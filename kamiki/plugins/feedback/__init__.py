"""\
Kamiki Feedback
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 24 December 2026

The feedback box after the content of a page. It shows when the site
or the page gives the address of the feedback. A `mailto:` address
opens an email with the title of the page in its subject. Another
address opens that page::

    kamiki.conf.feedback.url = "mailto:xa@mes3.dev"
    kamiki.conf.feedback.split = True

A page changes its own box above its title::

    :km-feedback-url: https://github.com/xames3/kamiki/issues/new
    :km-feedback-title: Is a utility missing?
    :km-feedback-button: Tell me
"""

import os
import typing as t
from urllib.parse import quote

from sphinx.locale import get_translator

from kamiki.machinery import Config
from kamiki.machinery.config import line_of
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import Switch
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.icons import Icons
from kamiki.machinery.site import Links

MAIL: t.Final[str] = "mailto:"


class Feedback(Config):
    """The feedback box after the content of each page.

    :cvar url: Where the feedback goes: a `mailto:` address, or the
        address of a page. The box shows only with one.
    :cvar subject: The subject of an email, where `%s` is the title of
        the page. The default is "Feedback about %s".
    :cvar title: The title of the box. The default is "Feedback".
    :cvar description: The text below the title. The default is "Tell
        us how this page can be improved."
    :cvar button: The text of the button. The default is "Submit".
    :cvar icon: The icon of the button, else a paper plane.
    :cvar split: Whether the title and the button share one row.
    :cvar hide: Whether the box is hidden on each page, or on one page
        with `:km-feedback-hide:`.
    """

    url = Url(schemes=("https", "http", "mailto"), metadata=True)
    subject = Text(max=120, metadata=True)
    title = Text(max=120, metadata=True)
    description = Text(metadata=True)
    button = Text(max=40, metadata=True)
    icon = Icon(metadata=True)
    split = Switch(default=False, metadata=True)
    hide = Switch(default=False, metadata=True)
    icons = {"button": "paper-plane"}
    free = {"paper-plane": "fa-regular fa-paper-plane"}

    if t.TYPE_CHECKING:
        pagename: str

    @property
    def link(self) -> str:
        """Return the address of the button, or nothing for no box.

        A `mailto:` address gets the subject, with the title of the
        page in place of `%s`.
        """
        if self.hide or not self.url:
            return ""
        url = str(self.url)
        if not url.startswith(MAIL):
            return url
        node = self._app.env.titles.get(self.pagename)
        title = node.astext() if node else ""
        subject = self.subject or get_translator().gettext("Feedback about %s")
        mark = "&" if "?" in url else "?"
        return f"{url}{mark}subject={quote(subject.replace('%s', title))}"

    @property
    def new_tab(self) -> bool:
        """Return whether the button opens in a new tab."""
        return Links.current.opens(self.link)

    @property
    def glyph(self) -> str:
        """Return the classes of the icon of the site or the page.

        It is empty when neither gives one, so the template draws the
        paper plane of `icons`.

        :raises KamikiError: For an icon of the page that the site
            cannot draw.
        """
        if not self.icon:
            return ""
        try:
            return Icons.current.draw(self.icon)
        except ValueError as error:
            field = self.spec.fields["icon"]
            if field in self._app.env.metadata.get(self.pagename, {}):
                where = f":{field}:"
                source = str(self._app.env.doc2path(self.pagename))
            else:
                where = "kamiki.conf.feedback.icon:"
                source = os.path.join(self._app.confdir, "conf.py")
            raise KamikiError(
                f"{where} {error}", source, line_of(source, where.rstrip(":"))
            ) from None
