"""\
Kamiki Last Updated
===================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 14 December 2026

The day of the last change of a page, first in the line above its
title. The day and its format come from the dates of the machinery. A
site hides the day on each page::

    kamiki.conf.last_updated.hide = True

A page hides it above its title::

    :km-last-updated-hide:
"""

import typing as t

from kamiki.machinery import Config
from kamiki.machinery.contracts import Switch
from kamiki.machinery.dates import Dates


class LastUpdated(Config):
    """The day of the last change of each page.

    :cvar hide: Hide the day on each page, or on one page with
        `:km-last-updated-hide:`.
    """

    hide = Switch(default=False, metadata=True)

    if t.TYPE_CHECKING:
        pagename: str

    @property
    def iso(self) -> str:
        """Return the day of the page as `2026-03-02`, or nothing."""
        day = Dates.current.day(self.pagename)
        return day.isoformat() if day else ""
