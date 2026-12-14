"""\
Kamiki Toctree
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 12 December 2026
Last updated on: 14 December 2026

The top nav and the sidebar, read from the toctrees of the root page.
Sphinx resolves them one time for each build, with the titles and the
line of each page. Each page then gets its own links, relative to the
page, with only its own branch open below the first level::

    .. toctree::
        :caption: Docs
        :hidden:

        docs/slowtorch/index

gives the group "Docs": a section with a dropdown in the top nav, and a
caption above a list in the sidebar. Both link to SlowTorch.
"""

import dataclasses
import posixpath
import typing as t

import markupsafe
from docutils import nodes
from sphinx import addnodes
from sphinx.environment.adapters.toctree import global_toctree_for_doc
from sphinx.util import url_re
from sphinx.util.osutil import relative_uri

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.builders.html import StandaloneHTMLBuilder

LINE: t.Final[str] = "km-nav-tagline"
SECTIONS: t.Final[str] = "kamiki_sections"


@dataclasses.dataclass(frozen=True, slots=True)
class Entry:
    """One caption, page, heading or address of the nav.

    The machinery makes each entry one time for each build.

    :param title: The title as HTML, with its icons.
    :param target: The address from the root of the output, for
        example `docs/slowtorch/index.html`, a full address, or nothing
        for a caption.
    :param anchor: The anchor of a heading, for example `#install-it`.
    :param docname: The page, or nothing for a caption or an address.
    :param tagline: The line of the page in a dropdown.
    :param pages: The page and each page below it.
    :param entries: The entries below it.
    """

    title: markupsafe.Markup
    target: str = ""
    anchor: str = ""
    docname: str = ""
    tagline: str = ""
    pages: frozenset[str] = frozenset()
    entries: tuple[Entry, ...] = ()


@dataclasses.dataclass(frozen=True, slots=True)
class Link:
    """One section or link of the nav, as one page shows it.

    :param title: The title as HTML, with its icons.
    :param url: The address from the page, or nothing for a caption.
    :param tagline: The line of the page in a dropdown.
    :param current: Whether the link goes to the page itself.
    :param links: The links below it, which make its dropdown.
    """

    title: markupsafe.Markup
    url: str
    tagline: str
    current: bool
    links: tuple[Link, ...]


def entries(
    app: Sphinx, *, includehidden: bool, maxdepth: int, titles_only: bool
) -> tuple[Entry, ...]:
    """Read the toctrees of the root page, one group for each.

    The title of a group is the caption of its toctree, or nothing for
    a toctree without a caption. The entries of a group are its pages.

    :param app: The Sphinx application.
    :param includehidden: Whether a hidden toctree is read.
    :param maxdepth: The depth, or 0 for the depth of each toctree.
    :param titles_only: Whether a page shows no headings below it.
    :return: The groups.
    """
    builder = t.cast("StandaloneHTMLBuilder", app.builder)
    root = app.config.root_doc
    tree = global_toctree_for_doc(
        app.env,
        root,
        builder,
        tags=builder.tags,
        includehidden=includehidden,
        maxdepth=maxdepth,
        titles_only=titles_only,
    )
    if tree is None:
        return ()
    names = {
        builder.get_relative_uri(root, name): name
        for name in app.env.found_docs
    }
    base = posixpath.dirname(builder.get_target_uri(root))
    metadata = app.env.metadata

    def read(item: nodes.Element) -> Entry:
        """Read one list item and the items below it."""
        reference = next(item.findall(nodes.reference))
        uri = reference["refuri"]
        below = tuple(
            read(each)
            for child in item.children
            if isinstance(child, nodes.bullet_list)
            for each in child.children
            if isinstance(each, nodes.list_item)
        )
        title = titled(builder, reference)
        if url_re.match(uri):
            return Entry(title, uri, entries=below)
        path, mark, anchor = uri.partition("#")
        docname = names.get(path, "")
        if docname:
            target = builder.get_target_uri(docname)
        else:
            target = posixpath.normpath(posixpath.join(base, path))
        return Entry(
            title,
            target,
            mark + anchor,
            docname,
            metadata.get(docname, {}).get(LINE, ""),
            frozenset((docname,)).union(*(each.pages for each in below)),
            below,
        )

    found: list[Entry] = []
    caption = None
    for child in tree.children:
        if isinstance(child, nodes.title):
            caption = markupsafe.escape(child.astext())
        elif isinstance(child, nodes.bullet_list):
            items = tuple(
                read(each)
                for each in child.children
                if isinstance(each, nodes.list_item)
            )
            pages = frozenset().union(*(each.pages for each in items))
            title = caption or markupsafe.Markup()
            found.append(Entry(title, pages=pages, entries=items))
            caption = None
    return tuple(found)


def titled(
    builder: StandaloneHTMLBuilder, reference: nodes.Element
) -> markupsafe.Markup:
    """Return the title of a link as HTML.

    :param builder: The HTML builder.
    :param reference: The link of the toctree.
    :return: The title. A title with only text is escaped; another
        title, for example one with an icon, is rendered.
    """
    if all(isinstance(each, nodes.Text) for each in reference.children):
        return markupsafe.escape(reference.astext())
    title = addnodes.compact_paragraph("", "", *reference.children)
    html = builder.render_partial(title)["fragment"].strip()
    return markupsafe.Markup(html)  # noqa: S704


def sections(
    found: tuple[Entry, ...], pagename: str, builder: StandaloneHTMLBuilder
) -> tuple[Link, ...]:
    """Return the groups of the toctrees, as one page shows them.

    The entries below the first level of a group show only on the
    branch of the page, as Sphinx collapses a toctree.

    :param found: The groups of the build.
    :param pagename: The page, for example `docs/slowtorch/index`.
    :param builder: The HTML builder.
    :return: The groups, with addresses from the page.
    """
    page = builder.get_target_uri(pagename)

    def link(entry: Entry, *, opened: bool) -> Link:
        """Return one link and, when it is open, the links below it."""
        if not entry.target or url_re.match(entry.target):
            url = entry.target
        else:
            url = relative_uri(page, entry.target) + entry.anchor or "#"
        below = entry.entries if opened or pagename in entry.pages else ()
        return Link(
            entry.title,
            url,
            entry.tagline,
            entry.docname == pagename and not entry.anchor,
            tuple(link(each, opened=False) for each in below),
        )

    return tuple(link(entry, opened=not entry.target) for entry in found)


def section_of(app: Sphinx, pagename: str) -> markupsafe.Markup:
    """Return the section of a page: the caption of its toctree.

    The section is the caption of the toctree of the root page that
    lists the page, or the top page above it. The machinery reads the
    sections one time for each build.

    :param app: The Sphinx application.
    :param pagename: The page, for example `docs/slowtorch/tensor`.
    :return: The caption as HTML, or nothing for the root page, a page
        in a toctree without a caption and a page in no toctree.
    """
    found = vars(app.builder).get(SECTIONS)
    if found is None:
        found = vars(app.builder)[SECTIONS] = sections_of(app)
    return found.get(pagename, markupsafe.Markup())


def sections_of(app: Sphinx) -> dict[str, markupsafe.Markup]:
    """Return the section of each page that has one.

    :param app: The Sphinx application.
    :return: The caption of each page, by its name.
    """
    root = app.config.root_doc
    captions: dict[str, markupsafe.Markup] = {}
    for tree in app.env.get_doctree(root).findall(addnodes.toctree):
        if caption := tree.get("caption"):
            for name in tree["includefiles"]:
                captions.setdefault(name, markupsafe.escape(caption))
    relations = app.env.collect_relations()
    found: dict[str, markupsafe.Markup] = {}
    for name in relations:
        top, seen = name, {name}
        while (parent := relations[top][0]) and parent != root:
            if parent in seen or parent not in relations:
                break
            top = parent
            seen.add(top)
        if parent == root and top in captions:
            found[name] = captions[top]
    return found
