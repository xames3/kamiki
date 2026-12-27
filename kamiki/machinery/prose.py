"""\
Kamiki Prose
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The text of each page, as the HTML writer writes it. A table goes in a
box of its own, so a wide table scrolls and the page doesn't. A long
literal can wrap. A topic and a sidebar are part of the text, not
landmarks. A toctree with nothing to show leaves no gap, and its
caption has a heading level. An image loads when it's near the window,
and it's as wide as its container if it has no size. A link to another
host opens in a new tab. `Prose` also has the name that a screen reader
gives to a table or a code block that scrolls.

These parts are always on. A plugin or a site changes one with a part
of its own, which runs before them, as the heading plugin does::

    class HeadingTexts(Translator):
        def visit_title(self, node):
            if texts := self.km_texts(node):
                self.km_write_text(texts, "above")
            super().visit_title(node)
"""

import re
import typing as t

from docutils import nodes
from sphinx import addnodes
from sphinx.util.images import get_image_size

from kamiki.machinery.config import Config
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.site import REL
from kamiki.machinery.site import Links
from kamiki.machinery.templates import N_
from kamiki.machinery.translators import Translator

LONG: t.Final[int] = 20
ASIDE: t.Final[re.Pattern[str]] = re.compile(r"\A(</?)aside\b")
HEADING: t.Final[str] = ' role="heading"'
SIZED: t.Final[str] = "km-image--sized"
SIZES: t.Final[tuple[str, ...]] = ("width", "height", "scale")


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
        """Open a literal, which can wrap if it's long.

        :param node: The literal. One of `LONG` characters fits the
            smallest phone.
        """
        if len(node.astext()) > LONG:
            node["classes"].append("km-literal--long")
        super().visit_literal(node)

    def visit_reference(self, node: nodes.Element) -> None:
        """Open a link, in a new tab if it goes to another host.

        :param node: The link.
        """
        url = node.get("refuri", "")
        if not node.get("internal") and Links.current.opens(url):
            node["target"] = "_blank"
            node["rel"] = REL
        super().visit_reference(node)

    def visit_image(self, node: nodes.image) -> None:
        """Write an image, which loads when it's near the window.

        :param node: The image. With no size it's as wide as its
            container. `:loading: link` loads it with the page.
        :raises KamikiError: For an image with no `alt`.
        """
        outer = around(node)
        if "alt" not in node:
            kind = "figure" if isinstance(outer, nodes.figure) else "image"
            raise KamikiError(
                f"{kind}: expected :alt: with a text, or an empty :alt: for a"
                " picture that only decorates, got none instead",
                node.source or "",
                node.line or 0,
            )
        node["classes"].append("km-image")
        if any(name in node for name in SIZES):
            node["classes"].append(SIZED)
            if isinstance(outer, nodes.TextElement):
                node["classes"].append("km-image--inline")
        for name in SIZES[:2]:
            if name in node:
                node[name] = node[name].removesuffix("px").strip()
        given = all(name in node for name in SIZES[:2])
        if not given and node["uri"] in self.builder.images:
            node["km_size"] = get_image_size(self.builder.srcdir / node["uri"])
        if self.image_loading == "link":
            self.image_loading = "lazy"
        super().visit_image(node)

    def image_size(self, node: nodes.image) -> t.Any:
        """Return the size of an image, so the page keeps its space.

        :param node: The image. The author gives a size, one side of it
            or none, and the real size of a local file gives the rest.
        :return: The attributes of the size.
        """
        size = t.cast("dict[str, str]", super().image_size(node))
        wide, high = size.get("width"), size.get("height")
        real = node.get("km_size")
        if wide and high:
            if not real:
                size["style"] = f"aspect-ratio: {wide} / {high};"
        elif real:
            width, height = real
            if wide:
                size["height"] = f"{round(int(wide) * height / width)}"
            elif high:
                size["width"] = f"{round(int(high) * width / height)}"
            else:
                size |= {"width": f"{width}", "height": f"{height}"}
                if size.get("style", "").startswith("height"):
                    size["style"] = f"width: auto; {size['style']}"
        return size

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
        :raises nodes.SkipNode: For a toctree with nothing to show.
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


def around(node: nodes.image) -> nodes.Element:
    """Return what holds an image, for example its figure.

    :param node: The image.
    :return: The node around the image, or around its link.
    """
    outer: nodes.Element = node.parent
    if isinstance(outer, nodes.reference):
        outer = outer.parent
    return outer
