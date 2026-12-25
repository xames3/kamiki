"""\
Kamiki Heading
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 24 December 2026

The texts around a section title. A small text stands above the title
and a grey text below it. The directive comes directly after the title,
and each option takes text with roles::

    ---------------------
    Love for open source.
    ---------------------

    .. heading::
        :above: Build and share
        :below: I share my **struggles** and my **achievements**.

The title and its texts are one group, so a link to the section shows
all of them. In each other place the directive stops the build. The
text below the title of a page is its lead, `km-text--lead`.
"""

import typing as t

from docutils import nodes

from kamiki.machinery import Directive
from kamiki.machinery import Translator
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import either
from kamiki.machinery.errors import option
from kamiki.machinery.site import LEAD

BETWEEN: t.Final[tuple[type[nodes.Node], ...]] = (
    nodes.comment,
    nodes.substitution_definition,
    nodes.target,
)


class km_heading(nodes.General, nodes.Element):
    """The texts of a title, which stand after it in the section."""


class Heading(Directive):
    """The texts around a section title.

    Options::

        - `above`: The small text above the title.
        - `below`: The grey text below the title.
        - `class`: More classes for the group.
        - `name`: A name for links.
    """

    above = Text()
    below = Text()

    def run(self) -> list[nodes.Node]:
        """Give the node of the texts, and what docutils tells of them.

        :return: The node, then the messages.
        :raises KamikiError: For a use that isn't directly after a
            section title, or that has no text.
        """
        if got := self.found():
            self.fail(f"expected a section title directly above, got {got}")
        node = km_heading(classes=self.options.get("class", []))
        self.set_source_info(node)
        messages: list[nodes.Node] = []
        for name in self.spec.options:
            if name not in self.options:
                continue
            texts, more = self.parse_inline(
                getattr(self, name), lineno=self.lineno
            )
            text = nodes.paragraph(
                getattr(self, name),
                "",
                *texts,
                classes=[str(getattr(self.bem, name))],
            )
            self.set_source_info(text)
            node += text
            messages += more
        if not len(node):
            names = either([*self.spec.options], option)
            self.fail(f"expected {names}, got none instead")
        self.add_name(node)
        return [node, *messages]

    def found(self) -> str:
        """Return what is above the directive, if it's no title.

        :return: For example `a paragraph instead`, or nothing after a
            section title. A comment, a target or a substitution can
            stand between the two.
        """
        parent = self.state.parent
        above = [each for each in parent if not isinstance(each, BETWEEN)]
        last = above[-1] if above else parent
        if not isinstance(last, nodes.title):
            if isinstance(last, nodes.document):
                return "none instead"
            name = last.get("km_name", last.tagname.removeprefix("km_"))
            name = name.replace("_", " ")
            return f"{'an' if name[0] in 'aeiou' else 'a'} {name} instead"
        if isinstance(parent.parent, nodes.document):
            return (
                "the title of the page instead; write the text below it with"
                f" .. rst-class:: {LEAD}"
            )
        if isinstance(parent, nodes.section):
            return ""
        return "the title of a box instead"


class HeadingTexts(Translator):
    """The group of a title, as the HTML writer writes it."""

    def visit_title(self, node: nodes.title) -> None:
        """Open a title, with the text above it.

        :param node: The title.
        """
        if texts := self.km_texts(node):
            self.body.append(
                self.starttag(texts, "hgroup", CLASS=str(Heading.spec.bem))
            )
            self.km_write_text(texts, "above")
        super().visit_title(node)

    def visit_km_heading(self, node: km_heading) -> None:
        """Write the text below a title, and close the group.

        :param node: The texts of the title.
        :raises nodes.SkipNode: Always, as the texts are complete.
        """
        self.km_write_text(node, "below")
        self.body.append("</hgroup>\n")
        raise nodes.SkipNode

    def km_write_text(self, texts: km_heading, name: str) -> None:
        """Write one of the texts, if the title has it.

        :param texts: The texts of the title.
        :param name: `above` or `below`.
        """
        element = str(getattr(Heading.spec.bem, name))
        for text in texts.findall(nodes.paragraph):
            if element in text["classes"]:
                text.walkabout(self)

    def km_texts(self, node: nodes.title) -> km_heading | None:
        """Return the texts of a title, if it has them.

        :param node: The title.
        :return: The node of the texts, or `None`.
        """
        return next(
            (each for each in node.parent if isinstance(each, km_heading)),
            None,
        )
