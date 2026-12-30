"""\
Kamiki Not Found
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 30 December 2026
Last updated on: 30 December 2026

`404.html`, the page that a host shows for an address with no page. It
has a link to the home page. Its links start at the path of
`html_baseurl`, so they work at each address::

    html_baseurl = "https://xa.mes3.dev/docs/kamiki/"

A site changes the words with its own template
`_templates/notfound/page.html.jinja`::

    {%- extends "!notfound/page.html.jinja" %}
    {%- block km_notfound_title %}
        <h1>You're lost beyond the Sirens</h1>
    {%- endblock km_notfound_title %}

A site with its own page `404` or its own `404.html` keeps it. A site
turns the plugin off in conf.py::

    kamiki.conf.plugins.disabled = ["notfound"]
"""

import re
import typing as t
from urllib.parse import urljoin
from urllib.parse import urlsplit

from kamiki.machinery import Config
from kamiki.machinery import on
from kamiki.machinery.plugins import mark
from kamiki.machinery.plugins import marked

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.builders.html import StandaloneHTMLBuilder

PAGE: t.Final[str] = "404"
LINK: t.Final[re.Pattern[str]] = re.compile(
    r'(?<=\s)(action|data-content_root|href|src)="([^"#][^"]*)"'
)


class Notfound(Config):
    """The page for an address with no page."""

    files = (f"{PAGE}.html",)

    @on("build-finished", html=True)
    def write(self, app: Sphinx, exception: Exception | None) -> None:
        """Write `404.html`, if the site has none.

        :param app: The Sphinx application.
        :param exception: What stopped the build, or `None`.
        """
        path = app.outdir / self.spec.files[0]
        if (
            exception
            or PAGE in app.env.found_docs
            or (path.exists() and not marked(str(path)))
        ):
            return
        builder = t.cast("StandaloneHTMLBuilder", app.builder)
        builder.handle_page(
            PAGE,
            {"pageurl": None},
            "notfound/page.html.jinja",
            outfilename=path,
        )
        home = urlsplit(app.config.html_baseurl).path.rstrip("/") + "/"
        html = rooted(
            path.read_text(encoding="utf-8"),
            home + builder.get_target_uri(PAGE),
        )
        first = f"<!-- {mark(self.spec.group)} -->\n<html"
        path.write_text(html.replace("<html", first, 1), encoding="utf-8")


def rooted(html: str, address: str) -> str:
    """Return a page whose links work at each address.

    :param html: The page, with links from its own address.
    :param address: The path of the page on the host, for example
        `/docs/kamiki/404.html`.
    :return: The page, with each link from the root of the host. A link
        to a part of the page or to another host stays.
    """
    return LINK.sub(
        lambda link: f'{link[1]}="{urljoin(address, link[2])}"', html
    )
