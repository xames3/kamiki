"""\
Kamiki Dates
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 29 December 2026

The day of the last change of each page. It's the field of the page,
else the day of its last commit in git, else `SOURCE_DATE_EPOCH`, else
the day of the build::

    kamiki.conf.dates.format = "%d %B %Y"

    :km-page-updated: 02 March 2026

The format is `dates.format`, else `html_last_updated_fmt`, else
`%d %b %Y` (`02 Mar 2026`). The field of a page follows it, with the
names of the months in English. A reader sees each date in the
`language` of the site. Templates read `kamiki.dates.updated`.
"""

import datetime as dt
import os
import subprocess
import typing as t
from pathlib import PurePath

from sphinx.util.i18n import format_date

from kamiki.machinery.config import Config
from kamiki.machinery.config import conf_path
from kamiki.machinery.config import line_of
from kamiki.machinery.contracts import DATE_FORMAT
from kamiki.machinery.contracts import Date
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import date_pattern
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import repaired
from kamiki.machinery.events import on
from kamiki.machinery.site import Page

if t.TYPE_CHECKING:
    from docutils import nodes
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig
    from sphinx.environment import BuildEnvironment

    from kamiki.machinery.errors import Form

UPDATED: t.Final[str] = "km-dates-updated"
COMMIT: t.Final[str] = "\x01"
GIT: t.Final[tuple[str, ...]] = (
    "git",
    "-c",
    "core.quotepath=false",
    "log",
    f"--format={COMMIT}%cI",
    "--name-only",
    "--diff-filter=d",
    "--relative",
    "-z",
    "--",
    ".",
)


class DateFormat(Text):
    """A date format with a day, a month and a year: `%d %b %Y`.

    It takes the directives of a date only, so a page can write each
    date in it.
    """

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the format."""
        text = super().check(value, form)
        date_pattern(text)
        return text


class Dates(Config):
    """The day of the last change of each page.

    :cvar format: The date format of the site, for example `%d %B %Y`.
        It needs a day, a month and a year.
    """

    format = DateFormat(max=40)

    _final: str = DATE_FORMAT
    _today: dt.date
    _history: dict[str, dt.date]

    @on("config-inited", priority=120)
    def settle(self, app: Sphinx, config: SphinxConfig) -> None:
        """Find the date format and the day of the build.

        :param app: The Sphinx application.
        :param config: The Sphinx configuration.
        :raises KamikiError: For `html_last_updated_fmt` without a day,
            a month and a year when `dates.format` has no value.
        """
        final = self.format or config["html_last_updated_fmt"] or DATE_FORMAT
        if not self.format and config["html_last_updated_fmt"]:
            try:
                date_pattern(final)
            except ValueError as error:
                message = repaired(str(error), "Set kamiki.conf.dates.format")
                if "html_last_updated_fmt" in config.overrides:
                    raise KamikiError(
                        f"-D html_last_updated_fmt: {message}"
                    ) from None
                conf_py = conf_path(app)
                raise KamikiError(
                    f"html_last_updated_fmt: {message}",
                    conf_py,
                    line_of(conf_py, "html_last_updated_fmt"),
                ) from None
        self._final = Date.format = final
        self._today = build_day()
        self._history = {}

    @on("env-before-read-docs")
    def warm(
        self, app: Sphinx, _env: BuildEnvironment, docnames: list[str]
    ) -> None:
        """Read the history of git one time, before Sphinx reads pages.

        :param app: The Sphinx application.
        :param _env: The build environment.
        :param docnames: The pages that Sphinx reads.
        """
        if docnames:
            self._history = history(str(app.srcdir))

    @on("doctree-read", priority=330)
    def keep(self, app: Sphinx, _doctree: nodes.document) -> None:
        """Keep the day of the last change of a page.

        :param app: The Sphinx application.
        :param _doctree: The page that Sphinx just read.
        """
        name = app.env.docname
        found = app.env.metadata[name]
        path = PurePath(str(app.env.doc2path(name, base=False))).as_posix()
        found[UPDATED] = (
            found.get(Page.spec.fields["updated"])
            or self._history.get(path)
            or self._today
        )

    def day(self, pagename: str) -> dt.date | None:
        """Return the day of the last change of a page.

        :param pagename: The page, for example `docs/slowtorch/tensor`.
        :return: The day, or `None` for a page that Sphinx makes, for
            example the search page.
        """
        found = self._app.env.metadata.get(pagename, {})
        return found.get(UPDATED)

    @property
    def updated(self) -> str:
        """Return the day of the last change of the page, for a reader.

        It's in the date format and the `language` of the site, for
        example `02 Mar 2026`, or empty for a page that Sphinx makes.
        """
        if (day := self.day(self.pagename)) is None:
            return ""
        return self.written(day)

    def written(self, day: dt.date) -> str:
        """Return a day for a reader, in the format and the language.

        :param day: The day.
        :return: The day, for example `02 Mar 2026`.
        """
        return format_date(
            self._final,
            date=dt.datetime(day.year, day.month, day.day, tzinfo=dt.UTC),
            language=self._app.config.language or "en",
        )


def build_day() -> dt.date:
    """Return the day of the build.

    :return: The day of `SOURCE_DATE_EPOCH` in UTC when it has a value,
        as in Sphinx, so a new build gives the same day. Else today.
        Sphinx stops for a `SOURCE_DATE_EPOCH` that isn't a number.
    """
    if (epoch := os.environ.get("SOURCE_DATE_EPOCH")) is None:
        return dt.datetime.now().astimezone().date()
    return dt.datetime.fromtimestamp(float(epoch), dt.UTC).date()


def history(srcdir: str) -> dict[str, dt.date]:
    """Ask git for the day of the last commit of each file.

    :param srcdir: The folder of the pages.
    :return: The path of each file from `srcdir`, with the day of its
        last commit in the time zone of that commit. It's empty outside
        a repository or without git. One `git log` reads the history
        from the newest commit, so the first day of a file is its last
        change.
    """
    try:
        raw = subprocess.run(  # noqa: S603
            GIT,
            cwd=srcdir,
            capture_output=True,
            check=True,
            stdin=subprocess.DEVNULL,
        ).stdout
    except OSError, subprocess.CalledProcessError:
        return {}
    found: dict[str, dt.date] = {}
    for commit in raw.decode("utf-8", "replace").split(COMMIT)[1:]:
        stamp, _, files = commit.partition("\0")
        day = dt.datetime.fromisoformat(stamp).date()
        for path in files.lstrip("\n").split("\0"):
            if path:
                found.setdefault(path, day)
    return found
