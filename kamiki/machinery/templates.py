"""\
Kamiki Templates
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 10 December 2026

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

    {{ kamiki.byline.align }}
    {{ kamiki.reading_time.minutes }}

The template of a directive also reads `kamiki.directive.<name>`. The
object cannot change, and an unknown name stops the build with the
closest name.

docutils changes each class name in rST into the form of an id, so
`km-byline__title` becomes `km-byline-title`. The machinery keeps each
Kamiki BEM name as it is written, in each `:class:` option, in
`.. class::` and in `.. role::`::

    .. container:: km-text--lead

All other names keep the form of docutils.

docutils writes a mistake in rST as a message in the page and
continues. The machinery stops the build at the first error.

A text in a template is translated with `_` and `ngettext`. A text
with keywords is formatted, and each value is escaped in a `.jinja`
template. `ngettext` always gives `num`::

    {{ _("By %(name)s", name=kamiki.directive.author) }}
    {{ ngettext("%(num)d min read", "%(num)d mins read", minutes) }}

The filter `km_classes` joins class names with one space and drops
the empty ones::

    <div class="{{ [bem(align), classes]|km_classes }}">
"""

import contextlib
import logging
import os
import os.path as p
import re
import types
import typing as t

import jinja2
import markupsafe
from docutils import nodes
from docutils.parsers.rst import Directive as DocutilsDirective
from docutils.parsers.rst import directives
from docutils.parsers.rst import roles
from docutils.transforms import Transform
from docutils.utils import Reporter
from sphinx.jinja2glue import BuiltinTemplateLoader
from sphinx.locale import get_translator

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Config
from kamiki.machinery.config import Spec
from kamiki.machinery.config import disabled_note
from kamiki.machinery.config import groups
from kamiki.machinery.config import line_of
from kamiki.machinery.config import off_groups
from kamiki.machinery.config import page_of
from kamiki.machinery.config import parent_of
from kamiki.machinery.config import path
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import suggestion

if t.TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable

    from jinja2.runtime import Context
    from sphinx.application import Sphinx
    from sphinx.builders import Builder
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment
    from sphinx.writers.html5 import HTML5Translator

SUFFIX: t.Final[str] = ".jinja"
NAME: t.Final[str] = "kamiki"
PACKAGE: t.Final[str] = p.dirname(p.dirname(__file__))
THEME: t.Final[str] = p.join(PACKAGE, "theme")
LOCALE: t.Final[str] = p.join(PACKAGE, "locale")
BASIC_FILES: t.Final[tuple[str, ...]] = (
    "basic.css",
    "file.png",
    "minus.png",
    "plus.png",
)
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
LISTED: t.Final[re.Pattern[str]] = re.compile(
    r"^\s*- `([\w-]+)`:", re.MULTILINE
)


def classes(argument: str) -> list[str]:
    """Read the class names of rST, and keep each Kamiki BEM name.

    :param argument: The names, between spaces.
    :return: Each Kamiki BEM name as it is written, and each other
        name in the form of docutils.
    :raises ValueError: For no names, as in docutils.
    """
    made = DOCUTILS_CLASSES(argument)
    return [
        given if BEM_NAME.fullmatch(given) else each
        for given, each in zip(argument.split(), made, strict=True)
    ]


@events.on("config-inited", priority=150)
def keep_bem(_app: Sphinx, _config: SphinxConfig) -> None:
    """Give each rST class option the function `classes`.

    The machinery changes the function of docutils, which the
    directives of later imports and `.. class::` read, and the function
    in the options of each directive and role that is loaded.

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
    """Replace the docutils class function in a dict of options."""
    if isinstance(options, dict):
        for name, value in options.items():
            if value is DOCUTILS_CLASSES:
                options[name] = classes


class BEM:
    """A class name of Kamiki in the BEM form.

    The machinery gives each directive its block, so a directive does
    not write its own name::

        class Byline(Directive):
            @property
            def look(self):
                return self.bem(self.align)

    `self.bem` is `km-byline`, `self.bem("center")` is `km-byline
    km-byline--center` and `self.bem.reading_time` is
    `km-byline__reading-time`. A template reads the same names from
    `kamiki.directive.bem`.

    Jinja reads `unsafe_callable`, `alters_data` and `jinja_pass_arg`
    on each object that a template calls, so these names are class
    attributes with the values of a plain callable, not elements.

    :param block: The block without `km-`, for example `byline`.
    :param element: The element, if this is an element of the block.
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
        """Return an element of the block, for example `bem.title`.

        :raises KamikiError: For an element of an element, which BEM
            does not permit.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        if self.element:
            raise KamikiError(
                f"{self}.{name}: expected an element of a block, got an"
                " element of an element"
            )
        if (found := self._elements.get(name)) is None:
            found = self._elements[name] = BEM(
                self.block, name.replace("_", "-")
            )
        return found

    def __call__(self, *modifiers: str) -> str:
        """Return the name and the name with each modifier.

        An empty modifier adds nothing, so `bem(self.align)` is
        `km-byline` when `align` is empty.
        """
        return " ".join(
            (str(self), *(f"{self}--{each}" for each in modifiers if each))
        )

    def __str__(self) -> str:
        """Return the name, for example `km-byline__title`."""
        element = f"__{self.element}" if self.element else ""
        return f"km-{self.block}{element}"


class Values(types.SimpleNamespace):
    """The values of one group of `kamiki`. They cannot change.

    :param path: The path of the group, for example `kamiki.byline`.
    :param values: The values by name.
    """

    _path: str

    def __init__(self, path: str, values: dict[str, t.Any]) -> None:
        """Keep the values as attributes, which a template reads."""
        super().__init__(**values)
        vars(self)["_path"] = path

    def __getattr__(self, name: str) -> t.NoReturn:
        """Stop the build for a name that is not a value.

        :raises KamikiError: For an unknown name, with the closest
            name.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        names = [each for each in vars(self) if not each.startswith("_")]
        raise KamikiError(
            f"{self._path}.{name}: expected a Kamiki value, got an unknown"
            f" name{suggestion(name, names)}"
        )

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"{self._path} cannot change")


class Namespace:
    """The `kamiki` object of one page.

    A group gets its values the first time that a template reads it.
    Each later read is a plain attribute lookup.

    :param pagename: The page, for example `guide/intro`.
    :param doctree: The page, or `None` for a page without a doctree.
    :param uses: The values of one use of a directive or a role, as
        `directive` or `role`, for its template.
    """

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
                f" one for plugin {plugin!r}, which is off"
            )
        if (cls := groups.get(name)) is None:
            raise KamikiError(
                f"{NAME}.{name}: expected a Kamiki group, got an unknown"
                f" name{suggestion(name, groups)}{disabled_note()}"
            )
        found = page_of(cls, self._pagename, self._doctree)
        names = [*cls.spec.values]
        if not hasattr(cls.spec, "directive"):
            names += cls.spec.properties
        if cls.spec.icons:
            names.append("icons")
        values = Values(
            f"{NAME}.{name}", {each: getattr(found, each) for each in names}
        )
        vars(self)[name] = values
        return values

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"{NAME} cannot change")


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
        conf_py = p.join(app.confdir, "conf.py")
        raise KamikiError(
            f"extensions: expected {NAME!r} in it, got"
            f" {app.config.extensions!r}; the theme needs the extension",
            conf_py,
            line_of(conf_py, "extensions"),
        )
    app.add_html_theme(NAME, THEME)
    app.add_message_catalog("sphinx", LOCALE)


@events.on("builder-inited", html=True)
def bridge(app: Sphinx) -> None:
    """Make the template bridge of Sphinx ready for Kamiki.

    It adds the template folder of each active plugin, the escape by
    name, the translations of Kamiki and the filter `km_classes`.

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
    """Translate a text, and format it with its keywords."""
    return formatted(context, get_translator().gettext(text), values)


@jinja2.pass_context
def ngettext(
    context: Context, one: str, more: str, num: int, **values: t.Any
) -> str:
    """Translate a text for a number, and format it with `num`."""
    text = get_translator().ngettext(one, more, num)
    return formatted(context, text, {"num": num, **values})


def joined(names: Iterable[t.Any]) -> str:
    """Join class names with one space, and drop the empty ones.

    :param names: Names, and lists of names, for example
        `[bem("center"), classes]`.
    :return: For example `km-byline km-byline--center km-text--lead`.
    """
    found: list[str] = []
    for each in names:
        if isinstance(each, list | tuple):
            found += map(str, each)
        elif each:
            found.append(str(each))
    return " ".join(each for each in found if each)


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
            os.remove(p.join(app.outdir, "_static", name))


def bridged(builder: Builder) -> BuiltinTemplateLoader:
    """Return the template bridge of Sphinx.

    :param builder: The builder.
    :raises KamikiError: For a site that sets another bridge with
        `template_bridge`.
    """
    templates = getattr(builder, "templates", None)
    if not isinstance(templates, BuiltinTemplateLoader):
        raise KamikiError(
            "expected the template bridge of Sphinx, got"
            f" {type(templates).__name__}; Kamiki renders its templates"
            " through it"
        )
    return templates


def escapes(name: str | None) -> bool:
    """Return whether a template escapes each value."""
    return name is not None and name.endswith(SUFFIX)


def has(builder: Builder, name: str) -> bool:
    """Return whether a template exists.

    :param builder: The builder.
    :param name: The template, for example `byline/byline.html.jinja`.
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

    :cvar template: The template, when it is not the template of the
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
        :raises KamikiError: For a name that rST cannot use, or a
            docstring that does not list each option.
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
                f" between hyphens, got {name!r}",
                *spec.place,
            )
        parent = parent_of(cls)
        cls.spec = Spec(
            **{
                **vars(spec),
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

    def fail(self, message: str) -> t.NoReturn:
        """Stop the build at the line of the use.

        A directive stops the build for an input that it refuses::

            if self.scheme == "chevron" and self.fa_icon:
                self.fail(":fa-icon: expected no icon with chevron")

        :param message: The message, without the name of the use.
        :raises KamikiError: Always.
        """
        source, line = self.get_source_info()
        raise KamikiError(f"{self.name}: {message}", source or "", line or 0)

    def read(self, option: str, text: str | None) -> t.Any:
        """Read the text of an option with the contract of its value.

        :param option: The name of the option, for example `max-tries`.
        :param text: The text of the option.
        :return: The checked value.
        :raises KamikiError: For an unknown option, or a value that its
            contract refuses.
        """
        known = self.spec.options
        if option not in known:
            self.fail(
                f":{option}: expected an option of the {self._kind}, got an"
                f" unknown name{suggestion(option, [*self._common, *known])}"
            )
        try:
            return self.spec.values[known[option]].parse(text)
        except (TypeError, ValueError) as error:
            self.fail(f":{option}: {error}")


def documented(cls: type[Markup]) -> None:
    """Check that the docstring of a class lists each option.

    :param cls: The class. A class without a docstring uses the
        docstring of its parent.
    :raises KamikiError: When the first `Options::` list of the
        docstring does not list each option, and only them.
    """
    text = next((base.__doc__ for base in cls.__mro__ if base.__doc__), "")
    block = text.partition("Options::")[2].split("::\n", 1)[0]
    listed = set(LISTED.findall(block))
    if listed != set(expected := [*cls._common, *cls.spec.options]):
        raise KamikiError(
            f"{cls.__name__}: expected the docstring to list"
            f" {sorted(expected)}, got {sorted(listed)}",
            *cls.spec.place,
        )


class Registered(t.NamedTuple):
    """One active directive or role, with its template."""

    cls: type[Markup]
    template: str
    renders: bool


registered: t.Final[dict[str, dict[str, Registered]]] = {
    "directive": {},
    "role": {},
}


def described(found: object, kind: str) -> str:
    """Return what already has a name, for an error.

    :param found: The directive or the role that has the name.
    :param kind: `directive` or `role`.
    :return: For example `a built-in role` or `a role of my_theme`.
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
    name, kind = cls.spec.name, cls._kind
    if other := registered[kind].get(name):
        owner = f"a {kind} of {path(other.cls)}"
    if owner:
        raise KamikiError(
            f"{cls.__name__}: {name!r} is already {owner} and can't be"
            f' used; give the class another name or set {kind} = "..."',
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
                    " got none",
                    *cls.spec.place,
                )


def visit(translator: HTML5Translator, node: km_directive | km_role) -> None:
    """Render one use of a directive or a role with its template.

    :param translator: The translator of the page.
    :param node: The node of the use.
    :raises nodes.SkipNode: Always. The template renders the content.
    """
    kind = node.kind
    cls, template, _ = registered[kind][node["km_name"]]
    builder = translator.builder
    pagename, doctree = builder.current_docname, translator.document
    use = page_of(cls, pagename, doctree)
    vars(use).update(
        node["km_values"], **node["km_parts"], name=node["km_name"]
    )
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


def content(
    translator: HTML5Translator, node: nodes.Element
) -> markupsafe.Markup:
    """Return the HTML of the parsed content of a use.

    :param translator: The translator of the page. It writes the
        content, as it writes the rest of the page.
    :param node: The node of the use.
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
    """Give the filter to each handler of the Sphinx log."""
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
    """Give Sphinx the transform that stops at the first error."""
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
            raise KamikiError(
                restated(message.children[0].astext()),
                message.get("source") or doctree["source"],
                message.get("line") or 0,
            )


def restated(text: str) -> str:
    """Return a message of docutils in the form of Kamiki.

    :param text: The message, for example `Unknown directive type
        "byline".`
    :return: The message on one line. For the name of a directive or a
        role of a plugin that is off, it names the plugin.
    """
    if not (found := UNKNOWN.fullmatch(text.strip())):
        flat = " ".join(text.split()).rstrip(".")
        return flat[:1].lower() + flat[1:]
    kind = "directive" if found["kind"] == "directive" else "role"
    name = found["name"]
    for group, plugin in off_groups.items():
        cls = config.classes[group]
        if issubclass(cls, Markup) and (cls._kind, cls.spec.name) == (
            kind,
            name,
        ):
            return (
                f"{name}: expected a {kind} of an active plugin, got one for"
                f" plugin {plugin!r}, which is off"
            )
    return f"{name}: expected a {kind}, got an unknown name{disabled_note()}"
