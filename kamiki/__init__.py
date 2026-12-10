"""\
Kamiki
======

Author: Akshay Mestry <xa@mes3.dev>
Created on: 08 December 2026
Last updated on: 10 December 2026

Kamiki is a theme and an extension for Sphinx. It gives a site its
layout, its styles, its directives and its roles.

conf.py imports Kamiki before Sphinx calls `setup`, so the import
installs the error handler. An error in conf.py then prints in the
Kamiki form.
"""

import typing as t

from kamiki.machinery import bundles
from kamiki.machinery import config
from kamiki.machinery import errors
from kamiki.machinery import events
from kamiki.machinery import icons  # noqa: F401
from kamiki.machinery import metadata
from kamiki.machinery import plugins
from kamiki.machinery import templates
from kamiki.machinery.config import conf
from kamiki.machinery.errors import KamikiError

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

__all__: list[str] = ["KamikiError", "__version__", "conf", "setup"]

__version__: t.Final[str] = "0.1.0"

errors.install_handler()


def setup(app: Sphinx) -> ExtensionMetadata:
    """Connect Kamiki to Sphinx.

    :param app: The Sphinx application.
    :return: The version, its `env_version` and the parallel flags.
        The flags are false when a class of the site is not parallel
        safe.
    """
    templates.add_theme(app)
    safe = plugins.load(app)
    bundles.collect()
    config.add_config_values(app)
    metadata.add_fields()
    events.connect(app)
    return {
        "version": __version__,
        "env_version": plugins.env_version(__version__),
        "parallel_read_safe": safe,
        "parallel_write_safe": safe,
    }
