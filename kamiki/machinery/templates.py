"""\
Kamiki Templates
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 09 December 2026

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
"""

import re
import types
import typing as t

import jinja2
from docutils.parsers.rst import Directive as DocutilsDirective
from docutils.parsers.rst import directives
from docutils.parsers.rst import roles
from sphinx.jinja2glue import BuiltinTemplateLoader

from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import disabled_note
from kamiki.machinery.config import groups
from kamiki.machinery.config import off_groups
from kamiki.machinery.config import page_of
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import suggestion

if t.TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.builders import Builder
    from sphinx.config import Config as SphinxConfig

SUFFIX: t.Final[str] = ".jinja"
NAME: t.Final[str] = "kamiki"
WORDS: t.Final[str] = r"[a-z0-9]+(?:-[a-z0-9]+)*"
BEM_NAME: t.Final[re.Pattern[str]] = re.compile(
    rf"km-{WORDS}(?:__{WORDS})?(?:--{WORDS})?"
)
DOCUTILS_CLASSES: t.Final = directives.class_option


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
        """Return the name and the name with each modifier."""
        return " ".join(
            (str(self), *(f"{self}--{each}" for each in modifiers))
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
    :param directive: The values of one use of a directive, for its
        template.
    """

    _pagename: str
    _doctree: nodes.document | None

    def __init__(
        self,
        pagename: str,
        doctree: nodes.document | None,
        directive: Values | None = None,
    ) -> None:
        """Keep the page, and the values of a directive if given."""
        vars(self).update(_pagename=pagename, _doctree=doctree)
        if directive is not None:
            vars(self)["directive"] = directive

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


@events.on("builder-inited", html=True)
def bridge(app: Sphinx) -> None:
    """Add the template folder of each active plugin to Sphinx.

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
    templates.environment.autoescape = escapes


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
