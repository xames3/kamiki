"""\
Kamiki Scroll to Top
====================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 24 December 2026

The round button that leads back to the top of a page. A ring around it
shows how far down the page the reader is. It shows when the reader
scrolls up, or at the end of the page, and it needs the script. It is
off until a site turns it on::

    kamiki.conf.plugins.enabled = ["scrolltop"]

A page hides it above its title::

    :km-scrolltop-hide:
"""

from kamiki.machinery import Config
from kamiki.machinery.contracts import Switch


class Scrolltop(Config):
    """The button that leads back to the top of each page.

    :cvar hide: Whether the button is hidden on each page, or on one
        page with `:km-scrolltop-hide:`.
    """

    load = False
    hide = Switch(default=False, metadata=True)
    icons = {"button": "fa-solid fa-chevron-up"}
