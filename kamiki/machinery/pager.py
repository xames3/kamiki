"""\
Kamiki Pager
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 14 December 2026

The way from a page to other pages, after its content. It is a group
of the machinery, so it is always on. A site picks its kind::

    kamiki.conf.pager.kind = "cards"         # the default
    kamiki.conf.pager.kind = "pagination"

Cards are a strip of the pages before and after the page, in the order
of the toctrees. The strip opens at the next page. Pagination is the
previous and the next arrows of Sphinx. Both kinds take one height, so
the end of each page looks the same.

A page changes its own cards above its title::

    :km-pager-title: More on tensors
    :km-pager-pages: docs/slowtorch/tensor, docs/slowtorch/creation
    :km-pager-skip:

`:km-pager-skip:` keeps the page out of the cards of each other page.
`kamiki.conf.pager.skip` does the same for a list of pages.
"""

import dataclasses
import functools
import os.path as p
import typing as t

from sphinx.util.osutil import relative_uri

from kamiki.machinery import toctree
from kamiki.machinery.config import Config
from kamiki.machinery.config import groups
from kamiki.machinery.config import line_of
from kamiki.machinery.config import rule
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.dates import Dates
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.events import on

if t.TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.environment import BuildEnvironment

    from kamiki.machinery.errors import Form

ORDER: t.Final[str] = "kamiki_order"
SKIPPED: t.Final[str] = "kamiki_skipped"
MOST_PAGES: t.Final[int] = 7
CARDS_ONLY: t.Final[tuple[str, ...]] = (
    "title",
    "before",
    "after",
    "arrows",
    "skip",
)
LAST_UPDATED: t.Final[str] = "last_updated"
OVERRIDE: t.Final[str] = "kamiki_pager_skip"


class Skip(List):
    """The pages that no card shows.

    conf.py gives a list of pages. A page gives the field alone, which
    keeps the page itself out of the cards::

        kamiki.conf.pager.skip = ["changelog", "license"]

        :km-pager-skip:
    """

    def parse(self, text: str | None) -> t.Any:
        """Read the field of a page: alone or `true` skips the page."""
        return Switch().parse(text)

    def override(self, text: str) -> tuple[t.Any, ...]:
        """Read the pages of a `-D` between commas."""
        return super().parse(text)


class Pages(List):
    """The pages of the cards of one page, at most seven."""

    def check(self, value: t.Any, form: Form = repr) -> tuple[t.Any, ...]:
        """Read the pages, seven at most."""
        found = super().check(value, form)
        if len(found) > MOST_PAGES:
            raise ValueError(
                f"expected {MOST_PAGES} pages or less, got {len(found)}"
                " instead"
            )
        return found


@dataclasses.dataclass(frozen=True, slots=True)
class Card:
    """One card of the strip, as one page shows it.

    :param url: The address of the page, from the page that shows it.
    :param title: The title of the page, as text.
    :param section: The section of the page, as HTML, or nothing.
    :param updated: The day of the last change, for a reader, or
        nothing when the day is hidden.
    :param iso: The day as `2026-03-02`, or nothing.
    """

    url: str
    title: str
    section: str
    updated: str
    iso: str


class Pager(Config):
    """The way from a page to other pages, after its content.

    :cvar kind: `cards` or `pagination`.
    :cvar title: The title above the cards, else "Read next".
    :cvar before: The number of cards of the pages before the page.
    :cvar after: The number of cards of the pages after the page.
    :cvar arrows: Whether the strip has arrows, which move it by one
        card.
    :cvar skip: The pages that no card shows. A page keeps itself out
        with `:km-pager-skip:`.
    :cvar pages: The pages of the cards of one page, in their order.
    :cvar align: The place of the arrows of pagination: `left`,
        `center` or `right`.
    """

    kind = Choice("cards", "pagination", default="cards")
    title = Text(max=120, metadata=True)
    before = Number(int, min=0, max=6, default=2)
    after = Number(int, min=0, max=6, default=4)
    arrows = Switch(default=False)
    skip = Skip(Text(), default=(), metadata=True)
    pages = Pages(Text(), config=False, metadata=True)
    align = Choice("left", "center", "right", default="center")
    icons = {"previous": "chevron-left", "next": "chevron-right"}
    free = {
        "chevron-left": "fa-solid fa-chevron-left",
        "chevron-right": "fa-solid fa-chevron-right",
    }

    if t.TYPE_CHECKING:
        pagename: str

    @rule(*CARDS_ONLY)
    def cards_only(self) -> str | None:
        """Refuse a value of the cards on a site with pagination."""
        if self.kind != "pagination":
            return None
        for name in CARDS_ONLY:
            if getattr(self, name) != self.spec.values[name].default:
                return (
                    f"expected kind 'cards' for {name}, got 'pagination'"
                    " instead"
                )
        return None

    @rule("align")
    def pagination_only(self) -> str | None:
        """Refuse a place of the arrows on a site with cards."""
        if self.kind == "cards" and self.align != "center":
            return "expected kind 'pagination' for align, got 'cards' instead"
        return None

    @on("doctree-read", priority=340)
    def refuse_fields(self, app: Sphinx, _doctree: nodes.document) -> None:
        """Refuse a field of the cards on a site with pagination.

        :param app: The Sphinx application.
        :param _doctree: The page, just read.
        :raises KamikiError: For a field of this group, with kind
            `pagination`.
        """
        if self.kind != "pagination":
            return
        found = app.env.metadata[app.env.docname]
        for field in self.spec.fields.values():
            if field in found:
                source = str(app.env.doc2path(app.env.docname))
                raise KamikiError(
                    f":{field}: expected kind 'cards', got 'pagination'"
                    " instead",
                    source,
                    line_of(source, f":{field}"),
                )

    @on("env-check-consistency")
    def check_pages(self, app: Sphinx, env: BuildEnvironment) -> None:
        """Check that each named page exists.

        :param app: The Sphinx application.
        :param env: The build environment, with all pages read.
        :raises KamikiError: For a page in `skip` or `:km-pager-pages:`
            that the site does not have.
        """
        for name in self.skip:
            if name in env.found_docs:
                continue
            message = f"expected a page of the site, got {name} instead"
            if OVERRIDE in app.config.overrides:
                raise KamikiError(f"-D {OVERRIDE}: {message}")
            conf_py = p.join(app.confdir, "conf.py")
            raise KamikiError(
                f"kamiki.conf.pager.skip: {message}",
                conf_py,
                line_of(conf_py, "kamiki.conf.pager.skip"),
            )
        field = self.spec.fields["pages"]
        for page in sorted(env.found_docs):
            for name in env.metadata.get(page, {}).get(field, ()):
                if name not in env.found_docs:
                    source = str(env.doc2path(page))
                    raise KamikiError(
                        f":{field}: expected a page of the site, got"
                        f" {name} instead",
                        source,
                        line_of(source, f":{field}"),
                    )

    @property
    def cards(self) -> tuple[Card, ...]:
        """Return the cards of the page, in the order of the toctrees.

        A page with `:km-pager-pages:` shows those pages. Else it shows
        `before` pages before it and `after` pages after it, and at an
        end of the site the strip fills from the other side. The root
        page and the skipped pages are never cards. A site of one page
        and a page in no toctree show no cards.
        """
        if self.kind != "cards":
            return ()
        names = self.pages or self.chosen[0]
        return tuple(self.card(name) for name in names)

    @property
    def start(self) -> int:
        """Return the card where the strip opens: the next page."""
        if self.kind != "cards" or self.pages:
            return 0
        return self.chosen[1]

    @functools.cached_property
    def chosen(self) -> tuple[list[str], int]:
        """The pages around the page and the place of the next page.

        The pages are in the order of the toctrees. The page reads them
        one time, for its cards and its start.
        """
        order = order_of(self._app)
        if self.pagename not in order:
            return [], 0
        skipped = skipped_of(self._app)
        at = order.index(self.pagename)
        root = self._app.config.root_doc
        before = [
            name for name in order[:at] if name != root and name not in skipped
        ]
        after = [
            name
            for name in order[at + 1 :]
            if name != root and name not in skipped
        ]
        some_before = min(self.before, len(before))
        some_after = min(self.after, len(after))
        more_after = min(len(after), some_after + self.before - some_before)
        more_before = min(len(before), some_before + self.after - some_after)
        found = before[len(before) - more_before :] + after[:more_after]
        return found, more_before

    def card(self, name: str) -> Card:
        """Return the card of one page.

        :param name: The page of the card.
        :return: The card, with the address from the page that shows
            it. The day shows when the plugin last_updated is on and
            the page of the card does not hide it.
        """
        builder = self._app.builder
        node = self._app.env.titles.get(name)
        url = relative_uri(
            builder.get_target_uri(self.pagename), builder.get_target_uri(name)
        )
        updated = iso = ""
        shown = groups.get(LAST_UPDATED)
        day = Dates.current.day(name)
        if shown and day and not shown.current.page(name).hide:
            updated = Dates.current.written(day)
            iso = day.isoformat()
        return Card(
            url or "#",
            node.astext() if node else name,
            toctree.section_of(self._app, name),
            updated,
            iso,
        )


def skipped_of(app: Sphinx) -> frozenset[str]:
    """Return the pages that no card shows.

    The machinery reads them one time for each build.

    :param app: The Sphinx application.
    :return: The pages of `kamiki.conf.pager.skip`, and each page with
        `:km-pager-skip:`.
    """
    found = vars(app.builder).get(SKIPPED)
    if found is None:
        field = Pager.spec.fields["skip"]
        found = frozenset(Pager.current.skip) | {
            name
            for name, metadata in app.env.metadata.items()
            if metadata.get(field)
        }
        vars(app.builder)[SKIPPED] = found
    return t.cast("frozenset[str]", found)


def order_of(app: Sphinx) -> list[str]:
    """Return the pages in the order of the toctrees, from the root.

    The machinery reads the order one time for each build.

    :param app: The Sphinx application.
    :return: The root page, then each page that its `next` gives.
    """
    found = vars(app.builder).get(ORDER)
    if found is None:
        relations = app.env.collect_relations()
        name: str | None = app.config.root_doc
        found = []
        seen: set[str] = set()
        while name and name in relations and name not in seen:
            found.append(name)
            seen.add(name)
            name = relations[name][2]
        vars(app.builder)[ORDER] = found
    return t.cast("list[str]", found)
