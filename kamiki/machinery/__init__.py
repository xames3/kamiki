"""\
Kamiki Machinery
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 24 December 2026

The machinery of Kamiki. It gives the bases and the tools that each
plugin uses.
"""

from kamiki.machinery.config import Config
from kamiki.machinery.config import rule
from kamiki.machinery.directives import Directive
from kamiki.machinery.directives import disallow
from kamiki.machinery.events import on
from kamiki.machinery.roles import Role
from kamiki.machinery.templates import N_
from kamiki.machinery.translators import Translator

__all__: list[str] = [
    "N_",
    "Config",
    "Directive",
    "Role",
    "Translator",
    "disallow",
    "on",
    "rule",
]
