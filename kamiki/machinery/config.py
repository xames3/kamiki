"""\
Kamiki Config
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 08 December 2026

`Config` is the base of each Kamiki feature. A feature declares its
values as contracts and its event handlers as methods:

    class Feedback(Config):
        url = Text(metadata=True)

        @on("build-finished", html=True)
        def write(self, app, exc): ...

At class creation the core reads the class one time and makes its
`spec`, the options object that all other code reads. The class name
gives the group, so `Feedback` gives `kamiki.conf.feedback`. A subclass
replaces its parent and keeps the group of the parent. Two subclasses
of one parent stop the build.
"""

import difflib
import re
import sys
import types
import typing as t

from kamiki.machinery import events
from kamiki.machinery.contracts import Contract
from kamiki.machinery.contracts import Switch
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import one_of

SNAKE: t.Final[re.Pattern[str]] = re.compile(
    r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"
)
NEAR: t.Final[float] = 0.8
METHODS: t.Final[tuple[type, ...]] = (
    types.FunctionType,
    property,
    classmethod,
    staticmethod,
)


class Attribute:
    """A class attribute of a base, with its contract.

    The author writes a plain value in the class body, for example
    `enabled = False`. The core checks it at class creation.

    :param contract: The contract of the value.
    """

    def __init__(self, contract: Contract) -> None:
        """Keep the contract of the attribute."""
        self.contract = contract

    def __get__(self, instance: object, owner: type | None = None) -> t.Any:
        """Return the default, when the class does not set a value."""
        return self.contract.default


class Spec(types.SimpleNamespace):
    """The options object of a class. It cannot change.

    It has the group, the values (the contracts by name), the handlers
    (by the name of their method) and each class attribute.
    """

    group: str
    values: types.MappingProxyType[str, Contract]
    handlers: types.MappingProxyType[str, events.Handler]

    def __setattr__(self, name: str, value: object) -> t.NoReturn:
        """Refuse each change."""
        raise AttributeError(f"the spec of {self.group!r} cannot change")


groups: t.Final[dict[str, type[Config]]] = {}


class Config:
    """The base of each Kamiki feature.

    :cvar enabled: Whether the feature is on when a site does not turn
        it on or off.
    :cvar parallel_safe: Whether Sphinx can read and write the pages in
        parallel with the feature.
    """

    enabled = Attribute(Switch(default=True))
    parallel_safe = Attribute(Switch(default=True))
    spec: t.ClassVar[Spec]

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Make the spec of the class and register it in its group.

        :param keywords: What the parent class takes.
        :raises KamikiError: For a declaration that is not correct.
        """
        super().__init_subclass__(**keywords)
        place = origin()
        parent = parent_of(cls)
        try:
            cls.spec = Spec(
                group=parent.spec.group if parent else group_of(cls),
                values=values_of(cls, parent),
                handlers=handlers_of(cls, parent),
                **attributes_of(cls),
            )
        except ValueError as error:
            raise KamikiError(f"{cls.__name__}: {error}", *place) from None
        register(cls, parent, place)


def origin() -> tuple[str, int]:
    """Return the file and the line of the class statement."""
    frame = sys._getframe(1)
    while frame.f_back and frame.f_code.co_name == "__init_subclass__":
        frame = frame.f_back
    return frame.f_code.co_filename, frame.f_lineno


def parent_of(cls: type) -> type[Config] | None:
    """Return the nearest parent that has a spec, if there is one."""
    for base in cls.__mro__[1:]:
        if issubclass(base, Config) and "spec" in vars(base):
            return base
    return None


def group_of(cls: type) -> str:
    """Return the group of a class, from its name in snake case.

    :param cls: The class, for example `CodeExplain`.
    :return: The group, for example `code_explain`.
    """
    return SNAKE.sub("_", cls.__name__).lower()


def values_of(
    cls: type, parent: type[Config] | None
) -> types.MappingProxyType[str, Contract]:
    """Return the contracts of the parent and of the class.

    :param cls: The class.
    :param parent: The class that it extends, if there is one.
    :return: The contracts by name, in the sequence of declaration.
    :raises KamikiError: For a value that has no place, an rST option
        on a Config, or a name of a class attribute.
    """
    values = dict(parent.spec.values) if parent else {}
    for name, value in vars(cls).items():
        if not isinstance(value, Contract):
            continue
        if value.option:
            raise KamikiError(
                f"{name}: expected no rST option on a Config, got option=True",
                *value.place,
            )
        if name in declared(cls):
            raise KamikiError(
                f"expected a name that is not a class attribute, got {name!r}",
                *value.place,
            )
        value.option = False
        if value.config is None:
            value.config = True
        if not (value.config or value.metadata):
            raise KamikiError(
                f"{name}: expected config or metadata, got neither",
                *value.place,
            )
        values[name] = value
    return types.MappingProxyType(values)


def handlers_of(
    cls: type, parent: type[Config] | None
) -> types.MappingProxyType[str, events.Handler]:
    """Return the event handlers of the parent and of the class.

    :param cls: The class.
    :param parent: The class that it extends, if there is one. A method
        with the name of a handler of the parent replaces it, also
        without `@on`.
    :return: The handlers by the name of their method.
    """
    handlers = dict(parent.spec.handlers) if parent else {}
    for name, value in vars(cls).items():
        if isinstance(value, types.FunctionType) and (
            handler := events.handlers.get(value)
        ):
            handlers[name] = handler
    return types.MappingProxyType(handlers)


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
    """Return the class attributes, each one checked by its contract.

    :param cls: The class.
    :return: The value of each class attribute that the bases declare.
    :raises ValueError: For a value that is not correct, or a name that
        is close to the name of a class attribute.
    """
    names = declared(cls)
    found: dict[str, t.Any] = {}
    for name, attribute in names.items():
        value = getattr(cls, name)
        if name in vars(cls):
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
        if difflib.get_close_matches(name, names, 1, NEAR):
            raise ValueError(one_of(names, name))
    return found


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
    current = groups.get(group)
    if current is None or current in cls.__mro__ or newer(cls, current):
        groups[group] = cls
        return
    names = f"{path(current)} and {path(cls)}"
    if parent:
        message = f"expected one subclass of {parent.__name__}, got {names}"
    else:
        message = f"expected one class for kamiki.conf.{group}, got {names}"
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
    :return: The path, for example `kamiki_quiz.Quiz`.
    """
    if cls.__module__ == "builtins":
        return cls.__qualname__
    return f"{cls.__module__}.{cls.__qualname__}"
