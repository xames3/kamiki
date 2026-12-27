"""\
Kamiki Events
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 26 December 2026

The `on` decorator declares a handler of a Sphinx event. A plugin
declares its handlers as methods of its class. The machinery declares
its own handlers as functions in `kamiki.machinery`. A handler with
`html=True` runs only for the builders that write web pages. Kamiki
writes web pages only, so a builder that isn't in `BUILDERS` stops the
build.
"""

import functools
import typing as t

from kamiki.machinery.contracts import Contract
from kamiki.machinery.contracts import Number
from kamiki.machinery.contracts import Switch
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.application import Sphinx

PAGES: t.Final[tuple[str, ...]] = ("html", "dirhtml")
BUILDERS: t.Final[tuple[str, ...]] = (*PAGES, "linkcheck")
MACHINERY: t.Final[str] = "kamiki.machinery"
KEYWORDS: t.Final[dict[str, Contract]] = {
    "priority": Number(int, min=0),
    "html": Switch(),
}


class Handler(t.NamedTuple):
    """One handler of a Sphinx event, as `on` declares it.

    :param function: The function or the method that handles the
        event.
    :param event: The Sphinx event, for example `doctree-read`.
    :param priority: The priority. A lower number runs first.
    :param html: Whether it runs for the html and dirhtml builders
        only.
    """

    function: Callable[..., t.Any]
    event: str
    priority: int
    html: bool

    def connect(self, app: Sphinx, callback: Callable[..., t.Any]) -> None:
        """Connect a callback to the event of the handler.

        :param app: The Sphinx application.
        :param callback: The function, or the method bound to its
            instance. With `html`, a gate skips it for linkcheck.
        :raises KamikiError: For an event that Sphinx doesn't have.
        """
        if self.event not in app.events.events:
            raise KamikiError(
                unknown("a valid Sphinx event", self.event, app.events.events),
                *place_of(self.function),
            )
        if self.html:
            callback = gate(callback)
        app.connect(self.event, callback, priority=self.priority)


handlers: t.Final[dict[Callable[..., t.Any], Handler]] = {}


def on[F: Callable[..., t.Any]](
    event: str, *, priority: int = 500, html: bool = False
) -> Callable[[F], F]:
    """Declare the function below as a handler of a Sphinx event.

    A plugin declares each handler as a method of its class::

        class Sitemap(Config):
            @on("build-finished", html=True)
            def write(self, app, exception): ...

    :param event: The Sphinx event, for example `doctree-read`.
    :param priority: The priority, defaults to `500`. A lower number
        runs first.
    :param html: Whether it runs for the html and dirhtml builders
        only, defaults to `False`.
    :return: The decorator, which gives back the same function.
    :raises KamikiError: For a `priority` or an `html` that isn't
        correct, for `html` on `config-inited` and for a function
        outside `kamiki.machinery` that isn't a method.
    """

    def declare(function: F) -> F:
        """Record the function as a handler, and give it back."""
        for name, value in (("priority", priority), ("html", html)):
            try:
                KEYWORDS[name].check(value)
            except (TypeError, ValueError) as error:
                raise KamikiError(
                    f"@on: {name}: {error}", *place_of(function)
                ) from None
        if html and event == "config-inited":
            raise KamikiError(
                "expected html=True on an event after 'config-inited', got"
                " html=True on 'config-inited' instead",
                *place_of(function),
            )
        if not (is_method(function) or is_machinery(function)):
            raise KamikiError(
                "expected @on on a method of a plugin class, got the"
                f" function {function.__name__} instead",
                *place_of(function),
            )
        handlers[function] = Handler(function, event, priority, html)
        return function

    return declare


def place_of(function: t.Any) -> tuple[str, int] | tuple[()]:
    """Return the file and the first line of a function, or nothing.

    :param function: The function or the method.
    :return: The file and the line, or nothing for an object with no
        code.
    """
    if code := getattr(function, "__code__", None):
        return code.co_filename, code.co_firstlineno
    return ()


def is_method(function: Callable[..., t.Any]) -> bool:
    """Return whether a function is the method of a class.

    :param function: The function.
    :return: Whether the body of a class declares it.
    """
    owner = function.__qualname__.rpartition(".")[0]
    return bool(owner) and not owner.endswith("<locals>")


def is_machinery(found: type | Callable[..., t.Any]) -> bool:
    """Return whether a class or a function is in `kamiki.machinery`.

    :param found: The class or the function.
    :return: Whether the machinery declares it.
    """
    return found.__module__.startswith(MACHINERY)


def gate(callback: Callable[..., t.Any]) -> Callable[..., t.Any]:
    """Make a callback run for the builders in `PAGES` only.

    :param callback: The handler of the event.
    :return: The callback in a gate that checks the builder.
    """

    @functools.wraps(callback)
    def gated(app: Sphinx, *args: t.Any) -> t.Any:
        """Run the callback when the builder writes web pages."""
        if app.builder.name in PAGES:
            return callback(app, *args)
        return None

    return gated


def connect(app: Sphinx) -> None:
    """Connect the handlers of the machinery to their events.

    :param app: The Sphinx application.
    """
    for function, handler in handlers.items():
        if not is_method(function):
            handler.connect(app, function)


@on("builder-inited", priority=100)
def refuse_builder(app: Sphinx) -> None:
    """Stop the build for a builder that doesn't write web pages.

    :param app: The Sphinx application.
    :raises KamikiError: For a builder that isn't in `BUILDERS`.
    """
    if (name := app.builder.name) not in BUILDERS:
        raise KamikiError(
            f"builder: expected {listed(BUILDERS, str)}, got {name} instead"
        )
