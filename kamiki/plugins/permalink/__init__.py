"""\
Kamiki Permalink
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 24 December 2026

The link of each heading, caption and table, with no pilcrow. The
title of a page has none. A click on the link, or on the text of its
heading, copies the address of that part, and the page stays where it
is. A site turns the copy off, so that a click leads to the part::

    kamiki.conf.permalink.copy = False

A site that sets `html_permalinks_icon` keeps its icon in each link.
Without the script, each link leads to its part.
"""

import typing as t

from docutils import nodes

from kamiki.machinery import N_
from kamiki.machinery import Config
from kamiki.machinery import Translator
from kamiki.machinery.contracts import Switch

PILCROW: t.Final[frozenset[str]] = frozenset(("", "\u00b6"))


class Permalink(Config):
    """The link of each heading.

    :cvar copy: Whether a click copies the address of the part. Else it
        leads to the part.
    """

    copy = Switch(default=True)
    strings = {
        "copy": N_("Copy link"),
        "copied": N_("Copied"),
        "failed": N_("Copy failed"),
    }


class PermalinkAnchors(Translator):
    """The links of the headings, as the HTML writer writes them."""

    def add_permalink_ref(self, node: nodes.Element, title: str) -> None:
        """Write the link of a heading, a caption or a table.

        :param node: The part whose first id the link points at.
        :param title: The title that Sphinx gives the link.
        """
        if not (
            node["ids"]
            and self.config.html_permalinks
            and self.builder.add_permalinks
        ):
            return
        if isinstance(node.parent, nodes.document) and node is next(
            node.parent.findall(nodes.section), None
        ):
            return
        icon = self.config.html_permalinks_icon
        if icon.strip() in PILCROW:
            icon = ""
        copy = " data-km-copy" if Permalink.current.copy else ""
        self.body.append(
            f'<a class="headerlink" href="#{node["ids"][0]}"'
            f' title="{title}"{copy}>{icon}</a>'
        )

    def section_title_tags(self, node: nodes.Element) -> tuple[str, str]:
        """Open and close a section title.

        When a click on the title copies, the title has no link to the
        contents.

        :param node: The title of the section.
        :return: The markup that opens it and the markup that closes
            it.
        """
        if not (Permalink.current.copy and node.hasattr("refid")):
            return super().section_title_tags(node)
        refid = node["refid"]
        del node["refid"]
        tags = super().section_title_tags(node)
        node["refid"] = refid
        return tags
