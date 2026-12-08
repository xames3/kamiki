"""\
Kamiki
======

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 08 December 2026

Kamiki is a theme and an extension for Sphinx. It gives a site its
layout, its styles, its directives and its roles.

conf.py imports Kamiki before Sphinx calls `setup`, so the import
installs the error handler. An error in conf.py then prints in the
Kamiki form.
"""

import re
import typing as t

from kamiki.machinery import config
from kamiki.machinery import errors
from kamiki.machinery import events
from kamiki.machinery.config import conf
from kamiki.machinery.errors import KamikiError

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__: list[str] = ["KamikiError", "__version__", "conf", "setup"]

__version__: t.Final[str] = "0.1.0"
VERSION: t.Final[re.Pattern[str]] = re.compile(
    r"([0-9]+)(?:\.([0-9]+))?(?:\.([0-9]+))?"
)

errors.install_handler()


def env_version(version: str) -> int:
    """Change a version into the number of the Sphinx cache.

    :param version: The version, for example `1.2.3`. A pre-release
        gives the number of its release.
    :return: The number `major * 1_000_000 + minor * 1_000 + patch`.
        It changes with each release, so Sphinx reads each page again.
    :raises KamikiError: For a version that does not start with a
        number.
    """
    if not (found := VERSION.match(version)):
        raise KamikiError(f"expected a version with numbers, got {version!r}")
    major, minor, patch = (int(part or 0) for part in found.groups())
    return major * 1_000_000 + minor * 1_000 + patch


def setup(app: Sphinx) -> ExtensionMetadata:
    """Connect Kamiki to Sphinx.

    :param app: The Sphinx application.
    :return: The version, its `env_version` and the parallel flags.
    """
    config.add_config_values(app)
    events.connect(app)
    return {
        "version": __version__,
        "env_version": env_version(__version__),
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
