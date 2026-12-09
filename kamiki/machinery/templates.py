"""\
Kamiki Templates
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 09 December 2026

The templates of the directives render through the template bridge of
Sphinx, so a site can replace each one in its `templates_path`. The
folder of each active plugin is a template folder under the name of
the plugin, so `byline/byline.html.jinja` is the template of the
byline plugin. A site replaces it with
`_templates/byline/byline.html.jinja`, which can extend the template
of the plugin::

    {% extends "!byline/byline.html.jinja" %}

A template whose name ends in `.jinja` escapes each value. The
templates of Sphinx keep their own rules.
"""

import typing as t

import jinja2
from sphinx.jinja2glue import BuiltinTemplateLoader

from kamiki.machinery import events
from kamiki.machinery import plugins
from kamiki.machinery.errors import KamikiError

if t.TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.builders import Builder

SUFFIX: t.Final[str] = ".jinja"


@events.on("builder-inited", html=True)
def bridge(app: Sphinx) -> None:
    """Add the template folder of each active plugin to Sphinx.

    :param app: The Sphinx application. The folders come after the
        site `templates_path`, so a site template replaces a plugin
        template, and `!` finds the plugin template.
    :raises KamikiError: For a site that replaces the template bridge
        of Sphinx.
    """
    templates = bridged(app.builder)
    loader = jinja2.PrefixLoader(
        {
            name: jinja2.FileSystemLoader(folder)
            for name, folder in plugins.folders.items()
        }
    )
    loaders = t.cast("list[jinja2.BaseLoader]", templates.loaders)
    loaders.insert(templates.templatepathlen, loader)
    templates.environment.autoescape = escapes


def bridged(builder: Builder) -> BuiltinTemplateLoader:
    """Return the template bridge of Sphinx.

    :param builder: The builder.
    :raises KamikiError: For a site that sets another bridge with
        `template_bridge`.
    """
    templates = getattr(builder, "templates", None)
    if not isinstance(templates, BuiltinTemplateLoader):
        raise KamikiError(
            "expected the template bridge of Sphinx, got"
            f" {type(templates).__name__}; Kamiki renders its templates"
            " through it"
        )
    return templates


def escapes(name: str | None) -> bool:
    """Return whether a template escapes each value."""
    return name is not None and name.endswith(SUFFIX)


def has(builder: Builder, name: str) -> bool:
    """Return whether a template exists.

    :param builder: The builder.
    :param name: The template, for example `byline/byline.html.jinja`.
    """
    templates = bridged(builder)
    try:
        templates.get_source(templates.environment, name)
    except jinja2.TemplateNotFound:
        return False
    return True


def render(builder: Builder, name: str, context: dict[str, t.Any]) -> str:
    """Render a template with a context.

    :param builder: The builder.
    :param name: The template, for example `byline/byline.html.jinja`.
    :param context: The values of the template.
    :return: The HTML.
    """
    return bridged(builder).render(name, context)
