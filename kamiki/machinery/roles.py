"""\
Kamiki Roles
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 24 December 2026

`Role` is the base of each Kamiki role. A role declares its values as
contracts, and its docstring lists each option. A use gives them by
their names, between `<` and `>`, with `;` between them::

    class Underline(Role):
        '''The underline role.

        Options::

            - `color`: The colour of the line.
            - `width`: The width of the line, from 0.5 to 4.
            - `class`: More classes.
        '''

        color = Paint(default="#FF9800", config=True)
        width = Number(min=0.5, max=4, default=2.5, config=True)

    :underline:`important <color: red; width: 3>`

`.. role::` presets the same names for a new role::

    .. role:: warn(underline)
        :color: red

A wrong preset stops the build at its own line, also when no text uses
the new role. A preset stays on its page, and one in `rst_prolog`
reaches all pages. A preset can have the name of a Kamiki role only to
change the values of that role::

    .. role:: roll(roll)
        :interval: 3s

A backslash before a `;` keeps it in the value. With `inline=True`, one
value is all the text between `<` and `>`, as the CSS of `:stylise:`.
With `required=True` too, each use needs it, or a preset. A role shows
only its words in a link, in the header, in the sidebar and in a list
of pages.

Each value comes from `<` and `>`, else the preset, else the page
metadata, else conf.py, else the default. The template of the role,
`underline/underline.html.jinja`, reads the text of the role as
`kamiki.role.text` and each value as `kamiki.role.<name>`.

The text can have a contract too. The template then reads the checked
value, and `kamiki.role.plain` is what a link, the search and a page
with no script show: the text, or the first of its words. A role that
shows other words gives its own `plain`::

    class Roll(Role):
        '''The roll role.

        Options::

            - `class`: More classes.
        '''

        text = Words(max=45)

    :roll:`understand|learn|rebuild`

One value can also come from the name of the role, with `domain=True`.
Its contract checks the name after the first `:`::

    class Kbd(Role):
        '''The kbd role.

        Options::

            - `class`: More classes.
        '''

        system = Choice(
            "mac", "windows", "linux", domain=True, required=True
        )

    :kbd:mac:`Cmd-K`

    .. role:: shortcut(kbd:mac)

With `required=True`, there is no role `:kbd:` of Kamiki, so the one of
Sphinx stays. Without it, the plain role takes the value from conf.py,
the page metadata or the default.
"""

import contextlib
import copy
import functools
import re
import typing as t

from docutils import utils
from docutils.parsers.rst import directives
from docutils.parsers.rst import languages
from docutils.parsers.rst import roles
from docutils.parsers.rst.directives import misc
from docutils.utils import Reporter
from sphinx.domains import Domain
from sphinx.util.docutils import SphinxRole
from sphinx.util.docutils import new_document

from kamiki.machinery import events
from kamiki.machinery import templates
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Spec
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.config import parent_of
from kamiki.machinery.contracts import Contract
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Words
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from docutils import nodes
    from docutils.parsers.rst.states import Inliner
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig
    from sphinx.util.typing import RoleFunction

VALUE: t.Final[re.Pattern[str]] = re.compile(
    r"(?:^|(?<=\s))<([^<]*)(?<!\x00)>\Z"
)
OPENED: t.Final[re.Pattern[str]] = re.compile(
    r"(?:^|(?<=\s))(?<!\x00)<(?=\S)[^>]*\Z"
)
END: t.Final[re.Pattern[str]] = re.compile(r"(?<!\x00);")


class Role(templates.Markup, SphinxRole, abstract=True):
    """The base of each Kamiki role.

    :cvar role: The name in rST, when it isn't the name of the class. A
        class that sets it gets its own group.
    """

    role = Attribute(Text(), own_group=True)
    _kind: t.ClassVar[str] = "role"
    _common: t.ClassVar[tuple[str, ...]] = ("class",)
    _inline: t.ClassVar[bool] = True
    _given: dict[str, t.Any]
    _after: str = ""

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Add the value between `<` and `>` and that of the name.

        :param keywords: What the parent class takes.
        :raises KamikiError: For `options` in the class body, or more
            than one value with `inline=True` or `domain=True`.
        """
        own = vars(cls).get("options")
        text = vars(cls).get("text")
        if isinstance(text, Contract):
            del cls.text
        super().__init_subclass__(**keywords)
        if "spec" not in vars(cls):
            return
        spec = cls.spec
        parent = parent_of(cls)
        if not isinstance(text, Contract):
            text = parent.spec.text if parent else None
        if own is not None:
            raise KamikiError(
                f"{cls.__name__}: expected the options as contracts, got"
                " options instead",
                *spec.place,
            )
        single = {"inline": "", "domain": ""}
        for place in single:
            names = [
                name
                for name, each in spec.values.items()
                if getattr(each, place)
            ]
            if len(names) > 1:
                raise KamikiError(
                    f"{cls.__name__}: expected {place}=True on at most 1"
                    f" value, got {len(names)} instead",
                    *spec.place,
                )
            single[place] = "".join(names)
        cls.spec = Spec(
            **{
                **vars(spec),
                **single,
                "text": text,
            }
        )
        cls.options = templates.Options(
            {"class": templates.classes},
            **dict.fromkeys(spec.options, directives.unchanged),
        )

    def __call__(
        self,
        name: str,
        rawtext: str,
        text: str,
        lineno: int,
        inliner: Inliner,
        options: dict[str, t.Any] | None = None,
        content: Sequence[str] = (),
    ) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Read one use of the role and run it.

        The role that Sphinx keeps is the instance of the site. Each
        use is a new instance with the values of the site.

        :param name: The name of the role, as written.
        :param rawtext: The role with its markup.
        :param text: The text of the role, with its escapes.
        :param lineno: The line of the role.
        :param inliner: The inliner of docutils.
        :param options: The presets of `.. role::` and the classes,
            which docutils gives as `classes`, defaults to `None`.
        :param content: The content of the role, defaults to `()`.
        :return: What `run` gives.
        :raises KamikiError: For an unknown name or a value that its
            contract refuses.
        """
        use = type(self).__new__(type(self))
        vars(use).update(vars(self))
        use.name = (name or self.spec.name).lower()
        use.rawtext, use.lineno, use.inliner = rawtext, lineno, inliner
        use.content = content
        use.options = dict(options or {})
        use.take(text)
        return use.run()

    def after(self, name: str) -> Role:
        """Return the role with the value that its name gives.

        :param name: The name after the first `:`, for example `solid`
            or `sharp:light`. Each use checks it, so an error has the
            line of the use.
        :return: A copy of the role, which keeps the name for each use.
        """
        role = copy.copy(self)
        role._after = name
        return role

    def take(self, text: str) -> None:
        """Read the presets, the name, the text and its settings.

        :param text: The text of the role, with its escapes.
        :raises KamikiError: For an unknown name or a value that its
            contract refuses.
        """
        spec = self.spec
        given: dict[str, t.Any] = {}
        for option, value in self.options.items():
            if option != "classes":
                checked = self.read(option, value)
                given[spec.options[option]] = checked
        if self._after:
            given[spec.domain] = self.check(spec.domain, self._after)
        if found := VALUE.search(text):
            text = text[: found.start()]
            given |= self.settings(found[1])
        elif OPENED.search(text):
            self.fail(
                "expected > at the end of the settings, got"
                f" {utils.unescape(text)} instead"
            )
        if isinstance(spec.text, Words) and "\x00|" in text:
            self.fail(
                "expected words with no | in them, got"
                f" {utils.unescape(text, restore_backslashes=True)} instead"
            )
        vars(self).update(given)
        self.text = utils.unescape(text).strip()
        self._given = given

    def check(self, name: str, text: str) -> t.Any:
        """Read the text of one value with its contract.

        :param name: The name of the value.
        :param text: The text of the value.
        :return: The checked value.
        :raises KamikiError: For a value that its contract refuses.
        """
        try:
            return self.spec.values[name].parse(text)
        except (TypeError, ValueError) as error:
            self.fail(f"{name}: {error}")

    def settings(self, text: str) -> dict[str, t.Any]:
        """Read the settings, as in `color: red; width: 3`.

        :param text: The text between `<` and `>`, with its escapes.
        :return: The checked value of each name.
        :raises KamikiError: For no settings, a value without its name,
            a name without its value, an unknown name or a name given
            two times.
        """
        inline, known = self.spec.inline, self.spec.options
        if not (inline or known):
            self.fail(
                "expected no settings between < and >, got"
                f" {utils.unescape(text)} instead"
            )
        if not text.strip(" \n;"):
            what = inline or "a name and a value"
            self.fail(f"expected {what} between < and >, got none instead")
        if inline:
            return {inline: self.check(inline, utils.unescape(text).strip())}
        given: dict[str, t.Any] = {}
        for part in filter(str.strip, END.split(text)):
            each = utils.unescape(part).strip()
            name, colon, value = map(str.strip, each.partition(":"))
            if not colon:
                self.fail(
                    f"expected a name and a value, got {each} instead"
                    f"{self.meant(each)}"
                )
            if name not in known:
                self.fail(unknown("a valid name", name, known, str))
            if known[name] in given:
                self.fail(f"{name}: expected once, got twice instead")
            if not value:
                self.fail(f"{name}: expected a value, got none instead")
            given[known[name]] = self.check(known[name], value)
        return given

    def meant(self, text: str) -> str:
        """Return a suggestion for a value without its name.

        :param text: The value, for example `red`.
        :return: For example `; did you mean color: red?`, or nothing.
        """
        for option, name in self.spec.options.items():
            with contextlib.suppress(TypeError, ValueError):
                self.spec.values[name].parse(text)
                return f"; did you mean {option}: {text}?"
        return ""

    @property
    def plain(self) -> str:
        """Return what a link, the search and a still page show."""
        text: t.Any = self.text
        return text[0] if isinstance(text, tuple) else str(text)

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Give the node of the use, which the template renders later.

        :return: The node, and no messages.
        :raises KamikiError: For a use with no text, or with no value
            that it needs.
        """
        inline = self.spec.inline
        if (
            inline
            and self.spec.values[inline].required
            and getattr(self, inline) is None
        ):
            self.fail(f"expected {inline} between < and >, got none instead")
        if not self.text:
            self.fail("expected some text, got none instead")
        if self.spec.text:
            try:
                self.text = self.spec.text.parse(self.text)
            except (TypeError, ValueError) as error:
                self.fail(str(error))
        plain = self.plain
        node = templates.km_role(
            self.rawtext,
            plain,
            km_name=self.spec.name,
            km_parts={"text": self.text, "plain": plain},
            km_values=self._given,
            classes=self.options.get("classes", []),
        )
        self.set_source_info(node)
        return [node], []


class Preset(misc.Role):
    """The `role` directive, which checks each new role.

    :cvar replaced: What docutils had for each new name of the page.
    """

    replaced: t.ClassVar[dict[str, t.Any]] = {}

    def run(self) -> Sequence[nodes.Node]:
        """Make the new role, then check its name and its presets.

        :return: The messages of docutils.
        :raises KamikiError: For a name that isn't free, or a preset
            that the role refuses.
        """
        name = "".join(self.content[:1]).partition("(")[0].strip().lower()
        self.replaced.setdefault(name, vars(roles)["_roles"].get(name))
        messages: Sequence[t.Any] = super().run()
        if any(each["level"] >= Reporter.ERROR_LEVEL for each in messages):
            return messages
        language: t.Any = self.state_machine.language
        made: t.Any = roles.role(
            name, language, self.lineno, self.state.reporter
        )[0]
        base = made
        while isinstance(base, roles.CustomRole):
            base = base.base_role
        owner = made if made is base else self.replaced[name]
        if made is base or (
            isinstance(owner, Role) and type(owner) is not type(base)
        ):
            what = (
                "a role of Kamiki"
                if isinstance(owner, Role)
                else templates.described(owner, "role")
            )
            raise KamikiError(
                f"{self.name}: expected a role name that is free, got {name}"
                f" instead, which is {what}; give the new role another name",
                *self.place(),
            )
        if isinstance(base, Role):
            self.check(base, made.supplied_options)
        return messages

    def check(self, base: Role, presets: dict[str, t.Any]) -> None:
        """Read each preset with the role that takes it.

        :param base: The Kamiki role that the new role uses.
        :param presets: The text of each option.
        :raises KamikiError: For an unknown option, or a value that its
            contract refuses.
        """
        role = copy.copy(base)
        vars(role).update(name=self.name, get_source_info=self.place)
        if role._after:
            role.check(role.spec.domain, role._after)
        for name, text in presets.items():
            if name not in role.spec.common:
                place = functools.partial(self.place, name)
                vars(role)["get_source_info"] = place
                role.read(name, text)

    def place(self, name: str = "") -> tuple[str, int]:
        """Return the file and the line of the directive or an option.

        :param name: The name of the option, defaults to `""`, which
            gives the line of the directive.
        :return: The file and the line, also in `rst_prolog`.
        """
        found = [line.lower().startswith(f":{name}:") for line in self.content]
        at = found.index(True) if True in found else 0
        source, line = self.state_machine.get_source_and_line(self.lineno + at)
        return source or "", line or 0


@events.on("source-read", priority=100)
def forget_presets(_app: Sphinx, _name: str, _source: list[str]) -> None:
    """Put back the roles that the presets of the last page replaced.

    :param _app: The Sphinx application.
    :param _name: The name of the page that Sphinx reads now.
    :param _source: The text of the page.
    """
    known = vars(roles)["_roles"]
    for name, role in Preset.replaced.items():
        known.pop(name, None)
        if role:
            known[name] = role
    Preset.replaced.clear()


class Names(Domain):
    """The domain of a role with a `domain=True` value.

    It gives each name after the first `:` to the role of the site. It
    keeps no data, so a parallel build has nothing to merge.
    """

    site: t.ClassVar[Role]

    def role(self, name: str) -> RoleFunction | None:
        """Return the role with the value of a name.

        :param name: The name after the first `:`.
        :return: The role, as `Role.after` gives it.
        """
        return self.site.after(name)

    def merge_domaindata(
        self, docnames: AbstractSet[str], otherdata: dict[str, t.Any]
    ) -> None:
        """Merge nothing."""


@events.on("config-inited", priority=200)
def add_roles(app: Sphinx, _config: SphinxConfig) -> None:
    """Register the role of each active class with Sphinx.

    :param app: The Sphinx application.
    :param _config: The Sphinx configuration.
    :raises KamikiError: For a name that docutils, Sphinx, another
        extension or another active role has, also as a domain.
    """
    templates.registered["role"].clear()
    Preset.replaced.clear()
    app.add_directive("role", Preset, override=True)
    domains = app.registry.domains
    for cls in groups.values():
        if issubclass(cls, Role):
            name, domain = cls.spec.name, cls.spec.domain
            plain = not (domain and cls.spec.values[domain].required)
            owner = ""
            if plain:
                owner = templates.taken(app, "role", name, built_in(name))
            if domain and name in domains:
                owner = templates.described(domains[name], "domain")
            templates.register(cls, owner, renders=cls.run is Role.run)
            site = instances[cls.spec.group]
            if plain:
                app.add_role(name, site)
            if domain:
                keywords = {"name": name, "label": name, "site": site}
                app.add_domain(type(cls.__name__, (Names,), keywords))
    app.add_node(
        templates.km_role, override=True, html=(templates.visit, None)
    )


def built_in(name: str) -> object:
    """Return the role that docutils has for a name.

    :param name: The name of the role.
    :return: The function, or `None`.
    """
    english: t.Any = languages.get_language("en")
    reporter = new_document("<kamiki>").reporter
    return roles.role(name, english, 0, reporter)[0]
