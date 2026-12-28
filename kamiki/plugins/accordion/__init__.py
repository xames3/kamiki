"""\
Kamiki Accordion
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 27 December 2026
Last updated on: 28 December 2026

A title that opens and closes its content::

    .. accordion:: What does the byline show?
        :below: Asked on 02 November 2025
        :marker: down

        The author of the page and the date of its last change.

An accordion goes only on the page itself or in a section.
When an accordion of a `group` opens, the others of the group close.
Content that is taller than the screen folds behind a Show more
button. A link, a hash or a search match in a closed accordion opens
it.

A site gives each accordion another marker with two lines::

    kamiki.conf.accordion.marker = "right"
    kamiki.conf.accordion.side = "before"
"""

import typing as t

from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.directives import Moving
from kamiki.machinery.directives import linked_lines
from kamiki.machinery.directives import turning_roles
from kamiki.machinery.errors import option
from kamiki.machinery.templates import Classes
from kamiki.machinery.templates import km_directive

if t.TYPE_CHECKING:
    from docutils import nodes

PLUS: t.Final[str] = "plus"


class Accordion(Moving):
    """The accordion directive.

    The argument is the title. The title, `above` and `below` take
    roles, but no link and no role that changes its words in turn.

    Options::

        - `open`: Whether the accordion is open at first. Only one of a
          group can have it.
        - `above`: The small text above the title.
        - `below`: The grey text below the title.
        - `inside`: Whether `below` is at the top of the content, so it
          shows only when the accordion is open.
        - `marker`: The icon that turns when the accordion opens:
          `plus`, `down` or `right`.
        - `side`: The side of the title for the marker: `before` or
          `after`.
        - `full`: Whether long content shows in full, with no Show more
          button.
        - `group`: A name that other accordions of the page also use.
          When one of them opens, the others close.
        - `label`: More classes for the title.
        - `panel`: More classes for the content.
        - `speed`: How quick the motion is, relative to the site:
          `0.25`, `0.5`, `0.75`, `1`, `1.5`, `2`, `3` or `4`. 2 is two
          times as quick.
        - `reduced-motion`: Whether each reader gets the form for less
          motion. A reader who asks for less motion always gets it.
        - `class`: More classes for the accordion.
        - `name`: A name for links. A link to it opens the accordion.
    """

    has_content = True
    allowed_in = "page"
    title = Line(argument=True)
    open = Switch(default=False)
    above = Line()
    below = Line()
    inside = Switch(default=False)
    marker = Choice(PLUS, "down", "right", default=PLUS, config=True)
    side = Choice("before", "after", default="after", config=True)
    full = Switch(default=False)
    group = Text()
    label = Classes()
    panel = Classes()
    icons = {
        PLUS: "plus",
        "down": "chevron-down",
        "right": "chevron-right",
        "button": "fa-solid fa-chevron-down",
    }

    @rule("title", "above", "below")
    def has_no_link(self) -> str | None:
        """Refuse a link in the texts, which open the accordion."""
        name = next(linked_lines(self._node), "")
        message = "expected no link in it, got one instead"
        if name in self.spec.options:
            self.fail(f"{option(name)} {message}", name)
        return message if name else None

    @rule("title")
    def stays_put(self) -> str | None:
        """Refuse a text that moves the page below it."""
        role = next(turning_roles(self._node), "")
        if not role:
            return None
        return f"expected texts that don't move, got :{role}: instead"

    @rule("inside")
    def has_a_text_to_move(self) -> str | None:
        """Refuse the place of a text that isn't there."""
        if not self.inside or self.below:
            return None
        return f"expected {option('below')} with it, got none instead"

    @rule("group")
    def has_a_group(self) -> str | None:
        """Refuse a group of one."""
        if not self.group or len(self._members) > 1:
            return None
        return (
            f"expected 2 or more accordions of the page in {self.group}, got"
            " 1 instead"
        )

    @rule("open")
    def is_the_one_that_is_open(self) -> str | None:
        """Refuse a second open accordion in a group."""
        if not (self.group and self.open):
            return None
        shown = [
            each for each in self._members if each["km_values"].get("open")
        ]
        if shown[0] is self._node:
            return None
        return f"expected once in {self.group}, got twice instead"

    @property
    def _members(self) -> list[nodes.Element]:
        """Return the accordions of the page in the group."""
        page: t.Any = self.doctree
        return [
            each
            for each in page.findall(km_directive)
            if each["km_name"] == self.spec.name
            and each["km_values"].get("group") == self.group
        ]
