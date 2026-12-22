"""\
Kamiki Quote
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 21 December 2026

The marks of a block quote and the words of an epigraph. The paragraphs
of a quote stand between quotation marks. The words of an epigraph come
into focus one after the other when the reader gets to it::

    .. epigraph::

        If you want to master something, teach it.

Without the script, or for a reader who asks for less motion, each word
shows at once.
"""

import re
import typing as t

from docutils import nodes

from kamiki.machinery import Config
from kamiki.machinery import Translator

SPACES: t.Final[re.Pattern[str]] = re.compile(r"(\s+)")


class Quote(Config):
    """The marks of a quote and the words of an epigraph."""


class QuoteMarks(Translator):
    """The marks and the words, as the HTML writer writes them.

    :cvar km_word: The place of the last word of an epigraph, or `None`
        outside an epigraph.
    :cvar km_spaced: Whether a space comes before the next text.
    """

    km_word: int | None = None
    km_spaced: bool = True

    def visit_block_quote(self, node: nodes.Element) -> None:
        """Open a block quote.

        :param node: The quote.
        """
        if "epigraph" in node["classes"]:
            node["classes"].append("km-quote--epigraph")
            self.km_word, self.km_spaced = -1, True
        node["classes"].append("km-quote")
        super().visit_block_quote(node)

    def depart_block_quote(self, node: nodes.Element) -> None:
        """Close a block quote.

        :param node: The quote.
        """
        super().depart_block_quote(node)
        if "epigraph" in node["classes"]:
            self.km_word = None

    def visit_paragraph(self, node: nodes.paragraph) -> None:
        """Open a paragraph, with a mark if it opens a quote.

        :param node: The paragraph.
        """
        super().visit_paragraph(node)
        self.km_spaced = True
        if node is self.km_marked(node)[0]:
            self.km_write("\u201c")

    def depart_paragraph(self, node: nodes.paragraph) -> None:
        """Close a paragraph, with a mark if it opens a quote.

        :param node: The paragraph.
        """
        if node is self.km_marked(node)[1]:
            self.km_spaced = False
            self.km_write("\u201d")
        super().depart_paragraph(node)

    def visit_attribution(self, node: nodes.Element) -> None:
        """Open the line that names the source of a quote.

        :param node: The line. In an epigraph, its dash is part of the
            first word.
        """
        super().visit_attribution(node)
        dash, _ = self.attribution_formats[self.settings.attribution]
        if self.km_word is None or not self.body[-1].endswith(dash):
            return
        self.km_spaced = True
        if dash:
            self.body[-1] = self.body[-1].removesuffix(dash)
            self.km_write(dash)

    @t.override
    def visit_Text(self, node: nodes.Text) -> None:
        """Write text, with each word of an epigraph in its own span.

        :param node: The text. Literal text is one word.
        """
        if self.km_word is None:
            super().visit_Text(node)
            return
        if self.protect_literal_text:
            start = len(self.body)
            super().visit_Text(node)
            literal = "".join(self.body[start:])
            del self.body[start:]
            self.km_write(literal)
            return
        for part in SPACES.split(node.astext()):
            if part.isspace():
                self.body.append(part)
                self.km_spaced = True
            elif part:
                self.km_write(self.encode(part))

    def km_marked(
        self, node: nodes.paragraph
    ) -> tuple[nodes.Node | None, nodes.Node | None]:
        """Return the paragraphs that open and close the quote.

        :param node: A paragraph. Only a quote that starts with a
            paragraph has marks.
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

    def km_write(self, text: str) -> None:
        """Write a word or a part of it, in a span in an epigraph.

        :param text: The encoded text. Text with no space before it is
            part of the last word.
        """
        if self.km_word is not None:
            self.km_word += self.km_spaced
            self.km_spaced = False
            text = (
                '<span class="km-quote__word"'
                f' style="--km-word: {self.km_word}">{text}</span>'
            )
        self.body.append(text)
