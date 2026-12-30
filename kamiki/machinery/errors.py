"""\
Kamiki Errors
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 29 December 2026

A wrong value from a site stops the build with one `KamikiError`. The
error prints as Python prints a `SyntaxError`: the file, the line, the
text of that line and the message. Sphinx keeps its handler of
uncaught errors in a private module, so `install_handler` replaces it
only when this Sphinx has it.

Each message has one form: `<where>: expected <what>, got <what>`. A
value shows as the site wrote it, as its `repr` from conf.py and bare
from rST. A repair, for example the closest name, is a sentence of its
own. It starts with a capital letter and has no full stop at its end.
"""

import difflib
import linecache
import os.path as p
import re
import sys
import traceback
import typing as t

from sphinx.errors import SphinxError
from sphinx.errors import SphinxParallelError
from sphinx.util import logging

if t.TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable
    from collections.abc import Iterator

    from sphinx._cli.util.errors import SupportsWrite

    Form = Callable[[t.Any], str]

logger = logging.getLogger(__name__)
SHOWN: t.Final[int] = 4
CUTOFF: t.Final[float] = 0.6
PARALLEL: t.Final[re.Pattern[str]] = re.compile(
    r'KamikiError: (?:File "(?P<file>.+?)"(?:, line (?P<line>[0-9]+))?: )?'
    r"(?P<message>.*)"
)


def place(file: str, line: int) -> str:
    """Return the place of a value as a Python traceback shows it.

    :param file: The file that has the value.
    :param line: The line of the value, or 0 for an unknown line.
    :return: The place, for example `File "conf.py", line 12`.
    """
    return f'File "{file}"' + (f", line {line}" if line else "")


def option(name: str) -> str:
    """Return an option as rST writes it, for example `:width:`.

    :param name: The name of the option.
    :return: The name between colons.
    """
    return f":{name}:"


def below(file: str, line: int) -> Iterator[tuple[int, str]]:
    """Give each line of the options and arguments of a directive.

    :param file: The file of the directive.
    :param line: The line of the directive.
    :return: The number and the text of each line below it, up to a
        blank line or a line with no more indentation than the
        directive.
    """
    head = linecache.getline(file, line)
    indent = len(head) - len(head.lstrip())
    number = line + 1
    while (text := linecache.getline(file, number)).strip():
        if len(text) - len(text.lstrip()) <= indent:
            return
        yield number, text.rstrip("\n")
        number += 1


def option_line(file: str, line: int, name: str, *, last: bool = False) -> int:
    """Return the line of an option below its directive.

    :param file: The file of the directive.
    :param line: The line of the directive.
    :param name: The option, for example `width`.
    :param last: Whether to find the last line of the option, for an
        option that the use gives twice, defaults to `False`.
    :return: The line of the option, else `line`.
    """
    found = line
    for number, text in below(file, line):
        if text.lstrip().startswith(option(name)):
            found = number
            if not last:
                break
    return found


def listed(
    names: Iterable[t.Any],
    form: Form = repr,
    got: object = None,
    most: int = SHOWN,
) -> str:
    """Return names as one list, for example `'a', 'b' or 'c'`.

    A list of more than `most` names shows that many and the number
    of the others, for example `a, b, c, d and 6 more`.

    :param names: The names, in the order of the list.
    :param form: The form of each name: `repr` for conf.py, `str` for
        rST and `option` for the options of a directive, defaults to
        `repr`.
    :param got: The name that the site gave, defaults to `None`. A long
        list then shows the names that are closest to it.
    :param most: How many names it shows, defaults to `SHOWN`.
    :return: The names on one line.
    """
    names = list(names)
    if len(names) > most:
        if isinstance(got, str):
            names.sort(
                key=lambda name: (
                    -difflib.SequenceMatcher(None, got, str(name)).ratio()
                )
            )
        more = len(names) - most
        return f"{', '.join(map(form, names[:most]))} and {more} more"
    *first, last = map(form, names)
    return f"{', '.join(first)} or {last}" if first else last


def either(names: list[t.Any], form: Form = repr, most: int = SHOWN) -> str:
    """Return up to `most` names for the expected part of a message.

    :param names: The names that are correct, in the order of the
        list.
    :param form: The form of each name, as in `listed`, defaults to
        `repr`.
    :param most: How many names it shows, defaults to `SHOWN`.
    :return: For example `either 'a', 'b' or 'c'`, or `'a'` alone.
    """
    text = listed(names, form, most=most)
    return f"either {text}" if len(names) > 1 else text


def one_of(names: Iterable[str], got: object, form: Form = repr) -> str:
    """Return the message for a value that isn't one of some values.

    :param names: The values that are correct, in the order of the
        list.
    :param got: The value that the site gave.
    :param form: The form of each value, as in `listed`, defaults to
        `repr`.
    :return: The message, as `unknown` gives it, with the values in
        their order, for example
        `expected either 'a' or 'b', got 'c' instead`.
    """
    return unknown("a valid value", got, names, form, sort=False)


def inactive(what: str, plugin: str) -> str:
    """Return the message for a part of a plugin that is off.

    :param what: The kind of the part, for example `a directive`.
    :param plugin: The name of the plugin.
    :return: The message, with the name of the plugin.
    """
    return (
        f"expected {what} of an active plugin, got one of plugin {plugin!r}"
        " instead, which is off"
    )


def unknown(
    kind: str,
    got: object,
    names: Iterable[str],
    form: Form = repr,
    fix: str | None = None,
    cutoff: float = CUTOFF,
    *,
    sort: bool = True,
) -> str:
    """Return the message for a name that a container doesn't have.

    Up to `SHOWN` names go in the expected part. For more names, the
    message names the kind, and the closest names follow when no name
    is near.

    :param kind: What the container takes, for example
        `a valid value`.
    :param got: The name that the site gave.
    :param names: The names of the container.
    :param form: The form of each name, as in `listed`, defaults to
        `repr`.
    :param fix: What follows the message, also after a near name,
        defaults to `None`. `None` lists the names of one container
        when no name is near.
    :param cutoff: How near a name must be for a suggestion, as in
        `suggestion`, defaults to `CUTOFF`.
    :param sort: Whether to sort the names, defaults to `True`. A list
        of choices keeps the order of its declaration.
    :return: For example `expected a valid value, got algn instead`,
        and after it the closest name, for example
        `Did you mean align?`.
    """
    names = sorted(names) if sort else list(names)
    hint = suggestion(got, names, form, cutoff)
    if 0 < len(names) <= SHOWN:
        kind = either(names, form)
    elif not hint and fix is None and names:
        hint = f"It takes {listed(names, form, got)}"
    message = f"expected {kind}, got {form(got)} instead"
    return repaired(repaired(message, hint), fix or "")


def suggestion(
    got: object,
    names: Iterable[str],
    form: Form = repr,
    cutoff: float = CUTOFF,
) -> str:
    """Return the closest name as a question, or nothing.

    :param got: The name that the site gave.
    :param names: The names that are correct.
    :param form: The form of the name, as in `listed`, defaults to
        `repr`.
    :param cutoff: How near a name must be, from 0 to 1, as `difflib`
        measures it, defaults to `CUTOFF`.
    :return: For example `Did you mean 'b'?`, or an empty text.
    """
    if isinstance(got, str) and (
        near := difflib.get_close_matches(got, list(names), 1, cutoff)
    ):
        return f"Did you mean {form(near[0])}?"
    return ""


def repaired(message: str, fix: str) -> str:
    """Return a message with its repair as the next sentence.

    :param message: The message, which can have a repair already.
    :param fix: The repair, for example `Did you mean align?`, or an
        empty text for none.
    :return: For example `got algn instead. Did you mean align?`.
    """
    if not fix:
        return message
    stop = "" if message.endswith("?") else "."
    return f"{message}{stop} {fix[0].upper()}{fix[1:]}"


class KamikiError(SphinxError):
    """A value from a site is wrong, so the build stops.

    :param message: What is wrong and what is correct.
    :param file: The file that has the wrong value, if there is one,
        defaults to `""`.
    :param line: The line of the wrong value in `file`, or 0 for an
        unknown line, defaults to `0`.
    """

    __module__ = "kamiki"
    category = "KamikiError"

    def __init__(self, message: str, file: str = "", line: int = 0) -> None:
        """Initialise the error with its message and its place."""
        super().__init__(message, file, line)
        self.message = message
        self.file = file
        self.line = line

    def __str__(self) -> str:
        """Return the message on one line, with its place first."""
        if not self.file:
            return self.message
        return f"{place(self.file, self.line)}: {self.message}"

    @classmethod
    def found_in(cls, exception: BaseException) -> KamikiError | None:
        """Find the Kamiki error that stopped the build.

        :param exception: What stopped the build. Sphinx gives an
            error from conf.py or from the import of an extension as
            the cause of its own error. A parallel reader gives only
            the first line of its error, as text.
        :return: The Kamiki error, or `None` for all other errors.
        """
        while exception.__cause__ and not isinstance(
            exception, cls | SphinxParallelError
        ):
            exception = exception.__cause__
        if isinstance(exception, cls):
            return exception
        if isinstance(exception, SphinxParallelError) and (
            found := PARALLEL.search(exception.message)
        ):
            return cls(
                found["message"], found["file"] or "", int(found["line"] or 0)
            )
        return None

    @property
    def report(self) -> str:
        """Return the error in the form of a Python `SyntaxError`."""
        lines: list[str] = []
        if self.file:
            try:
                file = p.relpath(self.file)
            except ValueError:
                file = self.file
            lines.append(f"  {place(file, self.line)}")
            if text := linecache.getline(self.file, self.line).strip():
                lines += (f"    {text}", f"    {'^' * len(text)}")
        name = f"{type(self).__module__}.{type(self).__qualname__}"
        lines.append(f"{name}: {self.message}")
        return "\n".join(lines)


def install_handler() -> None:
    """Replace the Sphinx handler of uncaught errors.

    The new handler prints a `KamikiError` alone, in the form of a
    `SyntaxError`, without the Sphinx request to report a bug. It gives
    all other errors to the handler of Sphinx. If this Sphinx doesn't
    have the handler, a warning tells the user, and the errors print in
    the Sphinx form.
    """
    try:
        from sphinx._cli.util import errors

        sphinx_handler = errors.handle_exception
    except ImportError, AttributeError:
        logger.warning(
            "this Sphinx has no sphinx._cli.util.errors.handle_exception,"
            " so Kamiki errors print in the Sphinx form",
            type="kamiki",
            subtype="errors",
        )
        return
    if sphinx_handler.__module__ == __name__:
        return

    def handle_exception(
        exception: BaseException,
        /,
        *,
        stderr: SupportsWrite = sys.stderr,
        print_traceback: bool = False,
        **options: t.Any,
    ) -> None:
        """Print a Kamiki error, or give the error to Sphinx."""
        if (error := KamikiError.found_in(exception)) is None:
            sphinx_handler(
                exception,
                stderr=stderr,
                print_traceback=print_traceback,
                **options,
            )
            return
        stderr.write(f"{error.report}\n")
        if print_traceback:
            if isinstance(exception, SphinxParallelError):
                stderr.write(f"{exception.traceback}\n")
            else:
                traceback.print_exception(exception, file=stderr)

    errors.handle_exception = handle_exception
