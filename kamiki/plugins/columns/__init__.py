"""\
Kamiki Columns
==============

Author: Akshay Mestry
Created on: 25 December 2026
Last updated on: 25 December 2026

Content side by side, in 1 to 6 columns. When a row is full, the next
one starts. On a phone, the columns go one below the other::

    .. columns:: 3
        :gap: 1.5rem
        :background:

        .. column::
            :span: 2

            This takes two of the three columns.

        .. column::

            This takes one.

A column with `:span: auto` is as wide as its content. Columns with
code go to fewer columns when the code doesn't fit. Columns need room,
so a column that shares its row can't hold them.
"""

import typing as t

from kamiki.machinery import Directive
from kamiki.machinery import disallow
from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Space
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import option
from kamiki.machinery.templates import Classes

SIZES: t.Final[tuple[str, ...]] = ("small", "medium", "large")
WORDS: t.Final[tuple[str, ...]] = (
    "gap",
    "valign",
    "padding",
    "margin",
    "stack",
)
BOXES: t.Final[tuple[str, ...]] = ("padding", "background")
SIDES: t.Final[dict[str, tuple[str, str]]] = {
    "gap": ("y", "x"),
    "padding": ("y", "x"),
    "margin": ("top", "bottom"),
}


class Columns(Directive):
    """The columns directive.

    The argument is the number of columns, from 1 to 6.

    Options::

        - `gap`: The space between the columns: `small`, `medium` or
          `large`, or lengths up to 4rem. Two lengths are the space
          between the rows, then between the columns.
        - `valign`: Where columns of different heights align: `top`,
          `middle` or `bottom`.
        - `flush`: Whether the first and the last thing in a column
          have no space above and below them.
        - `padding`: The space in each column: `small`, `medium` or
          `large`, or lengths up to 4rem. Two lengths are the space
          above and below, then at the sides.
        - `background`: Whether each column has a background.
        - `margin`: The space around the columns: `small`, `medium` or
          `large`, or lengths up to 8rem. Two lengths are the space
          above, then below.
        - `stack`: The side of the text on a phone: `left` or `center`.
        - `column`: More classes for each column.
        - `class`: More classes for the columns.
        - `name`: A name for links.
    """

    has_content = True
    wide = True
    allows = "column"
    number = Number(int, min=1, max=6, argument=True)
    gap = Choice(*SIZES, default="small") | Space(max=4)
    valign = Choice("top", "middle", "bottom", default="middle")
    flush = Switch(default=False)
    padding = Choice(*SIZES) | Space(max=4)
    background = Switch(default=False)
    margin = Choice(*SIZES, default="medium") | Space(max=8)
    stack = Choice("left", "center", default="left")
    column = Classes()

    @rule("flush", *BOXES)
    def flush_alone(self) -> str | None:
        """Refuse `flush` for columns that are flush already."""
        found = [option(name) for name in BOXES if getattr(self, name)]
        if not (self.flush and found):
            return None
        return (
            f"expected no {listed(BOXES, option)}, got {found[0]} instead;"
            " a column with one of them is flush"
        )

    @property
    def modifiers(self) -> list[str]:
        """Return the modifiers of the block."""
        found = [f"count-{self.number}"]
        for name in WORDS:
            value = getattr(self, name)
            if value in self.spec.values[name].fixed and (
                value != self.spec.values[name].default
            ):
                found.append(f"{name}-{value}")
        if self.background:
            found.append("background")
        boxed = any(getattr(self, name) for name in BOXES)
        if boxed:
            found.append("padded")
        if boxed or self.flush:
            found.append("flush")
        return found

    @property
    def style(self) -> str:
        """Return the lengths that the use gives, as CSS."""
        return "; ".join(
            f"--km-columns-{name}-{side}: {length}"
            for name, sides in SIDES.items()
            if isinstance(getattr(self, name), tuple)
            for side, length in zip(sides, getattr(self, name), strict=True)
        )


class Column(Directive):
    """One column.

    Options::

        - `span`: How many columns it takes, or `auto` for one that's
          as wide as its content.
        - `class`: More classes for the column.
        - `name`: A name for links.
    """

    has_content = True
    allowed_in = "columns"
    span = Number(int, min=1, max=6, default=1) | Text("auto")

    @rule("span")
    def fits(self) -> str | None:
        """Refuse a span of more columns than there are."""
        if self.span == "auto" or self.span <= self.host.number:
            return None
        return f"expected {self.host.number} or less, got {self.span} instead"

    @disallow("columns")
    def column_that_shares_its_row(self) -> bool:
        """Return whether another column can be next to it."""
        return bool(self.span == "auto" or self.span < self.host.number)

    @property
    def modifier(self) -> str:
        """Return the modifier of a column that doesn't take one."""
        return "" if self.span == 1 else f"span-{self.span}"

    @property
    def shared(self) -> tuple[str, ...]:
        """Return the classes that the columns give each column."""
        return self.host.column or ()
