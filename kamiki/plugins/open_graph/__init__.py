"""\
Kamiki Open Graph
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 14 December 2026

The link preview of each page, as Open Graph and X read it. conf.py
gives the card of the site::

    kamiki.conf.open_graph.image = (
        "https://avatars.githubusercontent.com/u/90549089?v=4"
    )
    kamiki.conf.open_graph.alt = "Akshay Mestry"
    kamiki.conf.open_graph.locale = "en_GB"
    kamiki.conf.open_graph.card = "summary"

A page changes its own card above its title::

    :km-open-graph-type: article
    :km-open-graph-image: _static/card.png

The title and the description of the card are the values of the page
group, so they stay when a site turns this plugin off.
"""

import re
import typing as t
from urllib.parse import quote

from kamiki.machinery import Config
from kamiki.machinery import rule
from kamiki.machinery.config import line_of
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.contracts import is_path
from kamiki.machinery.dates import Dates
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.site import Site

if t.TYPE_CHECKING:
    from kamiki.machinery.errors import Form

TYPES: t.Final[tuple[str, ...]] = (
    "website",
    "article",
    "book",
    "profile",
    "music.song",
    "music.album",
    "music.playlist",
    "music.radio_station",
    "video.movie",
    "video.episode",
    "video.tv_show",
    "video.other",
)
CARDS: t.Final[tuple[str, ...]] = ("summary", "summary_large_image")
HANDLE: t.Final[re.Pattern[str]] = re.compile(r"@[A-Za-z0-9_]{1,15}")
LOCALE: t.Final[re.Pattern[str]] = re.compile(r"[a-z]{2,3}_[A-Z]{2}")


class Twitter(Text):
    """A handle on X: an `@` and 1 to 15 letters, digits or `_`."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the handle."""
        handle = super().check(value, form)
        if not HANDLE.fullmatch(handle):
            raise ValueError(
                f"expected a handle such as {form('@xames3')}, got"
                f" {form(value)} instead"
            )
        return handle


class Locale(Text):
    """A locale of Open Graph: a language, `_` and a region."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the locale."""
        locale = super().check(value, form)
        if not LOCALE.fullmatch(locale):
            raise ValueError(
                f"expected a locale such as {form('en_GB')}, got"
                f" {form(value)} instead"
            )
        return locale


class OpenGraph(Config):
    """The card of each page in a link preview.

    :cvar image: The picture of the card, a full address or a path
        from the root of the site. A path needs `html_baseurl`.
    :cvar alt: The text of the picture for a reader who cannot see it.
        The alt of the site goes only with the picture of the site.
    :cvar type: The kind of the page, for example `article`.
    :cvar card: The size of the card on X. A card with no picture is
        always `summary`.
    :cvar locale: The language and the region, for example `en_GB`.
    :cvar site: The name of the site, else the site title.
    :cvar twitter: The handle of the site on X, for example `@xames3`.

    A page of the type `article` also gives the day of its last change
    as `article:modified_time`.
    """

    image = Url(paths=True, metadata=True)
    alt = Text(metadata=True)
    type = Choice(*TYPES, default="website", metadata=True)
    card = Choice(*CARDS, default="summary_large_image", metadata=True)
    locale = Locale(metadata=True)
    site = Text()
    twitter = Twitter()

    if t.TYPE_CHECKING:
        pagename: str

    @rule("image")
    def based(self) -> str | None:
        """Refuse a path for the picture of the site with no base."""
        if (
            self.image
            and is_path(self.image)
            and not self._app.config.html_baseurl
        ):
            return (
                f"expected a full address, got {self.image!r} instead; set"
                " html_baseurl"
            )
        return None

    @property
    def tags(self) -> dict[str, str]:
        """Return the og: and the twitter: values of the page.

        :raises KamikiError: For a path as the picture of the page,
            when the site has no `html_baseurl`.
        """
        found = self._app.env.metadata.get(self.pagename, {})
        fields = self.spec.fields
        home: str = self._app.config.html_baseurl
        image = self.image or ""
        alt = self.alt or ""
        if fields["image"] in found:
            if fields["alt"] not in found:
                alt = ""
            if is_path(image) and not home:
                source = str(self._app.env.doc2path(self.pagename))
                raise KamikiError(
                    f":{fields['image']}: expected a full address, got"
                    f" {image} instead; set html_baseurl",
                    source,
                    line_of(source, f":{fields['image']}"),
                )
        if image and is_path(image):
            image = f"{home.rstrip('/')}/" + quote(
                image.lstrip("/"), safe="/%?=&#:"
            )
        modified = self.type == "article" and Dates.current.day(self.pagename)
        tags = {
            "og:type": self.type,
            "og:site_name": self.site or Site.current.title,
            "og:locale": self.locale,
            "og:image": image,
            "og:image:alt": alt if image else "",
            "article:modified_time": modified.isoformat() if modified else "",
            "twitter:card": self.card if image else "summary",
            "twitter:site": self.twitter,
        }
        return {name: value for name, value in tags.items() if value}
