"""\
Kamiki Byline
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 29 December 2026
Last updated on: 29 December 2026

The line below the title of a page, with its author and the time that
it takes to read. It can have pictures behind the title::

    .. byline:: Akshay Mestry
        :avatar: https://avatars.githubusercontent.com/u/90549089?v=4
        :target: https://github.com/xames3
        :backdrop: https://i.imgur.com/aIQD5Bx.jpeg,
            https://i.imgur.com/CRsFJlJ.jpg

A site gives each byline its avatar and its link, and the parts that it
hides::

    kamiki.conf.site.project = {
        "avatar": "https://avatars.githubusercontent.com/u/90549089?v=4",
        "source": "https://github.com/xames3",
    }
    kamiki.conf.byline.hide = ["copy"]
    kamiki.conf.byline.language = True

The first picture is also the picture of the page in a link preview and
on its card in the pager. The name is the author of the page, unless
the page has the field `:author:`.
"""

import typing as t

from babel import Locale

from kamiki.machinery import N_
from kamiki.machinery import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Url
from kamiki.machinery.directives import Linking
from kamiki.machinery.directives import Moving
from kamiki.machinery.directives import linked_lines
from kamiki.machinery.errors import option
from kamiki.machinery.site import Links
from kamiki.machinery.site import Page
from kamiki.machinery.site import Site
from kamiki.machinery.site import address

if t.TYPE_CHECKING:
    from kamiki.machinery.errors import Form

MOST_PICTURES: t.Final[int] = 8


class Pictures(List):
    """The pictures of the backdrop, at most eight."""

    def check(self, value: t.Any, form: Form = repr) -> tuple[t.Any, ...]:
        """Read the pictures, eight at most."""
        found = super().check(value, form)
        if len(found) > MOST_PICTURES:
            raise ValueError(
                f"expected at most {MOST_PICTURES} pictures, got"
                f" {len(found)} instead"
            )
        return found


class Tongue(t.NamedTuple):
    """The language of a page, for a reader.

    :param code: The code, for example `pt-BR`.
    :param name: The name in its own words, for example `English`.
    """

    code: str
    name: str


class Byline(Moving, Linking):
    """The byline directive.

    The argument is the name of the author. It takes roles, but no
    link. A picture is a full address or a path from the root of the
    site.

    Options::

        - `avatar`: The picture of the author.
        - `size`: The width of the avatar in pixels, from 16 to 64.
        - `target`: An address. The name is a link to it.
        - `doc`: A page, as the role `doc` takes it.
        - `ref`: A label, as the role `ref` takes it.
        - `backdrop`: The pictures behind the title, one to eight, with
          commas between them.
        - `interval`: The seconds that each picture shows, from 2 to
          15.
        - `align`: Where the byline is: `left`, `center` or `right`.
        - `hide`: The parts that don't show: `time`, `copy` or the two,
          with a comma between them.
        - `language`: Whether the byline shows the language of the
          page.
        - `speed`: How quick the backdrop moves, relative to the site:
          `0.25`, `0.5`, `0.75`, `1`, `1.5`, `2`, `3` or `4`. 2 is two
          times as quick.
        - `reduced-motion`: Whether each reader gets the form for less
          motion. A reader who asks for less motion always gets it.
        - `class`: More classes for the byline.
        - `name`: A name for links.
    """

    allowed_in = "page"
    once = True
    author = Line(argument=True)
    avatar = Url(paths=True)
    size = Number(int, min=16, max=64, default=20)
    backdrop = Pictures(Url(paths=True), default=())
    interval = Number(min=2, max=15, default=7.0)
    align = Choice("left", "center", "right", default="left")
    hide = List(Choice("time", "copy"), default=(), config=True)
    language = Switch(default=False, config=True)
    icons = {"time": "clock", "language": "language", "copy": "link-simple"}
    free = {
        "clock": "fa-regular fa-clock",
        "language": "fa-solid fa-language",
        "link-simple": "fa-solid fa-link",
    }
    strings = {"copied": N_("Copied"), "failed": N_("Copy failed")}

    @rule("author")
    def has_no_link(self) -> str | None:
        """Refuse a link in the name, which is a link already."""
        if "author" not in linked_lines(self._node):
            return None
        return "expected no link in the name, got one instead"

    @rule("size")
    def is_the_size_of_an_avatar(self) -> str | None:
        """Refuse a size with no avatar."""
        if "size" not in self._node["km_values"] or self.picture:
            return None
        return f"expected {option('avatar')} with it, got none instead"

    @rule("interval")
    def changes_the_picture(self) -> str | None:
        """Refuse an interval with no second picture."""
        if "interval" not in self._node["km_values"] or self.backdrop[1:]:
            return None
        return (
            f"expected 2 or more pictures in {option('backdrop')} with it,"
            f" got {len(self.backdrop)} instead"
        )

    @rule("speed", "reduced_motion")
    def has_a_part_that_moves(self) -> str | None:
        """Refuse a speed or a reduced motion with no backdrop."""
        if self.backdrop or not (self.speed or self.reduced_motion):
            return None
        return f"expected {option('backdrop')} with it, got none instead"

    @property
    def modifiers(self) -> list[str]:
        """Return the modifiers of the block."""
        return [] if self.align == "left" else [f"align-{self.align}"]

    @property
    def style(self) -> str:
        """Return the time of each picture, as CSS."""
        if not self.backdrop[1:]:
            return ""
        return f"--km-byline-interval: {self.interval:g}s"

    @property
    def picture(self) -> str:
        """Return the avatar of the use, else that of the site."""
        url = self.avatar or Site.current.project["avatar"] or ""
        return address(self._app, url, self.pagename)

    @property
    def pictures(self) -> list[str]:
        """Return the pictures of the backdrop, as the page links."""
        return [
            address(self._app, url, self.pagename) for url in self.backdrop
        ]

    @property
    def profile(self) -> str:
        """Return the address of the author, or nothing for no link."""
        if self._links:
            return self.target or ""
        return Site.current.project["source"] or ""

    @property
    def url(self) -> str:
        """Return where the name goes, or nothing for no link."""
        if self.profile:
            return address(self._app, self.profile, self.pagename)
        return super().url

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return bool(self.profile) and Links.current.opens(self.profile)

    @property
    def tongue(self) -> Tongue | None:
        """Return the language of the page, or `None` for none."""
        if not self.language:
            return None
        page = Page.current.page(self.pagename).language
        code = (page or self.config.language or "en").replace("_", "-")
        name = Locale.parse(code, sep="-").get_display_name() or code
        return Tongue(code, name[:1].upper() + name[1:])
