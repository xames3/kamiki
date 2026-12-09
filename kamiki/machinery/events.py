"""\
Kamiki Events
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 09 December 2026

The `on` decorator declares a handler of a Sphinx event. A plugin
declares its handlers as methods of its class. The machinery declares
its own handlers as functions in `kamiki.machinery`. A handler with
`html=True` runs only for the builders that write web pages. Kamiki
writes web pages only, so a builder that is not in `BUILDERS` stops
the build.
"""

import functools
import typing as t

from kamiki.machinery.errors import KamikiError

if t.TYPE_CHECKING:
    from collections.abc import Callable

    from sphinx.application import Sphinx

PAGES: t.Final[tuple[str, ...]] = ("html", "dirhtml")
BUILDERS: t.Final[tuple[str, ...]] = (*PAGES, "linkcheck")
MACHINERY: t.Final[str] = "kamiki.machinery"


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

    @property
    def place(self) -> tuple[str, int]:
        """Return the file and the line of the declaration."""
        code = self.function.__code__
        return code.co_filename, code.co_firstlineno

    @property
    def method(self) -> bool:
        """Return whether the handler is the method of a class."""
        owner = self.function.__qualname__.rpartition(".")[0]
        return bool(owner) and not owner.endswith("<locals>")

    def connect(self, app: Sphinx, callback: Callable[..., t.Any]) -> None:
        """Connect a callback to the event of the handler.

        :param app: The Sphinx application.
        :param callback: The function, or the method bound to its
            instance. With `html`, a gate skips it for linkcheck.
        :raises KamikiError: For an event that Sphinx does not have.
        """
        if self.event not in app.events.events:
            raise KamikiError(
                f"expected a Sphinx event, got {self.event!r}", *self.place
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
            def write(self, app, exc): ...

    :param event: The Sphinx event, for example `doctree-read`.
    :param priority: The priority. A lower number runs first.
    :param html: Whether it runs for the html and dirhtml builders
        only.
    :return: The decorator, which gives back the same function.
    :raises KamikiError: For `html` on `config-inited`, and for a
        function outside `kamiki.machinery` that is not a method.
    """

    def declare(function: F) -> F:
        handler = Handler(function, event, priority, html)
        if html and event == "config-inited":
            raise KamikiError(
                "expected no html=True on 'config-inited', got it; the"
                " builder does not exist yet",
                *handler.place,
            )
        if not (handler.method or function.__module__.startswith(MACHINERY)):
            raise KamikiError(
                "expected @on on a method of a plugin class, got the"
                f" function {function.__name__!r}",
                *handler.place,
            )
        handlers[function] = handler
        return function

    return declare


def gate(callback: Callable[..., t.Any]) -> Callable[..., t.Any]:
    """Make a callback run for the builders in `PAGES` only.

    :param callback: The handler of the event.
    :return: The callback in a gate that checks the builder.
    """

    @functools.wraps(callback)
    def gated(app: Sphinx, *args: t.Any) -> t.Any:
        if app.builder.name in PAGES:
            return callback(app, *args)
        return None

    return gated


def connect(app: Sphinx) -> None:
    """Connect the handlers of the machinery to their events.

    :param app: The Sphinx application.
    """
    for function, handler in handlers.items():
        if not handler.method:
            handler.connect(app, function)


@on("builder-inited", priority=100)
def refuse_builder(app: Sphinx) -> None:
    """Stop the build for a builder that does not write web pages.

    :param app: The Sphinx application.
    :raises KamikiError: For a builder that is not in `BUILDERS`.
    """
    if (name := app.builder.name) not in BUILDERS:
        raise KamikiError(
            f"expected the {', '.join(BUILDERS[:-1])} or {BUILDERS[-1]}"
            f" builder, got {name!r}; Kamiki writes web pages only"
        )
