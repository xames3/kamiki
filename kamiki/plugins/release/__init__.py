"""\
Kamiki Release
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 29 December 2026
Last updated on: 29 December 2026

One entry of a changelog, with its version and its changes. A page has
one for each version, the latest first::

    .. release:: Bylines everywhere
        :version: 0.2.0
        :above: `v0.2.0 <https://github.com/xames3/kamiki>`_, build 41
        :below: Names, pictures and a reading time.

        Added
            - The ``byline`` directive
        Fixed
            - The copy button on a phone

        .. button:: Read the guide
            :doc: byline

Each term of a definition list is a type of change. Its changes have
its icon at the left and its name at the right. A site adds its own
types, and it says how it writes a version::

    kamiki.conf.release.types = {"security": "shield-halved"}
    kamiki.conf.release.versions = "calendar"

A calendar version is a date, so Kamiki checks that the latest one is
first. The author knows the order of semantic versions, as `0.1.5` can
come after `0.2.0`. A link to a release has its version, for example
:ref:`0.2.0`, so a site uses each version once.
"""

import datetime as dt
import random
import re
import types
import typing as t

from docutils import nodes
from sphinx import addnodes
from sphinx.locale import get_translator

from kamiki.machinery import N_
from kamiki.machinery import Directive
from kamiki.machinery import Translator
from kamiki.machinery import on
from kamiki.machinery import rule
from kamiki.machinery.config import source_of
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import ItemError
from kamiki.machinery.contracts import Line
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import located
from kamiki.machinery.directives import Linking
from kamiki.machinery.directives import contents
from kamiki.machinery.directives import stop
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import unknown
from kamiki.machinery.icons import Icons
from kamiki.machinery.templates import PARTS
from kamiki.machinery.templates import km_directive
from kamiki.machinery.templates import use_of

if t.TYPE_CHECKING:
    from collections.abc import Iterator

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment

    from kamiki.machinery.errors import Form

KEPT: t.Final[str] = "km-release-versions"
NUMBER: t.Final[str] = r"(?:0|[1-9][0-9]*)"
MARK: t.Final[str] = rf"(?:{NUMBER}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
SEMANTIC: t.Final[re.Pattern[str]] = re.compile(
    rf"{NUMBER}\.{NUMBER}\.{NUMBER}(?:-{MARK}(?:\.{MARK})*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
CALENDAR: t.Final[re.Pattern[str]] = re.compile(
    r"([1-9][0-9]{3})\.([1-9][0-9]?)\.([1-9][0-9]?)"
)
TYPES: t.Final[dict[str, str]] = {
    "added": N_("Added"),
    "changed": N_("Changed"),
    "deprecated": N_("Deprecated"),
    "fixed": N_("Fixed"),
    "removed": N_("Removed"),
}


class Types(Mapping):
    """The types of changes that a site adds, each with its icon."""

    def check(
        self, value: t.Any, form: Form = repr
    ) -> types.MappingProxyType[str, t.Any]:
        """Read the types, and refuse one that each site has."""
        found = super().check(value, form)
        for name in value:
            if name.strip().lower() in TYPES:
                raise ItemError(
                    name,
                    "expected a type that Kamiki doesn't have, got"
                    f" {form(name)} instead. Set its icon in"
                    " kamiki.conf.icons.names",
                    unknown=True,
                )
        return found


class km_changes(nodes.General, nodes.Element):
    """The list of the changes of a release."""


class km_change(nodes.General, nodes.Element):
    """One change, with the icon and the name of its type."""


class Release(Directive):
    """The release directive.

    The argument is the title, and a release without one has its
    version as the title. The title, `above` and `below` take roles.
    Each button goes below the title and its texts, wherever it is in
    the content.

    Options::

        - `version`: The version, for example `0.2.0`, or `2026.12.29`
          with calendar versions. Each release needs one.
        - `above`: The small text above the title, for example the tag
          with its link. Without it, the version is there.
        - `below`: The grey text below the title.
        - `shuffle`: Whether the changes of all types are mixed. The
          version sets the order, so it's the same in each build.
        - `class`: More classes for the release.
        - `name`: One more name for links.
    """

    has_content = True
    holds = "button"
    section = ("title", "version")
    whole = True
    title = Line(argument=True, optional=True)
    version = Text()
    above = Line()
    below = Line()
    shuffle = Switch(default=False)
    versions = Choice(
        "semantic", "calendar", default="semantic", config=True, option=False
    )
    types = Types(
        Text(lower=True), Icon(), default={}, config=True, option=False
    )
    icons = {
        "added": "fa-solid fa-star",
        "changed": "fa-solid fa-bolt",
        "deprecated": "fa-solid fa-hourglass-end",
        "fixed": "fa-solid fa-wrench",
        "removed": "fa-solid fa-trash",
    }

    @rule("version")
    def is_a_version(self) -> str | None:
        """Refuse a version that isn't in the form of the site."""
        if self.versions == "calendar":
            if day_of(self.version):
                return None
            example = "2026.12.29"
        elif SEMANTIC.fullmatch(self.version):
            return None
        else:
            example = "0.2.0"
        return (
            f"expected a {self.versions} version such as {example}, got"
            f" {self.version} instead"
        )

    @rule("shuffle")
    def has_changes(self) -> str | None:
        """Refuse a shuffle with nothing to mix."""
        if not self.shuffle or next(groups_in(self._node), None):
            return None
        return "expected a list of changes with it, got none instead"

    @on("config-inited", priority=120)
    def draw_types(self, _app: Sphinx, _config: SphinxConfig) -> None:
        """Draw the icon of each type of the site one time.

        :param _app: The Sphinx application.
        :param _config: The Sphinx configuration.
        """
        drawn = {}
        for name, icon in self.types.items():
            try:
                drawn[name] = Icons.current.draw(icon)
            except ValueError as error:
                source = source_of(self.spec.group, "types")
                message = located(source.where, ItemError(name, error))
                raise KamikiError(message, *source.place) from None
        self.types = types.MappingProxyType(drawn)

    @on("doctree-read", priority=400)
    def arrange(self, app: Sphinx, doctree: nodes.document) -> None:
        """Put the buttons first, and make one list of the changes.

        This runs after the check of the rules. It also keeps the
        versions of the page, for `check_versions`.

        :param app: The Sphinx application.
        :param doctree: The page that Sphinx just read.
        """
        kept: list[tuple[str, int]] = []
        for node in doctree.findall(km_directive):
            use = use_of(node, app.env.docname, doctree)
            if not isinstance(use, Release):
                continue
            if kept and use.versions == "calendar":
                use.follows(kept[-1][0])
            kept.append((use.version, node.line or 0))
            use.raise_buttons()
            for group in list(groups_in(node)):
                group.replace_self(use.changes_of(group))
        if kept:
            app.env.metadata[app.env.docname][KEPT] = kept

    @on("env-check-consistency")
    def check_versions(self, _app: Sphinx, env: BuildEnvironment) -> None:
        """Check that no two pages have the same version.

        :param _app: The Sphinx application.
        :param env: The build environment, after Sphinx read all pages.
        :raises KamikiError: For the second page with a version.
        """
        seen: dict[str, str] = {}
        for page in sorted(env.found_docs):
            for version, line in env.metadata[page].get(KEPT, ()):
                if version in seen:
                    raise KamikiError(
                        f"{self.spec.name}: :version: expected once on a"
                        f" site, got {version} on {seen[version]} and {page}"
                        " instead",
                        str(env.doc2path(page)),
                        line,
                    )
                seen[version] = page

    def follows(self, later: str) -> None:
        """Stop the build when the release above it is older.

        :param later: The calendar version of the release above it.
        :raises KamikiError: For a version that is later than `later`.
        """
        above, own = day_of(later), day_of(self.version)
        if above and own and own > above:
            message = (
                f"expected {later} or earlier, got {self.version} instead"
            )
            stop(self.spec, self._node, message, "version")

    def raise_buttons(self) -> None:
        """Put each button before the rest of the content."""
        node = self._node
        links = [each._node for each in self.held if isinstance(each, Linking)]
        lines, buttons, rest = [], [], []
        for child in node.children:
            if isinstance(child, PARTS):
                lines.append(child)
            elif child in links or (
                isinstance(child, addnodes.only)
                and all(each in links for each in contents(child))
            ):
                buttons.append(child)
            else:
                rest.append(child)
        node.children = [*lines, *buttons, *rest]

    def changes_of(self, group: nodes.definition_list) -> km_changes:
        """Return the changes of a definition list as one list.

        :param group: The list. Each term is a type of change.
        :return: The changes, each with the name of its type.
        """
        made: list[km_change] = []
        for item in group.children:
            term, *_, definition = item.children
            name = self.type_of(term)
            made += (
                km_change("", *part, km_type=name, km_label=term.astext())
                for part in parts_of(definition)
            )
        if self.shuffle:
            random.Random(self.version).shuffle(made)
        return km_changes("", *made)

    def type_of(self, term: nodes.Node) -> str:
        """Return the type of change that a term names.

        :param term: The term, in English or in the language of the
            site.
        :return: The type, for example `added`.
        :raises KamikiError: For a term that isn't a type.
        """
        said = term.astext().strip()
        translate = get_translator().gettext
        known = {name: translate(text) for name, text in TYPES.items()}
        known |= {name: name for name in self.types}
        for name, label in known.items():
            if said.lower() in (name, label.lower()):
                break
        else:
            names = known.values()
            message = unknown("a known type of change", said, names, str)
            stop(self.spec, term, message)
        return name

    def icon_of(self, name: str) -> str:
        """Return the drawn icon of a type of change.

        :param name: The type, for example `added`.
        :return: The classes of the icon.
        """
        return str(self.types.get(name) or self.icons[name])


class ReleaseChanges(Translator):
    """The changes of a release, as the HTML writer writes them."""

    def visit_km_changes(self, node: km_changes) -> None:
        """Open the list.

        :param node: The list.
        """
        names = str(Release.current.bem.changes)
        self.body.append(self.starttag(node, "ul", CLASS=names))

    def depart_km_changes(self, _node: km_changes) -> None:
        """Close the list.

        :param _node: The list.
        """
        self.body.append("</ul>\n")

    def visit_km_change(self, node: km_change) -> None:
        """Open a change, with its icon and the words for it.

        :param node: The change.
        """
        bem = Release.current.bem
        icon = Release.current.icon_of(node["km_type"])
        self.body += (
            self.starttag(node, "li", "", CLASS=str(bem.change)),
            self.km_icon(icon, str(bem.sign)),
            f'<span class="km-sr-only">{self.encode(node["km_label"])}: ',
            f'</span><div class="{bem.text}">',
        )

    def depart_km_change(self, node: km_change) -> None:
        """Close a change, with the name of its type.

        :param node: The change.
        """
        self.body += (
            f'</div><span class="{Release.current.bem.tag}"',
            f' aria-hidden="true">{self.encode(node["km_label"])}',
            "</span></li>\n",
        )


def day_of(version: str) -> dt.date | None:
    """Return the day of a calendar version.

    :param version: The version, for example `2026.12.29`.
    :return: The day, or `None` when it isn't a day of the calendar.
    """
    if not (found := CALENDAR.fullmatch(version)):
        return None
    try:
        return dt.date(*map(int, found.groups()))
    except ValueError:
        return None


def groups_in(node: nodes.Element) -> Iterator[nodes.definition_list]:
    """Give each list of changes that a release holds directly.

    :param node: The node of the release.
    :return: The definition lists. One in a note or in another list
        isn't a list of changes.
    """
    for each in contents(node):
        if isinstance(each, nodes.definition_list):
            yield each


def parts_of(definition: nodes.Node) -> Iterator[list[nodes.Node]]:
    """Give the content of each change of one type.

    :param definition: What is below the term.
    :return: The content of each item of a bullet list. Each other part
        is one change.
    """
    for child in definition.children:
        if isinstance(child, nodes.bullet_list):
            yield from (list(item.children) for item in child.children)
        else:
            yield [child]
