"""\
Kamiki Email
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

A link that opens an email. The address comes after the text, or it is
the text. The subject comes after the text too::

    Send me an :email:`email <address: xa@mes3.dev>`.
    Send me an :email:`xa@mes3.dev`.
    Say :email:`xa@mes3.dev <subject: Hello>`.

An email with no subject gets the title of the page.
"""

import typing as t
from urllib.parse import quote

from docutils import nodes

from kamiki.machinery import Role
from kamiki.machinery import on
from kamiki.machinery.contracts import EMAIL
from kamiki.machinery.contracts import Text

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx

    from kamiki.machinery.errors import Form

UNTITLED: t.Final[str] = "km_untitled"
SUBJECT_LENGTH: t.Final[int] = 150


class Address(Text):
    """An email address, for example `xa@mes3.dev`."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the address."""
        address = super().check(value, form)
        if not EMAIL.fullmatch(address):
            raise ValueError(
                "expected an email address such as xa@mes3.dev, got"
                f" {form(value)} instead"
            )
        return address


class Email(Role):
    """The email role.

    Options::

        - `address`: The address of the email.
        - `subject`: The subject of the email, up to 150 characters.
        - `class`: More classes for the link.
    """

    address = Address()
    subject = Text(max=SUBJECT_LENGTH)

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Give the link, where the text can be the address.

        :return: The link, and no messages.
        :raises KamikiError: For a text that isn't an address, when the
            use gives none.
        """
        if not self.address:
            self.address = self.check("address", self.text)
        link = nodes.reference(
            self.rawtext,
            self.text or self.address,
            refuri=f"mailto:{self.address}",
            classes=self.options.get("classes", []),
        )
        if self.subject:
            name_subject(link, self.subject)
        else:
            link[UNTITLED] = True
        self.set_source_info(link)
        return [link], []

    @on("doctree-read")
    def title(self, _app: Sphinx, doctree: nodes.document) -> None:
        """Give the title of the page to each email with no subject.

        :param _app: The Sphinx application.
        :param doctree: The page, just read.
        """
        title = doctree.next_node(nodes.title)
        for link in doctree.findall(nodes.reference):
            if link.attributes.pop(UNTITLED, False) and title:
                name_subject(link, title.astext())


def name_subject(link: nodes.reference, subject: str) -> None:
    """Add a subject to the address of a link.

    :param link: The link of an email.
    :param subject: The subject, as a reader sees it.
    """
    link["refuri"] += f"?subject={quote(' '.join(subject.split()))}"
