"""\
Kamiki Preview
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 29 December 2026

The link preview of each page, as Open Graph and X read it. conf.py
gives the card of the site::

    kamiki.conf.preview.image = (
        "https://avatars.githubusercontent.com/u/90549089?v=4"
    )
    kamiki.conf.preview.alt = "Akshay Mestry"
    kamiki.conf.preview.locale = "en_GB"
    kamiki.conf.preview.card = "summary"

A page changes its own card above its title::

    :km-preview-type: article
    :km-preview-image: _static/card.png

A page without its own picture shows the first picture of its byline,
else the picture of conf.py. `:km-preview-hide:` gives the page none::

    :km-preview-hide:

The title and the description of the card are the values of the page
group, so they stay when a site turns this plugin off.
"""

import re
import typing as t
from urllib.parse import quote

from kamiki.machinery import Config
from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.contracts import is_path
from kamiki.machinery.dates import Dates
from kamiki.machinery.errors import option
from kamiki.machinery.site import Page
from kamiki.machinery.site import Site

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


class Preview(Config):
    """The card of each page in a link preview.

    A page of the type `article` also gives the day of its last change
    as `article:modified_time`.

    :cvar image: The picture of the card, a full address or a path
        from the root of the site. A path needs `html_baseurl`.
    :cvar hide: Whether the page has no picture, in its preview and on
        its card in the pager. conf.py sets it for each page.
    :cvar alt: The text of the picture for a reader who can't see it.
        The alt of the site goes only with the picture of the site.
    :cvar type: The kind of the page, for example `article`.
    :cvar card: The size of the card on X. A card with no picture is
        always `summary`.
    :cvar locale: The language and the region, for example `en_GB`.
    :cvar site: The name of the site, else the site title.
    :cvar twitter: The handle of the site on X, for example `@xames3`.
    """

    image = Url(paths=True, metadata=True)
    hide = Switch(default=False, metadata=True)
    alt = Text(metadata=True)
    type = Choice(*TYPES, default="website", metadata=True)
    card = Choice(*CARDS, default="summary_large_image", metadata=True)
    locale = Text(
        pattern=LOCALE, what="a locale", example="en_GB", metadata=True
    )
    site = Text()
    twitter = Text(pattern=HANDLE, what="a handle", example="@xames3")

    @rule("image")
    def based(self) -> str | None:
        """Refuse a path for the picture of the site with no base."""
        if (
            self.image
            and is_path(self.image)
            and not self._app.config.html_baseurl
        ):
            return (
                f"expected a full address, got {self.image!r} instead. Set"
                " html_baseurl"
            )
        return None

    @property
    def tags(self) -> dict[str, str]:
        """Return the og: and the twitter: values of the page.

        A site with no `html_baseurl` gives a path in a byline no tag.

        :raises KamikiError: For a page that hides its own picture, or
            a path as its picture when the site has no `html_baseurl`.
        """
        found = self._app.env.metadata.get(self.pagename, {})
        fields = self.spec.fields
        home: str = self._app.config.html_baseurl
        own = fields["image"] in found
        if own and found.get(fields["hide"]):
            self.fail(
                f"expected no {option(fields['image'])} with it, got one"
                " instead",
                "hide",
            )
        image = Page.current.image(self.pagename)
        alt = self.alt or ""
        if image and fields["alt"] not in found:
            alt = ""
        if not (image or self.hide):
            image = self.image or ""
        if image and is_path(image) and not home:
            if own:
                self.fail(
                    f"expected a full address, got {image} instead. Set"
                    " html_baseurl",
                    "image",
                )
            image = ""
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
