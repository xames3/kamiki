"""\
Kamiki Quote
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The marks of a block quote. The paragraphs of a quote stand between
quotation marks, also in an epigraph::

    .. epigraph::

        If you want to master something, teach it.

The marks go around the paragraphs, not around the line that names the
source. A quote that starts with a list has no marks.
"""

from docutils import nodes

from kamiki.machinery import Config
from kamiki.machinery import Translator


class Quote(Config):
    """The marks of a quote."""


class QuoteMarks(Translator):
    """The marks of a quote, as the HTML writer writes them."""

    def visit_block_quote(self, node: nodes.Element) -> None:
        """Open a block quote.

        :param node: The quote.
        """
        node["classes"].append(str(Quote.current.bem))
        super().visit_block_quote(node)

    def visit_paragraph(self, node: nodes.paragraph) -> None:
        """Open a paragraph, with a mark if it opens a quote.

        :param node: The paragraph.
        """
        super().visit_paragraph(node)
        if node is self.km_marked(node)[0]:
            self.body.append("\u201c")

    def depart_paragraph(self, node: nodes.paragraph) -> None:
        """Close a paragraph, with a mark if it closes a quote.

        :param node: The paragraph.
        """
        if node is self.km_marked(node)[1]:
            self.body.append("\u201d")
        super().depart_paragraph(node)

    def km_marked(
        self, node: nodes.paragraph
    ) -> tuple[nodes.Node | None, nodes.Node | None]:
        """Return the paragraphs that open and close the quote.

        :param node: A paragraph. Only a quote that starts with a
            paragraph has marks.
        :return: The first and the last paragraph, or `None` for each.
        """
        quote = node.parent
        if not isinstance(quote, nodes.block_quote) or not isinstance(
            quote[0], nodes.paragraph
        ):
            return None, None
        *_, last = (
            each for each in quote if isinstance(each, nodes.paragraph)
        )
        return quote[0], last
