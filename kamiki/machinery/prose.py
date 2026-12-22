"""\
Kamiki Prose
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 21 December 2026

The text of each page, as the HTML writer writes it. A table goes in a
box of its own, so a wide table scrolls and the page does not. A long
literal can wrap. A topic and a sidebar are part of the text, not
landmarks. A toctree with nothing to show leaves no gap, and its
caption has a heading level. `Prose` also has the name that a screen
reader gives to a table or a code block that scrolls.

These parts are always on. A site changes one with a part of its own,
which runs before them::

    class NumberedTables(Translator):
        km_tables: int = 0

        def visit_table(self, node):
            self.km_tables += 1
            node["ids"].append(f"table-{self.km_tables}")
            super().visit_table(node)
"""

import re
import typing as t

from docutils import nodes
from sphinx import addnodes

from kamiki.machinery.config import Config
from kamiki.machinery.templates import N_
from kamiki.machinery.translators import Translator

LONG: t.Final[int] = 20
ASIDE: t.Final[re.Pattern[str]] = re.compile(r"\A(</?)aside\b")
HEADING: t.Final[str] = ' role="heading"'


class Prose(Config):
    """The text of each page."""

    strings = {"code": N_("Code"), "table": N_("Table")}


class ProseParts(Translator):
    """The parts of the text, as the HTML writer writes them."""

    def visit_table(self, node: nodes.table) -> None:
        """Open a table in its box.

        :param node: The table.
        """
        self.body.append('<div class="km-table">')
        super().visit_table(node)

    def depart_table(self, node: nodes.table) -> None:
        """Close a table and its box.

        :param node: The table.
        """
        super().depart_table(node)
        self.body.append("</div>\n")

    def visit_literal(self, node: nodes.Element) -> None:
        """Open a literal, which can wrap if it is long.

        :param node: The literal. One of `LONG` characters fits the
            smallest phone.
        """
        if len(node.astext()) > LONG:
            node["classes"].append("km-literal--long")
        super().visit_literal(node)

    def visit_topic(self, node: nodes.topic) -> None:
        """Open a topic as a `div`.

        :param node: The topic.
        """
        super().visit_topic(node)
        self.km_div()

    def depart_topic(self, node: nodes.topic) -> None:
        """Close a topic.

        :param node: The topic.
        """
        super().depart_topic(node)
        self.km_div()

    def visit_sidebar(self, node: nodes.sidebar) -> None:
        """Open a sidebar as a `div`.

        :param node: The sidebar.
        """
        super().visit_sidebar(node)
        self.km_div()

    def depart_sidebar(self, node: nodes.sidebar) -> None:
        """Close a sidebar.

        :param node: The sidebar.
        """
        super().depart_sidebar(node)
        self.km_div()

    def visit_compound(self, node: nodes.compound) -> None:
        """Open a compound, but not the empty box of a toctree.

        :param node: The compound.
        :raises SkipNode: For a toctree with nothing to show.
        """
        if "toctree-wrapper" in node["classes"] and not node.children:
            raise nodes.SkipNode
        super().visit_compound(node)

    def visit_title(self, node: nodes.title) -> None:
        """Open a title, with a level for the caption of a toctree.

        :param node: The title.
        """
        start = len(self.body)
        super().visit_title(node)
        parent = node.parent
        if isinstance(parent, addnodes.compact_paragraph) and parent.get(
            "toctree"
        ):
            self.body[start] = self.body[start].replace(
                HEADING, f'{HEADING} aria-level="2"', 1
            )

    def km_div(self) -> None:
        """Change the last tag from `aside` to `div`."""
        self.body[-1] = ASIDE.sub(r"\1div", self.body[-1])
