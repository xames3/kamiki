"""\
Kamiki Directives
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 31 December 2026

`Directive` is the base of each Kamiki directive. A directive declares
its options as contracts, and its docstring lists each option. Each
public property is a value of its template::

    class Github(Directive):
        '''The github directive.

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

    .. github:: xames3/slowtorch
        :hide-forks:

        A subset of core PyTorch features re-built in pure Python.

The class name gives the directive, so `Github` gives `.. github::`,
and two words get a hyphen. A class that sets `directive` to another
name gives a new directive with its own group, and its parent stays.
The attribute `hide_stars` gives the option `:hide-stars:`. A value
comes from an rST option, unless its contract says otherwise.

Each use of the directive is one instance. `run` checks the options and
gives one node, which keeps the given options, the arguments and the
parsed content. When Sphinx writes the page, the machinery makes the
instance again with each value. The order is the rST option, the page
metadata, conf.py and the default. The machinery then reads the
properties and renders the template, `github/github.html.jinja`, where
each value is `kamiki.directive.<name>`::

    <a class="{{ kamiki.directive.bem }}"
       href="{{ kamiki.directive.url }}">

A directive also declares where it can go and what it can hold. Each
rule is a line of its class::

    class Byline(Directive):
        allowed_in = "page"
        once = True

    class Tabs(Directive):
        clickable = True
        wide = True
        allows = "tab"

    class Tab(Directive):
        allowed_in = "tabs"
        disallows = "tabs"

`disallows` also goes on a Config with the name of a docutils node, as
a note is no directive of Kamiki::

    class Admonition(Config):
        disallows = "columns"

A directive with `once` also gives its values to the page. Each
template of the page reads them, and a page without the directive has
the defaults::

    {{ kamiki.byline.backdrop }}

`disallow` declares a rule that depends on a value of the use, and
`rule` a rule between its options. A value with `argument=True` is the
argument of the directive. `host` is the directive around the use, so
a column reads the number of the columns that hold it::

    class Columns(Directive):
        has_content = True
        allows = "column"
        number = Number(int, min=1, max=6, argument=True)

    class Column(Directive):
        has_content = True
        allowed_in = "columns"
        span = Number(int, min=1, max=6, default=1) | Text("auto")

        @rule("span")
        def fits(self):
            if self.span != "auto" and self.span > self.host.number:
                return (
                    f"expected {self.host.number} or less, got"
                    f" {self.span} instead"
                )

A `Line` is an option or an argument with roles, and its template
value is HTML. `narrow` tells that a directive has less room than the
page, so the blocks in it go one below the other::

    class Column(Directive):
        allowed_in = "columns"
        narrow = True

`held` gives the directives that a use holds directly. The template of
a directive with `allows` reads the values of each one, except its
content. `single` tells that the page shows one of them at a time, so
the reading time counts only the longest one::

    {%- for km_tab in kamiki.directive.held -%}
        <label>{{ km_tab.title }}</label>
    {%- endfor -%}

`items` has the HTML of each thing that such a directive holds, so its
template can put each one in a box. An argument with `optional=True`
can stay out of a use, and its value is then `None`::

    class Carousel(Moving):
        allows = ("block", "button", "figure", "image")
        title = Line(argument=True, optional=True)

    {%- for km_item in kamiki.directive.items -%}
        <div class="{{ kamiki.directive.bem.card }}">
            {{ km_item }}
        </div>
    {%- endfor -%}

A directive that moves uses the base `Moving`, which declares its
speed and its reduced motion. The macro `km_motion` of
`components/helpers.html.jinja` gives the class for them::

    class Tabs(Moving):
        allows = "tab"
        single = True

A directive that links uses the base `Linking`. It declares `target`,
`doc` and `ref`, and it gives the template `url` and `new_tab`. A
directive with an icon next to its title uses the base `Iconed`, which
declares `icon` and `side`. A directive can use the two::

    class Button(Linking, Iconed):
        label = Line(argument=True)

A directive with `has_content` needs some content in each use. With
`empty`, a use can have none::

    class Github(Moving):
        has_content = True
        empty = True
        allows = "paragraph"

`section` makes a directive a section of the page, so a table of
contents lists it. It names the values that can give the title, and the
first one of a use is its title. The last one also names the section
for links. `holds` names the only directives that it holds directly,
next to all that docutils has. With `whole`, its page never folds::

    class Release(Directive):
        section = ("title", "version")
        holds = "button"
        whole = True
        title = Line(argument=True, optional=True)
        version = Text()

    .. release:: Bylines everywhere
        :version: 0.2.0

    :ref:`0.2.0`

The machinery checks the names when the build starts, and it checks
each page one time, when Sphinx reads it. It reads the nodes that the
`run` of the base gives.
"""

import copy
import functools
import re
import types
import typing as t

from docutils import nodes
from docutils.parsers.rst import directives
from docutils.parsers.rst import languages
from docutils.utils import get_source_line
from sphinx import addnodes
from sphinx.util import docname_join
from sphinx.util.docutils import SphinxDirective
from sphinx.util.docutils import new_document

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery import templates
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Spec
from kamiki.machinery.config import disabled_fix
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.config import methods_of
from kamiki.machinery.config import named
from kamiki.machinery.config import parent_of
from kamiki.machinery.config import rule
from kamiki.machinery.contracts import SCHEMES
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Names
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.contracts import Words
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import either
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import option
from kamiki.machinery.errors import option_line
from kamiki.machinery.errors import unknown
from kamiki.machinery.icons import Icons
from kamiki.machinery.site import Links
from kamiki.machinery.site import address

if t.TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterator

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

    from kamiki.machinery.contracts import Contract

FACTS: t.Final[tuple[str, ...]] = ("clickable", "wide")
PLACES: t.Final[dict[str, tuple[type[nodes.Element], ...]]] = {
    "page": (nodes.document, nodes.section),
    "section": (nodes.section,),
}
SPEEDS: t.Final[tuple[str, ...]] = (
    "0.25",
    "0.5",
    "0.75",
    "1",
    "1.5",
    "2",
    "3",
    "4",
)
LINKS: t.Final[tuple[str, ...]] = ("target", "doc", "ref")
WHOLE: t.Final[str] = "km-whole"
NOT_IN_IDS: t.Final[re.Pattern[str]] = re.compile(r"[^\w-]+")
REFERENCES: t.Final = (
    nodes.reference
    | nodes.footnote_reference
    | addnodes.pending_xref
    | addnodes.download_reference
)


class Refusal(t.NamedTuple):
    """One rule of a container, as `disallow` declares it.

    :param function: The method that returns whether the rule applies.
    :param names: What the container then refuses.
    """

    function: Callable[..., bool]
    names: tuple[str, ...]


refusals: t.Final[dict[Callable[..., t.Any], Refusal]] = {}
containers: t.Final[dict[type, tuple[str, ...]]] = {}


def disallow[F: Callable[..., t.Any]](*names: str) -> Callable[[F], F]:
    """Declare the method below as a rule that depends on a value.

    The directive refuses the names only when the method returns
    `True`. The name of the method gives the words of the error::

        class Block(Directive):
            has_content = True
            target = Url()

            @disallow("clickable")
            def block_that_links(self):
                return bool(self.target)

    Tabs in a block with a target then stop the build with
    `tabs: expected no block that links around it, got one instead`.

    :param names: The directives that it refuses, or `clickable` and
        `wide` for each directive with that switch.
    :return: The decorator, which gives back the same function.
    :raises KamikiError: For no names, or a function that isn't a
        method.
    """
    return named(
        names,
        refusals,
        Refusal,
        expected="@disallow with the names that the directive refuses",
        method="@disallow on a method of a Directive class",
    )


class Directive(templates.Markup, SphinxDirective, abstract=True):
    """The base of each Kamiki directive.

    :cvar directive: The name in rST, when it isn't the name of the
        class. A class that sets it gets its own group.
    :cvar has_content: Whether the directive takes content. Each use
        then needs some.
    :cvar empty: Whether a use can leave out the content.
    :cvar required_arguments: The number of arguments that it needs. A
        value with `argument=True` sets it.
    :cvar optional_arguments: The number of arguments that it can
        take after them.
    :cvar final_argument_whitespace: Whether the last argument can
        have spaces.
    :cvar clickable: Whether it has its own controls to click.
    :cvar wide: Whether it needs more width than a table cell has. A
        table cell refuses it.
    :cvar narrow: Whether it has less room than the page. Blocks in it
        make no rows.
    :cvar single: Whether the page shows one of the directives in it
        at a time. The reading time counts only the longest one.
    :cvar once: Whether it goes only once on a page. The page then has
        its values too, for example `kamiki.byline.backdrop`.
    :cvar allowed_in: Where it must be: `page` for the page itself,
        `section` for a section or the directives that can hold it.
    :cvar allows: The only things that it holds directly: directives,
        or names of docutils such as `figure`.
    :cvar holds: The only directives that it holds directly. What
        docutils has can be in it too, for example a list or a figure.
    :cvar section: The values that can give the title of its section,
        for example `("title", "version")`. Each use needs the last
        one, which names the section for links.
    :cvar whole: Whether its page never folds.
    """

    directive = Attribute(Text(), own_group=True)
    has_content = Attribute(Switch(default=False))
    empty = Attribute(Switch(default=False))
    required_arguments = Attribute(Number(int, min=0, default=0))
    optional_arguments = Attribute(Number(int, min=0, default=0))
    final_argument_whitespace = Attribute(Switch(default=False))
    clickable = Attribute(Switch(default=False))
    wide = Attribute(Switch(default=False))
    narrow = Attribute(Switch(default=False))
    single = Attribute(Switch(default=False))
    once = Attribute(Switch(default=False))
    allowed_in = Attribute(Names(Text(), default=()))
    allows = Attribute(Names(Text(), default=()))
    holds = Attribute(Names(Text(), default=()))
    section = Attribute(Names(Text(), default=()))
    whole = Attribute(Switch(default=False))
    _kind: t.ClassVar[str] = "directive"
    _rules: t.ClassVar[bool] = True
    _arguments: t.ClassVar[bool] = True
    _node: templates.km_directive
    _common: t.ClassVar[tuple[str, ...]] = ("class", "name")

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Give docutils the options, and add the rules to the spec.

        :param keywords: What the parent class takes.
        :raises KamikiError: For an `option_spec` in the class body, a
            second argument or rules that aren't correct together.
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
        argument = argument_of(cls)
        spec = cls.spec
        if argument:
            optional = int(spec.values[argument].optional)
            cls.required_arguments = 1 - optional  # type: ignore[assignment]
            cls.optional_arguments = optional  # type: ignore[assignment]
        if isinstance(spec.values.get(argument), Line):
            cls.final_argument_whitespace = True  # type: ignore[assignment]
        facts = (each for each in FACTS if getattr(spec, each))
        cls.spec = copy.replace(
            spec,
            argument=argument,
            required_arguments=cls.required_arguments,
            optional_arguments=cls.optional_arguments,
            final_argument_whitespace=cls.final_argument_whitespace,
            lines=named_as(spec, Line),
            addresses=named_as(spec, Url),
            marks=frozenset((spec.name, *facts)),
            refusals=methods_of(cls, parent_of(cls), "refusals", refusals),
            allowed_in=places_of(cls),
        )
        refuses = spec.disallows or cls.spec.refusals
        if spec.allows and refuses:
            raise KamikiError(
                f"{cls.__name__}: expected either allows or disallows, got"
                " both instead",
                *spec.place,
            )
        if spec.allows and spec.holds:
            raise KamikiError(
                f"{cls.__name__}: expected either allows or holds, got both"
                " instead",
                *spec.place,
            )
        needs = {
            "allows": spec.allows,
            "holds": spec.holds,
            "disallows": refuses,
            "empty": spec.empty,
        }
        if not spec.has_content and any(needs.values()):
            name = next(name for name, value in needs.items() if value)
            raise KamikiError(
                f"{cls.__name__}: expected has_content = True with {name},"
                " got False instead",
                *spec.place,
            )

    def __init__(self, *parts: t.Any) -> None:
        """Read one use of the directive.

        :param parts: What docutils gives each directive.
        :raises KamikiError: For an unknown option, or an argument or
            an option value that its contract refuses.
        """
        SphinxDirective.__init__(self, *parts)
        vars(self).update(vars(instances[self.spec.group]))
        if (name := self.spec.argument) and self.arguments:
            try:
                value = self.spec.values[name].parse(self.arguments[0])
            except (TypeError, ValueError) as error:
                self.fail(str(error))
            setattr(self, name, value)
        for name, text in self.options.items():
            if name not in self.spec.common:
                value = self.read(name, text)
                setattr(self, self.spec.options[name], value)

    @functools.cached_property
    def host(self) -> t.Any:
        """Return the directive around the use, or `None`.

        It has its own values, as `self.host.number` in a column. A
        rule, a `@disallow` method and a property can read it.

        :raises KamikiError: For a read in `run`, when the page isn't
            complete.
        """
        if "_node" not in vars(self):
            self.fail(
                "expected a read of host when the page is complete, got one"
                " in run instead"
            )
        for node in hosts(self._node):
            if isinstance(node, templates.km_directive):
                return templates.use_of(node, self.pagename, self.doctree)
        return None

    @functools.cached_property
    def held(self) -> tuple[t.Any, ...]:
        """Return the directives that the use holds directly.

        Each one has its own values. A rule, a `@disallow` method and a
        property can read them.
        """
        return tuple(
            templates.use_of(node, self.pagename, self.doctree)
            for node in contents(self._node)
            if isinstance(node, templates.km_directive)
        )

    def page(self, pagename: str) -> types.SimpleNamespace:
        """Return the values for a page, with those of its one use."""
        found = super().page(pagename)
        metadata = self._app.env.metadata.get(pagename, {})
        vars(found).update(metadata.get(f"km-{self.spec.group}", {}))
        return found

    def get_source_info(self) -> tuple[t.Any, int | None]:
        """Return the place of the use, also when Sphinx writes."""
        if "_node" in vars(self):
            return get_source_line(self._node)
        return super().get_source_info()

    def run(self) -> list[nodes.Node]:
        """Give the node of the use, which the template renders later.

        :return: The node, with each parsed `Line`, and the parsed
            content when the directive takes content. With `section`,
            it's in its section. Then what docutils tells of each
            `Line`.
        """
        options = self.spec.options
        names = [options[each] for each in self.options if each in options]
        if self.arguments and self.spec.argument:
            names.append(self.spec.argument)
        node = templates.km_directive(
            km_name=self.spec.name,
            km_parts={"arguments": tuple(self.arguments)},
            km_values={name: getattr(self, name) for name in names},
            classes=self.options.get("class", []),
        )
        self.set_source_info(node)
        messages: list[nodes.Node] = []
        for name in names:
            if name in self.spec.lines:
                line, more = parsed_line(self, name)
                node += line
                messages += more
            elif name in self.spec.addresses:
                link = templates.km_address(source=getattr(self, name))
                self.set_source_info(link)
                node += link
        if self.spec.has_content:
            self.state.nested_parse(self.content, self.content_offset, node)
        found = sectioned(self, node) if self.spec.section else node
        self.add_name(found)
        return [found, *messages]


class Moving(Directive, abstract=True):
    """The base of each directive that moves.

    :cvar speed: How quick its motion is, relative to the site. 2 is
        two times as quick.
    :cvar reduced_motion: Whether it takes the form that a reader who
        asks for less motion gets. The setting of the reader doesn't
        need it.
    """

    speed = Choice(*SPEEDS)
    reduced_motion = Switch(default=False)

    @rule("speed", "reduced_motion")
    def moves_with_its_speed(self) -> str | None:
        """Refuse a speed for a directive with reduced motion."""
        if not (self.speed and self.reduced_motion):
            return None
        other = option("reduced-motion")
        return f"expected no {other} with it, got one instead"


class Linking(Directive, abstract=True):
    """The base of each directive that links to one place.

    :cvar target: A full address, or a path from the root of the site.
    :cvar doc: A page, as the role `doc` takes it.
    :cvar ref: A label, as the role `ref` takes it.
    """

    target = Url(schemes=SCHEMES, paths=True)
    doc = Text()
    ref = Text()

    @rule(*LINKS)
    def goes_to_one_place(self) -> str | None:
        """Refuse a second link."""
        if len(self._links) < 2:
            return None
        other = option(self._links[1])
        return f"expected no {other} with it, got one instead"

    @rule("doc")
    def goes_to_a_page(self) -> str | None:
        """Refuse a page that doesn't exist."""
        pages = self.env.found_docs
        if not self.doc or self.page_name in pages:
            return None
        return unknown("a page of the site", self.doc, pages, str, "")

    @property
    def _links(self) -> list[str]:
        """Return the names of the links that the use gives."""
        return [name for name in LINKS if getattr(self, name)]

    @property
    def page_name(self) -> str:
        """Return the page of `doc`, from the root of the site."""
        return docname_join(self.pagename, self.doc) if self.doc else ""

    @property
    def url(self) -> str:
        """Return where the link goes, or nothing for no link.

        :raises KamikiError: For a label that no page has.
        """
        if self.target:
            return address(self._app, self.target, self.pagename)
        name, anchor = self.page_name, ""
        if self.ref:
            labels = self.env.domains.standard_domain.anonlabels
            label = nodes.fully_normalize_name(self.ref)
            if label not in labels:
                message = unknown("a known label", self.ref, labels, str, "")
                self.fail(f"{option('ref')} {message}", "ref")
            name, label = labels[label]
            anchor = f"#{label}" if label else ""
        if not name or (anchor and name == self.pagename):
            return anchor
        builder = self._app.builder
        return f"{builder.get_relative_uri(self.pagename, name)}{anchor}"

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return bool(self.target) and Links.current.opens(self.target)


class Iconed(Directive, abstract=True):
    """The base of each directive with an icon next to its title.

    :cvar icon: The icon.
    :cvar side: The side of the title for the icon.
    """

    icon = Icon()
    side = Choice("before", "after", default="before", config=True)

    @rule("icon")
    def can_be_drawn(self) -> str | None:
        """Refuse an icon that the site can't draw."""
        try:
            self.drawn  # noqa: B018
        except ValueError as error:
            return str(error)
        return None

    @rule("side")
    def is_the_side_of_an_icon(self) -> str | None:
        """Refuse a side with no icon."""
        if self.icon or "side" not in self._node["km_values"]:
            return None
        return f"expected {option('icon')} with it, got none instead"

    @property
    def drawn(self) -> str:
        """Return the classes of the icon, or nothing for no icon.

        :raises ValueError: For an icon that the site can't draw.
        """
        return Icons.current.draw(self.icon) if self.icon else ""


def argument_of(cls: type[Directive]) -> str:
    """Return the value that is the argument of a directive.

    :param cls: The class.
    :return: The name of the value, or nothing when there is none.
    :raises KamikiError: For two of them, or one next to
        `required_arguments` or `optional_arguments`.
    """
    spec = cls.spec
    names = [name for name, value in spec.values.items() if value.argument]
    if not names:
        return ""
    if len(names) > 1:
        raise KamikiError(
            f"{cls.__name__}: expected argument=True on one value, got it on"
            f" {names[0]} and {names[1]} instead",
            *spec.values[names[1]].place,
        )
    parent = parent_of(cls)
    known = 1 if parent and vars(parent.spec).get("argument") else 0
    if spec.required_arguments + spec.optional_arguments > known:
        raise KamikiError(
            f"{cls.__name__}: expected no required_arguments or"
            f" optional_arguments with the argument {names[0]}, got one"
            " instead",
            *spec.place,
        )
    return names[0]


def places_of(cls: type[Directive]) -> tuple[str, ...]:
    """Return where a directive must be, from its rules.

    :param cls: The class. With `section`, it can only be on the page
        or in a section.
    :return: The names of `allowed_in`, else `page` for a section.
    :raises KamikiError: For a section with an unknown value or with a
        value that isn't text. Also for one whose last value is a
        `Line`, or that can be in another directive.
    """
    spec = cls.spec
    if not spec.section:
        return tuple(spec.allowed_in)
    where = f"{cls.__name__}: section"
    for name in spec.section:
        if name not in spec.values:
            raise KamikiError(
                f"{where}: {unknown('a valid value', name, spec.values)}",
                *spec.place,
            )
        value = spec.values[name]
        last = name == spec.section[-1]
        if not isinstance(value, Text) or (last and isinstance(value, Line)):
            raise KamikiError(
                f"{where}: expected {name} as {'a' if last else 'a Line or a'}"
                f" Text, got {type(value).__name__} instead",
                *value.place,
            )
    for name in spec.allowed_in:
        if name not in PLACES:
            raise KamikiError(
                f"{where}: expected allowed_in of {either([*PLACES])}, got"
                f" {name!r} instead",
                *spec.place,
            )
    return tuple(spec.allowed_in) or ("page",)


def named_as(spec: Spec, kind: type[Contract]) -> tuple[str, ...]:
    """Return the values of a directive with one kind of contract.

    :param spec: The spec of the directive.
    :param kind: The contract, for example `Line`.
    :return: The names of the values.
    """
    return tuple(
        name for name, value in spec.values.items() if isinstance(value, kind)
    )


def parsed_line(
    use: Directive, name: str
) -> tuple[templates.km_line, list[nodes.system_message]]:
    """Parse a `Line` of a use, as docutils parses a paragraph.

    :param use: The use, while docutils runs it.
    :param name: The name of the value, for example `above`.
    :return: The node of the line, and what docutils tells of it.
    :raises KamikiError: For a line with no words.
    """
    text = getattr(use, name)
    at = "" if name == use.spec.argument else name.replace("_", "-")
    source, first = use.get_source_info()
    line = first = first or 0
    if at and source:
        line = option_line(source, first, at)
    found, messages = use.parse_inline(text, lineno=use.lineno + line - first)
    node = templates.km_line(text, "", *found, km_name=name)
    node.source, node.line = source, line
    if not (messages or node.astext().strip()):
        where = f"{option(at)} " if at else ""
        use.fail(f"{where}expected some words, got none instead", at)
    return node, messages


def sectioned(use: Directive, node: templates.km_directive) -> nodes.section:
    """Put the node of a use in its section, below the title.

    :param use: The use, while docutils runs it.
    :param node: The node of the use, with its content.
    :return: The section. Its first id is the last value of `section`,
        with a hyphen for each run of other characters.
    :raises KamikiError: For a use without that value, or with one that
        names another part of the page.
    """
    *_, last = use.spec.section
    at, mark = last.replace("_", "-"), getattr(use, last)
    if not mark:
        use.fail(f"expected {option(at)}, got none instead")
    document = use.state.document
    name = nodes.fully_normalize_name(mark)
    if document.nametypes.get(name):
        use.fail(
            f"{option(at)} expected once on a page, got {mark} twice instead",
            at,
        )
    first = next(each for each in use.spec.section if getattr(use, each))
    words: list[nodes.Node] = [nodes.Text(getattr(use, first))]
    for child in node.children:
        if isinstance(child, templates.km_line) and child["km_name"] == first:
            node.remove(child)
            words = child.children
            break
    title = nodes.title("", "", *words, classes=[str(use.bem.title)])
    section = nodes.section(
        "",
        title,
        node,
        classes=[str(use.bem), *node["classes"]],
        ids=[NOT_IN_IDS.sub("-", mark)],
        names=[name],
    )
    use.set_source_info(title)
    use.set_source_info(section)
    document.note_explicit_target(section, section)
    return section


@events.on("config-inited", priority=200)
def add_directives(app: Sphinx, _config: SphinxConfig) -> None:
    """Register the directive of each active class with Sphinx.

    :param app: The Sphinx application. Each extension has its
        directives at `config-inited`, so the machinery can find each
        name that a directive already has.
    :param _config: The Sphinx configuration.
    :raises KamikiError: For a name that docutils, Sphinx, another
        extension or another active directive has, or a rule that isn't
        correct.
    """
    templates.registered["directive"].clear()
    for cls in groups.values():
        if issubclass(cls, Directive):
            name = cls.spec.name
            owner = templates.taken(app, "directive", name, built_in(name))
            templates.register(cls, owner, renders=cls.run is Directive.run)
            app.add_directive(name, cls)
    check_rules()
    app.add_node(
        templates.km_directive, override=True, html=(templates.visit, None)
    )


def built_in(name: str) -> object:
    """Return the directive that docutils has for a name.

    :param name: The name of the directive.
    :return: The class or the function, or `None`.
    """
    english: t.Any = languages.get_language("en")
    return directives.directive(name, english, new_document("<kamiki>"))[0]


def check_rules() -> None:
    """Check the names in the rules of each active directive.

    A rule can name a directive of a plugin that is off, as a site can
    turn off each plugin. The rule then has nothing to refuse.

    :raises KamikiError: For an unknown name, or a directive that no
        active place can hold. Also for a `@disallow` on a class that
        isn't a Directive, or `disallows` on a class with no node. Also
        for a `@rule` on a directive with its own `run`.
    """
    active = templates.registered["directive"]
    known = {*active, *off_directives()}
    places = {*known, *PLACES}
    things = {*known, *nodes.node_class_names}
    refusable = {*known, *FACTS}
    containers.clear()
    for cls in groups.values():
        if not issubclass(cls, Directive):
            if names := cls.spec.disallows:
                where = f"{cls.__name__}: disallows"
                check_names(where, names, refusable, cls.spec.place)
                containers[node_of(cls)] = names
            for function in vars(cls).values():
                if (
                    isinstance(function, types.FunctionType)
                    and function in refusals
                ):
                    raise KamikiError(
                        f"{cls.__name__}: expected @disallow only on a"
                        " Directive, got it on another class instead",
                        *events.place_of(function),
                    )
            continue
        spec, name = cls.spec, cls.__name__
        check_names(f"{name}: allowed_in", spec.allowed_in, places, spec.place)
        check_names(f"{name}: allows", spec.allows, things, spec.place)
        check_names(f"{name}: holds", spec.holds, known, spec.place)
        check_names(
            f"{name}: disallows", spec.disallows, refusable, spec.place
        )
        for method, (function, names) in spec.refusals.items():
            place = events.place_of(function)
            check_names(f"{name}.{method}: @disallow", names, refusable, place)
        for each in spec.rules.values():
            if cls.run is not Directive.run:
                raise KamikiError(
                    f"{name}: expected @rule on a directive with the run of"
                    " the base, got one with its own run instead",
                    *events.place_of(each.function),
                )
        if spec.allowed_in and not {*active, *PLACES} & {*spec.allowed_in}:
            raise KamikiError(
                f"{name}: allowed_in: expected a directive of an active"
                f" plugin, got {listed(spec.allowed_in)} instead, which is"
                " off",
                *spec.place,
            )
        for host in spec.allowed_in:
            if host not in active:
                continue
            other = active[host].cls
            takes = other.spec.allows or other.spec.holds
            if (takes and spec.name not in takes) or refused(
                spec, other.spec.disallows
            ):
                raise KamikiError(
                    f"{name}: allowed_in: expected a directive that takes"
                    f" {spec.name}, got {host!r} instead, which"
                    f" {other.__name__} refuses",
                    *spec.place,
                )


def node_of(cls: type[config.Config]) -> type:
    """Return the docutils node that a Config stands for.

    :param cls: The class, for example `Admonition`. A subclass stands
        for the node of its first parent.
    :return: The node with its name, or the group of nodes. The group
        `Admonition` has each kind of box, such as a note or a tip.
    :raises KamikiError: For a name that no docutils node has.
    """
    name = plugins.chain(cls)[0].__name__
    for each in (name, name.lower()):
        found = getattr(nodes, each, None)
        if isinstance(found, type) and found.__module__ == nodes.__name__:
            return found
    raise KamikiError(
        f"{cls.__name__}: expected disallows on a Directive or on a class"
        f" with the name of a docutils node, got {name} instead",
        *cls.spec.place,
    )


def off_directives() -> set[str]:
    """Return the names of the directives that are off.

    :return: The name of each directive of a built-in plugin that is
        off, and the name of each disabled plugin from outside Kamiki.
        Such a plugin doesn't import, and by convention its directive
        has its name.
    """
    classes = (config.classes[group] for group in config.off_groups)
    return {
        *(cls.spec.name for cls in classes if issubclass(cls, Directive)),
        *(name.replace("_", "-") for name in config.disabled),
    }


def check_names(
    where: str,
    names: tuple[str, ...],
    known: set[str],
    place: tuple[str, int] | tuple[()],
) -> None:
    """Check that a rule has no unknown name.

    :param where: The rule, for example `Tabs: allows`.
    :param names: The names of the rule.
    :param known: The names that the rule takes.
    :param place: The file and the line of the rule.
    :raises KamikiError: For an unknown name, with the closest name.
    """
    for name in names:
        if name not in known:
            raise KamikiError(
                f"{where}: "
                + unknown(
                    "a known directive",
                    name,
                    known,
                    fix=disabled_fix() or None,
                ),
                *place,
            )


@events.on("doctree-read", priority=350)
def check_nesting(app: Sphinx, doctree: nodes.document) -> None:
    """Check the rules of each directive on a page.

    This runs after `read_fields`, so a `@disallow` or a `@rule` method
    can read a value of the page metadata. It also keeps the values of
    each directive that goes once on a page, and whether the page can
    fold.

    :param app: The Sphinx application.
    :param doctree: The page that Sphinx just read.
    :raises KamikiError: For the first directive in a place that a rule
        refuses, or with wrong options. Also for a directive with a
        wrong thing or nothing in it, or the second use of one that
        goes once on a page.
    """
    seen: set[str] = set()
    for node in doctree.findall(templates.km_directive):
        spec = spec_of(node)
        if spec.once and spec.name in seen:
            stop(spec, node, "expected once on a page, got twice instead")
        seen.add(spec.name)
        if spec.once:
            kept = app.env.metadata[app.env.docname]
            kept[f"km-{spec.group}"] = plain_values(node)
        if spec.whole:
            app.env.metadata[app.env.docname][WHOLE] = True
        host = next(hosts(node))
        if spec.allowed_in and not any(
            fits(host, each) for each in spec.allowed_in
        ):
            names = [*spec.allowed_in]
            places = either(names, place_name, most=len(names))
            stop(
                spec,
                node,
                f"expected {places} around it, got {called(host)} instead",
            )
        for host in hosts(node):
            if found := refuser(host, spec, app.env.docname, doctree):
                stop(
                    spec,
                    node,
                    f"expected no {found} around it, got one instead",
                )
        around = (
            spec_of(host)
            for host in hosts(node)
            if isinstance(host, templates.km_directive)
        )
        holder = next(around, None)
        if holder and holder.holds and spec.name not in holder.holds:
            stop(
                holder,
                node,
                f"expected only {listed(holder.holds, str)} in it, got"
                f" {place_name(spec.name)} instead",
            )
        check_values(spec, node, app.env.docname, doctree)
        needs = spec.has_content and not spec.empty
        if needs and next(contents(node), None) is None:
            expected = spec.allows or ("content",)
            stop(
                spec,
                node,
                f"expected {listed(expected, str)} in it, got none instead",
            )
        if not spec.allows:
            continue
        for child in contents(node):
            if name_of(child) not in spec.allows:
                stop(
                    spec,
                    child,
                    f"expected only {listed(spec.allows, str)} in it, got"
                    f" {called(child)} instead",
                )


def plain_values(node: templates.km_directive) -> dict[str, t.Any]:
    """Return the values that a use gives, with no markup.

    :param node: The node of the use.
    :return: The values by name. A `Line` is its words, without its
        roles.
    """
    lines = {
        child["km_name"]: child.astext()
        for child in node.children
        if isinstance(child, templates.km_line)
    }
    return {**node["km_values"], **lines}


def check_values(
    spec: Spec,
    node: templates.km_directive,
    pagename: str,
    doctree: nodes.document,
) -> None:
    """Run each `@rule` of a directive on one use.

    :param spec: The spec of the directive.
    :param node: The node of the use.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :param doctree: The page.
    :raises KamikiError: For the first rule that gives a message. The
        error points to the first named option that the use gives.
    """
    if not spec.rules:
        return
    use = templates.use_of(node, pagename, doctree)
    for method, each in spec.rules.items():
        if message := getattr(use, method)():
            names = {value: name for name, value in spec.options.items()}
            given = (
                names[value]
                for value in each.names
                if value in names and value in node["km_values"]
            )
            stop(spec, node, message, next(given, ""))


def stop(
    spec: Spec, node: nodes.Node, message: str, at: str = ""
) -> t.NoReturn:
    """Stop the build at the line of a node, or of its option.

    :param spec: The spec of the directive that has the rule.
    :param node: What is wrong. A node without a line has the line of
        the node around it.
    :param message: The message, without the name of the directive.
    :param at: The option that is wrong, if there is one, defaults to
        `""`.
    :raises KamikiError: Always.
    """
    source, line = get_source_line(node)
    source, line = source or "", line or 0
    if at:
        message = f"{option(at)} {message}"
        line = option_line(source, line, at) if source else line
    raise KamikiError(f"{spec.name}: {message}", source, line)


def spec_of(node: nodes.Element) -> Spec:
    """Return the spec of the directive that made a node.

    :param node: The node of one use of a directive.
    :return: The spec of its class.
    """
    return templates.registered["directive"][node["km_name"]].cls.spec


def hosts(node: nodes.Node) -> Iterator[nodes.Element]:
    """Give each node around a node, the nearest one first.

    :param node: The node.
    :return: Each node around it that isn't an `.. only::` or the
        section of the directive itself.
    """
    if isinstance(node, templates.km_directive) and spec_of(node).section:
        node = node.parent
    while node := node.parent:
        if not isinstance(node, addnodes.only):
            yield node


def is_narrow(node: nodes.Element) -> bool:
    """Return whether a node is in a directive with `narrow`.

    :param node: The node.
    :return: Whether a directive around it, at each depth, is narrow.
    """
    return any(
        isinstance(host, templates.km_directive) and spec_of(host).narrow
        for host in hosts(node)
    )


def linked_lines(node: nodes.Element) -> Iterator[str]:
    """Give the name of each `Line` of a directive that has a link.

    :param node: The node of one use of the directive.
    :return: The names of the values, for example `above`.
    """
    for child in node.children:
        if isinstance(child, templates.km_line) and any(
            isinstance(each, REFERENCES) for each in child.findall()
        ):
            yield child["km_name"]


def turning_roles(node: nodes.Element) -> Iterator[str]:
    """Give each role in a `Line` that changes its words in turn.

    :param node: The node of one use of the directive.
    :return: The names of the roles whose text is `Words`, for example
        `roll`.
    """
    roles = templates.registered["role"]
    for child in node.children:
        if isinstance(child, templates.km_line):
            for each in child.findall(templates.km_role):
                if isinstance(roles[each["km_name"]].cls.spec.text, Words):
                    yield each["km_name"]


def contents(node: nodes.Element) -> Iterator[nodes.Element]:
    """Give each thing that a node holds directly.

    :param node: The node.
    :return: Each child that the page shows. An `.. only::` gives what
        it holds, an image with a link gives the image and the section
        of a directive gives the directive.
    """
    for child in node.children:
        if isinstance(child, addnodes.only):
            yield from contents(child)
        elif isinstance(child, nodes.section):
            yield from (
                each
                for each in child.children
                if isinstance(each, templates.km_directive)
            )
        elif (
            isinstance(child, nodes.reference)
            and len(child) == 1
            and isinstance(child[0], nodes.image)
        ):
            yield child[0]
        elif isinstance(child, nodes.Element) and not isinstance(
            child, nodes.Invisible | nodes.system_message | templates.PARTS
        ):
            yield child


def fits(host: nodes.Element, place: str) -> bool:
    """Return whether a node is the place that a rule names.

    :param host: The node around a directive.
    :param place: `page`, `section` or the name of a directive.
    :return: Whether the directive can be there.
    """
    if place in PLACES:
        return isinstance(host, PLACES[place])
    return bool(host.get("km_name") == place)


def refused(spec: Spec, names: tuple[str, ...]) -> bool:
    """Return whether the names of a rule include a directive.

    :param spec: The spec of the directive.
    :param names: The names, for example `("block", "clickable")`.
    :return: Whether its name or one of its switches is in them.
    """
    return not spec.marks.isdisjoint(names)


def refuser(
    host: nodes.Element, spec: Spec, pagename: str, doctree: nodes.document
) -> str:
    """Return the words for a node that refuses a directive.

    Sphinx makes `.. versionadded::` from the class of the boxes, but
    it's no box, so it refuses nothing.

    :param host: A node around the directive.
    :param spec: The spec of the directive.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :param doctree: The page.
    :return: For example `table cell` or `block that links`, or nothing
        when the node takes the directive.
    """
    if isinstance(host, nodes.entry):
        return words(name_of(host)) if spec.wide else ""
    if not isinstance(host, templates.km_directive):
        for kind, names in containers.items():
            if (
                isinstance(host, kind)
                and not isinstance(host, addnodes.versionmodified)
                and refused(spec, names)
            ):
                return words(name_of(host))
        return ""
    own = spec_of(host)
    if refused(spec, own.disallows):
        return words(name_of(host))
    for method, refusal in own.refusals.items():
        if refused(spec, refusal.names):
            use = templates.use_of(host, pagename, doctree)
            if getattr(use, method)():
                return words(method)
    return ""


def name_of(node: nodes.Element) -> str:
    """Return the name of a node, as a rule writes it.

    :param node: The node.
    :return: The name of its directive, else the name that docutils
        gives it, for example `list_item`.
    """
    if isinstance(node, templates.km_directive):
        return str(node["km_name"])
    return node.tagname.removeprefix("km_")


def words(name: str) -> str:
    """Return a name as a message writes it.

    :param name: The name of a directive, a node or a method.
    :return: For example `list item`. The `entry` of docutils is a
        `table cell`.
    """
    return "table cell" if name == "entry" else name.replace("_", " ")


def called(node: nodes.Element) -> str:
    """Return what a node is, for the end of a message.

    :param node: The node.
    :return: For example `a column`, `tabs` or `the page itself`.
    """
    if isinstance(node, PLACES["page"]):
        return place_name("page")
    return place_name(name_of(node))


def place_name(name: str) -> str:
    """Return a name with its article.

    :param name: The name of a directive, a node or a place.
    :return: For example `an accordion`. The name `page` gives
        `the page itself`, and `tabs` stays, as it's the plural of a
        directive.
    """
    if name == "page":
        return "the page itself"
    if name[:-1] in templates.registered["directive"] and name[-1] == "s":
        return name
    text = words(name)
    return f"{'an' if text[0] in 'aeiou' else 'a'} {text}"
