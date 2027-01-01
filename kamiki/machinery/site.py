"""\
Kamiki Site
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 31 December 2026

The values of the site and of each page, which the head, the header,
the sidebar and the footer of each page read. They are groups of the
machinery, so they are always on::

    kamiki.conf.site.favicons = {
        "ico": "favicons/favicon.ico",
        "svg": "favicons/favicon.svg",
    }
    kamiki.conf.site.logos = {
        "light": "logos/light.svg",
        "dark": "logos/dark.svg",
    }
    kamiki.conf.site.license = {
        "name": "CC BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/",
    }
    kamiki.conf.header.buttons = {
        "GitHub": {
            "url": "https://github.com/xames3",
            "icon": "fa-brands fa-github",
        },
    }
    kamiki.conf.sidebar.buttons = {
        "Sponsor on GitHub": {
            "url": "https://github.com/sponsors/xames3",
            "icon": "fa-solid fa-heart",
        },
    }
    kamiki.conf.links.hosts = ["mes3.dev"]
    kamiki.conf.appearance.mode = "system"
    kamiki.conf.motion.speed = 1.5
    kamiki.conf.motion.sidebar = False
    kamiki.conf.nav.tagline.hide = True

A page changes its own values in its metadata, above its title::

    :km-page-title: slowtorch.Tensor
    :km-page-robots: noindex, nofollow
    :km-page-updated: 02 Mar 2026
    :km-page-language: hi
    :km-nav-tagline-hide: false
"""

import functools
import re
import types
import typing as t
from urllib.parse import urlsplit

from babel import Locale
from babel import UnknownLocaleError
from docutils import nodes
from sphinx import addnodes
from sphinx.util.osutil import relative_uri

from kamiki.machinery import toctree
from kamiki.machinery.bundles import TRANSITIONS
from kamiki.machinery.bundles import inline
from kamiki.machinery.config import Config
from kamiki.machinery.config import groups
from kamiki.machinery.config import rule
from kamiki.machinery.contracts import SCHEMES
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Date
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import ItemError
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Path
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.contracts import is_path
from kamiki.machinery.events import on
from kamiki.machinery.icons import Icons
from kamiki.machinery.templates import Namespace

if t.TYPE_CHECKING:
    import markupsafe
    from sphinx.application import Sphinx
    from sphinx.builders.html import StandaloneHTMLBuilder
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment

    from kamiki.machinery.errors import Form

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
LONGEST: t.Final[int] = 300
DROPDOWN: t.Final[int] = 90
SECTIONS: t.Final[tuple[type[nodes.Element], ...]] = (
    nodes.document,
    nodes.section,
    addnodes.only,
)
REL: t.Final[str] = "noopener noreferrer"
SLASHES: t.Final[re.Pattern[str]] = re.compile(r"^/{2,}")
HOST: t.Final[re.Pattern[str]] = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*"
)
HOST_LENGTH: t.Final[int] = 253
ATTRIBUTES: t.Final[re.Pattern[str]] = re.compile(
    r"(?:(?:data|aria)-[a-z][\w:-]*=(?:\"[^\"<>]*\"|'[^'<>]*')\s*)+"
)


class Links(Config):
    """How the links of the site open.

    A link to another host opens in a new tab. The host of
    `html_baseurl` and the hosts in `hosts` are the site.

    :cvar new_tab: Whether a link to another host opens in a new tab.
    :cvar hosts: The other hosts of the site, for example `mes3.dev`.
        A host is only itself, with no wildcard, so a site lists each
        subdomain.
    """

    new_tab = Switch(default=True)
    hosts = List(
        Text(
            max=HOST_LENGTH,
            lower=True,
            pattern=HOST,
            what="a host name",
            example="mes3.dev",
        ),
        default=(),
    )

    @property
    def rel(self) -> str:
        """Return the `rel` of a link that opens in a new tab.

        `noopener` stops the new tab from reaching back into this tab,
        and `noreferrer` stops it from seeing the page that the reader
        came from.
        """
        return REL

    def opens(self, url: str) -> bool:
        """Return whether a link opens in a new tab.

        :param url: The link, as the site wrote it.
        :return: Whether `new_tab` is on and the link goes to a host
            that isn't of the site.
        """
        return self.new_tab and elsewhere(url, self._own)

    @functools.cached_property
    def _own(self) -> frozenset[str]:
        """Return the hosts of the site, without `www.`."""
        base = urlsplit(self._app.config.html_baseurl).hostname or ""
        return frozenset(
            host.removeprefix("www.") for host in (base, *self.hosts) if host
        )


class Appearance(Config):
    """The colour mode of the site.

    `dark` and `light` fix the colours of each page. `system` follows
    the device and adds the mode switch to the footer. The switch
    keeps the choice of the reader in `localStorage`, so the next page
    and the other open tabs show it too.

    :cvar mode: The colour mode: `dark`, `light` or `system`.
    """

    mode = Choice("dark", "light", "system", default="dark")
    icons = {
        "light": "lightbulb",
        "dark": "lightbulb-slash",
        "system": "hard-drive",
    }
    free = {
        "lightbulb": "fa-solid fa-sun",
        "lightbulb-slash": "fa-solid fa-moon",
        "hard-drive": "fa-solid fa-hard-drive",
    }


class Motion(Config):
    """The motion of the site.

    Each part that moves has a switch. A part that is off takes the
    form that a reader who asks for less motion gets, for example the
    sidebar opens at once. `reduce` gives each part that form::

        kamiki.conf.motion.speed = 1.5
        kamiki.conf.motion.sidebar = False
        kamiki.conf.motion.reduce = True

    The setting of the reader for less motion has priority over the
    values of the site. With `reduce`, a part or `speed` has no effect,
    so a site that sets one stops the build.

    :cvar reduce: Whether each part takes its reduced form.
    :cvar speed: How quick each motion is, from 0.25 to 4. 2 is two
        times as quick.
    :cvar entrance: Whether the parts of a page come in at a load.
    :cvar leave: Whether a page leaves with a view transition when a
        link opens another page of the site.
    :cvar fold: Whether a long page and an accordion open and fold
        with a spring.
    :cvar glide: Whether a link to a place on the page glides there.
    :cvar sidebar: Whether the sidebar slides in and out.
    :cvar menu: Whether the dropdowns of the header drop in.
    :cvar hover: Whether colours change slowly on hover and press.
    :cvar reveal: Whether a new colour mode comes in a circle.
    """

    reduce = Switch(default=False)
    speed = Number(min=0.25, max=4, default=1.0)
    entrance = Switch(default=True)
    leave = Switch(default=True)
    fold = Switch(default=True)
    glide = Switch(default=True)
    sidebar = Switch(default=True)
    menu = Switch(default=True)
    hover = Switch(default=True)
    reveal = Switch(default=True)
    _parts: tuple[str, ...] = tuple(
        name
        for name, value in vars().items()
        if isinstance(value, Switch) and name != "reduce"
    )

    @property
    def reduced(self) -> str:
        """Return the parts that are off, such as `sidebar hover`."""
        return " ".join(
            part for part in self._parts if not getattr(self, part)
        )

    @rule(*_parts, "speed", "reduce")
    def ignored(self) -> str | None:
        """Refuse a part or `speed` together with `reduce`."""
        if not self.reduce:
            return None
        for name in (*self._parts, "speed"):
            if name in self.given:
                return (
                    "expected no value with kamiki.conf.motion.reduce ="
                    f" True, got {self.given[name]} instead. Remove it or"
                    " set reduce to False"
                )
        return None

    @on("config-inited", priority=120)
    def hand(self, _app: Sphinx, _config: SphinxConfig) -> None:
        """Give the pages the transitions script when `leave` is on.

        Templates read it as `kamiki.transitions`. It's empty when
        `leave` is off or `reduce` is on.

        :param _app: The Sphinx application.
        :param _config: The Sphinx configuration.
        """
        moves = self.leave and not self.reduce
        Namespace.transitions = inline(TRANSITIONS) if moves else ""


class Site(Config):
    """The project and the files of the site.

    :cvar project: The `author` of the site, else the Sphinx `author`.
        A page without its own author shows this author. `avatar` is
        the picture of the author, and `source` is the link of the
        name. A byline without its own shows them.
    :cvar favicons: The icons of the site, by kind, each a file in
        `html_static_path`: `manifest` (the web manifest), `ico`, `png`
        (96x96), `svg` and `touch` (the Apple touch icon, 180x180).
    :cvar logos: The logo of the header in each colour mode, `light`
        and `dark`, each a file in `html_static_path`. A site with one
        logo sets `html_logo` instead.
    :cvar logo_size: The height of the logo in pixels.
    :cvar license: The licence of the content, in the footer: its
        `name` and the `url` of its text.
    """

    project = Mapping(
        author=Text(),
        avatar=Url(paths=True),
        source=Url(schemes=SCHEMES, paths=True),
    )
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
    license = Mapping(name=Text(), url=Url())
    _title: str = ""

    @rule("logos")
    def single(self) -> str | None:
        """Refuse a pair of logos together with `html_logo`."""
        if self.logos["light"] and self._app.config.html_logo:
            return "expected either logos or html_logo, got both instead"
        return None

    @rule("logo_size")
    def sized(self) -> str | None:
        """Refuse a size for a logo that the site doesn't have."""
        if self.logo_size and not (
            self.logos["light"] or self._app.config.html_logo
        ):
            return (
                "expected a logo, got none instead. Set"
                " kamiki.conf.site.logos or html_logo"
            )
        return None

    @rule("license")
    def credited(self) -> str | None:
        """Refuse the url of a licence that has no name."""
        if self.license["url"] and not self.license["name"]:
            return "expected a name with the url, got none instead"
        return None

    @property
    def title(self) -> str:
        """Return the name of the site, which starts each title."""
        return self._title

    @on("config-inited", priority=120)
    def fill(self, _app: Sphinx, config: SphinxConfig) -> None:
        """Take the author and the title of the site from Sphinx.

        The project gets the Sphinx `author` when it has no author. The
        title is `html_title`, else `project`. The licence gets
        `new_tab` for a url that opens in a new tab.

        :param _app: The Sphinx application.
        :param config: The Sphinx configuration. Its defaults, the
            author "Author name not set" and the title "<project>
            <release> documentation", aren't values of the site.
        """
        title = config.html_title
        if not title or title == config.values["html_title"].default(config):
            title = config.project
        self._title = title
        self.license = types.MappingProxyType(
            {
                **self.license,
                "new_tab": Links.current.opens(self.license["url"] or ""),
            }
        )
        author = config.author
        if self.project["author"] or author == config.values["author"].default:
            return
        self.project = types.MappingProxyType(
            {**self.project, "author": author}
        )


class Buttons(Config, abstract=True):
    """The icon links of a part, by their name.

    :cvar buttons: The links by their name. Each has a `url`, an `icon`
        and `extras`, the `data-` and `aria-` attributes of the link.
        The `url` is a full address, or a path from the root of the
        site. Other attributes could change what the link does, so they
        stop the build.
    """

    buttons = Mapping(
        Text(),
        Mapping(
            url=Url(schemes=SCHEMES, paths=True, required=True),
            icon=Icon(),
            extras=Text(
                pattern=ATTRIBUTES,
                what="data- or aria- attributes",
                example='data-cal-link="you/30min"',
            ),
        ),
        default={},
    )

    @rule("buttons")
    def usable(self) -> None:
        """Check the url and the icon of each button.

        :raises ItemError: For a button without a url, or an icon that
            the site can't draw.
        """
        for name, button in self.buttons.items():
            if not button["url"]:
                raise ItemError(
                    name,
                    ItemError("url", "expected a value, got none instead"),
                )
            try:
                if button["icon"]:
                    Icons.current.draw(button["icon"])
            except ValueError as error:
                raise ItemError(name, ItemError("icon", error)) from None

    @on("config-inited", priority=120)
    def draw(self, _app: Sphinx, _config: SphinxConfig) -> None:
        """Draw the icon of each button one time.

        A template reads the classes of the icon, and `new_tab` for a
        button that opens in a new tab.

        :param _app: The Sphinx application.
        :param _config: The Sphinx configuration.
        """
        icons, links = Icons.current, Links.current
        self.buttons = types.MappingProxyType(
            {
                name: types.MappingProxyType(
                    {
                        **button,
                        "icon": button["icon"] and icons.draw(button["icon"]),
                        "new_tab": links.opens(button["url"]),
                    }
                )
                for name, button in self.buttons.items()
            }
        )

    def page(self, pagename: str) -> types.SimpleNamespace:
        """Return the values for a page, with each url from it."""
        found = super().page(pagename)
        found.buttons = types.MappingProxyType(
            {
                name: types.MappingProxyType(
                    {
                        **button,
                        "url": address(self._app, button["url"], pagename),
                    }
                )
                for name, button in found.buttons.items()
            }
        )
        return found


class Tree(Config, abstract=True):
    """A part that shows the toctrees of the root page.

    :cvar includehidden: Whether the part lists the pages of a hidden
        toctree.
    :cvar maxdepth: The depth of the part, or 0 for the depth of each
        toctree.
    :cvar titles_only: Whether the part lists only the titles of the
        pages, and not their headings.
    """

    includehidden = Switch(default=True)
    maxdepth = Number(int, min=0, max=4, default=0)
    titles_only = Switch(default=True)

    _entries: tuple[toctree.Entry, ...] = ()

    @on("env-updated", html=True)
    def read(self, app: Sphinx, env: BuildEnvironment) -> list[str]:
        """Read the toctrees one time for each build.

        Two parts with the same values share one read. Each page lists
        the title and the line of other pages, so a change of one of
        them writes each page again.

        :param app: The Sphinx application.
        :param env: The build environment, after Sphinx read all pages.
        :return: Each page when the toctrees changed since the last
            build, else nothing.
        """
        values = (self.includehidden, self.maxdepth, self.titles_only)
        read = vars(app.builder).setdefault("kamiki_trees", {})
        if values not in read:
            read[values] = toctree.entries(
                app,
                includehidden=self.includehidden,
                maxdepth=self.maxdepth,
                titles_only=self.titles_only,
            )
        kept = f"kamiki_{self.spec.group}"
        before = vars(env).get(kept)
        vars(env)[kept] = self._entries = read[values]
        if before is None or before == self._entries:
            return []
        return sorted(env.found_docs)

    def _groups(self) -> tuple[toctree.Link, ...]:
        """Return each toctree as one group of links for the page.

        :return: The groups, with addresses from the page.
        """
        builder = t.cast("StandaloneHTMLBuilder", self._app.builder)
        return toctree.sections(self._entries, self.pagename, builder)


class Header(Buttons):
    """The bar at the top of each page.

    :cvar buttons: The links on the right of the header, by their name,
        which is the tooltip. A button with no icon shows its name.
        With more than two buttons, the header shows an ellipsis that
        opens a list of them. In the list, each one has its name and
        its icon, or the icon of an external link. With no JavaScript,
        the header shows all the buttons.
    """

    icons = {"more": "fa-solid fa-ellipsis"}


class Nav(Tree):
    """The top nav of the header, with a dropdown for each section.

    The nav comes from the toctrees of the root page. A toctree with a
    caption is a section with a dropdown of its pages. A toctree with
    no caption gives a top link for each of its pages::

        .. toctree::
            :caption: Docs
            :hidden:

            docs/slowtorch/index
            docs/xsnumpy/index

    :cvar hide: Whether the page has no top nav. The nav is then only
        in the sidebar. conf.py sets it for each page, and a page
        changes it with `:km-nav-hide:`.
    :cvar rows: The links in each column of a dropdown, before a new
        column starts.
    """

    hide = Switch(default=False, metadata=True)
    rows = Number(int, min=1, default=3)
    icons = {"arrow": "fa-solid fa-chevron-down"}

    @property
    def sections(self) -> tuple[toctree.Link, ...]:
        """Return the sections of the nav, as the page shows them.

        A caption is one section. Each page of a toctree without a
        caption is a section of its own.
        """
        return tuple(
            section
            for group in self._groups()
            for section in ((group,) if group.title else group.links)
        )


class Sidebar(Buttons, Tree):
    """The panel with the nav of the site and the sidebar buttons.

    It's a column at the side of the page from 768 px when the page has
    no top nav or no JavaScript. Else it's a drawer behind the menu
    button.

    A site removes it from some pages with `html_sidebars`::

        html_sidebars = {"changelogs/*": []}

    :cvar buttons: The links below the nav, by their name. A button
        with no icon shows the icon of an external link. Each button
        shows its name.
    """

    icons = {"external": "arrow-up-right-from-square", "menu": "bars"}

    @property
    def sections(self) -> tuple[toctree.Link, ...]:
        """Return each toctree of the sidebar, as the page shows it.

        A section with a title has a caption above its links.
        """
        return self._groups()


class Tagline(Config, within=Nav):
    """The line below the title of a page in a dropdown of the nav.

    A page gives its own line in its metadata::

        :km-nav-tagline-text: Per-page control over preview, feedback,
            pictures and layout

    :cvar text: The line of the page, 120 characters at most.
    :cvar hide: Whether a dropdown shows no line for the page. conf.py
        sets it for each page, and a page changes it for itself with
        `:km-nav-tagline-hide:`.
    """

    text = Text(max=120, config=False, metadata=True)
    hide = Switch(default=False, metadata=True)

    @on("doctree-read", priority=320)
    def keep(self, app: Sphinx, doctree: nodes.document) -> None:
        """Keep the line of a page for the dropdowns of each page.

        It's `:km-nav-tagline-text:`, else the lead, else
        `:km-page-description:`, on one line of 90 characters at most.
        A page with `hide` has no line.

        :param app: The Sphinx application.
        :param doctree: The page that Sphinx just read.
        """
        name = app.env.docname
        page = self.page(name)
        if page.hide:
            return
        found = app.env.metadata[name]
        text = (
            page.text
            or lead(doctree)
            or found.get(Page.spec.fields["description"], "")
        )
        if line := clipped(tidy(text), DROPDOWN):
            found["km-nav-tagline"] = line


class Language(Text):
    """The code of a language, such as `en`, `hi` or `pt-BR`."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the code, with a hyphen before its region."""
        code = super().check(value, form).replace("_", "-")
        try:
            Locale.parse(code, sep="-")
        except UnknownLocaleError, ValueError:
            raise ValueError(
                f"expected a language code such as {form('pt-BR')}, got"
                f" {form(value)} instead"
            ) from None
        return code


class Page(Config):
    """The values of each page.

    :cvar title: The title of the page in a link preview, when it isn't
        the title of the page.
    :cvar description: The description of the page in search results
        and link previews, 50 to 300 characters. conf.py gives the
        description of the site.
    :cvar robots: What a search engine does with the page, for example
        `noindex, nofollow`. A page with `noindex` or `none` isn't in
        the search of the site.
    :cvar updated: The day of the last change of the page, in the date
        format of the site. It replaces the day of git.
    :cvar language: The language of the text of the page, when it isn't
        the `language` of the site. The byline can show it.
    """

    title = Text(max=120, config=False, metadata=True)
    description = Text(min=50, metadata=True)
    robots = List(Choice(*ROBOTS), config=False, metadata=True)
    updated = Date(config=False, metadata=True)
    language = Language(config=False, metadata=True)

    @property
    def summary(self) -> str:
        """Return the description of the page.

        It's the description of `.. meta::`, else
        `:km-page-description:`, else `:km-nav-tagline-text:`, else the
        lead of the page, else the description of conf.py, else
        nothing. Kamiki cuts a lead over 300 characters at a space, to
        at most 300 characters with `...`. A short one stays as it is.
        """
        doctree = self.doctree
        if doctree is None:
            return self.description or ""
        for meta in doctree.findall(nodes.meta):
            if meta.get("name") == "description":
                return tidy(meta["content"])
        found = self._app.env.metadata.get(self.pagename, {})
        if self.spec.fields["description"] in found:
            return tidy(self.description)
        text = found.get(Tagline.spec.fields["text"]) or lead(doctree)
        return clipped(tidy(text), LONGEST) or tidy(self.description or "")

    @property
    def section(self) -> markupsafe.Markup:
        """Return the section of the page for the line above the title.

        It's the caption of the toctree of the root page that lists the
        page, or the top page above it, else nothing.
        """
        return toctree.section_of(self._app, self.pagename)

    @property
    def author(self) -> str:
        """Return the author of the page.

        It's the `:author:` field of the page, else the name of its
        byline, else nothing.
        """
        found = self._app.env.metadata.get(self.pagename, {})
        if author := found.get("author"):
            return str(author)
        if byline := groups.get("byline"):
            return byline.current.page(self.pagename).author or ""
        return ""

    def image(self, pagename: str) -> str:
        """Return the image that a page gives, or nothing.

        :param pagename: The page, for example `docs/slowtorch/tensor`.
        :return: The image of `:km-preview-image:`, else the first
            image of its byline. A page whose preview is hidden has
            none.
        """
        preview, byline = groups.get("preview"), groups.get("byline")
        if preview:
            found = self._app.env.metadata.get(pagename, {})
            if image := found.get(preview.spec.fields["image"]):
                return str(image)
            if preview.current.page(pagename).hide:
                return ""
        images = byline.current.page(pagename).backdrop if byline else ()
        return next(iter(images), "")

    @on("doctree-read", priority=310)
    def unlist(self, app: Sphinx, _doctree: nodes.document) -> None:
        """Keep a page that isn't for search engines out of search.

        :param app: The Sphinx application.
        :param _doctree: The page that Sphinx just read. Its robots
            come from `:km-page-robots:` or from `.. meta::`.
        """
        if self.hidden(name := app.env.docname):
            app.env.metadata[name]["nosearch"] = ""

    def hidden(self, pagename: str) -> bool:
        """Return whether a page isn't for search engines.

        :param pagename: The page, for example `docs/slowtorch/tensor`.
        :return: Whether its robots have `noindex` or `none`.
        """
        found = self._app.env.metadata.get(pagename, {})
        return bool(HIDDEN & set(found.get(self.spec.fields["robots"], ())))


def elsewhere(url: str, own: frozenset[str]) -> bool:
    """Return whether a link goes to a host that isn't of the site.

    :param url: The link, as the site wrote it. A browser reads a
        backslash as a slash, so a link that starts with two of them
        goes to another host, as with `//`.
    :param own: The hosts of the site, without `www.`.
    :return: Whether the link has a host, and that host without `www.`
        isn't in `own`. A link that urllib can't read stays on the
        site.
    """
    text = SLASHES.sub("//", url.strip().replace("\\", "/"))
    try:
        host = urlsplit(text).hostname
    except ValueError:
        return False
    return host is not None and host.removeprefix("www.") not in own


def address(app: Sphinx, url: str, pagename: str) -> str:
    """Return an address as a page links to it.

    An address keeps its anchor. One that is only an anchor, such as
    `#details`, stays on the page.

    :param app: The Sphinx application.
    :param url: A full address, or a path from the root of the site.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :return: The full address, or the path from the page.
    """
    if not (url and is_path(url)) or url.startswith("#"):
        return url
    path, mark, anchor = url.lstrip("/").partition("#")
    page = app.builder.get_target_uri(pagename)
    return f"{relative_uri(page, path)}{mark}{anchor}"


def tidy(text: str) -> str:
    """Return a text with each run of spaces as one space.

    :param text: The text.
    :return: The text on one line, with no spaces around it.
    """
    return " ".join(text.split())


def clipped(text: str, limit: int) -> str:
    """Return a text of `limit` characters at most, with `...`.

    :param text: The text, on one line.
    :param limit: The largest number of characters, with `...`.
    :return: The text. A long text ends at the last space that fits, or
        in the first word when that word is too long.
    """
    if len(text) <= limit:
        return text
    cut = text[: limit - 3]
    if text[limit - 3] != " ":
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;:.") + "..."


def lead(doctree: nodes.document) -> str:
    """Return the lead of a page, the paragraph below its title.

    The author writes it with `.. rst-class:: km-text--lead`.

    :param doctree: The page.
    :return: The text of the first lead directly in a section, or
        nothing. A lead in a note, a table, a tab or a quote doesn't
        make sense alone.
    """
    for paragraph in doctree.findall(nodes.paragraph):
        if LEAD in paragraph["classes"] and not buried(paragraph):
            return paragraph.astext()
    return ""


def buried(node: nodes.Element) -> bool:
    """Return whether a node isn't directly in a section.

    :param node: The node, for example a paragraph.
    :return: Whether a node above it isn't one of `SECTIONS`.
    """
    parent = node.parent
    while parent is not None:
        if not isinstance(parent, SECTIONS):
            return True
        parent = parent.parent
    return False
