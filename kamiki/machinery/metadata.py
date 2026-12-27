"""\
Kamiki Metadata
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 26 December 2026

The metadata of a page is the list of fields above its title. A value
with `metadata=True` is also a field. Its group and its name give the
name of the field::

    class Feedback(Config):
        url = Url(schemes=("https", "http", "mailto"), metadata=True)

gives `:km-feedback-url:`. When Sphinx reads a page, the machinery
checks each `km-` field with the contract of its value. It keeps the
checked value in `env.metadata`, where `Config.page` reads it.
"""

import typing as t

from docutils import nodes

from kamiki.machinery import config
from kamiki.machinery import events
from kamiki.machinery.config import line_of
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import inactive
from kamiki.machinery.errors import option
from kamiki.machinery.errors import unknown
from kamiki.machinery.site import Page

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx

PREFIX: t.Final[str] = "km-"

fields: t.Final[dict[str, tuple[type[config.Config], str]]] = {}
off_fields: t.Final[dict[str, str]] = {}


def add_fields() -> None:
    """Register the field of each value of the active groups.

    :raises KamikiError: For two values with one field, for example
        `nav.tagline.hide` and `nav.tagline_hide`.
    """
    fields.clear()
    off_fields.clear()
    for group, plugin in config.off_groups.items():
        for field in config.classes[group].spec.fields.values():
            off_fields[field] = plugin
    for cls in config.groups.values():
        for name, field in cls.spec.fields.items():
            if other := fields.get(field):
                message = config.shared(option(field), other, (cls, name))
                raise KamikiError(message, *cls.spec.values[name].place)
            fields[field] = cls, name


def read(field: str, text: str) -> t.Any:
    """Read the text of a field with the contract of its value.

    :param field: The field, for example `km-pager-title`.
    :param text: The text of the field.
    :return: The checked value.
    :raises ValueError: For a value that its contract refuses or that
        has no effect on the site.
    """
    cls, name = fields[field]
    value = cls.spec.values[name].parse(text)
    if message := config.unmet(cls, name):
        raise ValueError(message)
    return value


@events.on("doctree-read", priority=300)
def read_fields(app: Sphinx, doctree: nodes.document) -> None:
    """Check each `km-` field of a page and keep its value.

    A page gives its fields above its title::

        :km-page-title: SlowTorch utilities
        :km-feedback-title: Is a utility missing?
        :km-feedback-button: Tell me

        Utilities
        =========

    This runs before Sphinx reads the fields at priority 500. It takes
    each `km-` field out of the page and puts its checked value in
    `env.metadata`. Sphinx then reads the other fields.

    The robots of `.. meta::` are the robots of the page too, so a page
    gives them in one place only.

    :param app: The Sphinx application.
    :param doctree: The page that Sphinx just read.
    :raises KamikiError: For a field below the title, or a field that
        the page gives two times. Also for an unknown field, or a field
        of a plugin that is off. Also for a value that its contract
        refuses or that has no effect on the site.
    """
    found = app.env.metadata[app.env.docname]
    places: dict[str, tuple[str, int]] = {}
    for field in tuple(doctree.findall(nodes.field)):
        name = field[0].astext()
        if not name.startswith(PREFIX):
            continue
        place = places[name] = (
            field.source or doctree["source"],
            field.line or 0,
        )
        if not isinstance(field.parent, nodes.docinfo):
            raise KamikiError(
                f":{name}: expected above the title, got below the title"
                " instead",
                *place,
            )
        if name in found:
            raise KamikiError(
                f":{name}: expected once, got twice instead", *place
            )
        if name in off_fields:
            raise KamikiError(
                f":{name}: " + inactive("a field", off_fields[name]), *place
            )
        if name not in fields:
            raise KamikiError(
                "metadata: "
                + unknown(
                    "a valid Kamiki field",
                    name,
                    fields,
                    option,
                    config.disabled_fix(),
                ),
                *place,
            )
        try:
            found[name] = read(name, field[1].astext())
        except (TypeError, ValueError) as error:
            raise KamikiError(f":{name}: {error}", *place) from None
        field.parent.remove(field)
    robots = Page.spec.fields["robots"]
    for meta in doctree.findall(nodes.meta):
        if meta.get("name") != "robots":
            continue
        if robots in places:
            raise KamikiError(
                f":{robots}: expected once, got twice instead; remove it or"
                " the robots of .. meta::",
                *places[robots],
            )
        source = doctree["source"]
        try:
            found[robots] = read(robots, meta["content"])
        except (TypeError, ValueError) as error:
            raise KamikiError(
                f"meta: :robots: {error}", source, line_of(source, ":robots")
            ) from None
