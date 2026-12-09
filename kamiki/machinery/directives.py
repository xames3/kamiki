"""\
Kamiki Directives
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 09 December 2026

`Directive` is the base of each Kamiki directive. A directive declares
its options as contracts, its docstring lists each option, and each
public property is a value of its template::

    class Byline(Directive):
        '''The byline directive.

        Options::

            - `align`: left, center or right.
            - `class`: More classes for the byline.
            - `name`: A name for links.
        '''

        has_content = True
        align = Choice(
            "left", "center", "right", default="left", config=True
        )

        @property
        def centered(self):
            return self.align == "center"

    kamiki.conf.byline.align = "center"

The class name gives the directive, so `Byline` gives `.. byline::`
and `CodeExplain` gives `.. code-explain::`. `directive = "banner"` in
the class body gives a new directive with its own group, and the
parent stays. An attribute `icon_position` gives the option
`:icon-position:`. A value comes from an rST option, unless its
contract says otherwise.

Each use of the directive is one instance. `run` checks the options
and gives one node, which keeps the given options, the arguments and
the parsed content. When Sphinx writes the page, the machinery makes
the instance again with each value in this order: the rST option, the
page metadata, conf.py and the default. It reads the properties and
renders the template, `byline/byline.html.jinja`, where each value is
`kamiki.directive.<name>`::

    <div class="km-byline">{{ kamiki.directive.content }}</div>
"""

import re
import types
import typing as t

from docutils import nodes
from docutils.parsers.rst import directives
from docutils.parsers.rst import languages
from markupsafe import Markup
from sphinx.util.docutils import SphinxDirective
from sphinx.util.docutils import new_document

from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery import templates
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Config
from kamiki.machinery.config import Spec
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.config import path
from kamiki.machinery.contracts import RESERVED
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import suggestion

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment
    from sphinx.writers.html5 import HTML5Translator

NAME: t.Final[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
LISTED: t.Final[re.Pattern[str]] = re.compile(
    r"^\s*- `([\w-]+)`:", re.MULTILINE
)
COMMON: t.Final[dict[str, Callable[[str], t.Any]]] = {
    "class": directives.class_option,
    "name": directives.unchanged,
}


class Options(dict[str, "Callable[[str], t.Any]"]):
    """The `option_spec` of a directive.

    It takes each option name, so that the directive itself can stop
    at an unknown name with the closest name.
    """

    def __missing__(self, name: str) -> Callable[[str], t.Any]:
        """Take an unknown option as text."""
        return directives.unchanged


class km_directive(nodes.Element):
    """The node of one use of a Kamiki directive.

    It keeps the directive name, the arguments and the values of the
    given rST options. The class is the same for all directives, so
    Sphinx can keep a directive of conf.py in its cache.
    """


class Directive(Config, SphinxDirective, abstract=True):
    """The base of each Kamiki directive.

    :cvar directive: The name in rST, when it is not the name of the
        class. A class that sets it gets its own group.
    :cvar has_content: Whether the directive takes content.
    :cvar required_arguments: The number of arguments that it needs.
    :cvar optional_arguments: The number of arguments that it can
        take after them.
    :cvar final_argument_whitespace: Whether the last argument can
        have spaces.
    :cvar template: The template, when it is not the template of the
        parent or of the convention.
    """

    directive = Attribute(Text(), own_group=True)
    template = Attribute(Text())
    has_content = Attribute(Switch(default=False))
    required_arguments = Attribute(Number(int, min=0, default=0))
    optional_arguments = Attribute(Number(int, min=0, default=0))
    final_argument_whitespace = Attribute(Switch(default=False))
    _conventions: t.ClassVar[dict[str, bool]] = {
        "config": False,
        "option": True,
    }

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Add the directive name and the options to the spec.

        :param keywords: What the parent class takes.
        :raises KamikiError: For an `option_spec` in the class body, a
            name that rST cannot use, or a docstring that does not
            list each option.
        """
        own = vars(cls).get("option_spec")
        super().__init_subclass__(**keywords)
        if "spec" not in vars(cls):
            return
        spec = cls.spec
        if own is not None:
            raise KamikiError(
                f"{cls.__name__}: expected the options as contracts, got an"
                " option_spec",
                *spec.place,
            )
        name = spec.directive or spec.group.replace("_", "-")
        if not NAME.fullmatch(name):
            raise KamikiError(
                f"{cls.__name__}: expected a directive name in lowercase"
                f" words between hyphens, got {name!r}",
                *spec.place,
            )
        options = {
            value.replace("_", "-"): value
            for value, contract in spec.values.items()
            if contract.option
        }
        cls.spec = Spec(
            **{
                **vars(spec),
                "directive": name,
                "options": types.MappingProxyType(options),
                "properties": properties_of(cls),
            }
        )
        cls.option_spec = Options(
            COMMON, **dict.fromkeys(options, directives.unchanged)
        )
        documented(cls)

    def __init__(self, *parts: t.Any) -> None:
        """Read one use of the directive.

        :param parts: What docutils gives each directive.
        :raises KamikiError: For an unknown option, or an option value
            that its contract refuses.
        """
        SphinxDirective.__init__(self, *parts)
        vars(self).update(vars(instances[self.spec.group]))
        known = self.spec.options
        for option, text in self.options.items():
            if option in COMMON:
                continue
            if option not in known:
                self.fail(
                    f":{option}: expected an option of the directive, got an"
                    f" unknown name{suggestion(option, [*COMMON, *known])}"
                )
            name = known[option]
            try:
                value = self.spec.values[name].parse(text)
            except (TypeError, ValueError) as error:
                self.fail(f":{option}: {error}")
            setattr(self, name, value)

    def fail(self, message: str) -> t.NoReturn:
        """Stop the build at the line of the directive.

        A directive stops the build for an input that it refuses::

            if self.scheme == "chevron" and self.fa_icon:
                self.fail(":fa-icon: expected no icon with chevron")

        :param message: The message, without the name of the directive.
        :raises KamikiError: Always.
        """
        source, line = self.get_source_info()
        raise KamikiError(f"{self.name}: {message}", source or "", line or 0)

    @property
    def env(self) -> BuildEnvironment:
        """Return the build environment, also when Sphinx writes."""
        return self._app.env

    @property
    def config(self) -> SphinxConfig:
        """Return the Sphinx configuration, also when Sphinx writes."""
        return self._app.config

    def run(self) -> list[nodes.Node]:
        """Give the node of the use, which the template renders later.

        :return: The node, with the parsed content when the directive
            takes content.
        """
        options = self.spec.options
        node = km_directive(
            directive=self.spec.directive,
            arguments=tuple(self.arguments),
            values={
                options[option]: getattr(self, options[option])
                for option in self.options
                if option in options
            },
            classes=self.options.get("class", []),
        )
        self.set_source_info(node)
        self.add_name(node)
        if self.has_content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def properties_of(cls: type[Directive]) -> tuple[str, ...]:
    """Return the public properties of a directive and its parents.

    :param cls: The directive.
    :return: The names, which are values of the template.
    :raises KamikiError: For a property with a name that Kamiki
        reserves.
    """
    names = dict.fromkeys(
        name
        for base in reversed(cls.__mro__)
        if issubclass(base, Directive) and base is not Directive
        for name, value in vars(base).items()
        if isinstance(value, property) and not name.startswith("_")
    )
    for name in names:
        if name in RESERVED:
            raise KamikiError(
                f"{cls.__name__}: expected a property name that Kamiki does"
                f" not reserve, got {name!r}",
                *cls.spec.place,
            )
    return tuple(names)


def documented(cls: type[Directive]) -> None:
    """Check that the docstring of a directive lists each option.

    :param cls: The directive. A class without a docstring uses the
        docstring of its parent.
    :raises KamikiError: When the first `Options::` list of the
        docstring does not list each option, and only them.
    """
    text = next((base.__doc__ for base in cls.__mro__ if base.__doc__), "")
    block = text.partition("Options::")[2].split("::\n", 1)[0]
    listed = set(LISTED.findall(block))
    if listed != set(expected := [*COMMON, *cls.spec.options]):
        raise KamikiError(
            f"{cls.__name__}: expected the docstring to list"
            f" {sorted(expected)}, got {sorted(listed)}",
            *cls.spec.place,
        )


@events.on("config-inited", priority=200)
def add_directives(app: Sphinx, _config: SphinxConfig) -> None:
    """Register the directive of each active class with Sphinx.

    :param app: The Sphinx application. Each extension has its
        directives at `config-inited`, so the machinery can find each
        name that is taken.
    :param _config: The Sphinx configuration.
    :raises KamikiError: For a name that docutils, Sphinx, another
        extension or another active directive has.
    """
    registered.clear()
    added: dict[str, type[Directive]] = {}
    for cls in groups.values():
        if not issubclass(cls, Directive):
            continue
        name = cls.spec.directive
        if other := added.get(name):
            owner = f"a directive of {path(other)}"
        else:
            owner = taken(app, name)
        if owner:
            raise KamikiError(
                f"{cls.__name__}: {name!r} is already {owner} and can't be"
                " used; give the class another name or set"
                ' directive = "..."',
                *cls.spec.place,
            )
        added[name] = cls
        root = plugins.chain(cls)[0].spec.directive
        folder = plugins.plugin_names.get(cls.spec.group, root)
        template = cls.spec.template or f"{folder}/{root}.html.jinja"
        registered[name] = cls, template
        app.add_directive(name, cls)
    app.add_node(km_directive, override=True, html=(visit, None))


registered: t.Final[dict[str, tuple[type[Directive], str]]] = {}


@events.on("builder-inited", priority=600, html=True)
def check_templates(app: Sphinx) -> None:
    """Check that each active directive has its template.

    :param app: The Sphinx application.
    :raises KamikiError: For a directive that renders with the base
        `run` and has no template.
    """
    for cls, template in registered.values():
        if cls.run is Directive.run and not templates.has(
            app.builder, template
        ):
            raise KamikiError(
                f"{cls.__name__}: expected the template {template!r}, got"
                " none",
                *cls.spec.place,
            )


def visit(translator: HTML5Translator, node: km_directive) -> None:
    """Render one use of a directive with its template.

    :param translator: The translator of the page.
    :param node: The node of the use.
    :raises nodes.SkipNode: Always. The template renders the content.
    """
    cls, template = registered[node["directive"]]
    site = instances[cls.spec.group]
    builder = translator.builder
    use = cls.__new__(cls)
    vars(use).update(vars(site.page(builder.current_docname)), _app=site._app)
    vars(use).update(node["values"], name=node["directive"])
    use.arguments = list(node["arguments"])
    values = {name: getattr(use, name) for name in cls.spec.values}
    values |= {name: getattr(use, name) for name in cls.spec.properties}
    values |= {"classes": node["classes"], "ids": node["ids"]}
    if cls.has_content:
        values["content"] = content(translator, node)
    translator.body.append(
        templates.render(builder, template, {"kamiki": {"directive": values}})
    )
    raise nodes.SkipNode


def content(translator: HTML5Translator, node: km_directive) -> Markup:
    """Return the HTML of the parsed content of a use.

    :param translator: The translator of the page. It writes the
        content, as it writes the rest of the page.
    :param node: The node of the use.
    """
    body, translator.body = translator.body, []
    for child in node.children:
        child.walkabout(translator)
    html, translator.body = "".join(translator.body), body
    return Markup(html)  # noqa: S704


def taken(app: Sphinx, name: str) -> str:
    """Return what already has a directive name, or nothing.

    :param app: The Sphinx application.
    :param name: The name of the directive.
    :return: For example `a built-in directive`. Sphinx finds a name of
        the std domain and of `primary_domain` first, so a directive
        with that name would never run.
    """
    english: t.Any = languages.get_language("en")
    found, _ = directives.directive(name, english, new_document("<kamiki>"))
    registry = app.registry
    for domain in ("std", app.config.primary_domain):
        if domain in registry.domains:
            names = {
                **registry.domains[domain].directives,
                **registry.domain_directives.get(domain, {}),
            }
            found = names.get(name, found)
    if found is None or (
        isinstance(found, type) and issubclass(found, Directive)
    ):
        return ""
    module = found.__module__
    if module.startswith(("docutils.", "sphinx.")) and not module.startswith(
        "sphinx.ext."
    ):
        return "a built-in directive"
    return f"a directive of {module}"
