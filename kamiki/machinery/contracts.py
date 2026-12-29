"""\
Kamiki Contracts
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 28 December 2026

A contract holds the rules of one value. The contract is also the
declaration of the value::

    class Reading(Config):
        speed = Number(int, min=100, max=350, default=238)

Each contract is a descriptor. It checks its own declaration when
Python makes it. A wrong declaration thus stops the build at class
creation, with its file and its line. `check` reads a value from Python
(conf.py). `parse` reads a value from text (an rST option, the page
metadata or a `-D`). Both give the value in one immutable form, or
raise `TypeError` or `ValueError` with the reason.

A contract reads one type. `|` joins two contracts for a value that
takes two types, such as a number or the word `auto`::

    span = Number(int, min=1, max=6, default=1) | Text("auto")

The class that owns the contract keeps each checked value in its
instance. A contract gives its default only when the instance has no
value, so a read of a value is a plain attribute lookup.
"""

import annotationlib
import datetime as dt
import math
import os.path as p
import re
import sys
import types
import typing as t
from urllib.parse import urlsplit

from kamiki.machinery.errors import SHOWN
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import one_of
from kamiki.machinery.errors import repaired
from kamiki.machinery.errors import suggestion
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Mapping as AbstractMapping

    from kamiki.machinery.errors import Form

RESERVED: t.Final[frozenset[str]] = frozenset(
    (
        "arguments",
        "bem",
        "block_text",
        "classes",
        "config",
        "content",
        "content_offset",
        "current",
        "directive",
        "doctree",
        "env",
        "fail",
        "given",
        "held",
        "host",
        "ids",
        "items",
        "lineno",
        "name",
        "options",
        "page",
        "pagename",
        "reporter",
        "role",
        "spec",
        "state",
        "state_machine",
    )
)
RESERVED_ON_ROLES: t.Final[frozenset[str]] = frozenset(("rawtext", "text"))
INTEGER: t.Final[re.Pattern[str]] = re.compile(r"-?(?:0|[1-9][0-9]*)")
DECIMAL: t.Final[re.Pattern[str]] = re.compile(
    r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?"
)
TEXT_LENGTH: t.Final[int] = 300
URL_LENGTH: t.Final[int] = 2048
ICON_WORDS: t.Final[int] = 6
CLASSIC: t.Final[tuple[str, ...]] = ("solid", "regular", "light", "thin")
FAMILY_STYLES: t.Final[dict[str, tuple[str, ...]]] = {
    "classic": CLASSIC,
    "duotone": CLASSIC,
    "sharp": CLASSIC,
    "sharp-duotone": CLASSIC,
    "chisel": ("regular",),
    "etch": ("solid",),
    "graphite": ("thin",),
    "jelly": ("regular",),
    "jelly-fill": ("regular",),
    "jelly-duo": ("regular",),
    "mosaic": ("solid",),
    "notdog": ("solid",),
    "notdog-duo": ("solid",),
    "pixel": ("regular",),
    "slab": ("regular",),
    "slab-press": ("regular",),
    "slab-duo": ("regular",),
    "slab-press-duo": ("regular",),
    "thumbprint": ("light",),
    "utility": ("semibold",),
    "utility-fill": ("semibold",),
    "utility-duo": ("semibold",),
    "vellum": ("solid",),
    "whiteboard": ("semibold",),
}
STYLE_NAMES: t.Final[dict[str, str]] = {
    "fa-brands": "brands",
    **{
        f"fa-{style}": style
        for styles in FAMILY_STYLES.values()
        for style in styles
    },
    "fas": "solid",
    "far": "regular",
    "fal": "light",
    "fat": "thin",
    "fab": "brands",
}
FAMILY_NAMES: t.Final[dict[str, tuple[str, str | None]]] = {
    **{f"fa-{family}": (family, None) for family in FAMILY_STYLES},
    "fad": ("duotone", "solid"),
    "fass": ("sharp", "solid"),
    "fasds": ("sharp-duotone", "solid"),
}
TONES: t.Final[tuple[str, ...]] = ("red", "yellow", "green", "blue")
MODIFIERS: t.Final[re.Pattern[str]] = re.compile(
    r"fa-(?:fw|spin|pulse|beat|fade|beat-fade|bounce|shake|spin-pulse"
    r"|spin-reverse|flip-horizontal|flip-vertical|flip-both"
    r"|rotate-(?:90|180|270)|2xs|xs|sm|lg|xl|2xl|[1-9]x|10x"
    r"|swap-opacity)"
    rf"|km-tone--(?:{'|'.join(TONES)})"
)
ICON_NAME: t.Final[re.Pattern[str]] = re.compile(
    r"(?:fa-)?[a-z0-9]+(?:-[a-z0-9]+)*"
)
ROLE_NAME: t.Final[re.Pattern[str]] = re.compile(
    r"[a-z0-9]+(?:[-:][a-z0-9]+)*"
)
EMAIL: t.Final[re.Pattern[str]] = re.compile(
    r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+"
)
FILE: t.Final[re.Pattern[str]] = re.compile(
    r"(?!(?:.*/)?\.\.(?:/|$))[\w.+-][\w./+-]*"
)
TIME: t.Final[re.Pattern[str]] = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ms|s)")
LENGTH: t.Final[re.Pattern[str]] = re.compile(
    r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,3})?rem|0"
)
SCHEMES: t.Final[tuple[str, ...]] = ("https", "http", "mailto")
DATE_FORMAT: t.Final[str] = "%d %b %Y"
DIRECTIVE: t.Final[re.Pattern[str]] = re.compile(r"%(-?.)")
DATE_PARTS: t.Final[dict[str, str]] = {
    "d": r"(?P<day>[0-9]{1,2})",
    "-d": r"(?P<day>[0-9]{1,2})",
    "m": r"(?P<month>[0-9]{1,2})",
    "-m": r"(?P<month>[0-9]{1,2})",
    "b": r"(?P<month_abbr>[a-z]{3})",
    "B": r"(?P<month_name>[a-z]+)",
    "y": r"(?P<short_year>[0-9]{2})",
    "Y": r"(?P<year>[0-9]{4})",
    "j": r"(?P<year_day>[0-9]{1,3})",
    "-j": r"(?P<year_day>[0-9]{1,3})",
    "a": r"(?P<weekday_abbr>[a-z]{3})",
    "A": r"(?P<weekday_name>[a-z]+)",
    "%": "%",
}
MONTH: t.Final[frozenset[str]] = frozenset(("m", "b", "B"))
MONTHS: t.Final[tuple[str, ...]] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
WEEKDAYS: t.Final[tuple[str, ...]] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
SAMPLE: t.Final[dt.date] = dt.date(2026, 3, 2)
CENTURY: t.Final[int] = 69
NOT_ARGUMENTS: t.Final[tuple[str, ...]] = (
    "required",
    "config",
    "option",
    "metadata",
    "inline",
    "domain",
    "environ",
    "when",
)


class ItemError(ValueError):
    """A wrong key of a dict, or a wrong value of one key.

    The machinery then shows the line of conf.py that set the key. The
    path of a wrong value names its key, and the keys of a dict in a
    dict::

        kamiki.conf.site.license['url']: expected text, got 5 instead
        kamiki.conf.header.buttons['GitHub']['url']: ...

    :param key: The key, as the site wrote it.
    :param message: What is wrong, or the error of a key of the value.
    :param unknown: Whether the key itself is wrong, so the path
        doesn't name it, defaults to `False`.
    """

    def __init__(
        self, key: t.Any, message: object, *, unknown: bool = False
    ) -> None:
        """Keep the key, the keys below it and the message."""
        super().__init__(str(message))
        self.key = key
        self.keys: tuple[t.Any, ...] = (key,)
        self.unknown = unknown
        if isinstance(message, ItemError):
            self.keys += message.keys
            self.unknown = message.unknown


def located(where: str, error: object) -> str:
    """Return a message with its path, and the key of an `ItemError`.

    :param where: The path of the value, for example
        `kamiki.conf.site.project`.
    :param error: What is wrong.
    :return: For example `kamiki.conf.site.project['author']: ...`.
    """
    if isinstance(error, ItemError):
        keys = error.keys[:-1] if error.unknown else error.keys
        where += "".join(f"[{key!r}]" for key in keys)
    return f"{where}: {error}"


class Contract:
    r"""The rules of one value.

    Some values have an effect only with one setting of another value
    of their group. `when` names the two, so the build stops when the
    site sets the value with a different setting::

        class Pager(Config):
            kind = Choice("cards", "pagination", default="cards")
            before = Number(
                int, min=0, max=6, default=2, when=("kind", "cards")
            )

    :param default: The value when nothing sets one, defaults to
        `None`. `None` means that there is no value.
    :param required: Whether a site must set the value, defaults to
        `False`. With `domain=True`, whether each use must name the
        value, so there is no role without a name after `:`. With
        `inline=True`, whether each use of the role needs the value.
    :param config: Whether conf.py can set the value, defaults to
        `None`. `None` follows the convention of the class that owns
        it.
    :param option: Whether an rST option can set the value, defaults to
        `None`. `None` follows the convention of the class that owns
        it.
    :param metadata: Whether the page metadata can set the value,
        defaults to `False`.
    :param inline: Whether the value of a role is all the text between
        `<` and `>`, as in `:stylise:\`text <color: red;>\``, defaults
        to `False`.
    :param domain: Whether the value of a role comes from the name of
        the role, after `:`, as in `:fa-icon:solid:\`heart\``, defaults
        to `False`.
    :param environ: Whether an environment variable can set the value,
        defaults to `False`. Its name is the `-D` name in capitals, for
        example `KAMIKI_ICONS_KIT`.
    :param argument: Whether the value is the argument of a directive,
        as in `.. columns:: 3`, defaults to `False`. Each use must give
        it, unless `optional` is `True`.
    :param optional: Whether a use can leave the argument out, defaults
        to `False`. It's only for `argument=True`.
    :param when: The name of another value of the group and the setting
        that it must have, for example `("kind", "cards")`, defaults to
        `None`. It's only for a Config.
    :raises KamikiError: For a declaration that isn't correct.
    :cvar switches: Each keyword that is True or False, and whether it
        can be `None`. Kamiki reads them from the annotations.
    """

    switches: t.ClassVar[dict[str, bool]] = {}

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Find the switches of a new contract."""
        super().__init_subclass__(**keywords)
        cls.switches = switches_of(cls)

    def __init__(
        self,
        *,
        default: t.Any = None,
        required: bool = False,
        config: bool | None = None,
        option: bool | None = None,
        metadata: bool = False,
        inline: bool = False,
        domain: bool = False,
        environ: bool = False,
        argument: bool = False,
        optional: bool = False,
        when: tuple[str, t.Any] | None = None,
    ) -> None:
        """Keep the rules and check the declaration."""
        frame = sys._getframe()
        while frame.f_back and isinstance(
            frame.f_locals.get("self"), Contract
        ):
            frame = frame.f_back
        self.place = frame.f_code.co_filename, frame.f_lineno
        self.name = ""
        self.default = default
        self.required = required
        self.config = config
        self.option = option
        self.metadata = metadata
        self.inline = inline
        self.domain = domain
        self.environ = environ
        self.argument = argument
        self.optional = optional
        self.when = when
        try:
            self.verify_switches()
            self.verify()
        except (TypeError, ValueError) as error:
            raise KamikiError(str(error), *self.place) from None

    def verify_switches(self) -> None:
        """Check that each switch of the declaration is True or False.

        :raises TypeError: For a switch with a different value.
        """
        for name, optional in self.switches.items():
            value = vars(self).get(name, False)
            if type(value) is not bool and not (optional and value is None):
                raise TypeError(
                    f"expected True or False for {name}, got {value!r} instead"
                )

    def verify(self) -> None:
        """Check the declaration. A subclass adds its own rules.

        :raises TypeError: For a rule that needs a text form, on a
            contract without one, or a `when` that isn't a name and a
            setting.
        :raises ValueError: For rules that aren't correct together.
        """
        if self.when is not None:
            if (
                not isinstance(self.when, tuple)
                or len(self.when) != 2
                or not isinstance(self.when[0], str)
            ):
                raise TypeError(
                    "expected when as a name and a setting such as"
                    f" ('kind', 'cards'), got {self.when!r} instead"
                )
            if self.required:
                raise ValueError("expected required or when, got both instead")
        if self.required and self.default is not None:
            raise ValueError(
                "expected a default or required=True, got both instead"
            )
        if self.optional and not self.argument:
            raise ValueError(
                "expected optional with argument=True, got no argument instead"
            )
        if self.inline and self.domain:
            raise ValueError("expected inline or domain, got both instead")
        if self.argument:
            for name in NOT_ARGUMENTS:
                if getattr(self, name):
                    raise ValueError(
                        f"expected argument or {name}, got both instead"
                    )
            self.config = self.option = False
        elif self.domain:
            if self.option:
                raise ValueError("expected domain or option, got both instead")
            if self.required and (self.config or self.metadata):
                raise ValueError(
                    "expected no config or metadata with domain=True and"
                    " required=True, got one instead"
                )
            self.option = False
        elif self.config is self.option is self.metadata is False:
            raise ValueError(
                "expected config, option or metadata, got none instead"
            )
        for name in ("metadata", "environ", "domain", "argument"):
            if getattr(self, name) and not self.textual:
                raise TypeError(
                    f"expected a contract with a text form for {name}=True,"
                    f" got {type(self).__name__} instead"
                )
        if self.argument and self.default is not None:
            raise ValueError(
                "expected no default with argument=True, got one instead"
            )
        if self.default is not None:
            try:
                self.default = self.check(self.default)
            except (TypeError, ValueError) as error:
                raise ValueError(f"default: {error}") from None

    @property
    def textual(self) -> bool:
        """Return whether the contract reads a value from text."""
        return type(self).parse is not Contract.parse

    @property
    def fixed(self) -> tuple[str, ...]:
        """Return the fixed words that it takes, or none for others."""
        return ()

    def __or__(self, other: Contract) -> Either:
        """Join two contracts, as in `Number() | Text("auto")`."""
        return Either(self, other)

    def __set_name__(self, owner: type, name: str) -> None:
        """Keep the name of the value and check it.

        :param owner: The class that owns the value.
        :param name: The name of the value, for example `scheme`.
        :raises KamikiError: For a name that Kamiki reserves.
        """
        if name in RESERVED:
            raise KamikiError(
                "expected a name that Kamiki doesn't reserve, got"
                f" {name} instead",
                *self.place,
            )
        self.name = name

    def __get__(self, instance: object, owner: type | None = None) -> t.Any:
        """Return the contract on its class, else the default."""
        return self if instance is None else self.default

    def check(self, value: t.Any, form: Form = repr) -> t.Any:
        """Read a value from Python.

        :param value: The value, for example from conf.py.
        :param form: How a value shows in a message: `repr` for Python,
            `str` for text, defaults to `repr`.
        :return: The value in its immutable form.
        :raises TypeError: For a value of another type.
        :raises ValueError: For a value that isn't correct.
        """
        raise NotImplementedError

    def parse(self, text: str | None) -> t.Any:
        """Read a value from text.

        :param text: The text, for example from an rST option.
        :return: The value in its immutable form.
        :raises ValueError: For a contract that has no text form.
        """
        raise ValueError(f"expected a value from conf.py, got {text} instead")

    def override(self, text: str) -> t.Any:
        """Read a value from a `-D` on the command line.

        :param text: The text after `=`.
        :return: The value in its immutable form.
        """
        return self.parse(text)


def switches_of(cls: type) -> dict[str, bool]:
    """Return the switches that a contract takes as keywords.

    A keyword is a switch when its annotation is `bool`. Kamiki checks
    it when the contract keeps it in an attribute with the same name.

    :param cls: The class of the contract.
    :return: The name of each switch, and whether it can be `None`, for
        example `{"required": False, "config": True}`.
    """
    kinds = {"bool": False, "bool | None": True}
    return {
        name: kinds[kind]
        for each in cls.__mro__
        if "__init__" in vars(each)
        for name, kind in annotationlib.get_annotations(
            vars(each)["__init__"], format=annotationlib.Format.STRING
        ).items()
        if kind in kinds
    }


def verify_bounds(kind: type[float] = float, /, **bounds: t.Any) -> None:
    """Check that the bounds of a contract are finite numbers.

    :param kind: `int` for a contract of whole numbers, which can be
        larger than a float, defaults to `float`.
    :param bounds: Each bound by its keyword, for example `max=6`.
    :raises TypeError: For a bound that isn't a finite number.
    """
    for name, bound in bounds.items():
        whole = issubclass(kind, int) and type(bound) is int
        if not whole and (
            type(bound) not in (int, float) or not finite(bound)
        ):
            raise TypeError(
                f"expected a finite number for {name}, got {bound!r} instead"
            )


class Switch(Contract):
    """True or False.

    In text, a bare value or `true` is True and `false` is False. In a
    `-D`, 1 is True and 0 is False::

        class Motion(Config):
            sidebar = Switch(default=True)

        kamiki.conf.motion.sidebar = False
        -D kamiki_motion_sidebar=0
    """

    def check(self, value: t.Any, form: Form = repr) -> bool:
        """Read True or False."""
        if type(value) is not bool:
            raise TypeError(
                f"expected True or False, got {form(value)} instead"
            )
        return value

    def parse(self, text: str | None) -> bool:
        """Read a bare value, `true` or `false`."""
        if text in (None, "", "true"):
            return True
        if text == "false":
            return False
        raise ValueError(f"expected true or false, got {text} instead")

    def override(self, text: str) -> bool:
        """Read `0` or `1`, as Sphinx reads a switch from a `-D`."""
        if text not in ("0", "1"):
            raise ValueError(f"expected 0 or 1, got {text} instead")
        return text == "1"


class Number(Contract):
    """A number, from `min` to `max` if the contract has them.

    `Number(int)` takes a whole number. `Number()` also takes a number
    with a point::

        class Pager(Config):
            before = Number(int, min=0, max=6, default=2)


        class Motion(Config):
            speed = Number(min=0.25, max=4, default=1.0)


        kamiki.conf.pager.before = 3
        kamiki.conf.motion.speed = 1.5

    :param kind: `float`, or `int` for a whole number, defaults to
        `float`.
    :param min: The smallest value, if there is one, defaults to
        `None`.
    :param max: The largest value, if there is one, defaults to `None`.
    :param keywords: The rules of all contracts.
    """

    def __init__(
        self,
        kind: type[float] = float,
        /,
        *,
        min: float | None = None,
        max: float | None = None,
        **keywords: t.Any,
    ) -> None:
        """Keep the kind and the range of the number."""
        self.kind = kind
        self.min = min
        self.max = max
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check the kind and the range."""
        if self.kind not in (int, float):
            raise TypeError(
                f"expected int or float, got {self.kind!r} instead"
            )
        if self.min is not None:
            verify_bounds(self.kind, min=self.min)
        if self.max is not None:
            verify_bounds(self.kind, max=self.max)
        if (
            self.min is not None
            and self.max is not None
            and self.min > self.max
        ):
            raise ValueError(
                f"expected min of max or less, got min={self.min}"
                f" max={self.max} instead"
            )
        super().verify()

    def check(self, value: t.Any, form: Form = repr) -> float:
        """Read a number in the range."""
        if type(value) is not int and (
            self.kind is int or type(value) is not float
        ):
            raise TypeError(self.refusal(form(value), form))
        if self.kind is float and not finite(value):
            raise ValueError(
                f"expected a finite number, got {form(value)} instead"
            )
        if not self.fits(value):
            if self.max is None:
                expected = f"{self.min} or more"
            elif self.min is None:
                expected = f"{self.max} or less"
            else:
                expected = f"{self.min} to {self.max}"
            raise ValueError(f"expected {expected}, got {form(value)} instead")
        return self.kind(value)

    def parse(self, text: str | None) -> float:
        """Read digits, with a point for a float.

        A message shows the number as the site wrote it, so `5` stays
        `5` and doesn't become `5.0`.
        """
        value = (text or "").strip()
        pattern = INTEGER if self.kind is int else DECIMAL
        if not pattern.fullmatch(value):
            raise ValueError(self.refusal(text or "none", str))
        return self.check(self.kind(value), lambda _: value)

    def fits(self, value: float) -> bool:
        """Return whether a number is in the range.

        :param value: The number.
        :return: Whether it's from `min` to `max`, if the contract has
            them.
        """
        return (self.min is None or value >= self.min) and (
            self.max is None or value <= self.max
        )

    def refusal(self, got: str, form: Form) -> str:
        """Return the message for a value that isn't a number.

        :param got: The value, as the message shows it.
        :param form: How the examples show.
        :return: The message, with examples from `min` and `max`, for
            example
            `expected a whole number such as 16 or 64, got x instead`.
        """
        this = "a whole number" if self.kind is int else "a number"
        found = [each for each in (self.min, self.max) if each is not None]
        for each in (1, 10) if self.kind is int else (0.5, 2):
            if len(found) < 2 and each not in found and self.fits(each):
                found.append(each)
        return (
            f"expected {this} such as {listed(found, form)}, got {got} instead"
        )


def finite(number: float) -> bool:
    """Return whether a number is finite as a float.

    :param number: The number.
    :return: `False` for `inf`, `nan` and a number that a float can't
        hold, for example `10**400`.
    """
    try:
        return math.isfinite(number)
    except OverflowError:
        return False


class Duration(Contract):
    """A time with its unit, such as `1s` or `500ms`.

    `min` and `max` are in seconds, and the value is in milliseconds::

        duration = Duration(min=0.1, max=5)

        :ticker:`2025 <duration: 1s>`

    :param min: The shortest time, in seconds.
    :param max: The longest time, in seconds.
    :param keywords: The rules of all contracts.
    """

    def __init__(self, *, min: float, max: float, **keywords: t.Any) -> None:
        """Keep the range of the time."""
        self.min = min
        self.max = max
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check the range."""
        verify_bounds(min=self.min, max=self.max)
        if not 0 <= self.min <= self.max:
            raise ValueError(
                f"expected min from 0 to max, got min={self.min}"
                f" max={self.max} instead"
            )
        super().verify()

    def check(self, value: t.Any, form: Form = repr) -> int:
        """Read the time in milliseconds."""
        found = TIME.fullmatch(value.strip()) if type(value) is str else None
        if not found:
            raise ValueError(
                f"expected a time such as 1s or 500ms, got {form(value)}"
                " instead"
            )
        time = float(found[1]) * (1 if found[2] == "ms" else 1000)
        if not self.min * 1000 <= time <= self.max * 1000:
            raise ValueError(
                f"expected {self.min:g}s to {self.max:g}s, got"
                f" {form(value)} instead"
            )
        return round(time)

    def parse(self, text: str | None) -> int:
        """Read the time in milliseconds."""
        return self.check(text or "none", str)


class Space(Contract):
    """One or two lengths in `rem`, such as `1.5rem` or `1rem 2rem`.

    The value is a tuple of two lengths. One length counts for the two.
    A gap has the space between the rows, then between the columns. A
    margin has the space above, then below::

        gap = Choice(*SIZES, default="small") | Space(max=4)

        .. columns:: 2
            :gap: 1rem 2rem

    :param max: The largest length, in `rem`.
    :param keywords: The rules of all contracts.
    """

    def __init__(self, *, max: float, **keywords: t.Any) -> None:
        """Keep the largest length."""
        self.max = max
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check the largest length."""
        verify_bounds(max=self.max)
        if self.max <= 0:
            raise ValueError(
                f"expected max of more than 0, got {self.max!r} instead"
            )
        super().verify()

    def check(self, value: t.Any, form: Form = repr) -> tuple[str, str]:
        """Read the lengths as a tuple of two. `0` becomes `0rem`."""
        lengths = value.split() if isinstance(value, str) else value
        if (
            not isinstance(lengths, list | tuple)
            or len(lengths) not in (1, 2)
            or not all(map(self.fits, lengths))
        ):
            half = f"{self.max / 2:g}rem"
            examples = listed((half, f"{half} {self.max:g}rem"), form)
            raise ValueError(
                f"expected lengths up to {self.max:g}rem such as {examples},"
                f" got {form(value)} instead"
            )
        found = ["0rem" if each == "0" else each for each in lengths]
        return found[0], found[-1]

    def parse(self, text: str | None) -> tuple[str, str]:
        """Read the lengths, with a space between them."""
        return self.check(text or "none", str)

    def fits(self, length: object) -> bool:
        """Return whether a length is correct and in the range.

        :param length: The length, for example `1.5rem`.
        :return: Whether it's text in `rem`, from 0 to `max`.
        """
        return (
            isinstance(length, str)
            and LENGTH.fullmatch(length) is not None
            and float(length.removesuffix("rem")) <= self.max
        )


class Text(Contract):
    """Text that isn't blank and has no control characters.

    The spaces around the text go. `min` and `max` give the smallest
    and the largest length::

        class Feedback(Config):
            button = Text(max=40, metadata=True)


        class Page(Config):
            title = Text(max=120, config=False, metadata=True)
            description = Text(min=50, metadata=True)


        kamiki.conf.feedback.button = "Share feedback"

    A page gives its own text above its title::

        :km-feedback-button: Tell me
        :km-page-title: The byline directive

    `Text("auto")` takes only the word `auto`, next to another
    contract::

        span = Number(int, min=1, max=6, default=1) | Text("auto")

    :param word: The one word that it takes, defaults to `None`. `None`
        takes each text.
    :param min: The smallest number of characters, defaults to `1`.
    :param max: The largest number of characters, defaults to
        `TEXT_LENGTH`.
    :param lower: Whether the text becomes lower case, defaults to
        `False`.
    :param pattern: The pattern of all the text, defaults to `None`.
        It needs `what` and `example` for its message.
    :param what: What the text is, for example `a handle`.
    :param example: A correct text, for example `@xames3`.
    :param keywords: The rules of all contracts.
    """

    def __init__(
        self,
        word: str | None = None,
        /,
        *,
        min: int = 1,
        max: int = TEXT_LENGTH,
        lower: bool = False,
        pattern: re.Pattern[str] | None = None,
        what: str = "",
        example: str = "",
        **keywords: t.Any,
    ) -> None:
        """Keep the word, the lengths and the pattern of the text."""
        self.word = word
        self.min = min
        self.max = max
        self.lower = lower
        self.pattern = pattern
        self.what = what
        self.example = example
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check the word, the lengths and the pattern."""
        if self.word is not None and (
            not isinstance(self.word, str)
            or self.word.split(maxsplit=1) != [self.word]
        ):
            raise ValueError(f"expected one word, got {self.word!r} instead")
        if type(self.min) is not int or self.min < 1:
            raise ValueError(
                f"expected min of 1 or more, got {self.min!r} instead"
            )
        if type(self.max) is not int or self.max < self.min:
            raise ValueError(
                f"expected max of {self.min} or more, got {self.max!r} instead"
            )
        for name in ("what", "example"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError(
                    f"{name}: expected text, got {value!r} instead"
                )
            if self.pattern is not None and not value:
                raise ValueError(
                    f"{name}: expected text with pattern, got none instead"
                )
        if self.pattern is not None:
            if not isinstance(self.pattern, re.Pattern) or not isinstance(
                self.pattern.pattern, str
            ):
                raise TypeError(
                    "expected a compiled pattern of text, got"
                    f" {self.pattern!r} instead"
                )
            example = self.example.lower() if self.lower else self.example
            if not self.pattern.fullmatch(example):
                raise ValueError(
                    "expected an example that matches the pattern, got"
                    f" {self.example!r} instead"
                )
        super().verify()

    @property
    def fixed(self) -> tuple[str, ...]:
        """Return the one word that it takes, if there is one."""
        return () if self.word is None else (self.word,)

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the text without the spaces around it."""
        if not isinstance(value, str):
            raise TypeError(f"expected text, got {form(value)} instead")
        text = value.strip()
        if not text:
            raise ValueError("expected some text, got none instead")
        if self.fixed and text not in self.fixed:
            raise ValueError(one_of(self.fixed, text, form))
        if self.min > 1 and not self.min <= len(text) <= self.max:
            raise ValueError(
                f"expected {self.min} to {self.max} characters, got"
                f" {len(text)} instead"
            )
        if len(text) > self.max:
            raise ValueError(
                f"expected at most {self.max} characters, got {len(text)}"
                " instead"
            )
        if any(
            char != "\n" and (ord(char) < 32 or 127 <= ord(char) <= 159)
            for char in text
        ):
            raise ValueError(
                "expected text without control characters, got"
                f" {form(value)} instead"
            )
        if self.lower:
            text = text.lower()
        if self.pattern and not self.pattern.fullmatch(text):
            raise ValueError(
                f"expected {self.what} such as {form(self.example)}, got"
                f" {form(value)} instead"
            )
        return text

    def parse(self, text: str | None) -> str:
        """Read the text."""
        return self.check(text or "", str)


class Line(Text):
    """One line of rST, with its roles and links.

    Only the argument or an option of a directive can be a `Line`. The
    machinery reads it as docutils reads a paragraph, and the template
    gets its HTML::

        class Block(Directive):
            title = Line(argument=True)
            above = Line()

        .. block:: The byline directive
            :above: :fa-icon:regular:`heart` Teaching

    The line needs words, so an icon alone stops the build. An argument
    that is a `Line` can have spaces.
    """

    def verify(self) -> None:
        """Check that only a use of a directive gives the line."""
        for name in ("default", *NOT_ARGUMENTS):
            if name != "option" and getattr(self, name):
                raise ValueError(
                    f"expected a Line without {name}, got one instead"
                )
        super().verify()


class Words(Contract):
    """Two or more words or phrases, with `|` between them.

    The value is a tuple. `max` gives the largest length of one word::

        text = Words(max=45)

        :roll:`understand|learn|rebuild`

    :param max: The largest number of characters of one word, defaults
        to `TEXT_LENGTH`.
    :param keywords: The rules of all contracts.
    """

    def __init__(self, *, max: int = TEXT_LENGTH, **keywords: t.Any) -> None:
        """Keep the contract of one word."""
        self.each = Text(max=max)
        super().__init__(**keywords)

    def check(self, value: t.Any, form: Form = repr) -> tuple[str, ...]:
        """Read the words as a tuple."""
        if not isinstance(value, list | tuple) or len(value) < 2:
            got = "|".join(value) if isinstance(value, list | tuple) else value
            raise ValueError(
                "expected 2 or more words with | between them, got"
                f" {form(got)} instead"
            )
        words: list[str] = []
        for index, word in enumerate(value, 1):
            try:
                words.append(self.each.check(word, form))
            except (TypeError, ValueError) as error:
                raise ValueError(f"word {index}: {error}") from None
        return tuple(" ".join(word.split()) for word in words)

    def parse(self, text: str | None) -> tuple[str, ...]:
        """Read the words between each `|`."""
        return self.check((text or "").split("|"), str)


class Choice(Contract):
    """One word from a fixed list.

    A word that isn't in the list stops the build with the closest
    word::

        class Button(Config):
            icon_position = Choice("before", "after", default="before")


        kamiki.conf.button.icon_position = "after"

    :param choices: The words, as a site writes them.
    :param keywords: The rules of all contracts.
    """

    def __init__(self, *choices: str, **keywords: t.Any) -> None:
        """Keep the words."""
        self.choices = choices
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check that the words are text and each one is there once."""
        if not self.choices:
            raise ValueError("expected one or more choices, got none instead")
        for choice in self.choices:
            if not isinstance(choice, str):
                raise TypeError(
                    f"expected choices of text, got {choice!r} instead"
                )
        for choice in self.choices:
            if self.choices.count(choice) > 1:
                raise ValueError(
                    f"expected each choice once, got {choice!r} twice instead"
                )
            if self.domain and not ROLE_NAME.fullmatch(choice):
                raise ValueError(
                    "expected choices in lowercase words between hyphens or"
                    f" colons with domain=True, got {choice!r} instead"
                )
        super().verify()

    @property
    def fixed(self) -> tuple[str, ...]:
        """Return the words of the list."""
        return self.choices

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read one of the words."""
        if value not in self.choices or not isinstance(value, str):
            raise ValueError(one_of(self.choices, value, form))
        return value

    def parse(self, text: str | None) -> str:
        """Read one of the words."""
        return self.check(text, str)


class List(Contract):
    """A list of values. Each one follows the inner contract.

    Each value can be in the list one time only. rST and a `-D` give
    the values between commas::

        class Plugins(Config):
            disabled = List(Text(), default=())

        kamiki.conf.plugins.disabled = ["feedback", "sitemap"]
        -D kamiki_plugins_disabled=feedback,sitemap

    :param inner: The contract of each value.
    :param keywords: The rules of all contracts.
    """

    def __init__(self, inner: Contract, /, **keywords: t.Any) -> None:
        """Keep the inner contract."""
        self.inner = inner
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check the inner contract."""
        if not isinstance(self.inner, Contract):
            raise TypeError(f"expected a contract, got {self.inner!r} instead")
        super().verify()

    @property
    def textual(self) -> bool:
        """Return whether the inner contract reads text."""
        return self.inner.textual

    def check(self, value: t.Any, form: Form = repr) -> tuple[t.Any, ...]:
        """Read the list as a tuple, with each value once."""
        if not isinstance(value, list | tuple):
            raise TypeError(f"expected a list, got {form(value)} instead")
        items: list[t.Any] = []
        for index, each in enumerate(value, 1):
            try:
                item = self.inner.check(each, form)
            except (TypeError, ValueError) as error:
                raise ValueError(f"item {index}: {error}") from None
            if item in items:
                raise ValueError(
                    f"expected each item once, got {form(item)} twice instead"
                )
            items.append(item)
        return tuple(items)

    def parse(self, text: str | None) -> tuple[t.Any, ...]:
        """Read the values between commas, for example `a, b`."""
        items: list[t.Any] = []
        for index, each in enumerate((text or "").split(","), 1):
            if not each.strip():
                raise ValueError(
                    f"item {index}: expected a value, got none instead"
                )
            try:
                items.append(self.inner.parse(each.strip()))
            except (TypeError, ValueError) as error:
                raise ValueError(f"item {index}: {error}") from None
        return self.check(items, str)

    def override(self, text: str) -> tuple[t.Any, ...]:
        """Read the values between commas, as Sphinx reads a list."""
        items: list[t.Any] = []
        for index, each in enumerate(text.split(","), 1):
            try:
                items.append(self.inner.override(each))
            except (TypeError, ValueError) as error:
                raise ValueError(f"item {index}: {error}") from None
        return self.check(items, str)


class Names(List):
    """One name, or a list of names, for a class attribute."""

    def check(self, value: t.Any, form: Form = repr) -> tuple[t.Any, ...]:
        """Read one name as a list of one name."""
        if isinstance(value, str):
            value = (value,)
        elif not isinstance(value, list | tuple):
            raise TypeError(
                f"expected a name or a list of names, got {form(value)}"
                " instead"
            )
        return super().check(value, form)


class Mapping(Contract):
    """A dict, with free names or with fixed fields.

    With two contracts, the site picks the names. Each name follows the
    first contract and each value the second. With fields, the site
    sets only the fields that the author lists. A field that the site
    doesn't set gets its default::

        class Colors(Config):
            names = Mapping(Text(), Color(), default={})

        class Site(Config):
            license = Mapping(name=Text(), url=Url())

        kamiki.conf.colors.names = {"brand": "#7c3aed"}
        kamiki.conf.site.license = {
            "name": "CC BY 4.0",
            "url": "https://creativecommons.org/licenses/by/4.0/",
        }
        -D "kamiki_site_license.name=CC BY 4.0"

    :param pair: The contracts of the names and of the values.
    :param keywords: The fields, and the rules of all contracts.
    """

    def __init__(self, *pair: Contract, **keywords: t.Any) -> None:
        """Keep the contracts of the names and the values."""
        self.pair = pair
        self.fields = {
            name: value
            for name, value in keywords.items()
            if isinstance(value, Contract)
        }
        super().__init__(
            **{
                name: value
                for name, value in keywords.items()
                if name not in self.fields
            }
        )

    def verify(self) -> None:
        """Check that there is one form, and give fields a default."""
        if self.pair and self.fields:
            raise ValueError(
                "expected a name and a value contract, or fields, got both"
                " instead"
            )
        if not self.fields and (
            len(self.pair) != 2
            or not all(isinstance(each, Contract) for each in self.pair)
        ):
            count = len(self.pair)
            raise TypeError(
                "expected two contracts (names and values) or fields, got"
                f" {count} {'contract' if count == 1 else 'contracts'} instead"
            )
        if self.fields and self.default is None and not self.required:
            self.default = {}
        super().verify()

    def check(
        self, value: t.Any, form: Form = repr
    ) -> types.MappingProxyType[str, t.Any]:
        """Read the dict as a mapping that can't change."""
        if not isinstance(value, dict | types.MappingProxyType):
            raise TypeError(f"expected a dict, got {form(value)} instead")
        if self.fields:
            return types.MappingProxyType(self.read_fields(value, form))
        names, values = self.pair
        read: dict[t.Any, t.Any] = {}
        for name, each in value.items():
            try:
                key, item = names.check(name, form), values.check(each, form)
            except (TypeError, ValueError) as error:
                raise ItemError(name, error) from None
            if key in read:
                raise ItemError(
                    name,
                    f"expected each key once, got {form(key)} twice instead",
                    unknown=True,
                )
            read[key] = item
        return types.MappingProxyType(read)

    def override(self, text: str) -> t.Any:
        """Refuse a `-D` for the whole dict."""
        raise ValueError(
            f"expected name.key=value for each key, got {text} instead"
        )

    def item(self, key: str) -> Contract:
        """Return the contract of the value of one key.

        :param key: The key, for example from `-D name.key=value`.
        :return: The contract of its field, or of each value.
        :raises ValueError: For a key that isn't a field.
        """
        if not self.fields:
            return self.pair[1]
        if key not in self.fields:
            raise ValueError(unknown("a valid key", key, self.fields, str))
        return self.fields[key]

    def read_fields(
        self, value: AbstractMapping[t.Any, t.Any], form: Form = repr
    ) -> dict[str, t.Any]:
        """Read each field. A field with no value gets its default.

        A dict with a field must also have each required field. An
        empty dict is correct and gives each default.

        :param value: The dict from the site.
        :param form: How a value shows in a message, defaults to
            `repr`.
        :return: The value of each field.
        :raises ValueError: For an unknown field, a value that isn't
            correct or a required field with no value.
        """
        for name in value:
            if name not in self.fields:
                raise ItemError(
                    name,
                    unknown("a valid key", name, self.fields, form),
                    unknown=True,
                )
        read: dict[str, t.Any] = {}
        for name, field in self.fields.items():
            if name not in value:
                if field.required and value:
                    raise ItemError(name, "expected a value, got none instead")
                read[name] = field.default
                continue
            try:
                read[name] = field.check(value[name], form)
            except (TypeError, ValueError) as error:
                raise ItemError(name, error) from None
        return read


class Url(Contract):
    """A full address, with a scheme from `schemes` and a host.

    The address can't have spaces, a backslash, `"`, `<` or `>`. A
    `mailto` address in `schemes` has an email address and no host.
    With `paths=True`, a path from the root of the site is correct
    too::

        class Preview(Config):
            image = Url(paths=True, metadata=True)

        kamiki.conf.preview.image = (
            "https://avatars.githubusercontent.com/u/90549089?v=4"
        )
        :km-preview-image: _static/card.png

    :param schemes: The schemes that the address can start with,
        defaults to `("https", "http")`.
    :param paths: Whether a path with no scheme and no host is correct,
        defaults to `False`.
    :param keywords: The rules of all contracts.
    """

    def __init__(
        self,
        *,
        schemes: tuple[str, ...] = ("https", "http"),
        paths: bool = False,
        **keywords: t.Any,
    ) -> None:
        """Keep the schemes, and whether a path is correct."""
        self.schemes = schemes
        self.paths = paths
        super().__init__(**keywords)

    def verify(self) -> None:
        """Check that the schemes are a tuple of words."""
        if (
            not isinstance(self.schemes, tuple)
            or not self.schemes
            or not all(
                isinstance(each, str) and each.isalpha()
                for each in self.schemes
            )
        ):
            raise ValueError(
                "expected schemes as a tuple of words, got"
                f" {self.schemes!r} instead"
            )
        super().verify()

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the address."""
        if not isinstance(value, str):
            raise TypeError(f"expected an address, got {form(value)} instead")
        address = value.strip()
        if not address:
            raise ValueError("expected an address, got none instead")
        if len(address) > URL_LENGTH:
            raise ValueError(
                f"expected an address of at most {URL_LENGTH} characters,"
                f" got {len(address)} instead"
            )
        if re.search(r'[\s\\"<>]', address):
            raise ValueError(
                'expected an address without spaces, \\, ", < or >, got'
                f" {form(value)} instead"
            )
        parts = urlsplit(address)
        if self.paths and is_path(address):
            return address
        if parts.scheme == "mailto" and "mailto" in self.schemes:
            if not EMAIL.fullmatch(parts.path):
                raise ValueError(
                    "expected an email address after mailto: such as"
                    f" {form('mailto:xa@mes3.dev')}, got {form(value)} instead"
                )
            return address
        if parts.scheme not in self.schemes or not parts.hostname:
            starts = listed(
                (
                    f"{each}:" if each == "mailto" else f"{each}://"
                    for each in self.schemes
                ),
                str,
            )
            path = f", or a path such as {form('_static/card.png')}"
            raise ValueError(
                f"expected an address that starts with {starts} and a host"
                f"{path if self.paths else ''}, got {form(value)} instead"
            )
        return address

    def parse(self, text: str | None) -> str:
        """Read the address."""
        return self.check(text or "", str)


def is_path(address: str) -> bool:
    """Return whether an address is a path: no scheme and no host.

    :param address: The address.
    :return: Whether it's a path, for example `_static/card.png`.
    """
    parts = urlsplit(address)
    return not (parts.scheme or parts.netloc or address.startswith("//"))


class Path(Contract):
    """The name of a file, below the folder of its kind.

    The name can't leave the folder, so it has no `..` part. With
    `static=True`, the file must be in a folder of `html_static_path`::

        class Site(Config):
            favicons = Mapping(svg=Path(static=True))


        kamiki.conf.site.favicons = {"svg": "favicons/favicon.svg"}

    :param static: Whether the file must be in `html_static_path`,
        defaults to `False`.
    :param keywords: The rules of all contracts.
    :cvar folders: The folders of `html_static_path`, from the folder
        of conf.py. The machinery sets them one time for each build.
    """

    folders: t.ClassVar[tuple[str, ...]] = ()

    def __init__(self, *, static: bool = False, **keywords: t.Any) -> None:
        """Keep whether the file must be in `html_static_path`."""
        self.static = static
        super().__init__(**keywords)

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the name, and find the file when it's static."""
        if not isinstance(value, str) or not FILE.fullmatch(name := value):
            raise ValueError(
                f"expected a file name such as {form('favicons/favicon.svg')},"
                f" got {form(value)} instead"
            )
        if self.static and not any(
            p.isfile(p.join(folder, name)) for folder in self.folders
        ):
            raise ValueError(
                f"expected a file in html_static_path, got {form(value)}"
                " instead"
            )
        return name

    def parse(self, text: str | None) -> str:
        """Read the name."""
        return self.check((text or "").strip(), str)


class Date(Contract):
    """A day of the calendar, in the date format of the site.

    The names of the months and the days are in English, in each
    language of the site::

        class Page(Config):
            updated = Date(config=False, metadata=True)

        :km-page-updated: 02 Mar 2026

    :cvar format: The date format of the site, for example `%d %b %Y`.
        The machinery sets it one time for each build.
    """

    format: t.ClassVar[str] = DATE_FORMAT

    def check(self, value: t.Any, form: Form = repr) -> dt.date:
        """Read a date of Python, without a time."""
        if type(value) is not dt.date:
            raise TypeError(
                "expected a date such as datetime.date(2026, 3, 2), got"
                f" {form(value)} instead"
            )
        return value

    def parse(self, text: str | None) -> dt.date:
        """Read the date in the date format of the site."""
        return read_date(text or "", self.format)


def date_pattern(form: str) -> re.Pattern[str]:
    """Return the pattern of a date format.

    :param form: The format, for example `%d %b %Y`.
    :return: The pattern, with a group for each directive.
    :raises ValueError: For a directive that isn't of a date, a
        directive two times or a format without a year, a month and a
        day.
    """
    pieces = []
    for number, piece in enumerate(DIRECTIVE.split(form)):
        if number % 2 == 0:
            pieces.append(re.escape(piece))
        elif piece not in DATE_PARTS:
            raise ValueError(
                "expected a directive of a date such as %d, %b or %Y, got"
                f" %{piece} instead"
            )
        else:
            pieces.append(DATE_PARTS[piece])
    said = {piece.lstrip("-") for piece in DIRECTIVE.findall(form)}
    if not (
        said & {"Y", "y"} and ("j" in said or ("d" in said and said & MONTH))
    ):
        raise ValueError(
            "expected a date format with a day, a month and a year such as"
            f" %d %b %Y, got {form} instead"
        )
    try:
        return re.compile("".join(pieces), re.IGNORECASE)
    except re.error:
        raise ValueError(
            f"expected a date format with each directive once, got {form}"
            " instead"
        ) from None


def read_date(text: str, form: str) -> dt.date:
    """Read a date in a date format.

    :param text: The date, for example `02 Mar 2026`.
    :param form: The format, for example `%d %b %Y`.
    :return: The date.
    :raises ValueError: For a text that doesn't follow the format, or
        that isn't a day of the calendar.
    """
    refusal = (
        f"expected a date such as {english(SAMPLE, form)}, got"
        f" {text or 'none'} instead"
    )
    if not (found := date_pattern(form).fullmatch(text.strip())):
        raise ValueError(refusal)
    parts = {key: value for key, value in found.groupdict().items() if value}
    names = [name.lower() for name in MONTHS]
    year = int(parts.get("year") or 0)
    if "short_year" in parts:
        short = int(parts["short_year"])
        year = short + (2000 if short < CENTURY else 1900)
    month = int(parts.get("month") or 0)
    for key, size in (("month_name", None), ("month_abbr", 3)):
        if name := parts.get(key, "").lower():
            known = [each[:size] for each in names]
            month = known.index(name) + 1 if name in known else -1
    try:
        if "year_day" in parts:
            day = dt.date(year, 1, 1) + dt.timedelta(
                int(parts["year_day"]) - 1
            )
        else:
            day = dt.date(year, month, int(parts["day"]))
    except ValueError, OverflowError:
        raise ValueError(refusal) from None
    weekday = WEEKDAYS[day.weekday()].lower()
    if (
        day.year != year
        or (month and month != day.month)
        or parts.get("weekday_name", weekday).lower() != weekday
        or parts.get("weekday_abbr", weekday[:3]).lower() != weekday[:3]
    ):
        raise ValueError(refusal)
    return day


def english(day: dt.date, form: str) -> str:
    """Write a date in a date format, in English.

    :param day: The date.
    :param form: The format, for example `%d %b %Y`.
    :return: The date, for example `02 Mar 2026`.
    """
    values = {
        "d": f"{day.day:02}",
        "-d": str(day.day),
        "m": f"{day.month:02}",
        "-m": str(day.month),
        "b": MONTHS[day.month - 1][:3],
        "B": MONTHS[day.month - 1],
        "y": f"{day.year % 100:02}",
        "Y": str(day.year),
        "j": f"{day.timetuple().tm_yday:03}",
        "-j": str(day.timetuple().tm_yday),
        "a": WEEKDAYS[day.weekday()][:3],
        "A": WEEKDAYS[day.weekday()],
        "%": "%",
    }
    return DIRECTIVE.sub(lambda found: values[found[1]], form)


class Icon(Contract):
    """A Font Awesome icon, as conf.py or a page writes it.

    An icon is a name, or a style and a name. A family can come before
    the style, and it takes only its own styles. Sizes, animations and
    the Kamiki tones can come after the name. An icon has six words at
    most::

        class Feedback(Config):
            icon = Icon(metadata=True)

        kamiki.conf.feedback.icon = "fa-solid fa-arrow-right"
        :km-feedback-icon: fa-sharp fa-regular fa-heart fa-beat

    The contract checks only the form of the icon. Whether Font Awesome
    has the name depends on the kit of the site.
    """

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the icon."""
        if not isinstance(value, str) or not (parts := value.split()):
            raise ValueError(
                f"expected an icon such as {form('fa-plus')}, got"
                f" {form(value)} instead"
            )
        if len(parts) > ICON_WORDS:
            raise ValueError(
                f"expected an icon of at most {ICON_WORDS} words, got"
                f" {form(value)} instead"
            )
        rest = parts
        if len(parts) > 1:
            rest = self.after_style(parts, value, form)
        if (
            not ICON_NAME.fullmatch(rest[0])
            or rest[0] in STYLE_NAMES
            or rest[0] in FAMILY_NAMES
            or MODIFIERS.fullmatch(rest[0])
        ):
            raise ValueError(
                f"expected an icon name such as {form('fa-plus')}, got"
                f" {form(rest[0])} instead"
            )
        for each in rest[1:]:
            if not MODIFIERS.fullmatch(each):
                raise ValueError(
                    "expected a Font Awesome size or animation such as"
                    f" {listed(('fa-lg', 'fa-spin'), form)}, got {form(each)}"
                    " instead"
                )
        return " ".join(parts)

    def parse(self, text: str | None) -> str:
        """Read the icon."""
        return self.check(text or "", str)

    @staticmethod
    def after_style(parts: list[str], value: str, form: Form) -> list[str]:
        """Check the family and the style before the name.

        :param parts: The words of the icon.
        :param value: The icon, for the messages.
        :param form: How a value shows in a message.
        :return: The name and the words after it.
        :raises ValueError: For a style that isn't of the family, or a
            name without a style or a family before it.
        """
        first, *rest = parts
        if first in FAMILY_NAMES and rest and rest[0] in STYLE_NAMES:
            family, fixed = FAMILY_NAMES[first]
            styles = (fixed,) if fixed else FAMILY_STYLES[family]
            allowed = [f"fa-{each}" for each in styles]
            if f"fa-{STYLE_NAMES[rest[0]]}" not in allowed:
                raise ValueError(
                    f"expected {form(first)} with {listed(allowed, form)},"
                    f" got {form(rest[0])} instead"
                )
            rest = rest[1:]
        elif first in STYLE_NAMES:
            style = STYLE_NAMES[first]
            if style != "brands" and style not in CLASSIC:
                owner = next(
                    family
                    for family, styles in FAMILY_STYLES.items()
                    if style in styles
                )
                raise ValueError(
                    f"expected a family before {form(first)} such as"
                    f" {form(f'fa-{owner}')}, got {form(value)} instead"
                )
        elif first not in FAMILY_NAMES:
            raise ValueError(
                "expected a style or a family before the name such as"
                f" {listed(('fa-solid', 'fa-jelly'), form)}, got"
                f" {form(value)} instead"
            )
        if not rest or not rest[0].startswith("fa-"):
            raise ValueError(
                f"expected a name such as {form('fa-plus')} after the style,"
                f" got {form(value)} instead"
            )
        return rest


class Either(Contract):
    """Two contracts for one value, as `|` joins them.

    The first contract that reads the value gives it. A rule of all
    contracts, for example the default, goes on one of the two::

        class Column(Directive):
            span = Number(int, min=1, max=6, default=1) | Text("auto")

        .. column::
            :span: auto

    A wrong value gives one message with the fixed words first, for
    example `expected auto or 1 to 6, got 7 instead`.

    :param pair: The two contracts. One that `|` made counts as its
        own contracts.
    """

    def __init__(self, *pair: Contract) -> None:
        """Keep the contracts, and take the rules of the two."""
        self.pair = pair
        self.contracts: tuple[Contract, ...] = tuple(
            each
            for one in pair
            for each in (one.contracts if isinstance(one, Either) else (one,))
        )
        super().__init__(
            **{
                name: value
                for each in pair
                for name, value in given_rules(each).items()
            }
        )

    def verify(self) -> None:
        """Check that the two are contracts and give each rule once."""
        for each in self.pair:
            if not isinstance(each, Contract):
                raise TypeError(f"expected a contract, got {each!r} instead")
        if any(isinstance(each, Line) for each in self.contracts):
            raise TypeError("expected a Line alone, got one with | instead")
        first, second = map(given_rules, self.pair)
        for name in first:
            if name in second:
                raise ValueError(
                    f"expected {name} on one of the two contracts, got it on"
                    " both instead"
                )
        super().verify()

    @property
    def textual(self) -> bool:
        """Return whether each contract reads text."""
        return all(each.textual for each in self.contracts)

    @property
    def fixed(self) -> tuple[str, ...]:
        """Return the fixed words of all its contracts."""
        return tuple(word for each in self.contracts for word in each.fixed)

    def check(self, value: t.Any, form: Form = repr) -> t.Any:
        """Read the value with the first contract that takes it."""
        return self.first(lambda each: each.check(value, form), value, form)

    def parse(self, text: str | None) -> t.Any:
        """Read the text with the first contract that takes it."""
        return self.first(lambda each: each.parse(text), text or "none", str)

    def override(self, text: str) -> t.Any:
        """Read a `-D` with the first contract that takes it."""
        return self.first(lambda each: each.override(text), text, str)

    def first(
        self, read: Callable[[Contract], t.Any], value: object, form: Form
    ) -> t.Any:
        """Return what the first contract that takes a value reads.

        :param read: How a contract reads the value.
        :param value: The value, for the message.
        :param form: How a value shows in the message.
        :return: The value in its immutable form.
        :raises ValueError: For a value that no contract takes.
        """
        others: list[str] = []
        for each in self.contracts:
            try:
                return read(each)
            except (TypeError, ValueError) as error:
                if not each.fixed:
                    text = str(error).removeprefix("expected ")
                    others.append(text.partition(", got ")[0])
        words = self.fixed
        if not others:
            raise ValueError(one_of(words, value, form))
        if len(words) > SHOWN:
            others.insert(0, listed(words, form))
        elif words:
            others.insert(0, ", ".join(map(form, words)))
        raise ValueError(
            repaired(
                f"expected {' or '.join(others)}, got {form(value)} instead",
                suggestion(value, words, form),
            )
        )


def given_rules(contract: object) -> dict[str, t.Any]:
    """Return the rules of all contracts that a contract gives.

    :param contract: The contract.
    :return: Each rule that isn't as `Contract` has it, for example
        `{"default": "small"}`.
    """
    known = Contract.__init__.__kwdefaults__ or {}
    return {
        name: value
        for name, unset in known.items()
        if (value := getattr(contract, name, unset)) is not unset
    }
