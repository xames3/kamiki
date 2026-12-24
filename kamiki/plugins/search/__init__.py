"""\
Kamiki Search
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 12 December 2026
Last updated on: 24 December 2026

The search box in the header and in the sidebar, Cmd/Ctrl+K and the
search page. The box sends its words to the search page, where the
search of Sphinx finds them. A site hides the box on each page::

    kamiki.conf.search.hide = True

A page hides it above its title::

    :km-search-hide:

The search page and its link in the head stay, so a reader can still
search the site. A site turns all of it off with
`kamiki.conf.plugins.disabled = ["search"]`, and Sphinx then writes
its own plain search page.

After a click on a search result, a link at the top right of the page
hides the search matches. Escape hides them too.
"""

import typing as t

from kamiki.machinery import Config
from kamiki.machinery.contracts import Switch
from kamiki.machinery.events import on

if t.TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx


class Search(Config):
    """The search box, Cmd/Ctrl+K and the search page.

    :cvar hide: Whether the search box and Cmd/Ctrl+K are off on each
        page, or on one page with `:km-search-hide:`.
    """

    hide = Switch(default=False, metadata=True)
    icons = {"submit": "magnifying-glass"}
    free = {"magnifying-glass": "fa-solid fa-magnifying-glass"}

    @on("html-page-context", html=True)
    def results(
        self,
        _app: Sphinx,
        pagename: str,
        _templatename: str,
        _context: dict[str, t.Any],
        _doctree: nodes.document | None,
    ) -> str | None:
        """Write the search page with the template of this plugin.

        :param _app: The Sphinx application.
        :param pagename: The page that is written.
        :param _templatename: The template that Sphinx picked.
        :param _context: The values of the page.
        :param _doctree: The page, or nothing for the search page.
        :return: The template of the search page, else nothing.
        """
        return "search/page.html.jinja" if pagename == "search" else None
