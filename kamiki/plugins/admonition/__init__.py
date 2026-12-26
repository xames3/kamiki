"""\
Kamiki Admonition
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The box of a note, a tip or a warning. Each of the ten kinds of Sphinx
has its colour and its icon, and the icon gives the title to the eye.
A site changes the icon of one kind::

    kamiki.conf.icons.names = {"admonition.tip": "fa-solid fa-compass"}

Caution and attention take the icon and the colour of a warning. A
box of `.. admonition::` with its own title shows the title and has
no icon. A box has no room for columns, so it refuses them.
"""

import typing as t

from kamiki.machinery import Config
from kamiki.machinery import Translator

if t.TYPE_CHECKING:
    from docutils import nodes


class Admonition(Config):
    """The box of a note, a tip or a warning."""

    disallows = "columns"
    icons = {
        "note": "circle-info",
        "seealso": "globe",
        "tip": "compass",
        "hint": "lightbulb",
        "important": "star",
        "danger": "skull-crossbones",
        "error": "bug",
        "warning": "triangle-exclamation",
        "caution": "triangle-exclamation",
        "attention": "triangle-exclamation",
    }
    free = {
        "compass": "fa-solid fa-compass",
        "lightbulb": "fa-solid fa-lightbulb",
        "star": "fa-solid fa-star",
    }


class AdmonitionIcons(Translator):
    """The icon of each kind of box, as the HTML writer writes it."""

    def visit_admonition(self, node: nodes.Element, name: str = "") -> None:
        """Open a box with the icon of its kind.

        :param node: The box.
        :param name: Its kind, for example `note`, or nothing for a box
            of `.. admonition::`, defaults to `""`.
        """
        super().visit_admonition(node, name)
        if icon := vars(Admonition.current.icons).get(name):
            self.body.append(
                f'<i class="{icon} {Admonition.current.bem.icon}"'
                ' aria-hidden="true"></i>'
            )
