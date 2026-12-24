"""\
Kamiki Typewrite Role
=====================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

Words that are typed and deleted one after another, as a person types::

    I teach :typewrite:`Programming|Cloud Computing|Data Analysis`.
    I teach :typewrite:`Python|Sphinx <key: 100ms; rest: 2s>`.

A link, the search, a screen reader and a page with no script get all
the words as a list, for example `Python and Sphinx`. The paragraph
keeps the height that it needs with its longest word.
"""

from sphinx.locale import _

from kamiki.machinery import Role
from kamiki.machinery.contracts import Duration
from kamiki.machinery.contracts import Words


class Typewrite(Role):
    """The typewrite role.

    Options::

        - `interval`: How long a typed word stays, from 2s to 15s.
        - `rest`: The wait after a word is deleted, from 0.2s to 5s.
        - `key`: The time to type one letter, from 0.02s to 0.5s.
        - `delete`: The time to delete one letter, from 0.02s to 0.5s.
        - `class`: More classes for the words.
    """

    text = Words(max=45)
    interval = Duration(min=2, max=15)
    rest = Duration(min=0.2, max=5)
    key = Duration(min=0.02, max=0.5)
    delete = Duration(min=0.02, max=0.5)

    @property
    def plain(self) -> str:
        """Return the words as a list, for example `a, b and c`."""
        *words, last = self.text
        return _("%(words)s and %(last)s") % {
            "words": ", ".join(words),
            "last": last,
        }
