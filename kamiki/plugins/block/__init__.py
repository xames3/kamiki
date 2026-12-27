"""\
Kamiki Block
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 27 December 2026
Last updated on: 27 December 2026

A card with a title and some content. The full card can be a link to an
address, a page or a label::

    .. block:: The byline directive
        :above: :fa-icon:regular:`heart` Teaching
        :size: small
        :doc: byline

        The author of the page and the date of its last change.

Blocks of one size, one after the other, make a row: three small blocks
or two medium blocks. A large block has a row of its own. On a phone,
and in a column, the blocks go one below the other.
"""

import typing as t

from docutils import nodes
from sphinx.util import docname_join

from kamiki.machinery import Config
from kamiki.machinery import Directive
from kamiki.machinery import Translator
from kamiki.machinery import disallow
from kamiki.machinery import on
from kamiki.machinery import rule
from kamiki.machinery.contracts import SCHEMES
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.directives import is_narrow
from kamiki.machinery.directives import linked_lines
from kamiki.machinery.errors import option
from kamiki.machinery.errors import unknown
from kamiki.machinery.site import Links
from kamiki.machinery.templates import km_directive
from kamiki.machinery.templates import use_of

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx

LARGE: t.Final[str] = "large"
LINKS: t.Final[tuple[str, ...]] = ("target", "doc", "ref")


class km_blocks(nodes.General, nodes.Element):
    """A row of blocks of one size."""


class Block(Directive):
    """The block directive.

    The argument is the title. The title, `above`, `below` and `footer`
    take roles.

    Options::

        - `above`: The small text above the title.
        - `below`: The grey text below the title.
        - `footer`: The text at the bottom.
        - `size`: The width in a row: `small` for three blocks,
          `medium` for two or `large` for one.
        - `target`: An address. The full block is a link to it.
        - `doc`: A page, as the role `doc` takes it. The full block is
          a link to it.
        - `ref`: A label, as the role `ref` takes it. The full block is
          a link to it.
        - `class`: More classes for the block.
        - `name`: A name for links.
    """

    has_content = True
    disallows = "block"
    title = Line(argument=True)
    above = Line()
    below = Line()
    footer = Line()
    size = Choice("small", "medium", LARGE, default=LARGE)
    target = Url(schemes=SCHEMES, paths=True)
    doc = Text()
    ref = Text()

    @rule(*LINKS)
    def goes_to_one_place(self) -> str | None:
        """Refuse a second link."""
        found = [option(name) for name in LINKS if getattr(self, name)]
        if len(found) < 2:
            return None
        return f"expected no {found[1]} with it, got one instead"

    @rule("doc")
    def goes_to_a_page(self) -> str | None:
        """Refuse a page that doesn't exist."""
        pages = self.env.found_docs
        if not self.doc or self.page_name in pages:
            return None
        return unknown("a page of the site", self.doc, pages, str, "")

    @rule(*LINKS)
    def has_no_link_in_a_link(self) -> str | None:
        """Refuse a link in the texts of a block that links."""
        name = next(linked_lines(self._node), "")
        if name and self.block_that_links():
            at = name if name in self.spec.options else ""
            where = f"{option(at)} " if at else ""
            self.fail(f"{where}expected no link in it, got one instead", at)
        return None

    @disallow("columns")
    def block_that_shares_its_row(self) -> bool:
        """Return whether another block can be next to it."""
        return bool(self.size != LARGE)

    @disallow("clickable")
    def block_that_links(self) -> bool:
        """Return whether the full block is a link."""
        return any(getattr(self, name) for name in LINKS)

    @property
    def modifiers(self) -> list[str]:
        """Return the modifiers of the block."""
        found = [] if self.size == LARGE else [f"size-{self.size}"]
        return [*found, "link"] if self.block_that_links() else found

    @property
    def page_name(self) -> str:
        """Return the page of `doc`, from the root of the site."""
        return docname_join(self.pagename, self.doc) if self.doc else ""

    @property
    def url(self) -> str:
        """Return where the block goes, or nothing for no link.

        :raises KamikiError: For a label that no page has.
        """
        if self.target:
            return str(self.target)
        name, anchor = self.page_name, ""
        if self.ref:
            labels = self.env.domains.standard_domain.anonlabels
            label = nodes.fully_normalize_name(self.ref)
            if label not in labels:
                message = unknown("a known label", self.ref, labels, str, "")
                self.fail(f"{option('ref')} {message}", "ref")
            name, label = labels[label]
            anchor = f"#{label}" if label else ""
        if not name or (anchor and name == self.pagename):
            return anchor
        builder = self._app.builder
        return f"{builder.get_relative_uri(self.pagename, name)}{anchor}"

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return bool(self.target) and Links.current.opens(self.target)


class Blocks(Config):
    """The rows of blocks."""

    @on("doctree-read", priority=400)
    def make_rows(self, app: Sphinx, doctree: nodes.document) -> None:
        """Put blocks of one size, one after the other, in a row.

        A label or a comment can stand between two blocks. This runs
        after the check of the nesting rules.

        :param app: The Sphinx application.
        :param doctree: The page that Sphinx just read.
        """
        for node in list(doctree.findall(km_directive)):
            use = use_of(node, app.env.docname, doctree)
            if not isinstance(use, Block) or is_narrow(node):
                continue
            row = row_before(node)
            if use.size != LARGE and row and row["size"] == use.size:
                node.parent.remove(node)
            else:
                row = km_blocks(size=use.size)
                node.parent[node.parent.index(node)] = row
            row += node


class BlockRows(Translator):
    """The row of blocks, as the HTML writer writes it."""

    def visit_km_blocks(self, node: km_blocks) -> None:
        """Open a row.

        :param node: The row.
        """
        names = str(Blocks.current.bem)
        self.body.append(self.starttag(node, "div", "", CLASS=names))

    def depart_km_blocks(self, _node: km_blocks) -> None:
        """Close a row.

        :param _node: The row.
        """
        self.body.append("</div>\n")


def row_before(node: nodes.Element) -> km_blocks | None:
    """Return the row directly before a node.

    :param node: The node of a block.
    :return: The row, or `None` when something else is before it.
    """
    before = node.parent.children[: node.parent.index(node)]
    for each in reversed(before):
        if not isinstance(each, nodes.Invisible):
            return each if isinstance(each, km_blocks) else None
    return None
