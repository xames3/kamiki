"""\
Kamiki Bundles
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 26 December 2026

The machinery joins the CSS of the theme and of the active plugins
into one `_static/kamiki.css`, and their JS into one
`_static/kamiki.js`. The file of the theme comes first, then the files
of the plugins by the name of the plugin. A plugin keeps its files
next to its module, with the name of the plugin::

    kamiki_github/__init__.py
    kamiki_github/github.css
    kamiki_github/github.js

The CSS of a plugin styles only its own blocks: `km-<plugin>` and the
block of each of its classes. It can also read a state of the page,
which the theme sets on `<html>`::

    :root:not(.km-document--icons-loaded) .km-search__submit > i {
        opacity: 0;
    }

The CSS of the theme styles no block of a plugin. `font.css` and
`code.css` of the theme are their own files. Kamiki minifies them and
links them before `kamiki.css`. A site replaces one with a file of the
same name in `html_static_path`.

A file `head.js` goes in the head of each page, in the sequence that
`order` gives::

    class More(Config):
        order = {"head": 20}

Templates read the head scripts as `kamiki.head`. A template next to
the module with the name of a place goes in that place of each page.
`head.html.jinja` goes in the head, and `shell.html.jinja` at the top
of the page before the header. `header.html.jinja` goes at the end of
the header, and `sidebar.html.jinja` below the title of the sidebar.
`eyebrow.html.jinja` goes in the line above the title of a page.
`after.html.jinja` goes after the content of a page, and
`footer.html.jinja` in the lines of the footer. Templates read them as
`kamiki.parts.<place>`, for example `kamiki.parts.after`. A part
`fold.html.jinja` wraps the content of each page, which it reads as
`km_body`; only one plugin can have it. A plugin that is off adds no
CSS, no JS and no part.

The line above the title also needs an `order`. The section of the page
is at 50. A part below 50 comes before it and a part above 50 comes
after it, with a dot between them. The part at 50 joins the section and
has its own mark, as the trail of `breadcrumbs`::

    class Updated(Config):
        order = {"eyebrow": 20}

Templates read these parts as `kamiki.parts.eyebrow.before`,
`kamiki.parts.eyebrow.section` and `kamiki.parts.eyebrow.after`.
"""

import contextlib
import operator
import os
import os.path as p
import re
import typing as t

import lightningcss
from sphinx.util import logging

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import ORDERED
from kamiki.machinery.config import Config
from kamiki.machinery.config import path
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import listed
from kamiki.machinery.templates import NAME
from kamiki.machinery.templates import THEME
from kamiki.machinery.templates import Namespace
from kamiki.machinery.templates import Values

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.application import Sphinx
    from sphinx.builders import Builder

STATIC: t.Final[str] = "_static"
HEAD: t.Final[str] = ORDERED["head"]
SECTION: t.Final[int] = 50
SIDES: t.Final[dict[str, Callable[[int, int], bool]]] = {
    "before": operator.lt,
    "section": operator.eq,
    "after": operator.gt,
}
TRANSITIONS: t.Final[str] = p.join(THEME, "transitions.js")
PLACES: t.Final[tuple[str, ...]] = (
    "head",
    "shell",
    "header",
    "sidebar",
    "eyebrow",
    "after",
    "footer",
    "fold",
)
ALONE: t.Final[frozenset[str]] = frozenset(("fold",))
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
SHEETS: t.Final[dict[str, int]] = {"font.css": 400, "code.css": 600}
BASIC_FILES: t.Final[tuple[str, ...]] = (
    "basic.css",
    "file.png",
    "minus.png",
    "plus.png",
)
NOTICE: t.Final[re.Pattern[str]] = re.compile(r"/\*!.*?\*/", re.DOTALL)
COMMENT: t.Final[re.Pattern[str]] = re.compile(r"/\*.*?\*/", re.DOTALL)
HEADER: t.Final[re.Pattern[str]] = re.compile(
    r"\A\s*/\*(?!!).*?\*/\s*", re.DOTALL
)
BLOCK: t.Final[re.Pattern[str]] = re.compile(
    r"\.km-([a-z0-9]+(?:-[a-z0-9]+)*)(--)?"
)
ROOT: t.Final[str] = "document"
CLOSE: t.Final[str] = "</script"

logger = logging.getLogger(__name__)
parts: t.Final[dict[str, list[tuple[str, str]]]] = {}


def collect() -> None:
    """Find the CSS, the JS and the parts of each active plugin.

    The loader calls it after the plugins load. It reads each head
    script one time, so `kamiki.head` is ready for each page. It also
    lists each part by its place, for example `header.html.jinja` in
    `kamiki.parts.header`.

    :raises KamikiError: For an `order` and a file that don't agree, or
        two plugins with one `order` in a place. Also for a head script
        that closes its element, or two plugins with a part of a place
        for one plugin.
    """
    parts.clear()
    for suffix in SUFFIXES:
        if p.isfile(file := p.join(THEME, NAME + suffix)):
            parts[suffix] = [("", file)]
    places: dict[str, list[str]] = {place: [] for place in PLACES}
    for name, folder in sorted(plugins.folders.items()):
        for suffix in SUFFIXES:
            if p.isfile(file := p.join(folder, name + suffix)):
                parts.setdefault(suffix, []).append((name, file))
        for place, found in places.items():
            part = f"{place}.html.jinja"
            if p.isfile(p.join(folder, part)):
                found.append(f"{name}/{part}")
    for place in ALONE:
        if len(found := places[place]) > 1:
            first, second = (part.partition("/")[0] for part in found[:2])
            raise KamikiError(
                f"plugin {first!r}: expected no other plugin with"
                f" {place}.html.jinja, got {second!r} instead",
                p.join(plugins.folders[first], f"{place}.html.jinja"),
            )
    theme = (inline(file),) if p.isfile(file := p.join(THEME, HEAD)) else ()
    Namespace.head = theme + tuple(
        inline(p.join(plugins.folders[name], HEAD))
        for name, _ in ordered("head")
    )
    line = ordered("eyebrow")
    sides = {
        side: tuple(
            f"{name}/{ORDERED['eyebrow']}"
            for name, order in line
            if compare(order, SECTION)
        )
        for side, compare in SIDES.items()
    }
    Namespace.parts = Values(
        f"{NAME}.parts",
        {place: tuple(found) for place, found in places.items()}
        | {"eyebrow": Values(f"{NAME}.parts.eyebrow", sides)},
    )


def ordered(place: str) -> list[tuple[str, int]]:
    """Return the active plugins in a place, from the lowest `order`.

    :param place: A place of `ORDERED`, for example `eyebrow`.
    :return: The name of each plugin, with its order.
    :raises KamikiError: For a file of the place without an `order`, or
        an `order` without the file.
    """
    file = ORDERED[place]
    orders = orders_of(place)
    files = {
        name: at
        for name, folder in plugins.folders.items()
        if p.isfile(at := p.join(folder, file))
    }
    for name in sorted({*files, *orders}):
        if name not in orders:
            raise KamikiError(
                f"plugin {name!r}: expected order for {place} on a class for"
                f" its {file}, got none instead",
                files[name],
            )
        if name not in files:
            _, cls = orders[name]
            raise KamikiError(
                f"{cls.__name__}: expected a {file} next to plugin {name!r}"
                " for order, got none instead",
                *cls.spec.place,
            )
    return sorted(
        ((name, order) for name, (order, _) in orders.items()),
        key=operator.itemgetter(1),
    )


def orders_of(place: str) -> dict[str, tuple[int, type[Config]]]:
    """Return the `order` of each active plugin that sets one.

    :param place: A place of `ORDERED`, for example `eyebrow`.
    :return: The order and the first class that sets it, by plugin.
    :raises KamikiError: For an `order` on a class of the site, two
        classes of one plugin that don't agree or two plugins with one
        `order`.
    """
    found: dict[str, tuple[int, type[Config]]] = {}
    taken: dict[int, str] = {}
    for group, cls in config.groups.items():
        if (order := cls.spec.order.get(place)) is None:
            continue
        if (plugin := plugins.plugin_names.get(group)) is None:
            raise KamikiError(
                f"{cls.__name__}: expected order on a class of a plugin, got"
                " one on a class of the site instead",
                *cls.spec.place,
            )
        first, owner = found.setdefault(plugin, (order, cls))
        if order != first:
            raise KamikiError(
                f"{cls.__name__}: expected {first} as order for {place} as"
                f" in {path(owner)}, got {order} instead",
                *cls.spec.place,
            )
        if taken.setdefault(order, plugin) != plugin:
            raise KamikiError(
                f"{cls.__name__}: expected an order for {place} that no"
                f" other plugin has, got {order} instead, which plugin"
                f" {taken[order]!r} has",
                *cls.spec.place,
            )
    return found


def read(file: str) -> str:
    """Return the text of a file of the theme or of a plugin.

    :param file: The file.
    :return: The text, without the space at its end.
    :raises KamikiError: For a file that isn't UTF-8 text.
    """
    try:
        with open(file, encoding="utf-8-sig") as f:
            return f.read().rstrip()
    except (OSError, UnicodeDecodeError) as error:
        raise KamikiError(
            f"expected UTF-8 text, got {error} instead", file
        ) from None


def inline(file: str) -> str:
    """Return the text of a head script, which goes in `<script>`.

    Each page carries the script, so its header comment stays in the
    file. A `/*!` notice stays in the page.

    :param file: The head script, for example the `head.js` of a
        plugin.
    :return: The text, with no header comment.
    :raises KamikiError: For a text that closes the element, which
        would end the script early.
    """
    text = read(file)
    if (at := text.lower().find(CLOSE)) >= 0:
        raise KamikiError(
            f"{HEAD}: expected no {CLOSE} in it, got one instead",
            file,
            text.count("\n", 0, at) + 1,
        )
    return HEADER.sub("", text, count=1)


@events.on("builder-inited", html=True)
def link(app: Sphinx) -> None:
    """Link the sheets of the theme, `kamiki.css` and `kamiki.js`.

    :param app: The Sphinx application.
    """
    for name, priority in SHEETS.items():
        app.add_css_file(name, priority=priority)
    if ".css" in parts:
        app.add_css_file(f"{NAME}.css", priority=700)
    if ".js" in parts:
        app.add_js_file(f"{NAME}.js", loading_method="defer")


@events.on("write-started", html=True)
def join(app: Sphinx, _builder: Builder) -> None:
    """Write the sheets, `kamiki.css` and `kamiki.js` into `_static`.

    Sphinx copies the static files after this event and makes the `?v=`
    checksum of each page from the file in `_static`. Thus the checksum
    is of the bytes that a browser gets. A file of the same name in
    `html_static_path` replaces the file of Kamiki.

    :param app: The Sphinx application.
    :param _builder: The builder.
    :raises KamikiError: For CSS of a plugin that styles a block that
        isn't its own, or CSS of the theme that styles a block of a
        plugin.
    """
    folder = p.join(app.outdir, STATIC)
    os.makedirs(folder, exist_ok=True)
    for name in SHEETS:
        text = minified(read(p.join(THEME, name)) + "\n", name)
        with open(p.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)
    for suffix, found in parts.items():
        texts = []
        for plugin, file in found:
            text = read(file)
            if suffix == ".css":
                check_blocks(plugin, file, text)
            texts.append(text)
        joined = "\n".join(texts) + "\n"
        if suffix == ".css":
            joined = minified(joined, NAME + suffix)
        with open(p.join(folder, NAME + suffix), "w", encoding="utf-8") as f:
            f.write(joined)


def blocks_of(plugin: str) -> set[str]:
    """Return the BEM blocks of a plugin, without `km-`.

    :param plugin: The name of the plugin, for example `glyph`.
    :return: The block of the plugin name and the block of each of its
        classes, for example `columns` and `column`. When a site gives
        a subclass its own block, the block of the parent stays.
    """
    return {plugin.replace("_", "-")} | {
        each.spec.bem.block
        for group, cls in config.groups.items()
        if plugins.plugin_names.get(group) == plugin
        for each in plugins.chain(cls)
    }


def check_blocks(plugin: str, file: str, text: str) -> None:
    """Check that CSS styles only the blocks of its owner.

    A plugin can read a state of the page, a modifier of `km-document`,
    but it can't style `km-document` itself.

    :param plugin: The name of the plugin, or nothing for the theme.
    :param file: The CSS file.
    :param text: The text of the file.
    :raises KamikiError: For a block that isn't a block of the plugin,
        or a block of a plugin in the theme, at its line.
    """
    own = blocks_of(plugin) if plugin else set()
    taken: dict[str, str] = {}
    if not plugin:
        taken = {
            block: other
            for other in plugins.folders
            for block in blocks_of(other)
        }
    plain = COMMENT.sub(lambda found: "\n" * found[0].count("\n"), text)
    for number, line in enumerate(plain.splitlines(), 1):
        for block, state in BLOCK.findall(line):
            if plugin and block == ROOT and state:
                continue
            if block in taken:
                raise KamikiError(
                    f"{NAME}.css: expected a block of the theme, got"
                    f" km-{block} instead, which plugin {taken[block]!r}"
                    " has",
                    file,
                    number,
                )
            if plugin and block not in own:
                names = listed((f"km-{each}" for each in sorted(own)), str)
                raise KamikiError(
                    f"plugin {plugin!r}: expected its own block {names} or a"
                    f" state km-{ROOT}--x, got km-{block} instead",
                    file,
                    number,
                )


def minified(text: str, name: str) -> str:
    """Minify the CSS for the browsers of Kamiki.

    :param text: The CSS.
    :param name: The name of its file in `_static`, for the messages.
    :return: The minified CSS. Each `/*! */` notice stays at the top.
        When lightningcss refuses the CSS, a warning tells the user and
        the text stays as it is.
    """
    try:
        css = lightningcss.process_stylesheet(
            text,
            filename=name,
            browsers_list=list(BROWSERS),
            minify=True,
        )
    except ValueError as error:
        logger.warning(
            "%s stays unminified: %s",
            name,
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
    """Remove the files of the basic theme that Kamiki doesn't use.

    :param app: The Sphinx application.
    :param exception: What stopped the build, or `None`.
    """
    if exception:
        return
    for name in BASIC_FILES:
        with contextlib.suppress(FileNotFoundError):
            os.remove(p.join(app.outdir, STATIC, name))
