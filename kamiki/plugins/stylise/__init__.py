"""\
Kamiki Stylise
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

CSS on some text. The CSS comes after the text::

    It's :stylise:`red <color: red;>` now.
    It's :stylise:`big <font-size: 1.4rem;>` now.

It takes only the properties that style text, with no `url()` and with
a font size of 4rem, 4em, 400% or 64px at most.
"""

import re
import typing as t

from kamiki.machinery import Role
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from kamiki.machinery.errors import Form

LENGTH: t.Final[int] = 200
DECLARATION: t.Final[re.Pattern[str]] = re.compile(
    r"([a-z][a-z-]*)\s*:\s*([A-Za-z0-9#%.,() /_+-]+)"
)
PROPERTIES: t.Final[tuple[str, ...]] = (
    "background-color",
    "color",
    "font-family",
    "font-size",
    "font-style",
    "font-variant",
    "font-variant-caps",
    "font-variant-numeric",
    "font-weight",
    "letter-spacing",
    "text-decoration",
    "text-decoration-color",
    "text-decoration-line",
    "text-decoration-style",
    "text-decoration-thickness",
    "text-shadow",
    "text-transform",
    "text-underline-offset",
    "word-spacing",
)
SIZE: t.Final[re.Pattern[str]] = re.compile(
    r"([0-9]+(?:\.[0-9]+)?)(em|px|rem|%)"
)
LARGEST: t.Final[dict[str, int]] = {"rem": 4, "em": 4, "%": 400, "px": 64}


class Style(Text):
    """CSS that styles only text, for example `color: red`.

    :param keywords: The rules of `Text`, other than `max`.
    """

    def __init__(self, **keywords: t.Any) -> None:
        """Take a style of 200 characters at most."""
        super().__init__(max=LENGTH, **keywords)

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read each declaration, and end each one with `;`."""
        parts = super().check(value, form).split(";")
        found = [declared(part.strip()) for part in parts if part.strip()]
        if not found:
            raise ValueError(
                f"expected CSS such as color: red, got {form(value)} instead"
            )
        return " ".join(found)


class Stylise(Role):
    """The stylise role.

    Options::

        - `style`: The CSS of the text, up to 200 characters.
        - `class`: More classes for the text.
    """

    style = Style(inline=True, required=True)


def declared(part: str) -> str:
    """Return one declaration of a style, with `;` at its end.

    :param part: The declaration, for example `color: red`.
    :return: The declaration, for example `color: red;`.
    :raises ValueError: For a declaration that doesn't style text.
    """
    found = DECLARATION.fullmatch(part)
    if not found or "url(" in part.lower():
        raise ValueError(
            f"expected CSS such as color: red, got {part} instead"
        )
    name, value = found[1], found[2].strip()
    if name not in PROPERTIES:
        raise ValueError(
            unknown("a property that styles text", name, PROPERTIES, str)
        )
    if name == "font-size":
        size = SIZE.fullmatch(value)
        if not size or float(size[1]) > LARGEST[size[2]]:
            most = listed(
                [f"{most}{unit}" for unit, most in LARGEST.items()], str
            )
            raise ValueError(
                f"expected a font-size up to {most}, got {value} instead"
            )
    return f"{name}: {value};"
