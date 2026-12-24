"""\
Kamiki Show More
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 19 December 2026
Last updated on: 24 December 2026

The fold of a long page. A page that takes `more.after` minutes or
more to read shows one screen of text, and a button below the fold
opens the rest. The reading time comes from `reading.speed`::

    kamiki.conf.more.after = 8

A page keeps its full text with a field above its title::

    :km-more-hide:

The text below the fold is in the page, so search and the find of the
browser read it. Without the script, the page shows the full text.
"""

import typing as t

from kamiki.machinery import Config
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.reading import Reading


class More(Config):
    """The fold of a long page.

    :cvar after: The reading time in minutes from which a page folds,
        from 3 to 8.
    :cvar hide: Whether each page stays open, or one page with
        `:km-more-hide:`.
    """

    after = Number(int, min=3, max=8, default=5)
    hide = Switch(default=False, metadata=True)
    icons = {"button": "fa-solid fa-chevron-down"}
    head_order = 20

    if t.TYPE_CHECKING:
        pagename: str

    @property
    def folds(self) -> bool:
        """Return whether the page folds."""
        return not self.hide and (
            Reading.current.time(self.pagename) >= self.after
        )
