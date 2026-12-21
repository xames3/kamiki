"""\
Kamiki Prefetch
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 20 December 2026
Last updated on: 20 December 2026

The fetch of the page that a reader opens next. A pointer that rests
on a link, focus or a finger on it fetches its page, and the next and
the previous pages come when the page is calm. It is on by default,
and a site turns it off::

    kamiki.conf.plugins.disabled = ["prefetch"]
"""

from kamiki.machinery import Config


class Prefetch(Config):
    """The fetch of the page that a reader opens next."""
