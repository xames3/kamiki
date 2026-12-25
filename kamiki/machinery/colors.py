"""\
Kamiki Colors
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

The colours of the site. A role takes a hex colour, hsl numbers or the
name of a colour. `red`, `yellow`, `green` and `blue` are always there,
and a site adds a name or changes one of the four::

    kamiki.conf.colors.names = {
        "brand": "#7c3aed",
        "red": "0 70% 45%",
    }

    This is :sharpie:`important <color: brand>` information.

A plugin declares a value with `Paint` and writes it for CSS with
`draw`::

    color = Paint(default="yellow", config=True)

    Colors.current.draw(self.color)
"""

import os.path as p
import re
import typing as t

from kamiki.machinery.bundles import read
from kamiki.machinery.config import Config
from kamiki.machinery.config import instances
from kamiki.machinery.contracts import TONES
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import suggestion
from kamiki.machinery.templates import NAME
from kamiki.machinery.templates import THEME

if t.TYPE_CHECKING:
    from kamiki.machinery.errors import Form

HEX: t.Final[re.Pattern[str]] = re.compile(
    r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})"
)
HSL: t.Final[re.Pattern[str]] = re.compile(
    r"([0-9]{1,3}(?:\.[0-9]+)?) ([0-9]{1,3}(?:\.[0-9]+)?)%"
    r" ([0-9]{1,3}(?:\.[0-9]+)?)%"
)
HSL_MOST: t.Final[tuple[int, ...]] = (360, 100, 100)
COLOR_NAME: t.Final[re.Pattern[str]] = re.compile(r"[a-z0-9_-]+")
NAME_LENGTH: t.Final[int] = 64
FORMS: t.Final[str] = (
    "a hex colour such as #7c3aed or hsl numbers such as 262 83% 58%"
)


def token(name: str) -> str:
    """Return the value of a token of `kamiki.css`.

    :param name: The token, for example `--km-color-red`.
    :return: The value, for example `357.87 68.98% 57%`.
    :raises KamikiError: For a token that the stylesheet doesn't have.
    """
    file = p.join(THEME, f"{NAME}.css")
    if not (found := re.search(rf"{name}: ([^;]+);", read(file))):
        raise KamikiError(f"expected {name} in it, got none instead", file)
    return found[1]


PALETTE: t.Final[dict[str, str]] = {
    tone: token(f"--km-color-{tone}") for tone in TONES
}


class Name(Text):
    """The name of a colour, in lower case.

    :param keywords: The rules of `Text`, other than `max`.
    """

    def __init__(self, **keywords: t.Any) -> None:
        """Take a name of 64 characters at most."""
        super().__init__(max=NAME_LENGTH, **keywords)

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the name."""
        name = super().check(value, form).lower()
        if not COLOR_NAME.fullmatch(name):
            raise ValueError(
                "expected a name of letters, digits, - and _, got"
                f" {form(value)} instead"
            )
        return name


class Color(Text):
    """A hex colour, or the three numbers of hsl."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the colour, with one space between its numbers."""
        text = " ".join(super().check(value, form).split())
        if HEX.fullmatch(text):
            return text
        numbers = HSL.fullmatch(text)
        if numbers and all(
            float(number) <= most
            for number, most in zip(numbers.groups(), HSL_MOST, strict=True)
        ):
            return text
        raise ValueError(f"expected {FORMS}, got {form(value)} instead")


class Paint(Color):
    """A colour, or the name of a colour that the site has.

    The value stays as it's written. `Colors.draw` finds the colour of
    a name.
    """

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the name or the colour."""
        site = t.cast("Colors | None", instances.get("colors"))
        names = {**PALETTE, **(site.names if site else {})}
        if isinstance(value, str) and value.strip() in names:
            return value.strip()
        try:
            return super().check(value, form)
        except ValueError:
            raise ValueError(
                f"expected the name of a colour such as red, {FORMS}, got"
                f" {form(value)} instead{suggestion(value, names, form)}"
            ) from None


class Colors(Config):
    """The names of the colours that a role can use.

    :cvar names: The colour of each name of the site, as a hex colour
        or hsl numbers.
    """

    names = Mapping(Name(), Color(), default={})

    def draw(self, color: str) -> str:
        """Return a colour for CSS.

        :param color: A name, a hex colour or hsl numbers, as `Paint`
            gives it.
        :return: For example `#7c3aed` or `hsl(262 83% 58%)`.
        """
        found = self.names.get(color) or PALETTE.get(color, color)
        return found if found.startswith("#") else f"hsl({found})"
