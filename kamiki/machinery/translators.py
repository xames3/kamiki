"""\
Kamiki Translators
==================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

`Translator` is the base of each part that a plugin adds to the HTML
writer. A part declares the methods of the Sphinx translator that it
changes. Each `visit_` and `depart_` method calls `super()`, so the
parts below it and Sphinx still write their HTML::

    class ListTicks(Translator):
        def visit_bullet_list(self, node):
            self.km_mark(node)
            super().visit_bullet_list(node)

        def km_mark(self, node):
            node["classes"].append(str(Lists.current.bem))

A part reads the values and the BEM block of its plugin from its
Config class, for example `Lists.current.icons`. Each new name of a
part starts with `km_`, so a later Sphinx can't take it. One part can
replace a method of Sphinx other than a visitor with no `super()`, for
example `add_permalink_ref`.

A `visit_km_<name>` method declares the node `km_<name>`. The machinery
registers the node with Sphinx, so the title of a page can have it::

    class Glyphs(Translator):
        def visit_km_glyph(self, node):
            self.body.append(self.starttag(node, "span", ""))

When the builder starts, the machinery makes one translator. It joins
the parts of the site, then the parts of the active plugins by plugin
name. Then come the parts of the theme and the translator of the
builder. A subclass of a part takes the place of its parent. With the
translator of Sphinx, this gives the class `KamikiHTML5Translator`.
"""

import typing as t

from docutils import nodes
from sphinx.writers.html5 import HTML5Translator

from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.config import NEAR
from kamiki.machinery.config import origin
from kamiki.machinery.config import path
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import inactive
from kamiki.machinery.errors import repaired
from kamiki.machinery.errors import suggestion

if t.TYPE_CHECKING:
    import importlib.metadata
    from collections.abc import Iterator

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

    base = HTML5Translator
else:
    base = object

SPHINX: t.Final[frozenset[str]] = frozenset(dir(HTML5Translator))
VISITS: t.Final[tuple[str, str]] = ("visit_", "depart_")
VISITORS: t.Final[tuple[str, ...]] = tuple(
    sorted(name for name in SPHINX if name.startswith(VISITS))
)
PREFIX: t.Final[str] = "km_"
DECLARES: t.Final[str] = f"visit_{PREFIX}"


class Part(t.NamedTuple):
    """The options object of a part, which its declaration gives.

    :param place: The file and the line of the class statement.
    :param own: The names that the Sphinx translator doesn't have.
    :param replaces: The methods of Sphinx that it replaces with no
        `super()`.
    :param visits: Its `visit_` and `depart_` methods.
    """

    place: tuple[str, int]
    own: tuple[str, ...]
    replaces: tuple[str, ...]
    visits: tuple[str, ...]


parts: t.Final[dict[type[Translator], Part]] = {}


class Translator(base):
    """The base of each part of the HTML writer."""

    def __init_subclass__(
        cls, *, joined: bool = False, **keywords: t.Any
    ) -> None:
        """Check the part and record it.

        :param joined: Whether the machinery makes the class from the
            parts, defaults to `False`. It gets no checks.
        :param keywords: What the parent class takes.
        :raises KamikiError: For a visitor with no `super()`, a new
            name that doesn't start with `km_` or a name that this
            class has.
        """
        super().__init_subclass__(**keywords)
        if joined:
            return
        key = cls.__module__, cls.__qualname__
        for old in [
            old for old in parts if (old.__module__, old.__qualname__) == key
        ]:
            del parts[old]
        parts[cls] = read(cls, origin())

    def km_icon(self, icon: str, name: str) -> str:
        """Return the markup of an icon that screen readers skip.

        A part adds it to the body, as the plugin `lists` does::

            icon = Lists.current.icons["tick"]
            self.body.append(self.km_icon(icon, str(bem.tick)))

        :param icon: The classes of the drawn icon, for example
            `fa-solid fa-check`, or `""` for no icon.
        :param name: The BEM class of the icon, for example
            `km-lists__tick`.
        :return: The `<i>` element, or `""` for no icon.
        """
        if not icon:
            return ""
        return f'<i class="{icon} {name}" aria-hidden="true"></i>'


def read(cls: type, place: tuple[str, int]) -> Part:
    """Return the options object of a part from its class body.

    :param cls: The part.
    :param place: The file and the line of its class statement.
    :return: Its options object.
    :raises KamikiError: For a visitor of Sphinx with no `super()`, a
        new name that doesn't start with `km_` or a name that
        `Translator` has.
    """
    own: list[str] = []
    replaces: list[str] = []
    visits: list[str] = []
    for name, value in vars(cls).items():
        if name.startswith("__"):
            continue
        if name in vars(Translator):
            raise KamikiError(
                f"{cls.__name__}.{name}: expected a name that Translator"
                f" doesn't have, got {name} instead. Rename the method",
                *events.place_of(value),
            )
        visitor = name.startswith(VISITS)
        if visitor:
            visits.append(name)
        if name not in SPHINX:
            if not (visitor or name.startswith(PREFIX)):
                raise KamikiError(
                    f"{cls.__name__}.{name}: expected a name that starts with"
                    f" {PREFIX}, got {name} instead. A later Sphinx can give"
                    " the translator this name",
                    *events.place_of(value),
                )
            own.append(name)
        elif not calls_super(value):
            if visitor:
                raise KamikiError(
                    f"{cls.__name__}.{name}: expected a call of super(), got"
                    " none instead. Call it so that the parts below run",
                    *events.place_of(value),
                )
            replaces.append(name)
    return Part(place, tuple(own), tuple(replaces), tuple(visits))


def calls_super(value: object) -> bool:
    """Return whether a method calls `super()`.

    :param value: The method.
    :return: Whether its code calls `super()`.
    """
    code = getattr(value, "__code__", None)
    return code is not None and (
        "super" in code.co_names and "__class__" in code.co_freevars
    )


@events.on("config-inited", priority=200)
def add_nodes(app: Sphinx, _config: SphinxConfig) -> None:
    """Register the node of each `visit_km_<name>` method with Sphinx.

    Sphinx copies the title of a page for the navigation, and docutils
    must know each node in it. A subclass of a part keeps the nodes of
    its parent.

    :param app: The Sphinx application.
    :param _config: The Sphinx configuration.
    :raises KamikiError: For a visitor of a node that doesn't exist.
    """
    known = node_classes()
    for cls, part in declared(active()):
        for name in part.visits:
            node = name.partition("_")[2]
            if name not in SPHINX and node not in known:
                raise KamikiError(
                    repaired(
                        f"{cls.__name__}.{name}: expected a visitor of a"
                        f" node class, got {name} instead",
                        suggestion(name, VISITORS, str, NEAR),
                    ),
                    *part.place,
                )
            if name.startswith(DECLARES):
                app.add_node(known[node], override=True)


@events.on("builder-inited", html=True)
def join(app: Sphinx) -> None:
    """Put the active parts above the translator of the builder.

    :param app: The Sphinx application.
    :raises KamikiError: For a part that the build can't run.
    """
    found = active()
    if not found:
        return
    check(app, found)
    current = app.builder.get_translator_class()
    joined = type(
        f"Kamiki{current.__name__}", (*found, current), {}, joined=True
    )
    app.set_translator(app.builder.name, joined, override=True)


def active() -> list[type[Translator]]:
    """Return the parts that join, in the order of the parents.

    :return: The last subclass of each chain of the site, then of each
        active plugin by plugin name, then of the theme.
    :raises KamikiError: For a subclass outside a plugin that is off,
        of a part of that plugin.
    """
    if not parts:
        return []
    installed = plugins.entry_points()
    owners = {cls: part_owner(cls, installed) for cls in parts}
    for cls, plugin in owners.items():
        if (
            plugin
            and plugin not in plugins.active
            and plugins.plugin_of(cls, installed) != plugin
        ):
            raise KamikiError(
                f"{cls.__name__}: " + inactive("a subclass of a part", plugin),
                *parts[cls].place,
            )
    kept = [
        cls
        for cls, plugin in owners.items()
        if plugin is None or plugin in plugins.active
    ]
    last = [
        cls
        for cls in kept
        if not any(
            other is not cls and issubclass(other, cls) for other in kept
        )
    ]
    return sorted(
        last,
        key=lambda cls: (
            events.is_machinery(cls),
            owners[cls] is not None,
            owners[cls] or "",
        ),
    )


def part_owner(
    cls: type, installed: dict[str, importlib.metadata.EntryPoint]
) -> str | None:
    """Return the plugin of the first part in the chain of a part.

    :param cls: The part.
    :param installed: The entry points of the plugins by name.
    :return: The name of the plugin, or `None` for a part of no plugin.
    """
    for each in reversed(cls.__mro__):
        if each in parts and (plugin := plugins.plugin_of(each, installed)):
            return plugin
    return None


def declared(
    found: list[type[Translator]],
) -> Iterator[tuple[type[Translator], Part]]:
    """Give each part that joins and its parents.

    :param found: The parts that join.
    :return: Each part with its options object, a subclass before its
        parent.
    """
    for cls in found:
        for each in cls.__mro__:
            if each in parts:
                yield each, parts[each]


def check(app: Sphinx, found: list[type[Translator]]) -> None:
    """Check the parts that join, together and with the builder.

    :param app: The Sphinx application.
    :param found: The parts that join.
    :raises KamikiError: For a visitor that `app.add_node` hides, two
        parts with one new name or two parts that replace one method of
        Sphinx.
    """
    registry = app.registry.translation_handlers
    handlers = registry.get(app.builder.name)
    if handlers is None:
        handlers = registry.get(app.builder.format, {})
    own: dict[str, type] = {}
    replaced: dict[str, type] = {}
    for cls, part in declared(found):
        for name in part.visits:
            node = name.partition("_")[2]
            if node in handlers:
                raise KamikiError(
                    f"{cls.__name__}.{name}: expected a node with no"
                    f" visitor of app.add_node, got {node} instead. That"
                    " visitor hides this method",
                    *part.place,
                )
        for name in part.own:
            once(own, name, cls, "one part with this name", part.place)
        for name in part.replaces:
            once(
                replaced,
                name,
                cls,
                "one part that replaces it with no super()",
                part.place,
            )


def once(
    seen: dict[str, type],
    name: str,
    cls: type,
    expected: str,
    place: tuple[str, int],
) -> None:
    """Refuse a name in two parts that aren't in one chain.

    :param seen: The first part with each name.
    :param name: The name, for example `km_mark`.
    :param cls: The part that has it.
    :param expected: What the error expects.
    :param place: The place of the class statement of the part.
    :raises KamikiError: When a part in another chain has the name.
    """
    other = seen.setdefault(name, cls)
    if not (issubclass(cls, other) or issubclass(other, cls)):
        raise KamikiError(
            f"{name}: expected {expected}, got {path(other)} and {path(cls)}"
            " instead",
            *place,
        )


def node_classes() -> dict[str, type[t.Any]]:
    """Return each imported node class by its name.

    :return: The classes, for example `literal_block`.
    """
    found: dict[str, type[t.Any]] = {}
    todo: list[type[t.Any]] = [nodes.Node]
    while todo:
        cls = todo.pop()
        found[cls.__name__] = cls
        todo.extend(cls.__subclasses__())
    return found
