"""\
Kamiki Machinery
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 09 December 2026

The machinery of Kamiki. It gives the bases and the tools that each
plugin uses.
"""

from kamiki.machinery.config import Config
from kamiki.machinery.directives import Directive
from kamiki.machinery.events import on
from kamiki.machinery.roles import Role

__all__: list[str] = ["Config", "Directive", "Role", "on"]
