"""\
Kamiki Bundles
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 10 December 2026

The machinery joins the CSS of the active plugins into one
`_static/kamiki.css` and their JS into one `_static/kamiki.js`, by the
name of the plugin. A plugin keeps its files next to its module, with
the name of the plugin::

    kamiki_code_explain/__init__.py
    kamiki_code_explain/code_explain.css
    kamiki_code_explain/code_explain.js

The CSS of a plugin styles only its own blocks: `km-<plugin>` and the
block of each of its directives and roles. A file `head.js` goes in
the head of each page, at the place that `head_order` gives::

    class CodeExplain(Directive):
        head_order = 40

Templates read the head scripts as `kamiki.head`. A plugin that is off
adds no CSS, no JS and no head script.
"""

import contextlib
import os
import os.path as p
import re
import typing as t

import lightningcss
from sphinx.util import logging

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import Config
from kamiki.machinery.config import path
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.templates import NAME
from kamiki.machinery.templates import Namespace

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.builders import Builder

STATIC: t.Final[str] = "_static"
HEAD: t.Final[str] = "head.js"
SUFFIXES: t.Final[tuple[str, ...]] = (".css", ".js")
BROWSERS: t.Final[tuple[str, ...]] = (
    "chrome >= 120",
    "edge >= 120",
    "firefox >= 121",
    "ios_saf >= 17",
    "opera >= 106",
    "safari >= 17",
    "samsung >= 25",
)
BASIC_FILES: t.Final[tuple[str, ...]] = (
    "basic.css",
    "file.png",
    "minus.png",
    "plus.png",
)
NOTICE: t.Final[re.Pattern[str]] = re.compile(r"/\*!.*?\*/", re.DOTALL)
COMMENT: t.Final[re.Pattern[str]] = re.compile(r"/\*.*?\*/", re.DOTALL)
BLOCK: t.Final[re.Pattern[str]] = re.compile(
    r"\.km-([a-z0-9]+(?:-[a-z0-9]+)*)"
)
CLOSE: t.Final[str] = "</script"

logger = logging.getLogger(__name__)
parts: t.Final[dict[str, list[tuple[str, str]]]] = {}


def collect() -> None:
    """Find the CSS, the JS and the head script of each active plugin.

    The loader calls it after the plugins load. It reads each head
    script one time, so `kamiki.head` is ready for each page.

    :raises KamikiError: For a `head.js` without `head_order`,
        `head_order` without a `head.js`, two plugins with one
        `head_order`, or a head script that closes its element.
    """
    orders = head_orders()
    parts.clear()
    scripts: dict[int, str] = {}
    for name in sorted({*plugins.folders, *orders}):
        folder = plugins.folders.get(name, "")
        for suffix in SUFFIXES:
            if folder and p.isfile(file := p.join(folder, name + suffix)):
                parts.setdefault(suffix, []).append((name, file))
        head = p.join(folder, HEAD) if folder else ""
        order, cls = orders.get(name, (None, None))
        if cls is None:
            if head and p.isfile(head):
                raise KamikiError(
                    f"plugin {name!r}: expected head_order on a class for"
                    f" its {HEAD}, got none",
                    head,
                )
            continue
        if not (head and p.isfile(head)):
            raise KamikiError(
                f"{cls.__name__}: expected a {HEAD} next to plugin"
                f" {name!r} for head_order, got none",
                *cls.spec.place,
            )
        scripts[t.cast("int", order)] = inline(head)
    Namespace.head = tuple(scripts[order] for order in sorted(scripts))


def head_orders() -> dict[str, tuple[int, type[Config]]]:
    """Return the `head_order` of each active plugin that sets one.

    :return: The order and the first class that sets it, by plugin.
    :raises KamikiError: For `head_order` on a class of the site, two
        classes of one plugin that do not agree, or two plugins with
        one `head_order`.
    """
    found: dict[str, tuple[int, type[Config]]] = {}
    taken: dict[int, str] = {}
    for group, cls in config.groups.items():
        if (order := cls.spec.head_order) is None:
            continue
        if (plugin := plugins.plugin_names.get(group)) is None:
            raise KamikiError(
                f"{cls.__name__}: expected head_order on a class of a"
                " plugin, got one on a class of the site; only a plugin has"
                f" a {HEAD}",
                *cls.spec.place,
            )
        first, owner = found.setdefault(plugin, (order, cls))
        if order != first:
            raise KamikiError(
                f"{cls.__name__}: expected head_order = {first} as in"
                f" {path(owner)}, got {order}; all classes of the plugin"
                f" {plugin} must agree",
                *cls.spec.place,
            )
        if taken.setdefault(order, plugin) != plugin:
            raise KamikiError(
                f"{cls.__name__}: expected a head_order that no other"
                f" plugin has, got {order}, which plugin"
                f" {taken[order]!r} has",
                *cls.spec.place,
            )
    return found


def read(file: str) -> str:
    """Return the text of a file of a plugin.

    :param file: The file.
    :return: The text, without the space at its end.
    :raises KamikiError: For a file that is not UTF-8 text.
    """
    try:
        with open(file, encoding="utf-8-sig") as f:
            return f.read().rstrip()
    except (OSError, UnicodeDecodeError) as error:
        raise KamikiError(f"expected UTF-8 text, got {error}", file) from None


def inline(file: str) -> str:
    """Return the text of a head script, which goes in `<script>`.

    :param file: The `head.js` of a plugin.
    :return: The text.
    :raises KamikiError: For a text that closes the element, which
        would end the script early.
    """
    text = read(file)
    if (at := text.lower().find(CLOSE)) >= 0:
        raise KamikiError(
            f"{HEAD}: expected no {CLOSE!r} in it, got one, so the script"
            " would end early",
            file,
            text.count("\n", 0, at) + 1,
        )
    return text


@events.on("builder-inited", html=True)
def link(app: Sphinx) -> None:
    """Link `kamiki.css` and `kamiki.js` on each page that has text.

    :param app: The Sphinx application.
    """
    if ".css" in parts:
        app.add_css_file(f"{NAME}.css", priority=700)
    if ".js" in parts:
        app.add_js_file(f"{NAME}.js", loading_method="defer")


@events.on("write-started", html=True)
def join(app: Sphinx, _builder: Builder) -> None:
    """Write `kamiki.css` and `kamiki.js` into `_static`.

    Sphinx copies the static files after this event and makes the
    `?v=` checksum of each page from the file in `_static`, so the
    checksum is of the bytes that a browser gets. A file of the same
    name in `html_static_path` replaces the file of Kamiki.

    :param app: The Sphinx application.
    :param _builder: The builder.
    :raises KamikiError: For CSS of a plugin that styles a block that
        is not its own.
    """
    folder = p.join(app.outdir, STATIC)
    os.makedirs(folder, exist_ok=True)
    for suffix, found in parts.items():
        texts = []
        for plugin, file in found:
            text = read(file)
            if suffix == ".css":
                check_blocks(plugin, file, text)
            texts.append(text)
        joined = "\n".join(texts) + "\n"
        if suffix == ".css":
            joined = minified(joined)
        with open(p.join(folder, NAME + suffix), "w", encoding="utf-8") as f:
            f.write(joined)


def blocks_of(plugin: str) -> set[str]:
    """Return the BEM blocks of a plugin, without `km-`.

    :param plugin: The name of the plugin, for example `code_explain`.
    :return: The block of the plugin name and the block of each of its
        directives and roles, for example `code-explain`.
    """
    return {plugin.replace("_", "-")} | {
        cls.spec.bem.block
        for group, cls in config.groups.items()
        if plugins.plugin_names.get(group) == plugin
        and hasattr(cls.spec, "bem")
    }


def check_blocks(plugin: str, file: str, text: str) -> None:
    """Check that the CSS of a plugin styles only its own blocks.

    :param plugin: The name of the plugin.
    :param file: The CSS file.
    :param text: The text of the file.
    :raises KamikiError: For a block that is not a block of the plugin,
        at its line.
    """
    own = blocks_of(plugin)
    plain = COMMENT.sub(lambda found: "\n" * found[0].count("\n"), text)
    for number, line in enumerate(plain.splitlines(), 1):
        for block in BLOCK.findall(line):
            if block not in own:
                names = ", ".join(f"km-{each}" for each in sorted(own))
                raise KamikiError(
                    f"plugin {plugin!r}: expected its own blocks ({names}),"
                    f" got km-{block}; a plugin styles only its own blocks",
                    file,
                    number,
                )


def minified(text: str) -> str:
    """Return the CSS minified for the browsers of Kamiki.

    :param text: The joined CSS.
    :return: The minified CSS. Each `/*! */` notice stays at the top.
        When lightningcss refuses the CSS, a warning tells the user and
        the text stays as it is.
    """
    try:
        css = lightningcss.process_stylesheet(
            text,
            filename=f"{NAME}.css",
            browsers_list=list(BROWSERS),
            minify=True,
        )
    except ValueError as error:
        logger.warning(
            "%s.css stays unminified: %s",
            NAME,
            error,
            type="kamiki",
            subtype="css",
        )
        return text
    notices = "".join(
        f"{notice}\n" for notice in NOTICE.findall(text) if notice not in css
    )
    return notices + css


@events.on("build-finished", html=True)
def remove_basic_files(app: Sphinx, exception: Exception | None) -> None:
    """Remove the files of the basic theme that Kamiki does not use.

    :param app: The Sphinx application.
    :param exception: What stopped the build, or `None`.
    """
    if exception:
        return
    for name in BASIC_FILES:
        with contextlib.suppress(FileNotFoundError):
            os.remove(p.join(app.outdir, STATIC, name))
