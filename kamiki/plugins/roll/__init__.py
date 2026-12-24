"""\
Kamiki Roll Role
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

Words that take the place of each other. Each letter of the old word
folds away and the letter of the new one stands up, one after another
from the left::

    Rebuilding NumPy to :roll:`understand|learn|rebuild` it.
    :roll:`Hello.|Ciao. <interval: 3s; duration: 700ms; stagger: 45ms>`

A link, the search and a page with no script show the first word. The
paragraph keeps the height that it needs with its longest word.
"""

from kamiki.machinery import Role
from kamiki.machinery.contracts import Duration
from kamiki.machinery.contracts import Words


class Roll(Role):
    """The roll role.

    Options::

        - `interval`: How long a word stays, from 2s to 15s.
        - `duration`: How long one letter rolls, from 0.1s to 2s.
        - `stagger`: The wait between two letters, from 0s to 0.5s.
        - `class`: More classes for the words.
    """

    text = Words(max=45)
    interval = Duration(min=2, max=15)
    duration = Duration(min=0.1, max=2)
    stagger = Duration(min=0, max=0.5)
