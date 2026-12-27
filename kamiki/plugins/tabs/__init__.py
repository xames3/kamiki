"""\
Kamiki Tabs
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 27 December 2026
Last updated on: 27 December 2026

One part of some content at a time, under a row of titles::

    .. tabs::
        :group: setting

        .. tab:: conf.py
            :icon: fa-regular fa-gear
            :selected:

            One value for the site.

        .. tab:: Page field

            One value for the page.

A set has 2 to 6 tabs. The first tab shows, or the one with
`:selected:`. When a reader picks a tab in a set with a `group`, each
set of the group shows the tab with the same key. The browser keeps the
choice for the next page. A link, a hash or a search match in a closed
tab opens it.

A site puts the icon of each tab after its title with one line::

    kamiki.conf.tab.side = "after"
"""

import typing as t

from docutils import nodes

from kamiki.machinery import Directive
from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.directives import Moving
from kamiki.machinery.directives import linked_lines
from kamiki.machinery.directives import turning_roles
from kamiki.machinery.errors import option
from kamiki.machinery.icons import Icons
from kamiki.machinery.templates import Classes
from kamiki.machinery.templates import km_directive
from kamiki.machinery.templates import km_line

FEWEST: t.Final[int] = 2
MOST: t.Final[int] = 6
CENTER: t.Final[str] = "center"


class Tabs(Moving):
    """The tabs directive.

    Options::

        - `group`: A name that other sets also use. When a reader picks
          a tab, each set of the group shows the tab with the same key.
          The browser keeps the choice.
        - `align`: Where the row of titles is: `left`, `center` or
          `right`.
        - `bar`: More classes for the row of titles.
        - `speed`: How quick the motion is, relative to the site:
          `0.25`, `0.5`, `0.75`, `1`, `1.5`, `2`, `3` or `4`. 2 is two
          times as quick.
        - `reduced-motion`: Whether each reader gets the form for less
          motion. A reader who asks for less motion always gets it.
        - `class`: More classes for the set.
        - `name`: A name for links.
    """

    has_content = True
    clickable = True
    wide = True
    single = True
    allows = "tab"
    group = Text()
    align = Choice("left", CENTER, "right", default=CENTER)
    bar = Classes()

    @property
    def modifier(self) -> str:
        """Return the modifier of a row that isn't in the centre."""
        return "" if self.align == CENTER else f"align-{self.align}"

    @property
    def number(self) -> int:
        """Return the number of the set on its page, from 1."""
        page: t.Any = self.doctree
        uses = page.findall(km_directive)
        sets = (each for each in uses if each["km_name"] == self.spec.name)
        return next(
            number for number, each in enumerate(sets, 1) if each is self._node
        )


class Tab(Directive):
    """One tab, its title and its content.

    The argument is the title. It takes roles, but no link and no role
    that changes its words in turn.

    Options::

        - `icon`: The icon of the title.
        - `side`: The side of the title for the icon: `before` or
          `after`.
        - `selected`: Whether this tab shows first.
        - `key`: What the `group` matches the tab by, for tabs with
          other titles but the same meaning. Without it, the title is
          the key.
        - `label`: More classes for the title.
        - `panel`: More classes for the content.
        - `class`: More classes for the title and the content.
        - `name`: A name for links. A link to it opens the tab.
    """

    has_content = True
    allowed_in = "tabs"
    disallows = "tabs"
    title = Line(argument=True)
    icon = Icon()
    side = Choice("before", "after", default="before", config=True)
    selected = Switch(default=False)
    key = Text()
    label = Classes()
    panel = Classes()

    @rule("title")
    def is_in_a_full_set(self) -> str | None:
        """Refuse a set with too few or too many tabs."""
        count = len(self.host.held)
        if FEWEST <= count <= MOST:
            return None
        return f"expected {FEWEST} to {MOST} tabs, got {count} instead"

    @rule("title")
    def has_no_link(self) -> str | None:
        """Refuse a link in the title, which opens the tab."""
        if "title" not in linked_lines(self._node):
            return None
        return "expected no link in the title, got one instead"

    @rule("title")
    def stays_put(self) -> str | None:
        """Refuse a title that moves the other titles."""
        role = next(turning_roles(self._node), "")
        if not role:
            return None
        return f"expected a title that doesn't move, got :{role}: instead"

    @rule("icon")
    def can_be_drawn(self) -> str | None:
        """Refuse an icon that the site can't draw."""
        try:
            self.drawn  # noqa: B018
        except ValueError as error:
            return str(error)
        return None

    @rule("side")
    def is_the_side_of_an_icon(self) -> str | None:
        """Refuse a side for a tab with no icon."""
        if self.icon or "side" not in self._node["km_values"]:
            return None
        return f"expected {option('icon')} with it, got none instead"

    @rule("selected")
    def is_the_one_that_shows(self) -> str | None:
        """Refuse a second tab that shows first."""
        if not self.selected or self.shown:
            return None
        return "expected once in the tabs, got twice instead"

    @rule("key")
    def has_its_own_key(self) -> str | None:
        """Refuse the key of an earlier tab."""
        for other in self.host.held:
            if other._node is self._node:
                break
            if other.match == self.match:
                return (
                    "expected a key that no other tab of the set has, got"
                    f" {self.match} instead"
                )
        return None

    @property
    def drawn(self) -> str:
        """Return the classes of the icon, or nothing for no icon.

        :raises ValueError: For an icon that the site can't draw.
        """
        return Icons.current.draw(self.icon) if self.icon else ""

    @property
    def match(self) -> str:
        """Return what the group matches the tab by."""
        title = next(self._node.findall(km_line))
        return nodes.fully_normalize_name(self.key or title.astext())

    @property
    def shown(self) -> bool:
        """Return whether the tab shows first."""
        tabs = self.host.held
        first = next((each for each in tabs if each.selected), tabs[0])
        return bool(first._node is self._node)
