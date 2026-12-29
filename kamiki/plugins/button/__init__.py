"""\
Kamiki Button
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 28 December 2026
Last updated on: 29 December 2026

A link that looks like a button. It goes to an address, a page or a
label::

    .. button:: Read the guide
        :doc: byline
        :icon: chevron-right
        :side: after

A site gives each button its look and the side of its icon::

    kamiki.conf.button.scheme = "dark"
    kamiki.conf.button.side = "after"
"""

import typing as t

from kamiki.machinery import rule
from kamiki.machinery.colors import Colors
from kamiki.machinery.colors import Paint
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Path
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.directives import LINKS
from kamiki.machinery.directives import Iconed
from kamiki.machinery.directives import Linking
from kamiki.machinery.directives import linked_lines
from kamiki.machinery.directives import turning_roles
from kamiki.machinery.errors import either
from kamiki.machinery.errors import option
from kamiki.machinery.site import Links

LOOKS: t.Final[tuple[str, ...]] = ("light", "dark")
RELS: t.Final[tuple[str, ...]] = (
    "author",
    "external",
    "help",
    "license",
    "nofollow",
    "noopener",
    "noreferrer",
    "sponsored",
    "ugc",
)


class Button(Linking, Iconed):
    """The button directive.

    The argument is the label. It takes roles, but no link and no role
    that changes its words in turn.

    Options::

        - `target`: An address. The button is a link to it.
        - `doc`: A page, as the role `doc` takes it.
        - `ref`: A label, as the role `ref` takes it.
        - `icon`: The icon of the label.
        - `side`: The side of the label for the icon: `before` or
          `after`.
        - `scheme`: The look: `light`, `dark` or a colour.
        - `align`: Where the button is: `left`, `center` or `right`.
        - `tab`: Where the link opens: `new` or `same`.
        - `rel`: The `rel` of the link, with commas between the words.
        - `tooltip`: The text that shows on hover.
        - `download`: Whether the browser saves the file, or its name.
        - `class`: More classes for the button.
        - `name`: A name for links.
    """

    label = Line(argument=True)
    scheme = Choice(*LOOKS, default="light", config=True) | Paint()
    align = Choice("left", "center", "right", default="left")
    tab = Choice("new", "same")
    rel = List(Choice(*RELS))
    tooltip = Text(max=120)
    download = Switch() | Path()

    @rule("label")
    def goes_somewhere(self) -> str | None:
        """Refuse a button with no link."""
        if self._links:
            return None
        return f"expected {either([*LINKS], option)}, got none instead"

    @rule("label")
    def has_no_link(self) -> str | None:
        """Refuse a link in the label, which is a link already."""
        if "label" not in linked_lines(self._node):
            return None
        return "expected no link in the label, got one instead"

    @rule("label")
    def stays_put(self) -> str | None:
        """Refuse a label that changes the width of the button."""
        role = next(turning_roles(self._node), "")
        if not role:
            return None
        return f"expected a label that doesn't move, got :{role}: instead"

    @rule("tab")
    def changes_the_tab(self) -> str | None:
        """Refuse a tab that the link opens in already."""
        opens = "new" if super().new_tab else "same"
        if self.tab != opens:
            return None
        return f"expected a tab other than its own, got {opens} instead"

    @rule("download")
    def stays_on_the_page(self) -> str | None:
        """Refuse a download in a new tab."""
        if not (self.download and self.new_tab):
            return None
        return "expected a link in the same tab with it, got a new tab instead"

    @property
    def look(self) -> str:
        """Return `light` or `dark`, else `color` for each colour."""
        return str(self.scheme) if self.scheme in LOOKS else "color"

    @property
    def style(self) -> str:
        """Return the colour of the button, as CSS."""
        if self.look != "color":
            return ""
        return f"--km-button-color: {Colors.current.draw(self.scheme)}"

    @property
    def modifiers(self) -> list[str]:
        """Return the modifiers of the block."""
        found = [f"scheme-{self.look}"]
        return (
            found if self.align == "left" else [*found, f"align-{self.align}"]
        )

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return self.tab == "new" if self.tab else super().new_tab

    @property
    def rels(self) -> str:
        """Return the `rel` of the link, with that of a new tab."""
        words = Links.current.rel.split() if self.new_tab else []
        return " ".join(dict.fromkeys([*words, *(self.rel or ())]))
