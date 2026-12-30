"""\
Kamiki Github
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 29 December 2026
Last updated on: 29 December 2026

A card that links to a repository on GitHub, with its stars and its
forks::

    .. github:: xames3/slowtorch

        A subset of core PyTorch features re-built in pure Python.

The text is optional. The browser of the reader asks GitHub for the two
counts when the card comes into view, so they're always current and a
build needs no network. Without an answer or a script, the card shows
no counts.

A site hides a count on each card. A card that hides the two asks
GitHub for nothing::

    kamiki.conf.github.hide = ["stars", "forks"]
"""

import re
import typing as t

from docutils import nodes

from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.directives import Moving
from kamiki.machinery.directives import contents
from kamiki.machinery.site import Links

if t.TYPE_CHECKING:
    from kamiki.machinery.errors import Form

HOST: t.Final[str] = "https://github.com/"
NAME: t.Final[Text] = Text(
    pattern=re.compile(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}"
        r"/(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}(?<!\.git)"
    ),
    what="a repository",
    example="xames3/slowtorch",
)


class Repository(Url):
    """The address of a repository, from its owner and its name."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the owner and the name."""
        return super().check(f"{HOST}{NAME.check(value, form)}", form)


class Github(Moving):
    """The github directive.

    The argument is the owner and the name of the repository, with a
    slash between them. The content is one paragraph, or nothing.

    Options::

        - `hide`: The counts that don't show: `stars`, `forks` or the
          two, with a comma between them.
        - `speed`: How quick the counts come in, relative to the site:
          `0.25`, `0.5`, `0.75`, `1`, `1.5`, `2`, `3` or `4`. 2 is two
          times as quick.
        - `reduced-motion`: Whether each reader gets the form for less
          motion. A reader who asks for less motion always gets it.
        - `class`: More classes for the card.
        - `name`: A name for links.
    """

    has_content = True
    empty = True
    allowed_in = ("page", "accordion", "carousel", "column", "tab")
    allows = "paragraph"
    url = Repository(argument=True)
    hide = List(Choice("stars", "forks"), default=(), config=True)
    icons = {
        "mark": "fa-brands fa-github",
        "stars": "fa-solid fa-star",
        "forks": "fa-solid fa-code-fork",
    }

    @rule("url")
    def has_one_paragraph(self) -> str | None:
        """Refuse a second paragraph."""
        found = [
            each
            for each in contents(self._node)
            if isinstance(each, nodes.paragraph)
        ]
        if len(found) < 2:
            return None
        return f"expected one paragraph in it, got {len(found)} instead"

    @property
    def repository(self) -> str:
        """Return the owner and the name of the repository."""
        return str(self.url).removeprefix(HOST)

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return Links.current.opens(self.url)
