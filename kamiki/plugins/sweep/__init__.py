"""\
Kamiki Sweep Role
=================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

Phrases that take the place of each other behind a band of light::

    :sweep:`Docs that teach|Code you can read and run`
    Docs you can :sweep:`read|search|share` with anyone.

A link, the search and a page with no script show the first phrase. The
paragraph keeps the height that it needs with its longest phrase.
"""

from kamiki.machinery import Role
from kamiki.machinery.contracts import Words


class Sweep(Role):
    """The sweep role.

    Options::

        - `class`: More classes for the phrases.
    """

    text = Words(max=120)
