"""\
Kamiki Templates
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 25 December 2026

The templates of the directives render through the template bridge of
Sphinx, so a site can replace each one in its `templates_path`. The
folder of each active plugin is a template folder under the name of
the plugin, so `byline/byline.html.jinja` is the template of the
byline plugin. A site replaces it with
`_templates/byline/byline.html.jinja`, which can extend the template
of the plugin::

    {% extends "!byline/byline.html.jinja" %}

A template whose name ends in `.jinja` escapes each value. The
templates of Sphinx keep their own rules.

Each template reads the values of Kamiki through one object, `kamiki`.
`kamiki.<group>.<name>` is the value of the page, else the value of
the site, else the default, and each public property of a Config
class is a value too::

    {{ kamiki.pager.align }}
    {{ kamiki.reading.minutes }}

The template of a directive also reads `kamiki.directive.<name>`. The
object can't change, and an unknown name stops the build with the
closest name.

A plugin adds a part to the head of each page with a template
`head.html.jinja` next to its module. The layout includes the part of
each active plugin, from `kamiki.parts.head`. A site replaces the part
of the preview plugin with `_templates/preview/head.html.jinja`.

docutils changes each class name in rST into the form of an id, so
`km-heading__above` becomes `km-heading-above`. The machinery keeps
each Kamiki BEM name as it's written, in each `:class:` option, in
`.. rst-class::` and in `.. role::`::

    .. container:: km-text--lead

All other names keep the form of docutils.

docutils writes a mistake in rST as a message in the page and
continues. The machinery stops the build at the first error.

A plugin gives its script text in the class attribute `strings`, each
text marked with `N_` for the catalogue. The machinery translates it
when the build starts, and the script reads it with `Kamiki.say`::

    class Permalink(Config):
        strings = {"copied": N_("Copied")}

    say("permalink.copied")

A text in a template is translated with `_` and `ngettext`. A text
with keywords is formatted, and each value is escaped in a `.jinja`
template. `ngettext` always gives `num`::

    {{ _("Content licensed under %(km_license)s.",
         km_license=km_license) }}
    {{ ngettext("%(num)d min read", "%(num)d mins read", minutes) }}

The filter `km_classes` joins class names with one space and drops
the empty ones::

    <span class="{{ [kamiki.role.bem, kamiki.role.classes]
                    |km_classes }}">
"""

import ast
import difflib
import json
import logging
import os
import os.path as p
import re
import types
import typing as t
from encodings.aliases import aliases

import jinja2
import markupsafe
import sphinx
from docutils import languages
from docutils import nodes
from docutils.parsers.rst import Directive as DocutilsDirective
from docutils.parsers.rst import directives
from docutils.parsers.rst import roles
from docutils.transforms import Transform
from docutils.utils import Reporter
from sphinx import addnodes
from sphinx.jinja2glue import BuiltinTemplateLoader
from sphinx.locale import get_translator

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import NEAR
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Config
from kamiki.machinery.config import Spec
from kamiki.machinery.config import children
from kamiki.machinery.config import conf_path
from kamiki.machinery.config import disabled_fix
from kamiki.machinery.config import groups
from kamiki.machinery.config import line_of
from kamiki.machinery.config import off_groups
from kamiki.machinery.config import page_of
from kamiki.machinery.config import parent_of
from kamiki.machinery.config import path
from kamiki.machinery.contracts import Contract
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import SHOWN
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import below
from kamiki.machinery.errors import either
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import one_of
from kamiki.machinery.errors import option
from kamiki.machinery.errors import option_line
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable

    from jinja2.runtime import Context
    from sphinx.application import Sphinx
    from sphinx.builders import Builder
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment
    from sphinx.writers.html5 import HTML5Translator

    from kamiki.machinery.errors import Form

SUFFIX: t.Final[str] = ".jinja"
NAME: t.Final[str] = "kamiki"
CACHE: t.Final[str] = "kamiki-jinja"
PACKAGE: t.Final[str] = p.dirname(p.dirname(__file__))
THEME: t.Final[str] = p.join(PACKAGE, "theme")
LOCALE: t.Final[str] = p.join(PACKAGE, "locale")
WORDS: t.Final[str] = r"[a-z0-9]+(?:-[a-z0-9]+)*"
BEM_NAME: t.Final[re.Pattern[str]] = re.compile(
    rf"km-{WORDS}(?:__{WORDS})?(?:--{WORDS})?"
)
DOCUTILS_CLASSES: t.Final = directives.class_option
NAMES: t.Final[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
UNKNOWN: t.Final[re.Pattern[str]] = re.compile(
    r"Unknown (?P<kind>directive|interpreted text role)(?: type)?"
    r' "(?P<name>.+)"\.'
)
ERROR_IN: t.Final[re.Pattern[str]] = re.compile(
    r'Error in "(?P<name>[^"]+)" directive: (?P<why>.*)'
)
OPTION_VALUE: t.Final[re.Pattern[str]] = re.compile(
    r'invalid option value: \(option: "(?P<option>[^"]+)"; value:'
    r" (?P<value>None|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\)"
    r" (?P<why>.*)"
)
UNKNOWN_OPTION: t.Final[re.Pattern[str]] = re.compile(
    r'unknown option: "(?P<option>[^"]+)"'
)
DUPLICATE: t.Final[re.Pattern[str]] = re.compile(
    r'invalid option data: duplicate option "(?P<option>[^"]+)"'
)
NOT_VALID: t.Final[re.Pattern[str]] = re.compile(
    r'"(?P<value>.*)" is not a valid value for the "(?P<option>[^"]+)"'
    r" option(?: within a substitution definition)?\. Valid values for"
    r' "[^"]+" are: (?P<values>.*)'
)
CONTENT: t.Final[re.Pattern[str]] = re.compile(
    r'Content block expected for the "(?P<name>[^"]+)" directive; none'
    r" found\."
)
COUNTS: t.Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (re.compile(r"([0-9]+) argument\(s\) required, ([0-9]+) supplied"), ""),
    (
        re.compile(
            r"maximum ([0-9]+) argument\(s\) allowed, ([0-9]+) supplied"
        ),
        "at most ",
    ),
)
CHOICES: t.Final[re.Pattern[str]] = re.compile(r"choose from (?P<values>.*)")
QUOTED: t.Final[re.Pattern[str]] = re.compile(r'"([^"]*)"')
ENCODING: t.Final[str] = "a known encoding"
LENGTH: t.Final[str] = "a length such as"
DOCUTILS: t.Final[str] = "docutils.parsers.rst.directives."
CONVERTERS: t.Final[dict[str, str]] = {
    f"{DOCUTILS}flag": "no value",
    f"{DOCUTILS}unchanged_required": "a value",
    f"{DOCUTILS}path": "a value",
    f"{DOCUTILS}uri": "a value",
    f"{DOCUTILS}nonnegative_int": "0 or more",
    "sphinx.directives.optional_int": "0 or more",
    f"{DOCUTILS}positive_int": "1 or more",
    f"{DOCUTILS}positive_int_list": "whole numbers of 1 or more such as 1 3",
    f"{DOCUTILS}percentage": "a percentage such as 50 or 50%",
    f"{DOCUTILS}length_or_unitless": f"{LENGTH} 200 or 10em",
    f"{DOCUTILS}length_or_percentage_or_unitless": f"{LENGTH} 300px or 50%",
    f"{DOCUTILS}class_option": "a class name such as wide-image",
    f"{__name__}.classes": "a class name such as wide-image",
    f"{DOCUTILS}encoding": ENCODING,
    f"{DOCUTILS}single_char_or_unicode": (
        "a character or a Unicode code such as * or U+2022"
    ),
    f"{DOCUTILS}single_char_or_whitespace_or_unicode": (
        "a character or a Unicode code such as * or U+2022"
    ),
    "builtins.int": "a whole number such as 1 or 10",
    "builtins.float": "a number such as 0.5 or 2",
}
LISTED: t.Final[re.Pattern[str]] = re.compile(
    r"^\s*- `([\w-]+)`:", re.MULTILINE
)


def classes(argument: str) -> list[str]:
    """Read the class names of rST, and keep each Kamiki BEM name.

    :param argument: The names, between spaces.
    :return: Each Kamiki BEM name as it's written, and each other name
        in the form of docutils.
    :raises ValueError: For no names, as in docutils.
    """
    made = DOCUTILS_CLASSES(argument)
    return [
        given if BEM_NAME.fullmatch(given) else each
        for given, each in zip(argument.split(), made, strict=True)
    ]


class Classes(Contract):
    """Class names, with a space between them.

    The value is a tuple of names, each one as `classes` reads it::

        column = Classes()

        .. columns:: 2
            :column: km-text--lead
    """

    def check(self, value: t.Any, form: Form = repr) -> tuple[str, ...]:
        """Read the names as a tuple."""
        names = " ".join(value) if isinstance(value, tuple) else value
        try:
            return tuple(classes(names))
        except AttributeError, ValueError:
            raise ValueError(
                f"expected a class name such as {form('wide-image')}, got"
                f" {form(value)} instead"
            ) from None

    def parse(self, text: str | None) -> tuple[str, ...]:
        """Read the names."""
        if not text:
            raise ValueError(
                "expected a class name such as wide-image, got none instead"
            )
        return self.check(text, str)


@events.on("config-inited", priority=150)
def keep_bem(_app: Sphinx, _config: SphinxConfig) -> None:
    """Give each rST class option the function `classes`.

    The machinery changes the function of docutils, which the
    directives of later imports and `.. rst-class::` read, and the
    function in the options of each directive and role that is loaded.

    :param _app: The Sphinx application.
    :param _config: The Sphinx configuration.
    """
    directives.class_option = classes
    found: list[type] = [DocutilsDirective]
    while found:
        cls = found.pop()
        found += cls.__subclasses__()
        replace(vars(cls).get("option_spec"))
    for role in vars(roles).values():
        replace(getattr(role, "options", None))


def replace(options: object) -> None:
    """Replace the docutils class function in a dict of options.

    :param options: The options, or nothing.
    """
    if isinstance(options, dict):
        for name, value in options.items():
            if value is DOCUTILS_CLASSES:
                options[name] = classes


class BEM:
    """A class name of Kamiki in the BEM form.

    The machinery gives each directive and each role its block, so a
    template doesn't write the name::

        <span class="{{ kamiki.role.bem }}">

    For the button directive, `bem` is `km-button`, `bem("green")` is
    `km-button km-button--green` and `bem.icon` is `km-button__icon`.
    An underscore becomes a hyphen, so `bem.reading_time` of the byline
    is `km-byline__reading-time`. Python code reads the same names, as
    the heading directive reads `self.bem.above`.

    Jinja reads `unsafe_callable`, `alters_data` and `jinja_pass_arg`
    on each object that a template calls, so these names are class
    attributes with the values of a plain callable, not elements.

    :param block: The block without `km-`, for example `byline`.
    :param element: The element, if this is an element of the block,
        defaults to `""`.
    """

    __slots__ = ("_elements", "block", "element")
    unsafe_callable: t.Final[bool] = False
    alters_data: t.Final[bool] = False
    jinja_pass_arg: t.Final[None] = None

    def __init__(self, block: str, element: str = "") -> None:
        """Keep the block and the element."""
        self.block = block
        self.element = element
        self._elements: dict[str, BEM] = {}

    def __getattr__(self, name: str) -> BEM:
        """Return an element of the block, for example `bem.above`.

        :raises KamikiError: For an element of an element, which BEM
            doesn't permit.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        if self.element:
            raise KamikiError(
                f"{self}.{name}: expected an element of a block, got an"
                " element of an element instead"
            )
        if (found := self._elements.get(name)) is None:
            found = self._elements[name] = BEM(
                self.block, name.replace("_", "-")
            )
        return found

    def __call__(self, *modifiers: str) -> str:
        """Return the name and the name with each modifier.

        An empty modifier adds nothing, so `bem(self.scheme)` is
        `km-button` when `scheme` is empty.
        """
        return " ".join(
            (str(self), *(f"{self}--{each}" for each in modifiers if each))
        )

    def __str__(self) -> str:
        """Return the name, for example `km-heading__above`."""
        element = f"__{self.element}" if self.element else ""
        return f"km-{self.block}{element}"


class Values(types.SimpleNamespace):
    """The values of one group of `kamiki`. They can't change.

    :param path: The path of the group, for example `kamiki.pager`.
    :param values: The values by name.
    """

    _path: str

    def __init__(self, path: str, values: dict[str, t.Any]) -> None:
        """Keep the values as attributes, which a template reads."""
        super().__init__(**values)
        vars(self)["_path"] = path

    def __getattr__(self, name: str) -> t.NoReturn:
        """Stop the build for a name that isn't a value.

        :raises KamikiError: For an unknown name, with the closest
            name.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        names = [each for each in vars(self) if not each.startswith("_")]
        raise KamikiError(
            f"{self._path}: {unknown('a valid value', name, names, str)}"
        )

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"{self._path} can't change")


class Namespace:
    """The `kamiki` object of one page.

    A group gets its values the first time that a template reads it.
    Each later read is a plain attribute lookup.

    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :param doctree: The page, or `None` for a page without a doctree.
    :param uses: The values of one use of a directive or a role, as
        `directive` or `role`, for its template.
    :cvar directive: The values of one use of a directive.
    :cvar role: The values of one use of a role.
    :cvar head: The text of each head script, in its order. The
        machinery sets it one time for each build.
    :cvar transitions: The text of the transitions script, or empty
        when page transitions are off. The machinery sets it one time
        for each build.
    :cvar parts: The template parts of the active plugins, by the place
        in the page, for example `parts.head`. The machinery sets them
        one time for each build.
    :cvar strings: The translated `strings` of the active groups as
        JSON, by `<group>.<key>`, or empty when there are none. The
        machinery sets them one time for each build.
    """

    directive: Values
    role: Values
    head: tuple[str, ...] = ()
    transitions: str = ""
    parts: Values = Values(f"{NAME}.parts", {"head": ()})
    strings: str = ""
    _pagename: str
    _doctree: nodes.document | None

    def __init__(
        self, pagename: str, doctree: nodes.document | None, **uses: Values
    ) -> None:
        """Keep the page, and the values of a use if given."""
        vars(self).update(uses, _pagename=pagename, _doctree=doctree)

    def __getattr__(self, name: str) -> Values:
        """Return the values of an active group for the page.

        :raises KamikiError: For a group of a plugin that is off, or an
            unknown group.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        if plugin := off_groups.get(name):
            raise KamikiError(
                f"{NAME}.{name}: expected a group of an active plugin, got"
                f" one of plugin {plugin!r} instead, which is off"
            )
        if (cls := groups.get(name)) is None:
            raise KamikiError(
                f"{NAME}: "
                + unknown(
                    "a valid Kamiki group", name, groups, str, disabled_fix()
                )
            )
        values = vars(self)[name] = self._values(name, cls)
        return values

    def _values(self, group: str, cls: type[Config]) -> Values:
        """Return the values of a group for the page.

        :param group: The group, for example `nav`.
        :param cls: The class of the group.
        :return: The values, the public properties, the drawn icons and
            the values of each active group inside it, for example
            `kamiki.nav.tagline`.
        """
        found = page_of(cls, self._pagename, self._doctree)
        names = [*cls.spec.values]
        if not hasattr(cls.spec, "directive"):
            names += cls.spec.properties
        if cls.spec.icons:
            names.append("icons")
        values = {each: getattr(found, each) for each in names}
        for child in children.get(group, ()):
            values[child.rpartition(".")[2]] = self._values(
                child, groups[child]
            )
        return Values(f"{NAME}.{group}", values)

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"{NAME} can't change")


config.members.update(
    name for name in Namespace.__annotations__ if not name.startswith("_")
)


@events.on("html-page-context", priority=100, html=True)
def add_namespace(
    _app: Sphinx,
    pagename: str,
    _template: str,
    context: dict[str, t.Any],
    doctree: nodes.document | None,
) -> None:
    """Give the templates of a page the `kamiki` object.

    :param _app: The Sphinx application.
    :param pagename: The page.
    :param _template: The template of the page.
    :param context: The values of the templates of the page.
    :param doctree: The page, or `None` for a page without a doctree.
    """
    context[NAME] = Namespace(pagename, doctree)


def add_theme(app: Sphinx) -> None:
    """Give Sphinx the theme of Kamiki and its catalogue.

    The theme and the extension work only together, so conf.py sets
    both::

        extensions = ["kamiki"]
        html_theme = "kamiki"

    Sphinx loads the extension for `html_theme = "kamiki"` alone, so
    this stops that site with a clear error.

    :param app: The Sphinx application.
    :raises KamikiError: For the theme without the extension.
    """
    if NAME not in app.config.extensions:
        conf_py = conf_path(app)
        raise KamikiError(
            f"extensions: expected {NAME!r} in it, got"
            f" {app.config.extensions!r} instead",
            conf_py,
            line_of(conf_py, "extensions"),
        )
    app.add_html_theme(NAME, THEME)
    app.add_message_catalog("sphinx", LOCALE)


@events.on("builder-inited", html=True)
def bridge(app: Sphinx) -> None:
    """Make the template bridge of Sphinx ready for Kamiki.

    It adds the template folder of each active plugin, the escape by
    name, the translations of Kamiki and the filter `km_classes`. The
    compiled templates stay in the doctrees folder, so a later build
    compiles a template again only when its source, Sphinx or Kamiki
    changes.

    :param app: The Sphinx application. The folders come after the
        site `templates_path`, so a site template replaces a plugin
        template, and `!` finds the plugin template.
    :raises KamikiError: For a site that replaces the template bridge
        of Sphinx.
    """
    templates = bridged(app.builder)
    loader = jinja2.PrefixLoader(
        {
            name: jinja2.FileSystemLoader(folder)
            for name, folder in plugins.folders.items()
        }
    )
    loaders = t.cast("list[jinja2.BaseLoader]", templates.loaders)
    loaders.insert(templates.templatepathlen, loader)
    environment = templates.environment
    environment.autoescape = escapes
    translator = get_translator()
    environment.install_gettext_callables(  # type: ignore[attr-defined]
        gettext,
        ngettext,
        newstyle=False,
        pgettext=translator.pgettext,
        npgettext=translator.npgettext,
    )
    environment.filters["km_classes"] = joined
    folder = p.join(app.doctreedir, CACHE)
    os.makedirs(folder, exist_ok=True)
    versions = f"{sphinx.__version__}-{app.extensions[NAME].version}"
    environment.bytecode_cache = jinja2.FileSystemBytecodeCache(
        folder, f"{versions}-%s.cache"
    )


def N_(text: str) -> str:  # noqa: N802
    """Mark a text for the catalogue, which the machinery translates.

    :param text: The text in English.
    :return: The same text.
    """
    return text


@events.on("builder-inited", html=True)
def translate(_app: Sphinx) -> None:
    """Translate the `strings` of the active groups one time.

    :param _app: The Sphinx application.
    """
    gettext = get_translator().gettext
    found = {
        f"{group}.{key}": gettext(text)
        for group, cls in groups.items()
        for key, text in cls.spec.strings.items()
    }
    Namespace.strings = (
        json.dumps(found, separators=(",", ":")) if found else ""
    )


def formatted(context: Context, text: str, values: dict[str, t.Any]) -> str:
    """Return a translated text, formatted when it has values.

    :param context: The context of the template. In a `.jinja`
        template, each value is escaped.
    :param text: The translated text.
    :param values: The keywords of the call.
    :return: The text with the values, or the text as it is when there
        are none, so `_("100% sure")` stays correct.
    """
    if not values:
        return text
    if context.eval_ctx.autoescape:
        return markupsafe.Markup(text) % values  # noqa: S704
    return text % values


@jinja2.pass_context
def gettext(context: Context, text: str, **values: t.Any) -> str:
    """Translate a text, and format it with its keywords.

    :param context: The context of the template.
    :param text: The text in English.
    :param values: The keywords of the text.
    :return: The text in the language of the site.
    """
    return formatted(context, get_translator().gettext(text), values)


@jinja2.pass_context
def ngettext(
    context: Context, one: str, more: str, num: int, **values: t.Any
) -> str:
    """Translate a text for a number, and format it with `num`.

    :param context: The context of the template.
    :param one: The text in English for the number 1.
    :param more: The text in English for each other number.
    :param num: The number.
    :param values: The keywords of the text.
    :return: The text in the language of the site.
    """
    text = get_translator().ngettext(one, more, num)
    return formatted(context, text, {"num": num, **values})


def joined(names: Iterable[t.Any]) -> str:
    """Join class names with one space, and drop the empty ones.

    :param names: Names, and lists of names, for example
        `[kamiki.role.bem, kamiki.role.classes]`.
    :return: For example `km-sharpie km-text--lead`.
    """
    found: list[str] = []
    for each in names:
        if isinstance(each, list | tuple):
            found += map(str, each)
        elif each:
            found.append(str(each))
    return " ".join(each for each in found if each)


def bridged(builder: Builder) -> BuiltinTemplateLoader:
    """Return the template bridge of Sphinx.

    :param builder: The builder.
    :return: The template bridge.
    :raises KamikiError: For a site that sets another bridge with
        `template_bridge`.
    """
    templates = getattr(builder, "templates", None)
    if not isinstance(templates, BuiltinTemplateLoader):
        raise KamikiError(
            "template_bridge: expected the template bridge of Sphinx, got"
            f" {type(templates).__name__} instead"
        )
    return templates


def escapes(name: str | None) -> bool:
    """Return whether a template escapes each value.

    :param name: The template, or `None` for a template with no name.
    :return: Whether its name ends in `.jinja`.
    """
    return name is not None and name.endswith(SUFFIX)


def has(builder: Builder, name: str) -> bool:
    """Return whether a template exists.

    :param builder: The builder.
    :param name: The template, for example `byline/byline.html.jinja`.
    :return: Whether Sphinx finds the template.
    """
    templates = bridged(builder)
    try:
        templates.get_source(templates.environment, name)
    except jinja2.TemplateNotFound:
        return False
    return True


def render(builder: Builder, name: str, namespace: Namespace) -> str:
    """Render a template with the `kamiki` object.

    :param builder: The builder.
    :param name: The template, for example `byline/byline.html.jinja`.
    :param namespace: The `kamiki` object of the page.
    :return: The HTML.
    """
    return bridged(builder).render(name, {NAME: namespace})


class Options(dict[str, "Callable[[str], t.Any]"]):
    """The options of a directive or a role, for docutils.

    It takes each name, so that the directive or the role itself can
    stop at an unknown name with the closest name.
    """

    def __missing__(self, name: str) -> Callable[[str], t.Any]:
        """Take an unknown option as text."""
        return directives.unchanged


class km_directive(nodes.Element):
    """The node of one use of a Kamiki directive."""

    kind: t.ClassVar[str] = "directive"


class km_role(nodes.inline):
    """The node of one use of a Kamiki role."""

    kind: t.ClassVar[str] = "role"


class Markup(Config, abstract=True):
    """The base of each Kamiki directive and role.

    It gives a directive or a role its name, its options, its BEM block
    and its template, and it checks its docstring. The node of each use
    keeps the name, the given values and the parts of the use, so
    Sphinx can keep a class of conf.py in its cache. When Sphinx
    writes the page, the template renders the node.

    :cvar template: The template, when it isn't the template of the
        parent or of the convention.
    """

    template = Attribute(Text())
    _kind: t.ClassVar[str]
    _rules: t.ClassVar[bool] = False
    _common: t.ClassVar[tuple[str, ...]]
    _conventions: t.ClassVar[dict[str, bool]] = {
        "config": False,
        "option": True,
    }

    if t.TYPE_CHECKING:
        name: str

        def get_source_info(
            self, lineno: int | None = None
        ) -> tuple[t.Any, int | None]:
            """Return the file and the line of the use."""

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Add the name, the options and the BEM block to the spec.

        :param keywords: What the parent class takes.
        :raises KamikiError: For a name that rST can't use, or a
            docstring that doesn't list each option.
        """
        super().__init_subclass__(**keywords)
        if "spec" not in vars(cls):
            return
        spec = cls.spec
        kind = cls._kind
        name = getattr(spec, kind) or spec.group.replace("_", "-")
        if not NAMES.fullmatch(name):
            raise KamikiError(
                f"{cls.__name__}: expected a {kind} name in lowercase words"
                f" between hyphens, got {name!r} instead",
                *spec.place,
            )
        parent = parent_of(cls)
        cls.spec = Spec(
            **{
                **vars(spec),
                "kind": kind,
                "common": cls._common,
                "name": name,
                "options": types.MappingProxyType(
                    {
                        value.replace("_", "-"): value
                        for value, contract in spec.values.items()
                        if contract.option
                    }
                ),
                "bem": parent.spec.bem if parent else BEM(name),
            }
        )
        documented(cls)

    @property
    def bem(self) -> BEM:
        """Return the BEM block, for example `km-byline`."""
        return t.cast("BEM", self.spec.bem)

    @property
    def env(self) -> BuildEnvironment:
        """Return the build environment, also when Sphinx writes."""
        return self._app.env

    @property
    def config(self) -> SphinxConfig:
        """Return the Sphinx configuration, also when Sphinx writes."""
        return self._app.config

    def fail(self, message: str, at: str = "") -> t.NoReturn:
        """Stop the build at the line of the use, or of its option.

        A directive stops the build for an input that it refuses::

            if self.banner and self.swirl:
                self.fail(
                    ":swirl: expected no :banner:, got one instead",
                    "swirl",
                )

        :param message: The message, without the name of the use.
        :param at: The option that is wrong, if there is one, defaults
            to `""`. The error then shows the line of the option.
        :raises KamikiError: Always.
        """
        source, line = self.get_source_info()
        source, line = source or "", line or 0
        if at and source:
            line = option_line(source, line, at)
        raise KamikiError(f"{self.name}: {message}", source, line)

    def read(self, name: str, text: str | None) -> t.Any:
        """Read the text of an option with the contract of its value.

        :param name: The name of the option, for example `above`.
        :param text: The text of the option.
        :return: The checked value.
        :raises KamikiError: For an unknown option, or a value that its
            contract refuses.
        """
        known = self.spec.options
        if name not in known:
            names = [*self.spec.common, *known]
            self.fail(unknown("a valid option", name, names, option), name)
        try:
            return self.spec.values[known[name]].parse(text)
        except (TypeError, ValueError) as error:
            self.fail(f"{option(name)} {error}", name)


def documented(cls: type[Markup]) -> None:
    """Check that the docstring of a class lists each option.

    :param cls: The class. A class without a docstring uses the
        docstring of its parent.
    :raises KamikiError: When the first `Options::` list of the
        docstring doesn't list each option, and only them.
    """
    text = next((base.__doc__ for base in cls.__mro__ if base.__doc__), "")
    block = text.partition("Options::")[2].split("::\n", 1)[0]
    given = set(LISTED.findall(block))
    expected = {*cls.spec.common, *cls.spec.options}
    if missing := sorted(expected - given):
        message = f"expected {option(missing[0])} in it, got none instead"
    elif extra := sorted(given - expected):
        message = f"expected only its options, got {option(extra[0])} instead"
    else:
        return
    raise KamikiError(f"{cls.__name__}: docstring: {message}", *cls.spec.place)


class Registered(t.NamedTuple):
    """One active directive or role, with its template.

    :param cls: The class.
    :param template: The template, for example
        `byline/byline.html.jinja`.
    :param renders: Whether the template renders each use.
    """

    cls: type[Markup]
    template: str
    renders: bool


registered: t.Final[dict[str, dict[str, Registered]]] = {
    "directive": {},
    "role": {},
}


def taken(app: Sphinx, kind: str, name: str, found: object) -> str:
    """Return what already has a directive or role name, or nothing.

    :param app: The Sphinx application.
    :param kind: `directive` or `role`.
    :param name: The name of the directive or the role.
    :param found: What docutils has for the name, or `None`.
    :return: For example `a built-in role`. Sphinx finds a name of the
        std domain and of `primary_domain` first, so a directive or a
        role with that name would never run.
    """
    registry = app.registry
    for domain in ("std", app.config.primary_domain):
        if domain in registry.domains:
            names = {
                **getattr(registry.domains[domain], f"{kind}s"),
                **getattr(registry, f"domain_{kind}s").get(domain, {}),
            }
            found = names.get(name, found)
    cls = found if isinstance(found, type) else type(found)
    if found is None or issubclass(cls, Markup):
        return ""
    return described(found, kind)


def described(found: object, kind: str) -> str:
    """Return what already has a name, for an error.

    :param found: The directive or the role that has the name.
    :param kind: `directive` or `role`.
    :return: For example `a built-in role` or
        `a directive of kamiki_github`.
    """
    module = getattr(found, "__module__", None) or ""
    if module.startswith(("docutils.", "sphinx.")) and not module.startswith(
        "sphinx.ext."
    ):
        return f"a built-in {kind}"
    return f"a {kind} of {module}"


def register(cls: type[Markup], owner: str, *, renders: bool) -> None:
    """Register an active directive or role, with its template.

    :param cls: The class.
    :param owner: What already has the name, or nothing.
    :param renders: Whether its template renders it, which is true for
        the `run` of the base.
    :raises KamikiError: For a name that is taken.
    """
    name, kind = cls.spec.name, cls.spec.kind
    if other := registered[kind].get(name):
        owner = f"a {kind} of {path(other.cls)}"
    if owner:
        raise KamikiError(
            f"{cls.__name__}: expected a {kind} name that is free, got"
            f" {name!r} instead, which is {owner}; give the class another"
            f' name or set {kind} = "..."',
            *cls.spec.place,
        )
    root = plugins.chain(cls)[0].spec.name
    folder = plugins.plugin_names.get(cls.spec.group, root)
    template = cls.spec.template or f"{folder}/{root}.html.jinja"
    registered[kind][name] = Registered(cls, template, renders)


@events.on("builder-inited", priority=600, html=True)
def check_templates(app: Sphinx) -> None:
    """Check that each active directive and role has its template.

    :param app: The Sphinx application.
    :raises KamikiError: For a class that renders with the base `run`
        and has no template.
    """
    for each in registered.values():
        for cls, template, renders in each.values():
            if renders and not has(app.builder, template):
                raise KamikiError(
                    f"{cls.__name__}: expected the template {template!r},"
                    " got none instead",
                    *cls.spec.place,
                )


def visit(translator: HTML5Translator, node: km_directive | km_role) -> None:
    """Render one use of a directive or a role with its template.

    :param translator: The translator of the page.
    :param node: The node of the use.
    :raises nodes.SkipNode: Always. The template renders the content.
    """
    kind = node.kind
    if kind == "role" and linked(node):
        translator.body.append(translator.encode(node.astext()))
        raise nodes.SkipNode
    cls, template, _ = registered[kind][node["km_name"]]
    builder = translator.builder
    pagename, doctree = builder.current_docname, translator.document
    use = use_of(node, pagename, doctree)
    values = {name: getattr(use, name) for name in cls.spec.values}
    values |= {name: getattr(use, name) for name in cls.spec.properties}
    values |= node["km_parts"]
    if cls.spec.icons:
        values["icons"] = use.icons
    values |= {
        "bem": cls.spec.bem,
        "classes": node["classes"],
        "ids": node["ids"],
    }
    if kind == "directive" and node.children:
        values["content"] = content(translator, node)
    found = Namespace(
        pagename, doctree, **{kind: Values(f"{NAME}.{kind}", values)}
    )
    translator.body.append(render(builder, template, found))
    raise nodes.SkipNode


def use_of(
    node: km_directive | km_role,
    pagename: str,
    doctree: nodes.document | None,
) -> Markup:
    """Make the instance of one use of a directive or a role again.

    :param node: The node of the use.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :param doctree: The page.
    :return: The instance, with the values of the site, of the page and
        of the use, and with its node.
    """
    cls = registered[node.kind][node["km_name"]].cls
    use = page_of(cls, pagename, doctree)
    vars(use).update(
        node["km_values"],
        **node["km_parts"],
        name=node["km_name"],
        _node=node,
    )
    return use


def linked(node: nodes.Node | None) -> bool:
    """Return whether a role shows only its words.

    A title with a role also shows in a link, in the header, in the
    sidebar and in each list of pages.

    :param node: The role. Sphinx puts each title of a list of pages in
        a `compact_paragraph`.
    :return: Whether the role is in a link, in a list of pages or in
        the title of the page.
    """
    while node := node.parent if node else None:
        if isinstance(node, nodes.reference | addnodes.compact_paragraph):
            return True
        if isinstance(node, nodes.title):
            return isinstance(node.parent, nodes.document)
    return False


def content(
    translator: HTML5Translator, node: nodes.Element
) -> markupsafe.Markup:
    """Return the HTML of the parsed content of a use.

    :param translator: The translator of the page. It writes the
        content, as it writes the rest of the page.
    :param node: The node of the use.
    :return: The HTML, which the template doesn't escape.
    """
    body, translator.body = translator.body, []
    for child in node.children:
        child.walkabout(translator)
    html, translator.body = "".join(translator.body), body
    return markupsafe.Markup(html)  # noqa: S704


class Stopped(logging.Filter):
    """Stop an error of docutils that `stop_on_errors` reported.

    Sphinx keeps the messages of the pages that it reads, and it prints
    them after the build stops. The Kamiki error has the first one, so
    the filter removes each error of docutils after the stop.
    """

    def __init__(self) -> None:
        """Start with the build in progress."""
        super().__init__()
        self.stopped = False

    def filter(self, record: logging.LogRecord) -> bool:
        """Return whether Sphinx prints a record."""
        return not (
            self.stopped
            and getattr(record, "type", "") == "docutils"
            and record.levelno >= logging.ERROR
        )


stopped: t.Final[Stopped] = Stopped()


@events.on("builder-inited")
def hide_stopped(_app: Sphinx) -> None:
    """Give the filter to each handler of the Sphinx log.

    :param _app: The Sphinx application.
    """
    stopped.stopped = False
    for handler in logging.getLogger("sphinx").handlers:
        handler.addFilter(stopped)


class StopOnErrors(Transform):
    """Stop the build at the first error, before the smart quotes.

    The smart quotes of Sphinx change the quotes in each message, so
    the machinery reads the messages before them.
    """

    default_priority = 700

    def apply(self, **_keywords: t.Any) -> None:
        """Stop the build at the first error on the page."""
        stop_on_errors(self.document)


@events.on("config-inited", priority=200)
def add_stop(app: Sphinx, _config: SphinxConfig) -> None:
    """Give Sphinx the transform that stops at the first error.

    :param app: The Sphinx application.
    :param _config: The Sphinx configuration.
    """
    app.add_transform(StopOnErrors)


@events.on("doctree-read", priority=100)
def stop_late(_app: Sphinx, doctree: nodes.document) -> None:
    """Stop the build for an error from a transform after 700.

    :param _app: The Sphinx application.
    :param doctree: The page, just read.
    """
    stop_on_errors(doctree)


def stop_on_errors(doctree: nodes.document) -> None:
    """Stop the build at the first error that docutils gives.

    :param doctree: The page. docutils keeps the messages of the
        transforms apart from the page.
    :raises KamikiError: For the first error on the page.
    """
    for message in (
        *doctree.findall(nodes.system_message),
        *doctree.transform_messages,
    ):
        if message["level"] >= Reporter.ERROR_LEVEL:
            stopped.stopped = True
            source = message.get("source") or doctree["source"]
            text, line = restated(message, source, doctree)
            raise KamikiError(text, source, line)


def restated(
    message: nodes.system_message, source: str, doctree: nodes.document
) -> tuple[str, int]:
    """Return a message of docutils in the form of Kamiki.

    An error in an option points to the line of the option::

        figure: :align: expected either left, center or right, got
        centre instead; did you mean center?

    :param message: The message, for example
        `Unknown directive type "byline".`
    :param source: The file of the message.
    :param doctree: The page.
    :return: The message on one line and its line. A message that
        Kamiki doesn't know keeps the words of docutils.
    """
    line = message.get("line") or 0
    text = " ".join(message.children[0].astext().split())
    if found := UNKNOWN.fullmatch(text):
        return unknown_markup(found["kind"], found["name"]), line
    if found := CONTENT.fullmatch(text):
        return (
            f"{found['name']}: expected content, got none instead; indent it"
            " below the directive, after a blank line"
        ), line
    if not (found := ERROR_IN.fullmatch(text)):
        return lowered(text), line
    name, why = found["name"], found["why"].removesuffix(".")
    if found := OPTION_VALUE.fullmatch(why):
        spec = options_of(name, doctree)
        given = found["option"]
        return f"{name}: {option(given)} " + refused(
            spec.get(given), given_value(found["value"]), found["why"]
        ), option_line(source, line, given)
    if found := UNKNOWN_OPTION.fullmatch(why):
        given = found["option"]
        names = options_of(name, doctree)
        return f"{name}: " + unknown(
            "a valid option", given, names, option
        ), option_line(source, line, given)
    if found := DUPLICATE.fullmatch(why):
        given = found["option"]
        return (
            f"{name}: {option(given)} expected once, got twice instead",
            option_line(source, line, given, last=True),
        )
    if found := NOT_VALID.fullmatch(why):
        given = found["option"]
        values = QUOTED.findall(found["values"])
        return f"{name}: {option(given)} " + one_of(
            values, found["value"], str
        ), option_line(source, line, given)
    if why == "invalid option block" and (loose := not_options(source, line)):
        return (
            f'{name}: expected each option as ":name: value", got'
            f' "{loose[0]}" instead'
        ), loose[1]
    if why == "no content permitted":
        return (
            f"{name}: expected no content, got something instead; remove"
            " the indented text or change its indent"
        ), line
    for pattern, expected in COUNTS:
        if found := pattern.fullmatch(why):
            count, got = found.groups()
            noun = "argument" if count == "1" else "arguments"
            return (
                f"{name}: expected {expected}{count} {noun}, got {got} instead"
            ), line
    return f"{name}: {lowered(why)}", line


def lowered(text: str) -> str:
    """Return a text without its final point and with a lower start.

    :param text: The text, for example `No content permitted.`
    :return: The text, for example `no content permitted`.
    """
    text = text.removesuffix(".")
    return text[:1].lower() + text[1:]


def unknown_markup(kind: str, name: str) -> str:
    """Return the message for an unknown directive or role.

    :param kind: `directive` or `interpreted text role`.
    :param name: The name, as the page writes it.
    :return: For a name of a plugin that is off, the message names the
        plugin. Else it gives the closest known name.
    """
    kind = "directive" if kind == "directive" else "role"
    for group, plugin in off_groups.items():
        cls = config.classes[group]
        if (
            issubclass(cls, Markup)
            and cls.spec.kind == kind
            and (
                cls.spec.name == name
                or (
                    getattr(cls.spec, "domain", "")
                    and name.startswith(f"{cls.spec.name}:")
                )
            )
        ):
            return (
                f"{name}: expected a {kind} of an active plugin, got one of"
                f" plugin {plugin!r} instead, which is off"
            )
    module = directives if kind == "directive" else roles
    names = [
        *getattr(module, f"_{kind}_registry", {}),
        *getattr(module, f"_{kind}s", {}),
    ]
    if kind == "role":
        for cls, _, _ in registered["role"].values():
            value = cls.spec.values.get(cls.spec.domain)
            names += [
                f"{cls.spec.name}:{each}"
                for each in getattr(value, "choices", ())
            ]
    form = str if kind == "directive" else option
    return f"{kind}: " + unknown(
        f"a known {kind}", name, set(names), form, disabled_fix(), NEAR
    )


def options_of(name: str, doctree: nodes.document) -> dict[str, t.Any]:
    """Return the options of a directive, or none when it's unknown.

    :param name: The name of the directive, as the page writes it.
    :param doctree: The page.
    :return: The function of each option by its name.
    """
    english: t.Any = languages.get_language("en")
    found, _ = directives.directive(name, english, doctree)
    return dict(getattr(found, "option_spec", None) or {})


def given_value(text: str) -> str:
    """Return an option value of a docutils message as rST wrote it.

    :param text: The value as docutils writes it, for example `'wide'`
        or `None`.
    :return: The value, or `none` for no value.
    """
    value = ast.literal_eval(text)
    return (
        value.strip() if isinstance(value, str) and value.strip() else "none"
    )


def refused(converter: t.Any, got: str, why: str) -> str:
    """Return what an option expected and what it got.

    :param converter: The function of docutils that reads the option.
    :param got: The value, as rST wrote it.
    :param why: The words of docutils.
    :return: For example
        `expected a length such as 300px or 50%, got wide instead`.
    """
    if found := CHOICES.search(why):
        values = QUOTED.findall(found["values"])
        if got != "none":
            return one_of(values, got, str)
        if len(values) <= SHOWN:
            return f"expected {either(values, str)}, got none instead"
        return (
            "expected a valid value, got none instead; it takes"
            f" {listed(values, str)}"
        )
    name = f"{getattr(converter, '__module__', '')}." + getattr(
        converter, "__qualname__", ""
    )
    if (expected := CONVERTERS.get(name)) is None:
        return lowered(why)
    hint = encoding(got) if expected == ENCODING else ""
    return f"expected {expected}, got {got} instead{hint}"


def encoding(got: str) -> str:
    """Return the closest known encoding as a question, or nothing.

    :param got: The encoding, as rST wrote it.
    :return: For example `; did you mean utf-8?`, or nothing.
    """
    names = {**{each: each for each in aliases.values()}, **aliases}
    near = difflib.get_close_matches(got.lower(), list(names), 1)
    if not near:
        return ""
    return f"; did you mean {names[near[0]].replace('_', '-')}?"


def not_options(source: str, line: int) -> tuple[str, int] | None:
    """Return the first line among the options that isn't an option.

    :param source: The file of the directive.
    :param line: The line of the directive.
    :return: The text and the line, or `None` when it isn't found.
    """
    indent = None
    for number, text in below(source, line):
        size = len(text) - len(text.lstrip())
        if text.lstrip().startswith(":"):
            indent = size
        elif indent is not None and size <= indent:
            return text.strip(), number
    return None
