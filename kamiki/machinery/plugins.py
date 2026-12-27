"""\
Kamiki Plugins
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 26 December 2026

A plugin is a package of Kamiki classes that names itself in the
`kamiki.plugins` entry point group::

    [project.entry-points."kamiki.plugins"]
    github = "kamiki_github"

Each installed plugin loads, unless the site turns it off with
`kamiki.conf.plugins.disabled`. A plugin whose classes declare
`load = False` starts off, and `kamiki.conf.plugins.enabled` turns it
on. A disabled plugin from outside Kamiki doesn't import, so a site can
turn off a plugin that fails at import. Each other plugin imports,
because `load` is on its classes. A disabled built-in plugin imports
too, so an error for one of its names says that it's off. Only an
active plugin loads: its classes get their config values, their
instances and their handlers. Sphinx gets it as an extension with a
`setup` that the machinery makes.

A class that isn't in a plugin, for example a class in conf.py or in a
module that conf.py imports, is part of the site. It always loads.

A plugin names the files that it writes in the output folder, and
puts `mark` at the top of each one::

    class Sitemap(Config):
        files = ("sitemap.xml", "robots.txt")

When the plugin is off, the next build removes each of these files
that has `MARK` in its first `SEEN` bytes. A file of the site stays.
"""

import functools
import importlib
import importlib.metadata
import itertools
import os
import os.path as p
import re
import typing as t

from sphinx.util import logging

from kamiki.machinery import config
from kamiki.machinery.config import Config
from kamiki.machinery.config import path
from kamiki.machinery.contracts import List
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import inactive
from kamiki.machinery.errors import repaired
from kamiki.machinery.errors import unknown
from kamiki.machinery.events import is_machinery
from kamiki.machinery.events import on
from kamiki.machinery.events import place_of

if t.TYPE_CHECKING:
    import types
    from collections.abc import Callable

    from sphinx.application import Sphinx
    from sphinx.util.typing import ExtensionMetadata

GROUP: t.Final[str] = "kamiki.plugins"
BUILT_IN: t.Final[str] = "kamiki.plugins."
VERSION: t.Final[re.Pattern[str]] = re.compile(
    r"([0-9]+)(?:\.([0-9]+))?(?:\.([0-9]+))?"
)
MARK: t.Final[str] = "Written by Kamiki"
SEEN: t.Final[int] = 2048

logger = logging.getLogger(__name__)


class Plugins(Config):
    """The plugins that the site turns on or off.

    A site names each plugin by its entry point name in conf.py::

        kamiki.conf.plugins.enabled = ["credit", "scrolltop"]
        kamiki.conf.plugins.disabled = ["feedback", "sitemap"]

    :cvar enabled: The plugins that start off and that the site turns
        on.
    :cvar disabled: The plugins that the site turns off. Only the
        built-in plugins of them import.
    """

    enabled = List(Text(), default=())
    disabled = List(Text(), default=())


class Listed(t.NamedTuple):
    """The names in one list of `Plugins`, with their place.

    :param names: The names of the plugins.
    :param where: The list as the error names it, for example
        `kamiki.conf.plugins.disabled`.
    :param place: The file and the line, or nothing for a `-D`.
    """

    names: tuple[str, ...]
    where: str
    place: tuple[str, int] | tuple[()]


def env_version(version: str) -> int:
    """Change a version into the number of the Sphinx cache.

    A pre-release gives the number of its release::

        env_version("1.2.3")  # gives 1_002_003
        env_version("2.0.0rc1")  # gives 2_000_000

    :param version: The version, for example `1.2.3`.
    :return: The number `major * 1_000_000 + minor * 1_000 + patch`.
        It changes with each release, so Sphinx reads each page again.
    :raises KamikiError: For a version that doesn't start with a
        number.
    """
    if not (found := VERSION.match(version)):
        raise KamikiError(
            f"expected a version with numbers, got {version!r} instead"
        )
    major, minor, patch = (int(part or 0) for part in found.groups())
    return major * 1_000_000 + minor * 1_000 + patch


def metadata_of(version: str, *, safe: bool) -> ExtensionMetadata:
    """Return what the `setup` of an extension gives Sphinx.

    :param version: The version, for example `1.2.3`.
    :param safe: Whether Sphinx can read and write the pages in
        parallel with the extension.
    :return: The version, its `env_version` and the parallel flags.
    """
    return {
        "version": version,
        "env_version": env_version(version),
        "parallel_read_safe": safe,
        "parallel_write_safe": safe,
    }


@functools.cache
def entry_points() -> dict[str, importlib.metadata.EntryPoint]:
    """Return the entry points of the installed plugins by name.

    The first call reads them, and each other call gives the same dict.

    :return: The entry points of the group `kamiki.plugins`.
    """
    return {
        point.name: point
        for point in importlib.metadata.entry_points(group=GROUP)
    }


@functools.cache
def shipped() -> dict[str, type[Config]]:
    """Return each class of the built-in plugins by its name.

    The first call imports each built-in plugin one time, so
    `import kamiki` alone imports only the machinery.

    :return: The classes, for example `{"Preview": Preview}`.
    :raises KamikiError: For two built-in classes with one name.
    """
    found: dict[str, type[Config]] = {}
    for point in entry_points().values():
        if not point.module.startswith(BUILT_IN):
            continue
        module = importlib.import_module(point.module)
        for name, cls in vars(module).items():
            if not (
                isinstance(cls, type)
                and issubclass(cls, Config)
                and "spec" in vars(cls)
                and cls.__module__.startswith(point.module)
            ):
                continue
            if (other := found.setdefault(name, cls)) is not cls:
                raise KamikiError(
                    f"expected one built-in class named {name}, got"
                    f" {path(other)} and {path(cls)} instead",
                    *cls.spec.place,
                )
    return found


plugin_names: t.Final[dict[str, str]] = {}
folders: t.Final[dict[str, str]] = {}
active: t.Final[set[str]] = set()


def load(app: Sphinx) -> bool:
    """Load the active plugins and start the classes of the site.

    :param app: The Sphinx application.
    :return: Whether the classes of the site and of the machinery are
        parallel safe.
    :raises KamikiError: For a wrong name in a list, a plugin that
        fails at import or classes that don't agree on `load`.
    """
    enabled = read_list(app, "enabled")
    disabled = read_list(app, "disabled")
    installed = entry_points()
    check_lists(enabled, disabled, installed)
    imported = [
        load_module(name, point)
        for name, point in installed.items()
        if name not in disabled.names or point.module.startswith(BUILT_IN)
    ]
    owners = {
        group: owner(cls, installed) for group, cls in config.classes.items()
    }
    loads = agreed(owners)
    for name in enabled.names:
        if loads.get(name, True):
            raise KamikiError(
                f"{enabled.where}: expected a plugin that is off by default,"
                f" got {name!r} instead",
                *enabled.place,
            )
    active.clear()
    active.update(
        name
        for name, _ in imported
        if name not in disabled.names
        and (loads.get(name, True) or name in enabled.names)
    )
    config.groups.clear()
    config.off_groups.clear()
    config.instances.clear()
    config.disabled[:] = [
        name
        for name in disabled.names
        if not installed[name].module.startswith(BUILT_IN)
    ]
    plugin_names.clear()
    folders.clear()
    for group, plugin in owners.items():
        if plugin is None or plugin in active:
            config.groups[group] = config.classes[group]
            if plugin:
                plugin_names[group] = plugin
        else:
            refuse_subclass(config.classes[group], plugin, installed)
            config.off_groups[group] = plugin
    for group in [*config.groups]:
        holder = group.rpartition(".")[0]
        if holder and holder not in config.groups:
            del config.groups[group]
            config.off_groups[group] = config.off_groups[holder]
    config.children.clear()
    for group in config.groups:
        if holder := group.rpartition(".")[0]:
            config.children[holder] = (*config.children.get(holder, ()), group)
    site = [cls for group, cls in config.groups.items() if not owners[group]]
    start(app, site)
    for name, module in imported:
        if name in active:
            if paths := getattr(module, "__path__", None):
                folders[name] = paths[0]
            classes = [
                cls
                for group, cls in config.groups.items()
                if owners[group] == name
            ]
            vars(module)["setup"] = setup_of(module, classes, installed[name])
            app.setup_extension(module.__name__)
    return all(cls.spec.parallel_safe for cls in site)


def read_list(app: Sphinx, name: str) -> Listed:
    """Return one list of `Plugins`: `-D`, else conf.py, else empty.

    :param app: The Sphinx application. Its overrides have the `-D`.
    :param name: `enabled` or `disabled`.
    :return: The names, with the place to show in an error.
    """
    flat = config.flat_name("plugins", name)
    setting = config.settings.get(("plugins", name))
    override = app.config.overrides.get(flat)
    names = config.resolve(
        Plugins.spec.values[name],
        "plugins",
        name,
        setting,
        None,
        override,
        None,
    )
    if override is not None:
        return Listed(names, f"-D {flat}", ())
    place = (setting.file, setting.line) if setting else ()
    return Listed(names, f"kamiki.conf.plugins.{name}", place)


def check_lists(
    enabled: Listed,
    disabled: Listed,
    installed: dict[str, importlib.metadata.EntryPoint],
) -> None:
    """Check that each name in a list is one installed plugin.

    :param enabled: The plugins that the site turns on.
    :param disabled: The plugins that the site turns off.
    :param installed: The entry points of the plugins by name.
    :raises KamikiError: For an unknown name, or a name in both lists.
    """
    for each in (enabled, disabled):
        for name in each.names:
            if name not in installed:
                raise KamikiError(
                    f"{each.where}: "
                    + unknown("an installed plugin", name, installed, fix=""),
                    *each.place,
                )
    for name in enabled.names:
        if name in disabled.names:
            raise KamikiError(
                f"{enabled.where}: expected {name!r} in one list, got both"
                " lists instead",
                *enabled.place,
            )


def load_module(
    name: str, point: importlib.metadata.EntryPoint
) -> tuple[str, types.ModuleType]:
    """Import the module of a plugin.

    :param name: The name of the plugin.
    :param point: Its entry point, which names a module.
    :return: The name and the module.
    :raises KamikiError: For an entry point that names an object, or a
        module that fails at import. The error tells how to turn the
        plugin off.
    """
    if point.attr:
        raise KamikiError(
            f"plugin {name!r}: expected a module in the entry point, got"
            f" {point.value!r} instead"
        )
    try:
        return name, importlib.import_module(point.module)
    except KamikiError as error:
        raise KamikiError(
            repaired(error.message, off(name)), error.file, error.line
        ) from None
    except Exception as error:
        raise KamikiError(
            repaired(
                f"plugin {name!r}: expected an import with no error, got"
                f" {type(error).__name__}: {error} instead",
                off(name),
            )
        ) from error


def off(name: str) -> str:
    """Return how a site turns a plugin off.

    :param name: The name of the plugin, for example `sitemap`.
    :return: The text, for example `turn the plugin off with
        kamiki.conf.plugins.disabled = ['sitemap']`.
    """
    return (
        f"turn the plugin off with kamiki.conf.plugins.disabled = [{name!r}]"
    )


def mark(group: str) -> str:
    """Return the mark at the top of each file that a plugin writes.

    :param group: The group of a class of the active plugin.
    :return: `MARK` and the text of `off`, without the comment signs of
        the file.
    """
    return repaired(MARK, off(plugin_names[group]))


def marked(path: str) -> bool:
    """Return whether Kamiki wrote a file.

    :param path: The path of the file.
    :return: Whether its first `SEEN` bytes have `MARK`. A file that
        isn't there gives `False`.
    """
    try:
        with open(path, "rb") as f:
            return MARK.encode() in f.read(SEEN)
    except OSError:
        return False


@on("build-finished", html=True)
def forget(app: Sphinx, exception: Exception | None) -> None:
    """Remove the files that a plugin wrote before it was off.

    :param app: The Sphinx application.
    :param exception: What stopped the build, or `None`.
    """
    if exception:
        return
    gone: list[str] = []
    for group in config.off_groups:
        for name in config.classes[group].spec.files:
            if marked(path := p.join(app.outdir, name)):
                os.remove(path)
                gone.append(name)
    if gone:
        logger.info(
            "removed %s, which an earlier build wrote and this one doesn't",
            ", ".join(gone),
        )


def owner(
    cls: type[Config], installed: dict[str, importlib.metadata.EntryPoint]
) -> str | None:
    """Return the plugin of a class, or `None` for the site.

    :param cls: The last class of a group.
    :param installed: The entry points of the plugins by name.
    :return: The plugin of the first class in its chain that is in a
        plugin. A subclass follows the plugin of its parent.
    """
    for base in chain(cls):
        if plugin := plugin_of(base, installed):
            return plugin
    return None


def chain(cls: type[Config]) -> list[type[Config]]:
    """Return the classes with a spec, from the first parent on.

    :param cls: The class.
    :return: The classes that have a spec.
    """
    return [
        base
        for base in reversed(cls.__mro__)
        if issubclass(base, Config) and "spec" in vars(base)
    ]


def plugin_of(
    cls: type, installed: dict[str, importlib.metadata.EntryPoint]
) -> str | None:
    """Return the plugin whose package has the module of a class.

    :param cls: The class.
    :param installed: The entry points of the plugins by name.
    :return: The name of the plugin, or `None` for a class of no
        plugin.
    """
    module = cls.__module__
    for name, point in installed.items():
        if module == point.module or module.startswith(f"{point.module}."):
            return name
    return None


def agreed(owners: dict[str, str | None]) -> dict[str, bool]:
    """Return the `load` of each plugin, after a check of its classes.

    :param owners: The plugin of each group, or `None` for the site.
    :return: The `load` of each plugin by name.
    :raises KamikiError: For two classes of one plugin that don't agree
        on `load`, or `load = False` on a class of the site.
    """
    loads: dict[str, type[Config]] = {}
    for group, plugin in owners.items():
        for cls in chain(config.classes[group]):
            if plugin is None:
                if not cls.spec.load and not is_machinery(cls):
                    raise KamikiError(
                        f"{cls.__name__}: expected load = True on a class of"
                        " the site, got load = False instead",
                        *cls.spec.place,
                    )
                continue
            first = loads.setdefault(plugin, cls)
            if cls.spec.load != first.spec.load:
                raise KamikiError(
                    f"{cls.__name__}: expected load = {first.spec.load} as"
                    f" in {path(first)}, got load = {cls.spec.load} instead",
                    *cls.spec.place,
                )
    return {plugin: cls.spec.load for plugin, cls in loads.items()}


def refuse_subclass(
    cls: type[Config],
    plugin: str,
    installed: dict[str, importlib.metadata.EntryPoint],
) -> None:
    """Refuse a subclass outside a plugin that is off.

    :param cls: The last class of a group of the plugin.
    :param plugin: The plugin, which is off.
    :param installed: The entry points of the plugins by name.
    :raises KamikiError: For a class in the chain that isn't in the
        plugin.
    """
    bases = chain(cls)
    for _parent, child in itertools.pairwise(bases):
        if plugin_of(child, installed) != plugin:
            raise KamikiError(
                f"{child.__name__}: "
                + inactive("a subclass of a class", plugin),
                *child.spec.place,
            )


def start(app: Sphinx, classes: list[type[Config]]) -> None:
    """Make the instance of each class and connect its handlers.

    :param app: The Sphinx application.
    :param classes: The classes that load. `read_conf` gives each
        instance its values later, at `config-inited`. The instance of
        a directive is the instance of the site, so it has no parts of
        a use.
    """
    for cls in classes:
        instance = config.instances[cls.spec.group] = cls.__new__(cls)
        Config.__init__(instance, app)
        for name, handler in cls.spec.handlers.items():
            handler.connect(app, getattr(instance, name))


def setup_of(
    module: types.ModuleType,
    classes: list[type[Config]],
    point: importlib.metadata.EntryPoint,
) -> Callable[[Sphinx], ExtensionMetadata]:
    """Make the `setup` of a plugin from its classes.

    :param module: The module of the plugin.
    :param classes: The classes of the plugin that load.
    :param point: The entry point. Its distribution gives the version.
    :return: The `setup` that Sphinx calls for the plugin.
    :raises KamikiError: For a module that has its own `setup`.
    """
    if (own := vars(module).get("setup")) and own.__module__ != __name__:
        raise KamikiError(
            f"plugin {point.name!r}: expected no setup(), got one instead",
            *place_of(own),
        )
    version = t.cast("importlib.metadata.Distribution", point.dist).version
    safe = all(cls.spec.parallel_safe for cls in classes)
    locales = [
        locale
        for folder in getattr(module, "__path__", ())
        if p.isdir(locale := p.join(folder, "locale"))
    ]

    def setup(app: Sphinx) -> ExtensionMetadata:
        """Start the classes and give Sphinx the data of the plugin."""
        start(app, classes)
        for locale in locales:
            app.add_message_catalog("sphinx", locale)
        return metadata_of(version, safe=safe)

    return setup
