"""\
Kamiki Lists
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The marks of lists. A bullet is a tick, and a number stands in a ring
with a line to the next one. A site changes the icon of the tick::

    kamiki.conf.icons.names = {"lists.tick": "fa-solid fa-star"}

The lists of a table of contents and of a toctree have no marks. With
the plugin off, a list has plain bullets and numbers.
"""

import typing as t

from docutils import nodes

from kamiki.machinery import Config
from kamiki.machinery import Translator

PLAIN: t.Final[frozenset[str]] = frozenset(("contents", "toctree-wrapper"))


class Lists(Config):
    """The marks of lists."""

    icons = {"tick": "check"}


class ListTicks(Translator):
    """The marks of lists, as the HTML writer writes them."""

    def visit_bullet_list(self, node: nodes.bullet_list) -> None:
        """Open a bullet list.

        :param node: The list.
        """
        self.km_mark(node)
        super().visit_bullet_list(node)

    def visit_enumerated_list(self, node: nodes.enumerated_list) -> None:
        """Open a numbered list.

        :param node: The list.
        """
        self.km_mark(node)
        super().visit_enumerated_list(node)

    def visit_list_item(self, node: nodes.list_item) -> None:
        """Open an item, with a tick in a bullet list.

        :param node: The item.
        """
        bem = Lists.current.bem
        marked = str(bem) in node.parent["classes"]
        if marked:
            node["classes"].append(str(bem.item))
        super().visit_list_item(node)
        if marked and isinstance(node.parent, nodes.bullet_list):
            icon = vars(Lists.current.icons)["tick"]
            self.body.append(
                f'<i class="{icon} {bem.tick}" aria-hidden="true"></i>'
            )

    def km_mark(self, node: nodes.Element) -> None:
        """Give a list its class, if it's a list of the text.

        :param node: The list. A list that Sphinx writes for a template
            has a document with a source such as `<partial node>`.
        """
        if self.document.get("source", "").startswith("<"):
            return
        parent = node.parent
        while parent is not None:
            if PLAIN.intersection(parent["classes"]):
                return
            parent = parent.parent
        node["classes"].append(str(Lists.current.bem))
