"""\
Kamiki Machinery
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 08 December 2026

The core of Kamiki. It gives the bases and the tools that each plugin
uses.
"""

from kamiki.machinery.config import Config
from kamiki.machinery.events import on

__all__: list[str] = ["Config", "on"]
