"""\
Kamiki Site
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 10 December 2026

The values of the site and of each page, which the head and the header
of each page read. They are groups of the machinery, so they are always
on::

    kamiki.conf.site.favicons = {
        "ico": "favicons/favicon.ico",
        "svg": "favicons/favicon.svg",
    }
    kamiki.conf.site.logos = {
        "light": "logos/light.svg",
        "dark": "logos/dark.svg",
    }

A page changes its own values in its metadata, above its title::

    :km-page-title: slowtorch.Tensor
    :km-page-robots: noindex, nofollow
"""

import types
import typing as t

from docutils import nodes
from sphinx import addnodes

from kamiki.machinery.config import Config
from kamiki.machinery.config import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Path
from kamiki.machinery.contracts import Text
from kamiki.machinery.events import on

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

ROBOTS: t.Final[tuple[str, ...]] = (
    "all",
    "follow",
    "index",
    "noarchive",
    "nofollow",
    "noindex",
    "none",
    "nosnippet",
)
HIDDEN: t.Final[frozenset[str]] = frozenset(("noindex", "none"))
LEAD: t.Final[str] = "km-text--lead"
LEAST: t.Final[int] = 40
SECTIONS: t.Final[tuple[type[nodes.Element], ...]] = (
    nodes.document,
    nodes.section,
    addnodes.only,
)


class Site(Config):
    """The project and the files of the site.

    :cvar project: The author of the site, else the Sphinx `author`. A
        page without its own author shows this author.
    :cvar favicons: The icons of the site, by kind, each a file in
        `html_static_path`: `manifest` (the web manifest), `ico`, `png`
        (96x96), `svg` and `touch` (the Apple touch icon, 180x180).
    :cvar logos: The logo of the header in each colour mode, `light`
        and `dark`, each a file in `html_static_path`. A site with one
        logo sets `html_logo` instead.
    :cvar logo_size: The height of the logo in pixels.
    """

    project = Mapping(author=Text())
    favicons = Mapping(
        manifest=Path(static=True),
        ico=Path(static=True),
        png=Path(static=True),
        svg=Path(static=True),
        touch=Path(static=True),
    )
    logos = Mapping(
        light=Path(static=True, required=True),
        dark=Path(static=True, required=True),
    )
    logo_size = Number(int, min=8, max=64)

    @rule("logos")
    def single(self) -> str | None:
        """Refuse a pair of logos together with `html_logo`."""
        if self.logos["light"] and self._app.config.html_logo:
            return "expected either logos or html_logo, got both instead"
        return None

    @rule("logo_size")
    def sized(self) -> str | None:
        """Refuse a size for a logo that the site does not have."""
        if self.logo_size and not (
            self.logos["light"] or self._app.config.html_logo
        ):
            return (
                "expected a logo, got none instead; set"
                " kamiki.conf.site.logos or html_logo"
            )
        return None

    @on("config-inited", priority=120)
    def fill(self, _app: Sphinx, config: SphinxConfig) -> None:
        """Give the project the Sphinx `author` when it has no author.

        :param _app: The Sphinx application.
        :param config: The Sphinx configuration. Its default author,
            "Author name not set", is not an author.
        """
        author = config.author
        if self.project["author"] or author == config.values["author"].default:
            return
        self.project = types.MappingProxyType(
            {**self.project, "author": author}
        )


class Page(Config):
    """The values of each page.

    :cvar title: The title of the page in a link preview, when it is
        not the title of the page.
    :cvar description: The description of the page in search results
        and link previews. conf.py gives the description of the site.
    :cvar description_length: The largest number of characters of a
        description that Kamiki takes from the text of the page.
    :cvar robots: What a search engine does with the page, for example
        `noindex, nofollow`. A page with `noindex` or `none` is not in
        the search of the site.
    """

    title = Text(max=120, config=False, metadata=True)
    description = Text(metadata=True)
    description_length = Number(int, min=50, max=300, default=200)
    robots = List(Choice(*ROBOTS), config=False, metadata=True)

    if t.TYPE_CHECKING:
        pagename: str
        doctree: nodes.document | None

    @property
    def summary(self) -> str:
        """Return the description of the page.

        It is the description of `.. meta::`, else
        `:km-page-description:`, else the lead of the page, else the
        description of conf.py, else the first paragraph of 40 or more
        characters that is directly in a section. A text from the page
        is clipped to `description_length`.
        """
        doctree, limit = self.doctree, self.description_length
        if doctree is None:
            return self.description or ""
        for meta in doctree.findall(nodes.meta):
            if meta.get("name") == "description":
                return tidy(meta["content"])
        found = self._app.env.metadata.get(self.pagename, {})
        if self.spec.fields["description"] in found:
            return tidy(self.description)
        return (
            opening(doctree, limit, lambda each: LEAD in each["classes"])
            or tidy(self.description or "")
            or opening(doctree, limit, lambda _: True, LEAST)
        )

    @property
    def author(self) -> str:
        """Return the author of the page, from its `:author:` field."""
        found = self._app.env.metadata.get(self.pagename, {})
        return str(found.get("author", ""))

    @on("doctree-read", priority=310)
    def hide(self, app: Sphinx, _doctree: nodes.document) -> None:
        """Keep a page that is not for search engines out of search.

        :param app: The Sphinx application.
        :param _doctree: The page, just read. Its robots come from
            `:km-page-robots:` or from `.. meta::`.
        """
        found = app.env.metadata[app.env.docname]
        if HIDDEN & set(found.get(self.spec.fields["robots"], ())):
            found["nosearch"] = ""


def tidy(text: str) -> str:
    """Return a text with each run of spaces as one space."""
    return " ".join(text.split())


def clipped(text: str, limit: int) -> str:
    """Return a text of `limit` characters at most, with `...`.

    :param text: The text, on one line.
    :param limit: The largest number of characters, with `...`.
    :return: The text, cut at the last space that fits, or in the first
        word when that word is too long.
    """
    if len(text) <= limit:
        return text
    cut = text[: limit - 3]
    if text[limit - 3] != " ":
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;:.") + "..."


def opening(
    doctree: nodes.document,
    limit: int,
    kept: Callable[[nodes.paragraph], bool],
    least: int = 1,
) -> str:
    """Return the first paragraph of a page that a test keeps.

    :param doctree: The page.
    :param limit: The largest number of characters.
    :param kept: The test of a paragraph.
    :param least: The smallest number of characters.
    :return: The text on one line and clipped, or nothing. A paragraph
        in a note, a table, a tab or a quote does not make sense alone,
        so only a paragraph directly in a section counts.
    """
    for paragraph in doctree.findall(nodes.paragraph):
        if not kept(paragraph) or buried(paragraph):
            continue
        if len(text := tidy(paragraph.astext())) >= least:
            return clipped(text, limit)
    return ""


def buried(node: nodes.Element) -> bool:
    """Return whether a node is not directly in a section."""
    parent = node.parent
    while parent is not None:
        if not isinstance(parent, SECTIONS):
            return True
        parent = parent.parent
    return False
