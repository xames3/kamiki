"""\
Kamiki Figure
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 22 December 2026
Last updated on: 26 December 2026

The effects of a picture. A grey picture shows its colours on hover,
with the focus of the keyboard and on a tap. A picture with a zoom
grows a little in its frame on hover and with the focus::

    .. figure:: images/landscape.jpg
        :alt: The author in a black suit
        :figclass: km-figure--greyscale km-figure--zoom

        Both effects, with a caption.

An image with no caption takes the same names in its `:class:`. A name
that starts with `km-figure` and isn't an effect stops the build.
"""

import typing as t

from docutils import nodes

from kamiki.machinery import Config
from kamiki.machinery import Translator
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import one_of
from kamiki.machinery.errors import option_line
from kamiki.machinery.prose import SIZED

ZOOM: t.Final[str] = "zoom"
EFFECTS: t.Final[tuple[str, ...]] = ("greyscale", ZOOM)


class Figure(Config):
    """The effects of a picture."""


class FigureEffects(Translator):
    """The effects, as the HTML writer writes them."""

    def visit_figure(self, node: nodes.figure) -> None:
        """Open a figure, with its effects checked.

        :param node: The figure.
        """
        self.km_check(node, "figure", "figclass")
        super().visit_figure(node)

    def visit_image(self, node: nodes.image) -> None:
        """Write an image, in a frame if it has a zoom.

        :param node: The image. The frame takes its place on the page,
            so it takes the classes and the side of the image too.
        """
        outer = node.parent
        if isinstance(outer, nodes.reference):
            outer = outer.parent
        framed = isinstance(outer, nodes.figure)
        self.km_check(node, "figure" if framed else "image", "class")
        bem = Figure.current.bem
        zoom = f"{bem}--{ZOOM}"
        if zoom not in node["classes"] and not (
            framed and zoom in outer["classes"]
        ):
            super().visit_image(node)
            return
        given, node["classes"] = node["classes"], []
        if side := node.attributes.pop("align", None):
            given.append(f"align-{side}")
        start = len(self.body)
        super().visit_image(node)
        names = [str(bem.clip), *node["classes"], *given]
        if SIZED in names:
            names.append(f"{bem.clip}--sized")
        self.body.insert(
            start,
            f'<span class="{" ".join(names)}"><span class="{bem.scale}">',
        )
        self.body.append("</span></span>")

    def km_check(self, node: nodes.Element, kind: str, option: str) -> None:
        """Check the effects of a figure or an image.

        :param node: The figure or the image.
        :param kind: The directive, as the message names it.
        :param option: The option that has the classes.
        :raises KamikiError: For a name that isn't an effect.
        """
        block = str(Figure.current.bem)
        effects = [f"{block}--{each}" for each in EFFECTS]
        for name in node["classes"]:
            if name.startswith(block) and name not in effects:
                file, line = node.source or "", node.line or 0
                raise KamikiError(
                    f"{kind}: {one_of(effects, name, str)}",
                    file,
                    option_line(file, line, option),
                )
