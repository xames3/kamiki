"""\
Kamiki Breadcrumbs
==================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 24 December 2026

The trail of a page in the line above its title: each page above it,
then the page itself. It comes after the section of the page::

    Docs >> Kamiki > Directives > byline

The first item keeps its full text. A long later item ends in `...`,
and the long items share the room. On a phone the line shows only the
page above. A site hides the trail on each page::

    kamiki.conf.breadcrumbs.hide = True

A page hides it above its title::

    :km-breadcrumbs-hide:
"""

from kamiki.machinery import Config
from kamiki.machinery.contracts import Switch


class Breadcrumbs(Config):
    """The trail of each page in the line above its title.

    :cvar hide: Whether the trail is hidden on each page, or on one
        page with `:km-breadcrumbs-hide:`.
    """

    hide = Switch(default=False, metadata=True)
    icons = {"first": "angles-right", "next": "angle-right"}
    free = {
        "angles-right": "fa-solid fa-angles-right",
        "angle-right": "fa-solid fa-angle-right",
    }
