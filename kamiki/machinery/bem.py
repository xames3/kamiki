"""\
Kamiki BEM
==========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 26 December 2026
Last updated on: 29 December 2026

The names of the CSS classes of Kamiki. Each class has a block, and
the machinery makes it from the name of the group, the directive or
the role. `block` replaces the word::

    class Glyph(Role):
        role = "fa-icon"
        block = "glyph"

A subclass keeps the block of its parent, also with a new directive
or role name. Only its own `block` replaces it. A template reads the
names from `kamiki.<group>.bem`, `kamiki.directive.bem` or
`kamiki.role.bem`, so this gives `km-lists__tick`::

    {{ kamiki.lists.bem.tick }}

Python code reads the names of the active class, for example
`Lists.current.bem.tick`.
"""

import re
import typing as t

from kamiki.machinery.errors import KamikiError

WORDS: t.Final[str] = r"[a-z0-9]+(?:-[a-z0-9]+)*"
NAMES: t.Final[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
BEM_NAME: t.Final[re.Pattern[str]] = re.compile(
    rf"km-{WORDS}(?:__{WORDS})?(?:--{WORDS})?"
)


class BEM:
    """A class name of Kamiki in the BEM form.

    The machinery gives each class its block, so a template and the
    code of a plugin don't write the name::

        <span class="{{ kamiki.role.bem }}">

    For the button directive, `bem` is `km-button`, `bem.icon` is
    `km-button__icon` and `bem("scheme-dark")` is
    `km-button km-button--scheme-dark`. An underscore becomes a hyphen,
    so `bem.reading_time` of the byline is
    `km-byline__reading-time`.

    Jinja reads `unsafe_callable`, `alters_data` and `jinja_pass_arg`
    on each object that a template calls. Thus these names are class
    attributes with the values of a plain callable, not elements.

    :param block: The block without `km-`, for example `byline`.
    :param element: The element, if this is an element of the block,
        defaults to `""`.
    """

    __slots__ = ("_elements", "block", "element")
    unsafe_callable: t.Final[bool] = False
    alters_data: t.Final[bool] = False
    jinja_pass_arg: t.Final[None] = None

    def __init__(self, block: str, element: str = "") -> None:
        """Keep the block and the element."""
        self.block = block
        self.element = element
        self._elements: dict[str, BEM] = {}

    def __getattr__(self, name: str) -> BEM:
        """Return an element of the block, for example `bem.above`.

        :raises KamikiError: For an element of an element, which BEM
            doesn't permit.
        """
        if name.startswith("_"):
            raise AttributeError(name)
        if self.element:
            raise KamikiError(
                f"{self}.{name}: expected an element of a block, got an"
                " element of an element instead"
            )
        if (found := self._elements.get(name)) is None:
            found = self._elements[name] = BEM(
                self.block, name.replace("_", "-")
            )
        return found

    def __call__(self, *modifiers: str) -> str:
        """Return the name and the name with each modifier.

        An empty modifier adds nothing, so `bem(self.modifier)` is
        `km-tabs` when `modifier` is empty.
        """
        return " ".join(
            (str(self), *(f"{self}--{each}" for each in modifiers if each))
        )

    def __str__(self) -> str:
        """Return the name, for example `km-heading__above`."""
        element = f"__{self.element}" if self.element else ""
        return f"km-{self.block}{element}"
