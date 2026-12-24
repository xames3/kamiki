"""\
Kamiki Credit
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 24 December 2026

The line "Styled and extended with Kamiki." in the footer, with a link
to the docs of Kamiki. It is off until a site turns it on::

    kamiki.conf.plugins.enabled = ["credit"]

A page hides it above its title::

    :km-credit-hide:
"""

import typing as t

from kamiki.machinery import Config
from kamiki.machinery.contracts import Switch
from kamiki.machinery.site import Links

URL: t.Final[str] = "https://xa.mes3.dev/docs/kamiki/"


class Credit(Config):
    """The credit line in the footer of each page.

    :cvar hide: Whether the line is hidden on each page, or on one page
        with `:km-credit-hide:`.
    """

    load = False
    hide = Switch(default=False, metadata=True)

    @property
    def url(self) -> str:
        """Return the address of the docs of Kamiki."""
        return URL

    @property
    def new_tab(self) -> bool:
        """Return whether the link opens in a new tab."""
        return Links.current.opens(URL)
