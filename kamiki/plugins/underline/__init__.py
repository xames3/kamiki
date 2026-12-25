"""\
Kamiki Underline
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

A pencil line below some text. The colour, the width and the wobble
come after the text::

    This is :underline:`notable` content.
    This is :underline:`critical <color: red; width: 3>` content.
    This is :underline:`neat <color: blue; wobble: 0>` content.

    kamiki.conf.underline.color = "blue"
    kamiki.conf.underline.width = 3
    kamiki.conf.underline.wobble = 0

The line is as wide as its words, with more waves below a longer text.
It's the same in each build.
"""

import typing as t
from collections import Counter
from random import Random
from urllib.parse import quote

from kamiki.machinery import Role
from kamiki.machinery.colors import Colors
from kamiki.machinery.colors import Paint
from kamiki.machinery.contracts import Number

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from docutils import nodes

HEIGHT: t.Final[int] = 8
LETTER: t.Final[int] = 8
WAVE: t.Final[int] = 30
WIDTHS: t.Final[tuple[int, int]] = (24, 500)
WAVES: t.Final[tuple[int, int]] = (2, 7)
LOW: t.Final[float] = 5.5
HIGH: t.Final[float] = 2.5
SAFE: t.Final[str] = "/:=,.' <>-"


class Underline(Role):
    """The underline role.

    Options::

        - `color`: The colour of the line: a name, a hex colour or hsl
          numbers.
        - `width`: The width of the line, from 0.5 to 4.
        - `wobble`: How much the line moves, from 0 (straight) to 2.
        - `class`: More classes for the text.
    """

    color = Paint(default="#FF9800", config=True)
    width = Number(min=0.5, max=4, default=2.5, config=True)
    wobble = Number(min=0, max=2, default=1.0, config=True)
    _seed: str

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Give the node, with a line of its own for each use.

        :return: The node, and no messages.
        """
        seen = t.cast(
            "Counter[str]",
            self.env.temp_data.setdefault("km_underlines", Counter()),
        )
        seen[self.rawtext] += 1
        self._given["_seed"] = (
            f"{self.env.docname}:{self.rawtext}:{seen[self.rawtext]}"
        )
        return super().run()

    @property
    def lines(self) -> str:
        """Return the style with the line to the right and back."""
        color = Colors.current.draw(self.color)
        letters = len(self.text) * LETTER
        box = min(max(letters, WIDTHS[0]), WIDTHS[1])
        uniform = Random(self._seed).uniform
        return " ".join(
            f'--km-underline-{name}: url("data:image/svg+xml,'
            f'{quote(self.draw(path, box, color), safe=SAFE)}");'
            for name, path in (
                ("forward", stroke(LOW, HIGH, box, self.wobble, uniform)),
                ("return", stroke(HIGH, LOW, box, self.wobble, uniform)),
            )
        )

    def draw(self, path: str, box: int, color: str) -> str:
        """Return the SVG of one line.

        :param path: The path of the pencil.
        :param box: The width of the SVG.
        :param color: The colour for CSS.
        :return: The markup of the SVG.
        """
        return (
            "<svg xmlns='http://www.w3.org/2000/svg'"
            f" viewBox='0 0 {box} {HEIGHT}' preserveAspectRatio='none'>"
            f"<path d='{path}' fill='none' stroke='{color}'"
            f" stroke-width='{self.width:g}' stroke-linecap='round'/></svg>"
        )


def stroke(
    start: float,
    stop: float,
    box: int,
    wobble: float,
    uniform: Callable[[float, float], float],
) -> str:
    """Return the path of the pencil between two heights.

    :param start: The height where the pencil starts.
    :param stop: The height where the pencil stops.
    :param box: The width of the path.
    :param wobble: How much the pencil moves.
    :param uniform: What gives a number between two others.
    :return: The path, for the `d` of the SVG.
    """
    waves = min(max(round(box / WAVE), WAVES[0]), WAVES[1])
    step = box / waves
    x = uniform(1.5, 2.5)
    y = start + uniform(-0.4, 0.4) * wobble
    path = [f"M{x:.1f} {y:.1f}"]
    for wave in range(1, waves):
        height = start + (stop - start) * wave / waves
        bend_x = step * wave - uniform(0, step * 0.4) * wobble
        bend_y = height + uniform(-1.2, 1.2) * wobble
        x = step * wave + uniform(-2, 2) * wobble
        y = height + uniform(-0.8, 0.8) * wobble
        path.append(f"Q{bend_x:.1f} {bend_y:.1f} {x:.1f} {y:.1f}")
    x = uniform(box - 3, box - 1)
    y = stop + uniform(-0.4, 0.4) * wobble
    path.append(f"L{x:.1f} {y:.1f}")
    return " ".join(path)
