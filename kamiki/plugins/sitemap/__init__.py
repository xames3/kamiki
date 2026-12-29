"""\
Kamiki Sitemap
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 17 December 2026
Last updated on: 29 December 2026

`sitemap.xml` and `robots.txt` for search engines, written in the
output folder after each build. The sitemap has the full address of
each page and the day of its last change. It needs the address of the
site in conf.py::

    html_baseurl = "https://xa.mes3.dev/docs/kamiki/"

A site with no address turns the plugin off::

    kamiki.conf.plugins.disabled = ["sitemap"]

A page with `noindex` or `none` in its robots isn't in the sitemap. A
`robots.txt` of the site in `html_extra_path` stays, and Kamiki writes
only the sitemap.
"""

import os.path as p
import typing as t
from html import escape
from urllib.parse import quote
from urllib.parse import unquote

from kamiki.machinery import Config
from kamiki.machinery import on
from kamiki.machinery.config import conf_path
from kamiki.machinery.config import line_of
from kamiki.machinery.dates import Dates
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.plugins import mark
from kamiki.machinery.plugins import off
from kamiki.machinery.plugins import plugin_names
from kamiki.machinery.site import Page

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig


class Sitemap(Config):
    """The sitemap and `robots.txt` of the site."""

    files = ("sitemap.xml", "robots.txt")

    @on("config-inited")
    def based(self, app: Sphinx, config: SphinxConfig) -> None:
        """Stop the build when the site has no address.

        :param app: The Sphinx application.
        :param config: The Sphinx configuration.
        :raises KamikiError: For no `html_baseurl`.
        """
        if config["html_baseurl"]:
            return
        name = plugin_names[self.spec.group]
        conf_py = conf_path(app)
        line = (
            0
            if "html_baseurl" in config.overrides
            else line_of(conf_py, "html_baseurl")
        )
        raise KamikiError(
            f"plugin {name!r}: expected html_baseurl such as"
            " 'https://xa.mes3.dev/', got nothing instead. Set html_baseurl or"
            f" {off(name)}",
            *((conf_py, line) if line else ()),
        )

    @on("build-finished", html=True)
    def write(self, app: Sphinx, exception: Exception | None) -> None:
        """Write `sitemap.xml`, and `robots.txt` if the site has none.

        :param app: The Sphinx application.
        :param exception: What stopped the build, or `None`.
        """
        if exception:
            return
        home = app.config["html_baseurl"].rstrip("/") + "/"
        first = mark(self.spec.group)
        save(
            p.join(app.outdir, "sitemap.xml"),
            '<?xml version="1.0" encoding="UTF-8"?>',
            f"<!-- {first} -->",
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *urls(app, home),
            "</urlset>",
        )
        if not kept(app):
            save(
                p.join(app.outdir, "robots.txt"),
                f"# {first}",
                "User-agent: *",
                "Disallow:",
                "",
                f"Sitemap: {home}sitemap.xml",
            )


def urls(app: Sphinx, home: str) -> list[str]:
    """Return the `<url>` line of each page for search engines.

    :param app: The Sphinx application.
    :param home: The address of the site, with a `/` at the end.
    :return: The lines, in the order of the page names.
    """
    lines: list[str] = []
    for pagename in sorted(app.env.found_docs):
        if Page.current.hidden(pagename):
            continue
        uri = quote(unquote(app.builder.get_target_uri(pagename)))
        day = Dates.current.day(pagename)
        lastmod = f"<lastmod>{day.isoformat()}</lastmod>" if day else ""
        lines.append(f"  <url><loc>{escape(home + uri)}</loc>{lastmod}</url>")
    return lines


def kept(app: Sphinx) -> bool:
    """Return whether `html_extra_path` has a `robots.txt`.

    :param app: The Sphinx application.
    :return: Whether a path is a `robots.txt` or a folder with one.
    """
    return any(
        (p.basename(path) == "robots.txt" and p.isfile(path))
        or p.isfile(p.join(path, "robots.txt"))
        for path in (
            p.join(app.confdir, extra) for extra in app.config.html_extra_path
        )
    )


def save(path: str, *lines: str) -> None:
    """Write the lines of a file, each with a newline.

    :param path: The path of the file.
    :param lines: The lines.
    """
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(f"{line}\n" for line in lines))
