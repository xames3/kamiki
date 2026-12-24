"""\
Kamiki Directives
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 24 December 2026

`Directive` is the base of each Kamiki directive. A directive declares
its options as contracts, its docstring lists each option, and each
public property is a value of its template::

    class Repository(Directive):
        '''The repository directive.

        Options::

            - `hide-stars`: Whether the card has no stars.
            - `hide-forks`: Whether the card has no forks.
            - `class`: More classes for the card.
            - `name`: A name for links.
        '''

        has_content = True
        required_arguments = 1
        hide_stars = Switch(default=False)
        hide_forks = Switch(default=False)

        @property
        def url(self):
            return f"https://github.com/{self.arguments[0]}"

    .. repository:: xames3/slowtorch
        :hide-forks:

        A subset of core PyTorch features re-built in pure Python.

The class name gives the directive, so `Repository` gives
`.. repository::`, and two words get a hyphen, as in
`.. code-explain::`. A class that sets `directive` to another name
gives a new directive with its own group, and its parent stays. The
attribute `hide_stars` gives the option `:hide-stars:`. A value comes
from an rST option, unless its contract says otherwise.

Each use of the directive is one instance. `run` checks the options
and gives one node, which keeps the given options, the arguments and
the parsed content. When Sphinx writes the page, the machinery makes
the instance again with each value in this order: the rST option, the
page metadata, conf.py and the default. It reads the properties and
renders the template, `repository/repository.html.jinja`, where each
value is `kamiki.directive.<name>`::

    <a class="{{ kamiki.directive.bem }}"
       href="{{ kamiki.directive.url }}">
"""

import typing as t

from docutils.parsers.rst import directives
from docutils.parsers.rst import languages
from sphinx.util.docutils import SphinxDirective
from sphinx.util.docutils import new_document

from kamiki.machinery import events
from kamiki.machinery import templates
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError

if t.TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig


class Directive(templates.Markup, SphinxDirective, abstract=True):
    """The base of each Kamiki directive.

    :cvar directive: The name in rST, when it is not the name of the
        class. A class that sets it gets its own group.
    :cvar has_content: Whether the directive takes content.
    :cvar required_arguments: The number of arguments that it needs.
    :cvar optional_arguments: The number of arguments that it can
        take after them.
    :cvar final_argument_whitespace: Whether the last argument can
        have spaces.
    """

    directive = Attribute(Text(), own_group=True)
    has_content = Attribute(Switch(default=False))
    required_arguments = Attribute(Number(int, min=0, default=0))
    optional_arguments = Attribute(Number(int, min=0, default=0))
    final_argument_whitespace = Attribute(Switch(default=False))
    _kind: t.ClassVar[str] = "directive"
    _common: t.ClassVar[tuple[str, ...]] = ("class", "name")

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Give docutils the options of the directive.

        :param keywords: What the parent class takes.
        :raises KamikiError: For an `option_spec` in the class body.
        """
        own = vars(cls).get("option_spec")
        super().__init_subclass__(**keywords)
        if "spec" not in vars(cls):
            return
        if own is not None:
            raise KamikiError(
                f"{cls.__name__}: expected the options as contracts, got an"
                " option_spec instead",
                *cls.spec.place,
            )
        cls.option_spec = templates.Options(
            {"class": templates.classes, "name": directives.unchanged},
            **dict.fromkeys(cls.spec.options, directives.unchanged),
        )

    def __init__(self, *parts: t.Any) -> None:
        """Read one use of the directive.

        :param parts: What docutils gives each directive.
        :raises KamikiError: For an unknown option, or an option value
            that its contract refuses.
        """
        SphinxDirective.__init__(self, *parts)
        vars(self).update(vars(instances[self.spec.group]))
        for option, text in self.options.items():
            if option not in self._common:
                value = self.read(option, text)
                setattr(self, self.spec.options[option], value)

    def run(self) -> list[nodes.Node]:
        """Give the node of the use, which the template renders later.

        :return: The node, with the parsed content when the directive
            takes content.
        """
        options = self.spec.options
        node = templates.km_directive(
            km_name=self.spec.name,
            km_parts={"arguments": tuple(self.arguments)},
            km_values={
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
    templates.registered["directive"].clear()
    for cls in groups.values():
        if issubclass(cls, Directive):
            name = cls.spec.name
            templates.register(
                cls, taken(app, name), renders=cls.run is Directive.run
            )
            app.add_directive(name, cls)
    app.add_node(
        templates.km_directive, override=True, html=(templates.visit, None)
    )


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
    return templates.described(found, "directive")
