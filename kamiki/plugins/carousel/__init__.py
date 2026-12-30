"""\
Kamiki Carousel
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 28 December 2026
Last updated on: 29 December 2026

Blocks, buttons, figures, images and `github` cards in a row that a
reader scrolls to the side::

    .. carousel:: Where to go next
        :above: Guides
        :gap: medium

        .. block:: The byline directive
            :doc: byline

            The author of the page and the date of its last change.

The title is optional, and it looks like the title of a section. A
carousel goes only on the page itself or in a section. The arrows are
next to the title, or below the cards when there is no title. On a
phone, they're always below the cards.

A site gives each carousel dots in place of the arrows with one line::

    kamiki.conf.carousel.controls = "dots"
"""

import typing as t

from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Duration
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Space
from kamiki.machinery.directives import Moving
from kamiki.machinery.directives import contents
from kamiki.machinery.errors import option
from kamiki.machinery.templates import km_line

SIZES: t.Final[tuple[str, ...]] = ("small", "medium", "large")
CARDS: t.Final[int] = 2
INTERVAL: t.Final[int] = 4000


class Carousel(Moving):
    """The carousel directive.

    The argument is the title. A carousel can have none. The title,
    `above` and `below` take roles.

    Options::

        - `above`: The small text above the title.
        - `below`: The grey text below the title.
        - `cards`: How many cards show in full, from 1 to 4. A quarter
          of the next card shows too. A phone shows one card and a
          quarter.
        - `gap`: The space between the cards: `small`, `medium` or
          `large`, or a length up to 4rem.
        - `controls`: What moves the cards, besides a swipe and the
          keyboard: `arrows`, `dots` or `none`.
        - `play`: The side that the cards move to on their own: `right`
          or `left`. They wait for a reader who points at them, touches
          them or has the focus in them.
        - `interval`: How long a card stays with `play`, from 2s to
          15s. Without it, a card stays for 4s.
        - `speed`: How quick the motion is, relative to the site:
          `0.25`, `0.5`, `0.75`, `1`, `1.5`, `2`, `3` or `4`. 2 is two
          times as quick.
        - `reduced-motion`: Whether each reader gets the form for less
          motion. A reader who asks for less motion always gets it.
        - `class`: More classes for the carousel.
        - `name`: A name for links.
    """

    has_content = True
    narrow = True
    allowed_in = "page"
    allows = ("block", "button", "figure", "github", "image")
    title = Line(argument=True, optional=True)
    above = Line()
    below = Line()
    cards = Number(int, min=1, max=4, default=CARDS, config=True)
    gap = Choice(*SIZES, default="small") | Space(max=4)
    controls = Choice("arrows", "dots", "none", default="arrows", config=True)
    play = Choice("right", "left")
    interval = Duration(min=2, max=15)
    icons = {"previous": "chevron-left", "next": "chevron-right"}

    @rule("above", "below")
    def has_a_title(self) -> str | None:
        """Refuse a text next to a title that isn't there."""
        if self.title or not (self.above or self.below):
            return None
        return "expected a title with it, got none instead"

    @rule("cards")
    def has_enough_cards(self) -> str | None:
        """Refuse a number that the carousel can't show."""
        count = len(list(contents(self._node)))
        if "cards" not in self._node["km_values"] or count >= self.cards:
            return None
        return f"expected {self.cards} or more cards, got {count} instead"

    @rule("interval")
    def plays(self) -> str | None:
        """Refuse a time for cards that don't move on their own."""
        if not self.interval or self.play:
            return None
        return f"expected {option('play')} with it, got none instead"

    @rule("play", "reduced_motion")
    def can_move(self) -> str | None:
        """Refuse cards that move on their own with less motion."""
        if not (self.play and self.reduced_motion):
            return None
        other = option("reduced-motion")
        return f"expected no {other} with it, got one instead"

    @property
    def heading(self) -> str:
        """Return the words of the title, or nothing for no title."""
        for child in self._node.children:
            if isinstance(child, km_line) and child["km_name"] == "title":
                return child.astext()
        return ""

    @property
    def modifiers(self) -> list[str]:
        """Return the modifiers of the block."""
        found = ["titled"] if self.title else []
        if self.cards != CARDS:
            found.append(f"cards-{self.cards}")
        if self.gap in SIZES[1:]:
            found.append(f"gap-{self.gap}")
        return found

    @property
    def style(self) -> str:
        """Return the length that the use gives, as CSS."""
        if isinstance(self.gap, str):
            return ""
        return f"--km-strip-gap: {self.gap[-1]}"

    @property
    def wait(self) -> int | None:
        """Return how long a card stays, in milliseconds."""
        return (self.interval or INTERVAL) if self.play else None
