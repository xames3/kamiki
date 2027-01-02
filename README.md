<!--
Author: Akshay Mestry <xa@mes3.dev>
Created on: 01 January 2027
Last updated on: 01 January 2027
-->

![Kamiki banner](https://i.imgur.com/haNKupd.jpg)

# Kamiki

[![Version on PyPI][pypi-badge]][PyPI]
[![Python versions][python-badge]][PyPI]
[![Status of the checks on main][ci-badge]][ci]

**Kamiki** is a theme and an extension for [Sphinx].

Although I wrote Kamiki for [myself] so I could share my thoughts and
experiments, I realised that other people, especially my students, can use it
to write their own static websites with very little setup, which is also a good
way to keep this project alive.

## Installation

You'll need Python 3.14 or newer and Sphinx 9.1 or newer. Install Kamiki from
[PyPI] using [pip]:

```console
pip install kamiki-sphinx-theme
```

**NOTE.** The package is `kamiki-sphinx-theme`. Everywhere else, in your
`conf.py` and in Python, it's just `kamiki`.

## Usage

Make a folder for your website and put a `conf.py` in it:

```python
import kamiki

project = "My website"
extensions = ["kamiki"]
html_theme = "kamiki"
html_baseurl = "https://xa.mes3.dev/"
```

Change `html_baseurl` to the address of your website. Don't have one yet?
Replace that line with `kamiki.conf.plugins.disabled = ["sitemap"]`.

Next to it, write your first page in `index.rst`:

```rst
===========
Hello there
===========

This is my first page with Kamiki.
```

Then build it:

```console
sphinx-build -b dirhtml . _build
```

Open `_build/index.html` in your browser. That's your website, and you can host
the `_build` folder anywhere that serves static files.

## Contributions and Feedback

If you find a bug or want to suggest improvements, please open an [issue] or
submit a pull request on [GitHub].

## Licences

- Kamiki is under the [MIT License]
- Kamiki's fonts, Inter and Geist Mono, are under the
  [SIL Open Font License 1.1]
- Everything else that it includes is in [THIRD-PARTY-NOTICES], with its
  licence

[GitHub]: https://github.com/xames3/kamiki
[MIT License]: https://github.com/xames3/kamiki/blob/main/LICENSE
[PyPI]: https://pypi.org/project/kamiki-sphinx-theme/
[SIL Open Font License 1.1]: https://spdx.org/licenses/OFL-1.1.html
[Sphinx]: https://www.sphinx-doc.org/
[THIRD-PARTY-NOTICES]: https://github.com/xames3/kamiki/blob/main/THIRD-PARTY-NOTICES
[ci]: https://github.com/xames3/kamiki/actions/workflows/ci.yml
[ci-badge]: https://img.shields.io/github/actions/workflow/status/xames3/kamiki/ci.yml?branch=main&style=flat-square&label=ci
[issue]: https://github.com/xames3/kamiki/issues
[myself]: https://xa.mes3.dev/
[pip]: https://pip.pypa.io/en/stable/getting-started/
[pypi-badge]: https://img.shields.io/pypi/v/kamiki-sphinx-theme?style=flat-square&label=pypi&color=black
[python-badge]: https://img.shields.io/pypi/pyversions/kamiki-sphinx-theme?style=flat-square&label=python&color=black
