"""\
Kamiki Roles
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 09 December 2026
Last updated on: 10 December 2026

`Role` is the base of each Kamiki role. A role declares its values as
contracts, and its docstring lists each option. One value can be the
text between `<` and `>`, and each value with `query=True` can also
come after `?`, with `&` between them::

    class Underline(Role):
        '''The underline role.

        Options::

            - `color`: The colour of the line.
            - `width`: The width of the line, from 1 to 6.
            - `class`: More classes.
        '''

        color = Text(inline=True, config=True)
        width = Number(
            min=1, max=6, default=2, query=True, config=True
        )

    :underline:`important <red?width=3>`

A role without a value between `<` and `>` takes `?` in its text, as
in `:ticker:`1200?short``. `.. role::` presets the values of a new
role::

    .. role:: alert(underline)
       :color: red

Each value comes from `<` and `>` or from `?`, else the preset, else
the page metadata, else conf.py, else the default. The template of the
role, `underline/underline.html.jinja`, reads the text of the role as
`kamiki.role.text` and each value as `kamiki.role.<name>`.
"""

import re
import types
import typing as t

from docutils import utils
from docutils.parsers.rst import directives
from docutils.parsers.rst import languages
from docutils.parsers.rst import roles
from sphinx.util.docutils import SphinxRole
from sphinx.util.docutils import new_document

from kamiki.machinery import events
from kamiki.machinery import templates
from kamiki.machinery.config import Attribute
from kamiki.machinery.config import Spec
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.contracts import Text
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import unknown

if t.TYPE_CHECKING:
    from collections.abc import Sequence

    from docutils import nodes
    from docutils.parsers.rst.states import Inliner
    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

VALUE: t.Final[re.Pattern[str]] = re.compile(
    r"(?:^|(?<=\s))<([^<]*)(?<!\x00)>\Z"
)
QUERY: t.Final[re.Pattern[str]] = re.compile(r"(?<!\x00)\?")


class Role(templates.Markup, SphinxRole, abstract=True):
    """The base of each Kamiki role.

    :cvar role: The name in rST, when it is not the name of the class.
        A class that sets it gets its own group.
    """

    role = Attribute(Text(), own_group=True)
    _kind: t.ClassVar[str] = "role"
    _common: t.ClassVar[tuple[str, ...]] = ("class",)
    _inline: t.ClassVar[bool] = True
    _given: dict[str, t.Any]

    def __init_subclass__(cls, **keywords: t.Any) -> None:
        """Add the value between `<` and `>` and the `?` names.

        :param keywords: What the parent class takes.
        :raises KamikiError: For `options` in the class body, or more
            than one value with `inline=True`.
        """
        own = vars(cls).get("options")
        super().__init_subclass__(**keywords)
        if "spec" not in vars(cls):
            return
        spec = cls.spec
        if own is not None:
            raise KamikiError(
                f"{cls.__name__}: expected the options as contracts, got"
                " options instead",
                *spec.place,
            )
        inline = [name for name, each in spec.values.items() if each.inline]
        if len(inline) > 1:
            raise KamikiError(
                f"{cls.__name__}: expected inline=True on 1 value, got"
                f" {len(inline)} instead",
                *spec.place,
            )
        cls.spec = Spec(
            **{
                **vars(spec),
                "inline": inline[0] if inline else "",
                "queries": types.MappingProxyType(
                    {
                        name.replace("_", "-"): name
                        for name, each in spec.values.items()
                        if each.query
                    }
                ),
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
            which docutils gives as `classes`.
        :param content: The content of the role.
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

    def take(self, text: str) -> None:
        """Read the presets, the text, the value and the `?` names.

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
        query = None
        found = VALUE.search(text) if spec.inline else None
        if found:
            text = text[: found.start()]
            value, *rest = QUERY.split(found[1], maxsplit=1)
            query = rest[0] if rest else None
            if value := utils.unescape(value).strip():
                given[spec.inline] = self.check(spec.inline, value)
            elif query is None:
                self.fail(
                    f"expected {spec.inline} between < and >, got none instead"
                )
        elif spec.queries and not spec.inline:
            text, *rest = QUERY.split(text, maxsplit=1)
            query = rest[0] if rest else None
        if query is not None:
            given |= self.ask(query)
        vars(self).update(given)
        self.text = utils.unescape(text).strip()
        self._given = given

    def check(self, name: str, text: str | None) -> t.Any:
        """Read the text of one value with its contract.

        :param name: The name of the value.
        :param text: The text, or `None` for a bare name after `?`.
        :return: The checked value.
        :raises KamikiError: For a value that its contract refuses.
        """
        try:
            return self.spec.values[name].parse(text)
        except (TypeError, ValueError) as error:
            self.fail(f"{name}: {error}")

    def ask(self, query: str) -> dict[str, t.Any]:
        """Read the names after `?`, as `width=3&wobble=0` or `short`.

        :param query: The text after `?`, with its escapes.
        :return: The checked value of each name.
        :raises KamikiError: For no names, an unknown name or a name
            given two times.
        """
        known = self.spec.queries
        given: dict[str, t.Any] = {}
        for part in query.split("&"):
            key, equal, value = utils.unescape(part).partition("=")
            key = key.strip()
            if key not in known:
                self.fail(
                    unknown("a name it takes after ?", key, known, str)
                    if key
                    else "expected a name after ?, got none instead"
                )
            if known[key] in given:
                self.fail(f"?{key}: expected once, got twice instead")
            given[known[key]] = self.check(
                known[key], value.strip() if equal else None
            )
        return given

    def run(self) -> tuple[list[nodes.Node], list[nodes.system_message]]:
        """Give the node of the use, which the template renders later.

        :return: The node, and no messages.
        """
        node = templates.km_role(
            self.rawtext,
            self.text,
            km_name=self.spec.name,
            km_parts={"text": self.text},
            km_values=self._given,
            classes=self.options.get("classes", []),
        )
        self.set_source_info(node)
        return [node], []


@events.on("config-inited", priority=200)
def add_roles(app: Sphinx, _config: SphinxConfig) -> None:
    """Register the role of each active class with Sphinx.

    :param app: The Sphinx application.
    :param _config: The Sphinx configuration.
    :raises KamikiError: For a name that docutils, Sphinx, another
        extension or another active role has.
    """
    templates.registered["role"].clear()
    for cls in groups.values():
        if issubclass(cls, Role):
            name = cls.spec.name
            templates.register(
                cls, taken(app, name), renders=cls.run is Role.run
            )
            app.add_role(name, instances[cls.spec.group])
    app.add_node(
        templates.km_role, override=True, html=(templates.visit, None)
    )


def taken(app: Sphinx, name: str) -> str:
    """Return what already has a role name, or nothing.

    :param app: The Sphinx application.
    :param name: The name of the role.
    :return: For example `a built-in role`. Sphinx finds a name of the
        std domain and of `primary_domain` first, so a role with that
        name would never run.
    """
    english: t.Any = languages.get_language("en")
    reporter = new_document("<kamiki>").reporter
    found: object
    found, _ = roles.role(name, english, 0, reporter)
    registry = app.registry
    for domain in ("std", app.config.primary_domain):
        if domain in registry.domains:
            names = {
                **registry.domains[domain].roles,
                **registry.domain_roles.get(domain, {}),
            }
            found = names.get(name, found)
    if found is None or isinstance(found, Role):
        return ""
    return templates.described(found, "role")
