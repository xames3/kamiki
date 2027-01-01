"""\
Kamiki Config
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 31 December 2026

`Config` is the base of each Kamiki feature. A feature declares its
values as contracts, and its event handlers and its rules between
values as methods::

    class Search(Config):
        hide = Switch(default=False, metadata=True)

        @on("html-page-context", html=True)
        def results(self, app, pagename, template, context, doctree):
            if pagename == "search":
                return "search/page.html.jinja"

At class creation the machinery reads the class one time and makes
its `spec`, the options object that all other code reads. The class
name gives the group, so `Search` gives `kamiki.conf.search`. A
subclass replaces its parent and keeps the group of the parent. Two
subclasses of one parent stop the build. `classes` has the last class
of each group. At setup, the loader puts the classes that load in
`groups`, which all other code reads.

A value with `metadata=True` is also a field of each page, so `hide`
above gives `:km-search-hide:`. `self.hide` is the value of the site
and `self.page(pagename).hide` is the value of one page.
"""

import difflib
import linecache
import os
import os.path as p
import re
import sys
import types
import typing as t

from kamiki.machinery import events
from kamiki.machinery.bem import BEM
from kamiki.machinery.bem import NAMES
from kamiki.machinery.contracts import RESERVED
from kamiki.machinery.contracts import RESERVED_ON_ROLES
from kamiki.machinery.contracts import Contract
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import ItemError
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Names
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Path
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import located
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import inactive
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

SNAKE: t.Final[re.Pattern[str]] = re.compile(
    r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
)
NEAR: t.Final[float] = 0.8
ORDERED: t.Final[dict[str, str]] = {
    "head": "head.js",
    "eyebrow": "eyebrow.html.jinja",
}
HYPHENS: t.Final[dict[int, int]] = str.maketrans("_.", "--")
REPLACEABLE: t.Final[frozenset[str]] = frozenset(("run",))
METHODS: t.Final[tuple[type, ...]] = (
    types.FunctionType,
    property,
    classmethod,
    staticmethod,
)


class Attribute:
    """A class attribute of a base, with its contract.

    The author writes a plain value in the class body, for example
    `load = False`. The machinery checks it at class creation.

    :param contract: The contract of the value.
    :param own_group: Whether a class that sets the attribute in its
        body gets its own group, defaults to `False`. Then its parent
        stays.
    """

    def __init__(self, contract: Contract, *, own_group: bool = False) -> None:
        """Keep the contract of the attribute."""
        self.contract = contract
        self.own_group = own_group

    def __set_name__(self, owner: type, name: str) -> None:
        """Record the base that declares the attribute."""
        owners[name] = owner

    def __get__(self, instance: object, owner: type | None = None) -> t.Any:
        """Return the default, when the class doesn't set a value."""
        return self.contract.default


class Current:
    """The active instance of a group, as an attribute of its class.

    Python reads another group as its class gives it, with its type::

        Icons.current.draw("fa-brands fa-github")
        Site.current.project["author"]
    """

    def __get__[C](self, instance: object, owner: type[C]) -> C:
        """Return the instance of the group of the class.

        :raises KamikiError: For a group of a plugin that is off, or a
            read before setup.
        """
        spec = vars(owner).get("spec")
        found = instances.get(spec.group) if spec else None
        if found is None:
            where = f"{owner.__name__}.current"
            frame = sys._getframe(1)
            place = (frame.f_code.co_filename, frame.f_lineno)
            if spec and (plugin := off_groups.get(spec.group)):
                raise KamikiError(
                    f"{where}: " + inactive("a group", plugin), *place
                )
            raise KamikiError(
                f"{where}: expected a read after setup, got one before"
                " instead",
                *place,
            )
        return t.cast("C", found)


class Spec(types.SimpleNamespace):
    """The options object of a class. It can't change.

    It has the group, the BEM block, the public properties, the place
    of the class statement and each class attribute. It has the values,
    which are the contracts by name, and the fields of the page, by the
    name of their value. The needs are what each value with `when`
    needs. The handlers and the rules are by the name of their method.
    """

    group: str
    bem: BEM
    values: types.MappingProxyType[str, Contract]
    fields: types.MappingProxyType[str, str]
    needs: types.MappingProxyType[str, tuple[str, t.Any]]
    handlers: types.MappingProxyType[str, events.Handler]
    rules: types.MappingProxyType[str, Rule]
    properties: tuple[str, ...]
    place: tuple[str, int]
    load: bool
    parallel_safe: bool
    block: str | None
    icons: types.MappingProxyType[str, str]
    blank: tuple[str, ...]
    free: types.MappingProxyType[str, str]
    order: types.MappingProxyType[str, int | None]
    files: tuple[str, ...]
    disallows: tuple[str, ...]

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"the spec of {self.group!r} can't change")


class Rule(t.NamedTuple):
    """One rule between values, as `rule` declares it.

    :param function: The method that checks the values. It returns a
        message when the values are wrong, else nothing.
    :param names: The values that it reads.
    """

    function: Callable[..., str | None]
    names: tuple[str, ...]


rules: t.Final[dict[Callable[..., t.Any], Rule]] = {}


def rule[F: Callable[..., t.Any]](*names: str) -> Callable[[F], F]:
    """Declare the method below as a rule between values of its class.

    The machinery runs each rule of an active group one time, after
    each value passed its contract. The rule of a directive runs for
    each use, when the page is complete. A rule returns a message when
    the values are wrong::

        class Icons(Config):
            style = Choice(*STYLES, default="regular")
            kit = Kit(environ=True)

            @rule("style", "kit")
            def pro(self):
                if self.style in PRO and not self.kit:
                    return (
                        f"expected a kit for {self.style!r}, got"
                        " none instead. Set kamiki.conf.icons.kit"
                    )

    The error points to the line of the first named value that the
    site or the use set. A rule about one key of a dict raises
    `ItemError(key, message)`, so the error points to the line of the
    key.

    :param names: The values that the rule reads.
    :return: The decorator, which gives back the same function.
    :raises KamikiError: For no names, or a function that isn't a
        method.
    """
    return named(
        names,
        rules,
        Rule,
        expected="@rule with the names of the values that the rule reads",
        method="@rule on a method of a Config or a Directive class",
    )


def named[F: Callable[..., t.Any]](
    names: tuple[t.Any, ...],
    found: dict[Callable[..., t.Any], t.Any],
    kind: Callable[..., t.Any],
    *,
    expected: str,
    method: str,
) -> Callable[[F], F]:
    """Return a decorator that records a method with its names.

    :param names: The names that the decorator takes.
    :param found: The dict that keeps each method.
    :param kind: What the dict keeps, for example `Rule`.
    :param expected: The decorator with its names, for the error.
    :param method: The decorator on its method, for the error.
    :return: The decorator, which gives back the same function.
    :raises KamikiError: For no names, or a function that isn't a
        method.
    """

    def declare(function: F) -> F:
        """Record the function, and give it back."""
        if not names or function in names:
            raise KamikiError(
                f"expected {expected}, got none instead",
                *events.place_of(function),
            )
        if not events.is_method(function):
            raise KamikiError(
                f"expected {method}, got the function {function.__name__}"
                " instead",
                *events.place_of(function),
            )
        found[function] = kind(function, names)
        return function

    if names and callable(names[0]):
        declare(names[0])
    return declare


members: t.Final[set[str]] = set()
owners: t.Final[dict[str, type]] = {}
classes: t.Final[dict[str, type[Config]]] = {}
groups: t.Final[dict[str, type[Config]]] = {}
children: t.Final[dict[str, tuple[str, ...]]] = {}


class Config:
    """The base of each Kamiki feature.

    :cvar load: Whether the feature loads when a site doesn't turn it
        on or off.
    :cvar parallel_safe: Whether Sphinx can read and write the pages in
        parallel with the feature.
    :cvar block: The word of the BEM block of the class, for example
        `glyph` for `km-glyph`. Without it, a class has the block of
        its parent, else the name of its group, directive or role.
    :cvar icons: The icon of each part of the feature, by the key of
        the part. A site changes one in `kamiki.conf.icons.names`.
    :cvar blank: The keys of the parts that a site can give no icon.
    :cvar free: The Font Awesome Free icon of a name in `icons`, for a
        site without a kit. A Pro name needs it, and it also replaces a
        Free name, for example `"lightbulb": "fa-solid fa-sun"`.
    :cvar strings: The text that the script of the plugin shows, by
        its key. `N_` marks each text for the catalogue, and the
        script reads it with `Kamiki.say("<group>.<key>")`.
    :cvar order: The position of the plugin in a place of the page,
        from 0 to 99, by the place. `head` is for its `head.js` and
        `eyebrow` for its `eyebrow.html.jinja`, for example
        `{"eyebrow": 20}`.
    :cvar files: The files that the plugin writes in the output folder,
        for example `sitemap.xml`. When the plugin is off, the next
        build removes each one that has the mark of Kamiki.
    :cvar disallows: What a directive refuses at each depth:
        directives, or `clickable` and `wide` for each directive with
        that switch. A Config with the name of a docutils node, such as
        `Admonition`, can have it too.
    :cvar current: The active instance of the group, which other code
        reads, for example `Icons.current.draw(icon)`.
    :cvar given: Each value of the group that conf.py, `-D` or the
        environment set, as the site wrote it.
    :cvar pagename: The page, which a property reads.
    :cvar doctree: The page, or `None` for a page without a doctree.
    """

    load = Attribute(Switch(default=True))
    parallel_safe = Attribute(Switch(default=True))
    block = Attribute(
        Text(
            pattern=NAMES,
            what="lowercase words between hyphens",
            example="glyph",
        )
    )
    icons = Attribute(Mapping(Text(), Icon(), default={}))
    blank = Attribute(List(Text(), default=()))
    free = Attribute(Mapping(Text(), Icon(), default={}))
    strings = Attribute(Mapping(Text(), Text(), default={}))
    order = Attribute(
        Mapping(
            **{place: Number(int, min=0, max=99) for place in ORDERED},
        )
    )
    files = Attribute(List(Text(), default=()))
    disallows = Attribute(Names(Text(), default=()))
    current = Current()
    given: types.MappingProxyType[str, str] = types.MappingProxyType({})
    pagename: str
    doctree: nodes.document | None
    spec: t.ClassVar[Spec]
    _conventions: t.ClassVar[dict[str, bool]] = {
        "config": True,
        "option": False,
    }
    _inline: t.ClassVar[bool] = False
    _rules: t.ClassVar[bool] = True
    _arguments: t.ClassVar[bool] = False

    def __init_subclass__(
        cls,
        *,
        abstract: bool = False,
        within: type[Config] | None = None,
        **keywords: t.Any,
    ) -> None:
        """Make the spec of the class and register it in its group.

        A group can sit inside another group, one level deep. It names
        the group that holds it::

            class Tagline(Config, within=Nav):
                hide = Switch(default=False, metadata=True)

        This gives `kamiki.conf.nav.tagline.hide` and the page field
        `:km-nav-tagline-hide:`.

        :param abstract: Whether the class is only a base of other
            classes, defaults to `False`. It gets no spec and no group.
            Its subclasses get its values and its handlers.
        :param within: The group that holds the group of the class,
            defaults to `None`.
        :param keywords: What the parent class takes.
        :raises KamikiError: For a declaration that isn't correct, or
            `load = False` on a class of the machinery. Also for a
            group that is a member of the `kamiki` namespace.
        """
        super().__init_subclass__(**keywords)
        if abstract:
            return
        place = origin()
        parent = parent_of(cls)
        if parent is None or forks(cls):
            group = group_of(cls)
        else:
            group = parent.spec.group
        if group in members:
            raise KamikiError(
                f"{cls.__name__}: expected a group other than"
                f" {listed(sorted(members), str, group)}, got {group} instead",
                *place,
            )
        if within is not None:
            group = nested(cls, parent, within, group, place)
        values = values_of(cls, parent)
        check_methods(cls, parent)
        for name in values:
            if f"{group}.{name}" in classes:
                raise KamikiError(
                    f"{cls.__name__}: expected a value name other than a"
                    f" group inside {group}, got {name} instead",
                    *values[name].place,
                )
        try:
            attributes = attributes_of(cls)
            cls.spec = Spec(
                group=group,
                bem=bem_of(attributes["block"], parent, group),
                values=values,
                fields=types.MappingProxyType(
                    {
                        name: f"km-{group}-{name}".translate(HYPHENS)
                        for name, value in values.items()
                        if value.metadata
                    }
                ),
                needs=needs_of(cls, values),
                handlers=methods_of(cls, parent, "handlers", events.handlers),
                rules=rules_of(cls, parent, values),
                properties=properties_of(cls, place),
                place=place,
                **attributes,
            )
            check_parts(cls.spec)
        except ValueError as error:
            raise KamikiError(f"{cls.__name__}: {error}", *place) from None
        if not cls.spec.load and events.is_machinery(cls):
            raise KamikiError(
                f"{cls.__name__}: expected load = True on a class of the"
                " machinery, got load = False instead",
                *place,
            )
        register(cls, parent, place)

    def __init__(self, app: Sphinx) -> None:
        """Keep the Sphinx application, which has the pages."""
        self._app = app

    @property
    def bem(self) -> BEM:
        """Return the BEM block, for example `km-lists`."""
        return self.spec.bem

    def page(self, pagename: str) -> types.SimpleNamespace:
        """Return the values of the group for one page.

        A handler reads the values of the page that Sphinx reads::

            @on("doctree-read", priority=320)
            def keep(self, app, doctree):
                page = self.page(app.env.docname)
                if page.hide:
                    return

        :param pagename: The page, for example `docs/slowtorch/tensor`.
        :return: Each value: the field of the page, else the value of
            the site, else the default.
        """
        found = self._app.env.metadata.get(pagename, {})
        values = {name: getattr(self, name) for name in self.spec.values}
        for name, field in self.spec.fields.items():
            if field in found:
                values[name] = found[field]
        return types.SimpleNamespace(**values)

    def fail(self, message: str, at: str) -> t.NoReturn:
        """Stop the build at the place that gives a value.

        A property stops the build for a value that it can't use::

            try:
                return Icons.current.draw(self.icon)
            except ValueError as error:
                self.fail(str(error), "icon")

        :param message: The message, without the name of the value.
        :param at: The value that is wrong, for example `icon`.
        :raises KamikiError: Always. It points to the field of the
            page, else to what the site set.
        """
        pagename = getattr(self, "pagename", "")
        field = self.spec.fields.get(at)
        if field in self._app.env.metadata.get(pagename, {}):
            where = f":{field}"
            file = str(self._app.env.doc2path(pagename))
            raise KamikiError(
                f"{where}: {message}", file, line_of(file, where)
            )
        source = source_of(self.spec.group, at)
        raise KamikiError(f"{source.where}: {message}", *source.place)


def origin() -> tuple[str, int]:
    """Return the file and the line of the class statement.

    :return: The path of the file and the number of the line.
    """
    frame = sys._getframe(1)
    while frame.f_back and frame.f_code.co_name == "__init_subclass__":
        frame = frame.f_back
    return frame.f_code.co_filename, frame.f_lineno


def parent_of(cls: type) -> type[Config] | None:
    """Return the nearest parent that has a spec, if there is one.

    :param cls: The class.
    :return: The parent, or `None` when no parent has a spec.
    """
    for base in cls.__mro__[1:]:
        if issubclass(base, Config) and "spec" in vars(base):
            return base
    return None


def group_of(cls: type) -> str:
    """Return the group of a class, from its name in snake case.

    :param cls: The class, for example `Github`.
    :return: The group, for example `github`.
    """
    return SNAKE.sub("_", cls.__name__).lower()


def bem_of(block: str | None, parent: type[Config] | None, name: str) -> BEM:
    """Return the BEM block of a class.

    :param block: The class attribute `block`, if the class or one of
        its parents sets it.
    :param parent: The class that it extends, if there is one. Its
        block has priority over the name.
    :param name: The name of the group, the directive or the role, for
        example `nav.tagline`.
    :return: The block, for example `km-nav-tagline`.
    """
    if block:
        return BEM(block)
    return parent.spec.bem if parent else BEM(name.translate(HYPHENS))


def nested(
    cls: type,
    parent: type[Config] | None,
    within: t.Any,
    group: str,
    place: tuple[str, int],
) -> str:
    """Return the group of a class inside the group that holds it.

    :param cls: The class, for example `Tagline`.
    :param parent: The class that it extends, if there is one.
    :param within: The class of the group that holds it, for example
        `Nav`.
    :param group: The group of the class alone, for example `tagline`.
    :param place: The file and the line of the class statement.
    :return: The group, for example `nav.tagline`.
    :raises KamikiError: For `within` on a subclass, or a holder that
        isn't a group or is inside another group. Also for a group with
        the name of a value of its holder.
    """
    where = f"{cls.__name__}: within"
    if parent is not None:
        raise KamikiError(
            f"{where}: expected only on a new group, got on a subclass"
            f" of {parent.__name__} instead",
            *place,
        )
    spec = vars(within).get("spec") if isinstance(within, type) else None
    if not isinstance(spec, Spec):
        name = getattr(within, "__name__", repr(within))
        raise KamikiError(
            f"{where}: expected a group class such as Nav, got {name} instead",
            *place,
        )
    if "." in spec.group:
        raise KamikiError(
            f"{where}: expected a group of the top level, got {spec.group}"
            " instead",
            *place,
        )
    if group in {*spec.values, "bem"}:
        raise KamikiError(
            f"{cls.__name__}: expected a group name other than a value of"
            f" {spec.group}, got {group} instead",
            *place,
        )
    return f"{spec.group}.{group}"


def properties_of(cls: type, place: tuple[str, int]) -> tuple[str, ...]:
    """Return the public properties of a class and of its parents.

    :param cls: The class.
    :param place: The file and the line of the class statement.
    :return: The names, which are values of the templates. A base of
        the machinery gives them only when it declares a value.
    :raises KamikiError: For a property with a name that Kamiki
        reserves.
    """
    names = dict.fromkeys(
        name
        for base in reversed(cls.__mro__)
        if issubclass(base, Config)
        and (
            base is cls
            or "spec" in vars(base)
            or not events.is_machinery(base)
            or any(isinstance(each, Contract) for each in vars(base).values())
        )
        for name, value in vars(base).items()
        if isinstance(value, property) and not name.startswith("_")
    )
    for name in names:
        if name in reserved(cls):
            raise KamikiError(
                f"{cls.__name__}: expected a property name that Kamiki"
                f" doesn't reserve, got {name} instead",
                *place,
            )
    return tuple(names)


def reserved(cls: type) -> frozenset[str]:
    """Return the names that a class can't give a value or property.

    :param cls: The class. A role also has the names of its text,
        `text` and `rawtext`.
    :return: The names that Kamiki reserves on the class.
    """
    if getattr(cls, "_inline", False):
        return RESERVED | RESERVED_ON_ROLES
    return RESERVED


def page_of[C: Config](
    cls: type[C], pagename: str, doctree: nodes.document | None
) -> C:
    """Return an instance of a class for one page.

    :param cls: The class of an active group.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :param doctree: The page, or `None` for a page without a doctree,
        for example the search page.
    :return: The instance, with `pagename`, `doctree`, the drawn icons
        of the site and the values of `page`, which the properties
        read.
    """
    site = instances[cls.spec.group]
    found = cls.__new__(cls)
    vars(found).update(vars(site))
    vars(found).update(
        vars(site.page(pagename)), pagename=pagename, doctree=doctree
    )
    return found


def forks(cls: type) -> bool:
    """Return whether a class sets an attribute that gives a group.

    :param cls: The class.
    :return: Whether its body sets one, for example `directive`.
    """
    return any(
        attribute.own_group and name in vars(cls)
        for name, attribute in declared(cls).items()
    )


def bodies(cls: type, parent: type[Config] | None) -> list[type]:
    """Return the classes whose bodies add to the spec of a class.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :return: The abstract classes between the parent and the class,
        then the class.
    """
    mro = cls.__mro__
    stop = mro.index(parent) if parent else len(mro)
    return [base for base in reversed(mro[:stop]) if issubclass(base, Config)]


def values_of(
    cls: type[Config], parent: type[Config] | None
) -> types.MappingProxyType[str, Contract]:
    """Return the contracts of the parent and of the class.

    A contract that doesn't say where the site gives the value follows
    the conventions of the base. A Config value comes from conf.py. A
    Directive value comes from an rST option.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :return: The contracts by name, in the sequence of declaration.
    :raises KamikiError: For a value that has no place, or an rST
        option on a Config. Also for a name of a class attribute, or a
        required value that conf.py can't set.
    """
    values = dict(parent.spec.values) if parent else {}
    conventions = cls._conventions
    for body in bodies(cls, parent):
        for name, value in vars(body).items():
            if not isinstance(value, Contract):
                continue
            if name in RESERVED_ON_ROLES and cls._inline:
                raise KamikiError(
                    "expected a name that Kamiki doesn't reserve on a role,"
                    f" got {name} instead",
                    *value.place,
                )
            if any(
                name in vars(base)
                and not isinstance(vars(base)[name], Contract)
                for base in cls.__mro__
            ):
                raise KamikiError(
                    "expected a name that isn't a class attribute, got"
                    f" {name} instead",
                    *value.place,
                )
            if (value.inline or value.domain) and not cls._inline:
                raise KamikiError(
                    f"{name}: expected inline and domain only on a Role,"
                    " got one on another class instead",
                    *value.place,
                )
            if value.argument and not cls._arguments:
                raise KamikiError(
                    f"{name}: expected argument=True only on a Directive,"
                    " got it on another class instead",
                    *value.place,
                )
            if isinstance(value, Line) and not cls._arguments:
                raise KamikiError(
                    f"{name}: expected a Line only on a Directive, got it on"
                    " another class instead",
                    *value.place,
                )
            if value.option and not conventions["option"]:
                raise KamikiError(
                    f"{name}: expected no rST option on a Config, got"
                    " option=True instead",
                    *value.place,
                )
            for key, default in conventions.items():
                if getattr(value, key) is None:
                    setattr(value, key, default)
            if not (
                value.config
                or value.option
                or value.metadata
                or value.domain
                or value.argument
            ):
                raise KamikiError(
                    f"{name}: expected config, option or metadata, got none"
                    " instead",
                    *value.place,
                )
            for keyword in ("required", "environ"):
                if keyword == "required" and (value.domain or value.inline):
                    continue
                if getattr(value, keyword) and not value.config:
                    raise KamikiError(
                        f"{name}: expected config=True with {keyword}=True,"
                        " got config=False instead",
                        *value.place,
                    )
            values[name] = value
    return types.MappingProxyType(values)


def needs_of(
    cls: type[Config], values: types.MappingProxyType[str, Contract]
) -> types.MappingProxyType[str, tuple[str, t.Any]]:
    """Return the setting that each value with `when` needs.

    :param cls: The class.
    :param values: The contracts of the class by name.
    :return: The name of the other value and its checked setting, by
        the name of the value, for example
        `{"before": ("kind", "cards")}`.
    :raises KamikiError: For `when` on a class that isn't a Config, or
        a `when` that names an unknown value. Also for a `when` that
        names a value that a page can set, or a setting that isn't
        correct.
    """
    needs: dict[str, tuple[str, t.Any]] = {}
    for name, value in values.items():
        if value.when is None:
            continue
        if not cls._conventions["config"]:
            raise KamikiError(
                f"{name}: expected when only on a Config, got it on another"
                " class instead",
                *value.place,
            )
        other, setting = value.when
        if other == name or other not in values:
            others = [each for each in values if each != name]
            raise KamikiError(
                f"{name}: when: {unknown('a valid value', other, others)}",
                *value.place,
            )
        if values[other].metadata:
            raise KamikiError(
                f"{name}: when: expected a value that a page can't set, got"
                f" {other!r} instead",
                *value.place,
            )
        try:
            needs[name] = other, values[other].check(setting)
        except (TypeError, ValueError) as error:
            raise KamikiError(
                f"{name}: when: {other}: {error}", *value.place
            ) from None
    return types.MappingProxyType(needs)


def methods_of[M](
    cls: type[Config],
    parent: type[Config] | None,
    kind: str,
    known: dict[Callable[..., t.Any], M],
) -> types.MappingProxyType[str, M]:
    """Return the declared methods of the parent and of the class.

    :param cls: The class.
    :param parent: The class that it extends, if there is one. A method
        with the name of a handler or a rule of the parent replaces it,
        also without its decorator.
    :param kind: `handlers`, `rules` or `refusals`, the name in the
        spec.
    :param known: Each handler or rule by its function.
    :return: The handlers or the rules by the name of their method.
    """
    methods = dict(getattr(parent.spec, kind)) if parent else {}
    for body in bodies(cls, parent):
        for name, value in vars(body).items():
            if isinstance(value, types.FunctionType) and value in known:
                methods[name] = known[value]
    return types.MappingProxyType(methods)


def rules_of(
    cls: type[Config],
    parent: type[Config] | None,
    values: types.MappingProxyType[str, Contract],
) -> types.MappingProxyType[str, Rule]:
    """Return the rules of the parent and of the class.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :param values: The contracts of the class by name.
    :return: The rules by the name of their method.
    :raises KamikiError: For a rule on a Role, or a rule that names an
        unknown value. Also for a rule of a Config that names a value
        that conf.py can't set.
    """
    found = methods_of(cls, parent, "rules", rules)
    for each in found.values():
        if not cls._rules:
            raise KamikiError(
                f"{cls.__name__}: expected @rule only on a Config or a"
                " Directive, got @rule on a Role instead",
                *events.place_of(each.function),
            )
        for name in each.names:
            if name not in values:
                raise KamikiError(
                    f"@rule: {unknown('a valid value', name, values)}",
                    *events.place_of(each.function),
                )
            if cls._conventions["config"] and not values[name].config:
                raise KamikiError(
                    "@rule: expected a value that conf.py sets, got"
                    f" {name!r} instead, which only the page can set",
                    *events.place_of(each.function),
                )
    return found


def declared(cls: type) -> dict[str, Attribute]:
    """Return the class attributes that the bases of a class declare.

    :param cls: The class.
    :return: Each `Attribute` by its name.
    """
    return {
        name: value
        for base in reversed(cls.__mro__)
        for name, value in vars(base).items()
        if isinstance(value, Attribute)
    }


def attributes_of(cls: type) -> dict[str, t.Any]:
    """Return the class attributes after their contracts check them.

    :param cls: The class.
    :return: The value of each class attribute that the bases declare.
    :raises ValueError: For a value that isn't correct, a class
        attribute of another base or a name that is close to the name
        of a class attribute.
    """
    names = declared(cls)
    found: dict[str, t.Any] = {}
    for name, attribute in names.items():
        value = getattr(cls, name)
        if value is not attribute.contract.default:
            try:
                value = attribute.contract.check(value)
            except (TypeError, ValueError) as error:
                raise ValueError(f"{name}: {error}") from None
        found[name] = value
    for name, value in vars(cls).items():
        if (
            name.startswith("_")
            or name in names
            or isinstance(value, (Contract, *METHODS))
        ):
            continue
        if owner := owners.get(name):
            raise ValueError(
                f"{name}: expected only on a subclass of {owner.__name__},"
                " got on another class instead"
            )
        if difflib.get_close_matches(name, names, 1, NEAR):
            raise ValueError(
                unknown("a valid class attribute", name, names, str)
            )
    return found


def check_methods(cls: type[Config], parent: type[Config] | None) -> None:
    """Refuse a method that hides a method of a machinery base.

    A handler named `page` hides `Config.page`, which the machinery
    calls at write time. A class can replace only `run`, and a handler
    or a rule of the machinery, as in each group.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :raises KamikiError: For the first method that hides one.
    """
    kept = {
        name
        for base in cls.__mro__
        if events.is_machinery(base)
        for name, value in vars(base).items()
        if isinstance(value, types.FunctionType)
        and not name.startswith("__")
        and value not in events.handlers
        and value not in rules
    } - REPLACEABLE
    for body in bodies(cls, parent):
        if events.is_machinery(body):
            continue
        for name, value in vars(body).items():
            if name in kept and isinstance(value, types.FunctionType):
                raise KamikiError(
                    f"{body.__name__}.{name}: expected a name that the"
                    f" machinery doesn't use, got {name} instead. Give the"
                    " method another name",
                    *events.place_of(value),
                )


def check_parts(spec: Spec) -> None:
    """Check the keys of the icons and the files of a class.

    :param spec: The spec of the class.
    :raises ValueError: For a key that isn't a name in snake case, or a
        key in `blank` that isn't a key of `icons`. Also for a file
        that isn't a name in the output folder.
    """
    for key in spec.icons:
        if not (key.isidentifier() and key.islower()):
            raise ValueError(
                f"icons: expected a key in snake case, got {key!r} instead"
            )
    for key in spec.blank:
        if key not in spec.icons:
            raise ValueError(
                f"blank: {unknown('a valid key of icons', key, spec.icons)}"
            )
    for name in spec.files:
        if p.basename(name) != name or name in {".", ".."}:
            raise ValueError(
                "files: expected a file name such as 'sitemap.xml', got"
                f" {name!r} instead"
            )


def register(
    cls: type[Config], parent: type[Config] | None, place: tuple[str, int]
) -> None:
    """Make the class the one class of its group.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :param place: The file and the line of the class statement.
    :raises KamikiError: For a second subclass of one parent, or for a
        second class with the same group.
    """
    group = cls.spec.group
    current = classes.get(group)
    if current is None or current in cls.__mro__ or newer(cls, current):
        classes[group] = cls
        return
    names = f"{path(current)} and {path(cls)}"
    if parent:
        message = (
            f"expected one subclass of {parent.__name__}, got {names} instead"
        )
    else:
        message = (
            f"expected one class for kamiki.conf.{group}, got {names} instead"
        )
    raise KamikiError(message, *place)


def newer(cls: type, current: type) -> bool:
    """Return whether a class is a new run of the same declaration.

    :param cls: The new class.
    :param current: The class in the group. When Sphinx runs conf.py
        again in the same process, it makes each class again. A class
        with the module and the name of `current` or of one of its
        parents replaces it.
    :return: Whether `cls` replaces `current`.
    """
    return any(
        (base.__module__, base.__qualname__)
        == (cls.__module__, cls.__qualname__)
        for base in current.__mro__
    )


def path(cls: type) -> str:
    """Return the module and the name of a class.

    :param cls: The class. Sphinx runs conf.py without a module name,
        so a class from conf.py has only its name.
    :return: The path, for example `kamiki_github.Github`.
    """
    if cls.__module__ == "builtins":
        return cls.__qualname__
    return f"{cls.__module__}.{cls.__qualname__}"


class Setting(t.NamedTuple):
    """One value that conf.py set on `kamiki.conf`, with its place.

    A dict also keeps each key with its value at that time and its
    line. Thus `|=` on a later line gives the new keys that line.

    :param value: The value, as conf.py set it.
    :param file: The file that set the value.
    :param line: The line of the assignment.
    :param keys: Each key of a dict, with its value and its line.
    """

    value: t.Any
    file: str
    line: int
    keys: dict[t.Any, tuple[t.Any, int]]


settings: t.Final[dict[tuple[str, str], Setting]] = {}
flat_names: t.Final[dict[str, tuple[type[Config], str]]] = {}
page_names: t.Final[dict[str, str]] = {}
instances: t.Final[dict[str, Config]] = {}
off_groups: t.Final[dict[str, str]] = {}
off_names: t.Final[dict[str, str]] = {}
disabled: t.Final[list[str]] = []


class Group:
    """One group of `kamiki.conf` while conf.py runs.

    It records each value with the file and the line of conf.py. The
    machinery checks the values at `config-inited`, when it knows each
    group. A name that conf.py didn't set gives the group inside it, so
    `kamiki.conf.nav.tagline.hide = True` works. A read of such a name
    as a value stops the build.

    :param name: The name of the group, for example `button` or
        `nav.tagline`.
    """

    __slots__ = ("_name",)

    def __init__(self, name: str) -> None:
        """Keep the name of the group."""
        object.__setattr__(self, "_name", name)

    def __setattr__(self, name: str, value: t.Any) -> None:
        """Record a value with the place of the assignment."""
        frame = sys._getframe(1)
        line = frame.f_lineno
        keys = {}
        if isinstance(value, dict):
            before = settings.get((self._name, name))
            seen = before.keys if before else {}
            keys = {
                key: seen[key]
                if key in seen and seen[key][0] == each
                else (each, line)
                for key, each in value.items()
            }
        settings[self._name, name] = Setting(
            value, frame.f_code.co_filename, line, keys
        )

    def __getattr__(self, name: str) -> t.Any:
        """Return a value that conf.py set above, else a group inside.

        :raises KamikiError: For a name inside a group inside a group
            that conf.py didn't set.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        if setting := settings.get((self._name, name)):
            return setting.value
        if "." in self._name:
            unset(f"{self._name}.{name}", sys._getframe(1))
        return Group(f"{self._name}.{name}")

    def _unset(self, *_: t.Any) -> t.NoReturn:
        """Stop the build for a value use of a name with no value.

        :param _: What Python gives to the operation.
        :raises KamikiError: Always, with the line of the read.
        """
        unset(self._name, sys._getframe(1))

    __or__ = __ror__ = __ior__ = __add__ = __iadd__ = _unset
    __getitem__ = __setitem__ = __contains__ = _unset
    __iter__ = __len__ = __bool__ = _unset


def unset(where: str, frame: types.FrameType) -> t.NoReturn:
    """Stop the build for a read of a value that conf.py didn't set.

    :param where: The value, for example `icons.names`.
    :param frame: The frame of the read in conf.py.
    :raises KamikiError: Always, with the line of the read.
    """
    raise KamikiError(
        f"kamiki.conf.{where}: expected a value that conf.py set above, got"
        " none instead. Set it with = before you read it or use |= on it"
        " (a group has no methods)",
        frame.f_code.co_filename,
        frame.f_lineno,
    )


class Conf:
    """`kamiki.conf`, where conf.py sets the values of each group.

    A site sets each value through its group::

        import kamiki

        kamiki.conf.plugins.enabled = ["credit", "scrolltop"]
        kamiki.conf.dates.format = "%d %B %Y"
        kamiki.conf.motion.speed = 1.5
        kamiki.conf.pager.kind = "pagination"
    """

    __slots__ = ()

    def __getattr__(self, name: str) -> Group:
        """Return the group with the name."""
        if name.startswith("_"):
            raise AttributeError(name)
        return Group(name)

    def __setattr__(self, name: str, value: t.Any) -> t.NoReturn:
        """Refuse a value that isn't in a group."""
        frame = sys._getframe(1)
        raise KamikiError(
            f"kamiki.conf.{name}: expected a value in a group such as"
            f" kamiki.conf.{name}.<name>, got the group instead",
            frame.f_code.co_filename,
            frame.f_lineno,
        )


conf: t.Final[Conf] = Conf()


def add_config_values(app: Sphinx) -> None:
    """Register each config value with Sphinx by its flat name.

    :param app: The Sphinx application. Sphinx then takes a `-D` for
        the value and reads all pages again when it changes.
    :raises KamikiError: For two values with one flat name.
    """
    flat_names.clear()
    page_names.clear()
    off_names.clear()
    for group, plugin in off_groups.items():
        for name in classes[group].spec.values:
            off_names[flat_name(group, name)] = plugin
    for group, cls in groups.items():
        for name, contract in cls.spec.values.items():
            flat = flat_name(group, name)
            if not contract.config:
                if contract.metadata:
                    page_names[flat] = f"kamiki.conf.{group}.{name}"
                continue
            if other := flat_names.get(flat):
                message = shared(flat, other, (cls, name))
                raise KamikiError(message, *contract.place)
            flat_names[flat] = cls, name
            app.add_config_value(
                flat, constant(plain(contract.default)), "env", types=t.Any
            )


def shared(shown: str, *values: tuple[type[Config], str]) -> str:
    """Return the message for two values that have one name.

    :param shown: The `-D` name or the page field that the two share.
    :param values: The class and the name of each value.
    :return: The message, with the path of each value in conf.py.
    """
    first, last = (f"{path(cls)}.{name}" for cls, name in values)
    return f"expected one value for {shown}, got {first} and {last} instead"


def constant(value: t.Any) -> Callable[[SphinxConfig], t.Any]:
    """Return a default that Sphinx calls to get the value.

    :param value: The default.
    :return: A function that gives the default. Sphinx compares
        `types=Any` incorrectly, so it changes the text of a `-D` by
        the type of the default. A default that is a function keeps
        the text, which the contract then reads.
    """
    return lambda _: value


@events.on("config-inited", priority=100)
def read_conf(app: Sphinx, config: SphinxConfig) -> None:
    """Check each value from conf.py and `-D`, and keep it.

    Kamiki has no page for the general index, so `html_use_index` goes
    off here, before the builder reads it. `Path` gets the folders of
    `html_static_path` before the machinery checks the values.

    :param app: The Sphinx application.
    :param config: The Sphinx configuration. Sphinx has no public way
        to read the names that conf.py set, so the machinery reads
        `_raw_config` one time.
    :raises KamikiError: For the first wrong name or value.
    """
    raw: dict[str, t.Any] | None = getattr(config, "_raw_config", None)
    if raw is None:
        raise KamikiError(
            "expected Config._raw_config in this Sphinx, got none instead"
        )
    conf_py = conf_path(app)
    given = dict(settings)
    settings.clear()
    Path.folders = tuple(
        p.join(app.confdir, folder) for folder in config.html_static_path
    )
    refuse_flat_names(raw, config.overrides, conf_py)
    refuse_index(config, raw, conf_py)
    refuse_theme(config, raw, conf_py)
    config["html_use_index"] = False
    for (group, name), setting in sorted(
        given.items(), key=lambda item: item[1].line
    ):
        check_name(group, name, setting)
    sources.clear()
    for group, cls in groups.items():
        instance = instances[group]
        written: dict[str, str] = {}
        for name, contract in cls.spec.values.items():
            if contract.config:
                flat = flat_name(group, name)
                setting = given.get((group, name))
                found = None
                if contract.environ:
                    found = os.environ.get(variable(group, name))
                value = resolve(
                    contract,
                    group,
                    name,
                    setting,
                    raw.get(flat),
                    override := config.overrides.get(flat),
                    found,
                )
                setattr(instance, name, value)
                config[flat] = plain(value)
                if override is not None or flat in raw:
                    sources[group, name] = Source(f"-D {flat}", (), {})
                    typed = raw[flat] if override is None else override
                    written[name] = (
                        typed if isinstance(typed, str) else repr(typed)
                    )
                elif setting:
                    sources[group, name] = Source(
                        f"kamiki.conf.{group}.{name}",
                        (setting.file, setting.line),
                        {key: line for key, (_, line) in setting.keys.items()},
                    )
                    written[name] = repr(setting.value)
                elif found:
                    sources[group, name] = Source(
                        variable(group, name), (), {}
                    )
                    written[name] = found
        vars(instance)["given"] = types.MappingProxyType(written)
    refuse_unmet()
    run_rules()


def flat_name(group: str, name: str) -> str:
    """Return the flat name of a value, which Sphinx and `-D` use.

    :param group: The group, for example `nav.tagline`.
    :param name: The name of the value, for example `hide`.
    :return: The flat name, for example `kamiki_nav_tagline_hide`.
    """
    return f"kamiki_{group.replace('.', '_')}_{name}"


def variable(group: str, name: str) -> str:
    """Return the environment variable of a value.

    :param group: The group, for example `icons`.
    :param name: The name of the value, for example `kit`.
    :return: The `-D` name in capitals, for example `KAMIKI_ICONS_KIT`.
    """
    return flat_name(group, name).upper()


class Source(t.NamedTuple):
    """Where a site set one value, for an error.

    :param where: The value as the error names it, for example
        `kamiki.conf.icons.style`.
    :param place: The file and the line, or nothing for a `-D` or an
        environment variable.
    :param keys: The line of each key of a dict.
    """

    where: str
    place: tuple[str, int] | tuple[()]
    keys: dict[t.Any, int]


sources: t.Final[dict[tuple[str, str], Source]] = {}


def source_of(group: str, name: str) -> Source:
    """Return where the site set a value.

    :param group: The group, for example `feedback`.
    :param name: The name of the value, for example `icon`.
    :return: The place, or only the name for a value that the site
        didn't set.
    """
    return sources.get(
        (group, name), Source(f"kamiki.conf.{group}.{name}", (), {})
    )


def refuse_unmet() -> None:
    """Refuse each value that the site set and that has no effect.

    :raises KamikiError: For the first one, also when it's the same as
        the default. The error points to the line of the value.
    """
    for (group, name), source in sources.items():
        if message := unmet(groups[group], name):
            raise KamikiError(f"{source.where}: {message}", *source.place)


def unmet(cls: type[Config], name: str) -> str | None:
    """Return the message for a value that has no effect.

    :param cls: The class of an active group.
    :param name: The name of the value, for example `before`.
    :return: For example
        `expected kind 'cards' for before, got 'pagination' instead`,
        or nothing for a value that has an effect.
    """
    if name not in cls.spec.needs:
        return None
    other, setting = cls.spec.needs[name]
    found = getattr(instances[cls.spec.group], other)
    if found == setting:
        return None
    got = "none" if found is None else repr(found)
    return f"expected {other} {setting!r} for {name}, got {got} instead"


def run_rules() -> None:
    """Run each rule of the active groups with values from conf.py.

    :raises KamikiError: For the first rule that gives a message. The
        error points to the first named value that the site set, or to
        the line of the key of an `ItemError`.
    """
    for group, cls in groups.items():
        if not cls._conventions["config"]:
            continue
        instance = instances[group]
        for name, each in cls.spec.rules.items():
            key = None
            try:
                message: object = getattr(instance, name)()
            except ItemError as error:
                message, key = error, error.key
            if not message:
                continue
            given = [
                sources[group, value]
                for value in each.names
                if (group, value) in sources
            ]
            where, place, keys = next(
                (source for source in given if key in source.keys),
                given[0] if given else source_of(group, each.names[0]),
            )
            if key in keys and place:
                place = (place[0], keys[key])
            raise KamikiError(located(where, message), *place)


def refuse_flat_names(
    raw: dict[str, t.Any], overrides: dict[str, t.Any], conf_py: str
) -> None:
    """Refuse a flat name in conf.py and an unknown flat name.

    :param raw: The names that conf.py set. Sphinx also puts each
        `-D name.key=value` here, as a dict below the name.
    :param overrides: The other `-D` values.
    :param conf_py: The path of conf.py.
    :raises KamikiError: For a flat name in conf.py, a value of a
        plugin that is off or an unknown Kamiki name in conf.py or in a
        `-D`.
    """
    for name, value in (*raw.items(), *overrides.items()):
        if not name.startswith("kamiki_"):
            continue
        place = (conf_py, line_of(conf_py, name)) if name in raw else ()
        if name in page_names:
            raise KamikiError(
                f"{name}: expected {page_names[name]} in the page metadata,"
                " got a value in conf.py or -D instead",
                *place,
            )
        if name in off_names:
            raise KamikiError(
                f"{name}: " + inactive("a value", off_names[name]), *place
            )
        if name not in flat_names:
            given = "conf.py" if name in raw else "-D"
            raise KamikiError(
                f"{given}: "
                + unknown(
                    "a valid Kamiki config value",
                    name,
                    flat_names,
                    str,
                    disabled_fix(),
                ),
                *place,
            )
        if name not in raw:
            continue
        cls, attribute = flat_names[name]
        where = f"kamiki.conf.{cls.spec.group}.{attribute}"
        if not is_dotted(value):
            raise KamikiError(
                f"{name}: expected {where}, got a flat name instead",
                *place,
            )
        if not isinstance(cls.spec.values[attribute], Mapping):
            raise KamikiError(
                f"-D {name}.{next(iter(value))}: expected -D {name}=value,"
                " got a key after a dot instead"
            )


def refuse_index(
    config: SphinxConfig, raw: dict[str, t.Any], conf_py: str
) -> None:
    """Stop the build for a site that turns `html_use_index` on.

    :param config: The Sphinx configuration.
    :param raw: The names that conf.py set.
    :param conf_py: The path of conf.py.
    :raises KamikiError: For `html_use_index` that conf.py or a `-D`
        sets to true.
    """
    name = "html_use_index"
    if config[name] and name in config.overrides:
        raise KamikiError(f"-D {name}: expected 0 or nothing, got 1 instead")
    if config[name] and name in raw:
        raise KamikiError(
            f"{name}: expected False or nothing, got True instead",
            conf_py,
            line_of(conf_py, name),
        )


def refuse_theme(
    config: SphinxConfig, raw: dict[str, t.Any], conf_py: str
) -> None:
    """Stop the build for another theme than the theme of Kamiki.

    :param config: The Sphinx configuration.
    :param raw: The names that conf.py set.
    :param conf_py: The path of conf.py.
    :raises KamikiError: For `html_theme` that isn't `kamiki`, from
        conf.py, from a `-D` or from the Sphinx default.
    """
    name, theme = "html_theme", config.html_theme
    if theme == "kamiki":
        return
    if name in config.overrides:
        raise KamikiError(f"-D {name}: expected kamiki, got {theme} instead")
    got = repr(theme) if name in raw else "none"
    raise KamikiError(
        f"{name}: expected 'kamiki', got {got} instead",
        conf_py,
        line_of(conf_py, name),
    )


def is_dotted(value: t.Any) -> bool:
    """Return whether a value is what Sphinx makes from `-D name.key`.

    :param value: A value below a flat name in `_raw_config`. Sphinx
        puts each `-D name.key=value` there as text in a dict.
    :return: Whether it's a dict of text.
    """
    return isinstance(value, dict) and all(
        isinstance(each, str) for each in value.values()
    )


def check_name(group: str, name: str, setting: Setting) -> None:
    """Check that a value that conf.py set has a known place.

    :param group: The group, for example `button`.
    :param name: The name of the value, for example `scheme`.
    :param setting: The value with its place in conf.py.
    :raises KamikiError: For an unknown group or name, a value of a
        plugin that is off or a value that conf.py can't set.
    """
    where = "kamiki.conf"
    if plugin := off_groups.get(group):
        raise KamikiError(
            f"{where}.{group}.{name}: " + inactive("a value", plugin),
            setting.file,
            setting.line,
        )
    if group not in groups:
        raise KamikiError(
            f"{where}: "
            + unknown(
                "a valid Kamiki group", group, groups, str, disabled_fix()
            ),
            setting.file,
            setting.line,
        )
    values = groups[group].spec.values
    if f"{group}.{name}" in groups:
        raise KamikiError(
            f"{where}.{group}.{name}: expected a value in the group such as"
            f" {where}.{group}.{name}.<name>, got the group instead",
            setting.file,
            setting.line,
        )
    if name not in values:
        raise KamikiError(
            f"{where}.{group}: " + unknown("a valid value", name, values, str),
            setting.file,
            setting.line,
        )
    if not (value := values[name]).config:
        role = getattr(groups[group].spec, "name", "")
        found = [
            place
            for place, given in (
                ("the argument of the directive", value.argument),
                ("an rST option", value.option),
                ("the page metadata", value.metadata),
                (
                    f"the name of the role such as :{role}:<{name}>:",
                    value.domain,
                ),
            )
            if given
        ]
        raise KamikiError(
            f"{where}.{group}.{name}: expected a value in"
            f" {listed(found, str)}, got one in conf.py instead",
            setting.file,
            setting.line,
        )


def disabled_fix() -> str:
    """Return the disabled plugins from outside Kamiki as a fix.

    Their classes don't import, so Kamiki doesn't know the names of
    their groups and values. An error for an unknown name adds the fix,
    or nothing when there are none.

    :return: For example
        `Remove 'github' from kamiki.conf.plugins.disabled`, or
        nothing.
    """
    if not disabled:
        return ""
    return f"Remove {listed(disabled)} from kamiki.conf.plugins.disabled"


def resolve(
    contract: Contract,
    group: str,
    name: str,
    setting: Setting | None,
    dotted: t.Any,
    override: t.Any,
    found: str | None,
) -> t.Any:
    """Return one checked value: -D, conf.py, the shell or the default.

    A `-D` uses the flat name. A switch takes 0 or 1, a list takes
    values between commas and a Mapping takes one key at a time::

        -D kamiki_motion_sidebar=0
        -D kamiki_plugins_disabled=feedback,sitemap
        -D "kamiki_site_license.name=CC BY 4.0"

    :param contract: The contract of the value.
    :param group: The group, for example `button`.
    :param name: The name of the value, for example `scheme`.
    :param setting: The value from conf.py, with its place, if there is
        one.
    :param dotted: The keys of each `-D flat.key=value`, if any.
    :param override: The value of a `-D flat=value`, if any.
    :param found: The text of the environment variable of the value, if
        the contract has `environ=True` and the shell has the variable.
    :return: The value in its immutable form.
    :raises KamikiError: For a value that its contract refuses, or a
        required value that the site didn't set. The error for one key
        of a dict points to the line of the key.
    """
    flat = flat_name(group, name)
    where = f"kamiki.conf.{group}.{name}"
    place = (setting.file, setting.line) if setting else ()
    if override is not None:
        try:
            return read(contract, override)
        except (TypeError, ValueError) as error:
            raise KamikiError(f"-D {flat}={override}: {error}") from None
    value = setting.value if setting else contract.default
    if isinstance(contract, Mapping) and isinstance(dotted, dict):
        value = dict(setting.value if setting else {})
        for key, text in dotted.items():
            try:
                value[key] = read(contract.item(key), text)
            except (TypeError, ValueError) as error:
                raise KamikiError(f"-D {flat}.{key}={text}: {error}") from None
    elif not setting:
        if found:
            try:
                return contract.parse(found)
            except (TypeError, ValueError) as error:
                message = f"{variable(group, name)}: {error}"
                raise KamikiError(message) from None
        if contract.required:
            raise KamikiError(
                f"{where}: expected a value in conf.py, got none instead"
            )
        return contract.default
    try:
        return contract.check(value)
    except (TypeError, ValueError) as error:
        if (
            setting
            and isinstance(error, ItemError)
            and error.key in setting.keys
        ):
            place = (setting.file, setting.keys[error.key][1])
        raise KamikiError(located(where, error), *place) from None


def read(contract: Contract, value: t.Any) -> t.Any:
    """Read a `-D` value: text from the command line, else Python.

    :param contract: The contract of the value.
    :param value: The value of the `-D`.
    :return: The checked value.
    """
    if isinstance(value, str):
        return contract.override(value)
    return contract.check(value)


def conf_path(app: Sphinx) -> str:
    """Return the path of conf.py.

    :param app: The Sphinx application.
    :return: The path.
    """
    return p.join(app.confdir, "conf.py")


def line_of(file: str, name: str) -> int:
    """Return the line where a file sets a name, or 0.

    :param file: The path of the file.
    :param name: The name, for example `html_baseurl`.
    :return: The line, or 0 when the file doesn't set the name.
    """
    pattern = re.compile(rf"\s*{re.escape(name)}\s*[:=]")
    for number, text in enumerate(linecache.getlines(file), 1):
        if pattern.match(text):
            return number
    return 0


def plain(value: t.Any) -> t.Any:
    """Return a value that Sphinx can keep in its pickled cache.

    :param value: The checked value.
    :return: The value, with a dict in place of each mapping that
        can't change.
    """
    if isinstance(value, types.MappingProxyType):
        return {key: plain(each) for key, each in value.items()}
    if isinstance(value, tuple):
        return tuple(plain(each) for each in value)
    return value
