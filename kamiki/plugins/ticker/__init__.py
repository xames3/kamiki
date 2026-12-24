"""\
Kamiki Ticker Role
==================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

A number that counts up from zero when it comes into view. The settings
come after the number::

    We've :ticker:`2025` stars.
    We've :ticker:`2025 <format: short>` stars.
    We've :ticker:`2025 <format: short; duration: 1s>` stars.

Each digit rolls up from the bottom, and the last ones come in slowly.
A link, the search and a page with no script show the number as it is
at the end, for example `2k`.
"""

import typing as t

from kamiki.machinery import Role
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Duration
from kamiki.machinery.contracts import Number

LARGEST: t.Final[int] = 999_999_999
UNITS: t.Final[dict[str, int]] = {"k": 10**3, "m": 10**6, "b": 10**9}


class Ticker(Role):
    """The ticker role.

    Options::

        - `format`: How the number is written: `full`, or `short` with
          k, m or b.
        - `duration`: How long the count takes, from 0.1s to 5s.
        - `class`: More classes for the number.
    """

    text = Number(int, min=0, max=LARGEST)
    format = Choice("full", "short", default="full")
    duration = Duration(min=0.1, max=5)

    @property
    def plain(self) -> str:
        """Return the number in its format."""
        number = t.cast("int", self.text)
        return short(number) if self.format == "short" else str(number)


def short(number: int) -> str:
    """Return a number with k, m or b, and one decimal at most.

    :param number: The number, for example `12400`.
    :return: The short form, for example `12.4k`. A number below 1000
        stays as it is.
    """
    found = str(number)
    for unit, size in UNITS.items():
        if number < size and len(found) < 4:
            break
        tenths = (number * 10 + size // 2) // size
        whole, tenth = divmod(tenths, 10)
        found = f"{whole}.{tenth}".removesuffix(".0") + unit
        if whole < 1000:
            break
    return found
