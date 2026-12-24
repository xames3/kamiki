"""\
Kamiki Sharpie
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

A highlighter over some text. The colour comes after the text, else
from the site::

    This is :sharpie:`important` information.
    This is :sharpie:`critical <color: red>` information.
    This is :sharpie:`good <color: #7c3aed>` news.

    kamiki.conf.sharpie.color = "blue"

In light mode, the words keep the colour of the text, so each colour is
easy to read.
"""

from kamiki.machinery import Role
from kamiki.machinery.colors import Colors
from kamiki.machinery.colors import Paint


class Sharpie(Role):
    """The sharpie role.

    Options::

        - `color`: The colour of the highlighter: a name, a hex colour
          or hsl numbers.
        - `class`: More classes for the text.
    """

    color = Paint(default="yellow", config=True)

    @property
    def ink(self) -> str:
        """Return the colour for CSS."""
        return Colors.current.draw(self.color)
