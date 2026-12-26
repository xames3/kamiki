"""\
Kamiki Code
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The copy button of a code block and the language icon of its caption. A
site turns each one off, or changes the icon of a language::

    kamiki.conf.code.copy = False
    kamiki.conf.code.language = False
    kamiki.conf.icons.languages = {"python": "fa-solid fa-code"}

The icon is that of the language, else that of the file name in the
caption, else a plain file. A site that loads `sphinx_copybutton` gets
the buttons of that extension and none from Kamiki. Without the script,
a code block has no button.
"""

import html
import typing as t

from docutils import nodes
from sphinx.locale import _

from kamiki.machinery import N_
from kamiki.machinery import Config
from kamiki.machinery import Translator
from kamiki.machinery.contracts import Switch
from kamiki.machinery.icons import Icons
from kamiki.machinery.icons import km_glyph

END: t.Final[str] = "</div>\n</div>\n"


class Code(Config):
    """The parts of a code block.

    :cvar copy: Whether a code block has the button that copies it.
    :cvar language: Whether a caption has the icon of the language.
    """

    copy = Switch(default=True)
    language = Switch(default=True)
    icons = {"copy": "clipboard", "copied": "check"}
    strings = {"copied": N_("Copied"), "failed": N_("Copy failed")}


class CodeParts(Translator):
    """The parts of a code block, as the HTML writer writes them."""

    def visit_literal_block(self, node: nodes.literal_block) -> None:
        """Write a code block with its copy button.

        :param node: The code block.
        :raises nodes.SkipNode: When Sphinx wrote the full block.
        """
        try:
            super().visit_literal_block(node)
        except nodes.SkipNode:
            if (
                Code.current.copy
                and "sphinx_copybutton" not in self.config.extensions
                and self.body[-1].endswith(END)
            ):
                block = self.body[-1].removesuffix(END)
                self.body[-1] = f"{block}{self.km_button()}{END}"
            raise

    def visit_caption(self, node: nodes.caption) -> None:
        """Open a caption, with the language icon of a code block.

        :param node: The caption. One that starts with an icon of its
            own gets no other icon.
        """
        super().visit_caption(node)
        parent = node.parent
        if not (
            Code.current.language
            and isinstance(parent, nodes.container)
            and parent.get("literal_block")
            and not isinstance(node[0], km_glyph)
        ):
            return
        block = next(parent.findall(nodes.literal_block))
        icon = Icons.current.language(
            block.get("language", ""), node.astext().strip()
        )
        self.body.append(
            f'<i class="{icon} {Code.current.bem.icon}"'
            ' aria-hidden="true"></i>'
        )

    def km_button(self) -> str:
        """Return the copy button, with an icon for each state.

        :return: The markup of the button.
        """
        bem = Code.current.bem
        drawn = vars(Code.current.icons)
        icons = "".join(
            f'<i class="{drawn[state]} {bem.mark(state)}"'
            ' aria-hidden="true"></i>'
            for state in ("copy", "copied")
        )
        label = html.escape(_("Copy the code"))
        return (
            f'<button type="button" class="{bem.copy}"'
            f' aria-label="{label}">{icons}</button>'
        )
