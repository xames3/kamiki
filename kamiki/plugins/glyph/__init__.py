"""\
Kamiki Glyph
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 23 December 2026
Last updated on: 26 December 2026

A Font Awesome icon in the text. The name of the role gives a style, a
family or a family and one of its styles. Sizes, animations and tones
can come after the name of the icon::

    :fa-icon:`headphones`
    :fa-icon:brands:`youtube`
    :fa-icon:sharp:light:`house`
    :fa-icon:solid:`heart fa-beat km-tone--red`

A role with no style draws in `kamiki.conf.icons.style`. A site with no
kit gets the nearest icon of Font Awesome Free.

An icon that starts or ends a line has a gap of `--km-glyph-gap` to its
text. An icon in a sentence keeps the spaces around it. The title of a
page shows its icon in the dropdowns of the header and in the sidebar,
but not in the page itself.
"""

import re
import typing as t

from docutils import nodes

from kamiki.machinery import Role
from kamiki.machinery import Translator
from kamiki.machinery import on
from kamiki.machinery.contracts import CLASSIC
from kamiki.machinery.contracts import FAMILY_STYLES
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Icon
from kamiki.machinery.errors import one_of
from kamiki.machinery.icons import Icons

if t.TYPE_CHECKING:
    from docutils.nodes import document
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

    from kamiki.machinery.errors import Form

WORD: t.Final[re.Pattern[str]] = re.compile(r"\w")
STYLES: t.Final[tuple[str, ...]] = (
    *CLASSIC,
    "brands",
    *(
        name
        for family, styles in FAMILY_STYLES.items()
        for name in (family, *(f"{family}:{style}" for style in styles))
    ),
)


class km_glyph(nodes.inline):
    """An icon, which the stylesheet draws in an empty span."""


class IconStyle(Choice):
    """A style, a family or a family and one of its styles."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the style. A wrong style shows those of its family."""
        family = str(value).partition(":")[0]
        own = [name for name in self.choices if name.startswith(f"{family}:")]
        if own and value not in self.choices:
            raise ValueError(one_of(own, value, form))
        return super().check(value, form)


class Glyph(Role):
    """The fa-icon role.

    Options::

        - `class`: More classes for the icon.
    """

    role = "fa-icon"
    block = "glyph"
    style = IconStyle(*STYLES, domain=True)

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Give the node of the icon.

        :return: The icon, and no messages.
        :raises KamikiError: For an icon that isn't correct, or that
            the site can't draw.
        """
        look = [f"fa-{each}" for each in (self.style or "").split(":") if each]
        name = f"fa-{self.text.removeprefix('fa-')}"
        try:
            icon = Icon().parse(" ".join((*look, name)))
            drawn = Icons.current.draw(icon)
        except ValueError as error:
            self.fail(str(error))
        more = self.options.get("classes", [])
        node = km_glyph(
            self.rawtext,
            km_bem=self.bem,
            classes=[*drawn.split(), str(self.bem), *more],
        )
        self.set_source_info(node)
        return [node], []

    @on("config-inited")
    def name_node(self, app: Sphinx, _config: SphinxConfig) -> None:
        """Name the node to Sphinx, so a title can have an icon.

        :param app: The Sphinx application.
        :param _config: The Sphinx configuration.
        """
        app.add_node(km_glyph)

    @on("doctree-read", priority=400)
    def space(self, _app: Sphinx, doctree: document) -> None:
        """Mark the icons that start or end a line.

        It runs before Sphinx collects the titles, so the header and
        the sidebar get the marks too.

        :param _app: The Sphinx application.
        :param doctree: The page, just read.
        """
        lines: dict[int, nodes.Element] = {}
        for glyph in doctree.findall(km_glyph):
            line: nodes.Element = glyph.parent
            while isinstance(line, nodes.Inline):
                line = line.parent
            lines[id(line)] = line
        for line in lines.values():
            mark_edges(line)


class Glyphs(Translator):
    """The icons, as the HTML writer writes them."""

    def visit_km_glyph(self, node: km_glyph) -> None:
        """Open the span of an icon, which a screen reader skips.

        :param node: The icon.
        """
        hidden: dict[str, t.Any] = {"aria-hidden": "true"}
        self.body.append(self.starttag(node, "span", "", **hidden))

    def depart_km_glyph(self, _node: km_glyph) -> None:
        """Close the span of an icon.

        :param _node: The icon.
        """
        self.body.append("</span>")


def mark_edges(line: nodes.Element) -> None:
    """Mark the icons before the first word and after the last one.

    The space between a marked icon and its text goes, as the
    stylesheet gives the gap. A line with no words has no marks.

    :param line: The nearest node above the icons that isn't inline.
    """
    order = [
        each
        for each in line.findall()
        if isinstance(each, nodes.Text | km_glyph)
    ]
    words = [
        at
        for at, each in enumerate(order)
        if isinstance(each, nodes.Text) and WORD.search(each)
    ]
    if not words:
        return
    for at, glyph in enumerate(order):
        if isinstance(glyph, nodes.Text) or words[0] < at < words[-1]:
            continue
        edge, beside, trim = "suffix", at - 1, str.rstrip
        if at < words[0]:
            edge, beside, trim = "prefix", at + 1, str.lstrip
        glyph["classes"].append(f"{glyph['km_bem']}--{edge}")
        if isinstance(text := order[beside], nodes.Text):
            order[beside] = trimmed = nodes.Text(trim(text))
            siblings = text.parent.children
            place = next(
                index for index, each in enumerate(siblings) if each is text
            )
            text.parent[place] = trimmed
