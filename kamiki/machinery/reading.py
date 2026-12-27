"""\
Kamiki Reading
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 19 December 2026
Last updated on: 27 December 2026

The reading time of each page. The machinery counts the words of each
page one time, when Sphinx reads it. Only the words of paragraphs
count: code blocks, tables, the lists of a toctree and the contents box
don't. Of a directive that shows one part at a time, such as tabs, only
the longest part counts. Kamiki divides the words by `reading.speed`
and rounds the minutes up::

    kamiki.conf.reading.speed = 200

Templates read `kamiki.reading.minutes`. Python code reads the minutes
of each page::

    Reading.current.time("docs/slowtorch/tensor")
"""

import math
import typing as t

from docutils import nodes
from sphinx import addnodes

from kamiki.machinery.config import Config
from kamiki.machinery.contracts import Number
from kamiki.machinery.directives import contents
from kamiki.machinery.directives import spec_of
from kamiki.machinery.events import on
from kamiki.machinery.templates import km_directive

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx

WORDS: t.Final[str] = "km-reading-words"
SKIPPED: t.Final[tuple[type[nodes.Node], ...]] = (
    addnodes.toctree,
    nodes.comment,
    nodes.literal_block,
    nodes.raw,
    nodes.table,
)
CONTENTS: t.Final[str] = "contents"


class Reading(Config):
    """The reading time of each page.

    :cvar speed: The words that a reader reads in one minute, from 100
        to 350.
    """

    speed = Number(int, min=100, max=350, default=238)

    @on("doctree-read", priority=340)
    def count(self, app: Sphinx, doctree: nodes.document) -> None:
        """Keep the words of the paragraphs of a page.

        :param app: The Sphinx application.
        :param doctree: The page that Sphinx just read.
        """
        app.env.metadata[app.env.docname][WORDS] = words(doctree)

    def time(self, pagename: str) -> int:
        """Return the minutes that a page takes to read, rounded up.

        :param pagename: The page, for example `docs/slowtorch/tensor`.
        :return: The minutes, or 0 for a page that Sphinx makes, for
            example the search page.
        """
        found = self._app.env.metadata.get(pagename, {})
        count: int = found.get(WORDS, 0)
        speed: int = self.speed
        return math.ceil(count / speed)

    @property
    def minutes(self) -> int:
        """Return the minutes that the page takes to read."""
        return self.time(self.pagename)


def words(node: nodes.Node) -> int:
    """Return the words of the paragraphs in a node.

    :param node: The node.
    :return: The words, without the words of a node of `SKIPPED` or of
        the contents box.
    """
    if isinstance(node, SKIPPED) or (
        isinstance(node, nodes.topic) and CONTENTS in node["classes"]
    ):
        return 0
    if isinstance(node, nodes.paragraph):
        return len(node.astext().split())
    if not isinstance(node, nodes.Element):
        return 0
    if isinstance(node, km_directive) and spec_of(node).single:
        return max(map(words, contents(node)), default=0)
    return sum(words(child) for child in node.children)
