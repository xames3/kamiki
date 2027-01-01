.. Author: Akshay Mestry <xa@mes3.dev>
.. Created on: 08 December 2026
.. Last updated on: 01 January 2027

.. image:: https://i.imgur.com/haNKupd.jpg
    :alt: Kamiki banner

===============================================================================
Kamiki
===============================================================================

|pypi| |python| |ci|

**Kamiki** is a theme and an extension for `Sphinx`_.

Although I wrote Kamiki for `myself`_ so I could share my thoughts and
experiments, I realised that other people, especially my students, can use it
to write their own static websites with very little setup, which is also a good
way to keep this project alive.

-------------------------------------------------------------------------------
Installation
-------------------------------------------------------------------------------

You'll need Python 3.14 or newer and Sphinx 9.1 or newer. Install Kamiki from
`PyPI`_ using `pip`_:

.. code-block:: console

    pip install kamiki-sphinx-theme

**NOTE.** The package is ``kamiki-sphinx-theme``. Everywhere else, in your
``conf.py`` and in Python, it's just ``kamiki``.

-------------------------------------------------------------------------------
Usage
-------------------------------------------------------------------------------

Make a folder for your website and put a ``conf.py`` in it:

.. code-block:: python

    import kamiki

    project = "My website"
    extensions = ["kamiki"]
    html_theme = "kamiki"
    html_baseurl = "https://xa.mes3.dev/"

Change ``html_baseurl`` to the address of your website. Don't have one yet?
Replace that line with ``kamiki.conf.plugins.disabled = ["sitemap"]``.

Next to it, write your first page in ``index.rst``:

.. code-block:: rst

    ===========
    Hello there
    ===========

    This is my first page with Kamiki.

Then build it:

.. code-block:: console

    sphinx-build -b dirhtml . _build

Open ``_build/index.html`` in your browser. That's your website, and you can
host the ``_build`` folder anywhere that serves static files.

-------------------------------------------------------------------------------
Contributions and Feedback
-------------------------------------------------------------------------------

If you find a bug or want to suggest improvements, please open an `issue`_ or
submit a pull request on `GitHub`_.

-------------------------------------------------------------------------------
Licences
-------------------------------------------------------------------------------

- Kamiki is under the `MIT License`_
- Kamiki's fonts, Inter and Geist Mono, are under the `SIL Open Font License
  1.1`_
- Everything else that it includes is in `THIRD-PARTY-NOTICES`_, with its
  licence

.. _GitHub: https://github.com/xames3/kamiki
.. _MIT License: https://github.com/xames3/kamiki/blob/main/LICENSE
.. _PyPI: https://pypi.org/project/kamiki-sphinx-theme/
.. _SIL Open Font License 1.1: https://spdx.org/licenses/OFL-1.1.html
.. _Sphinx: https://www.sphinx-doc.org/
.. _THIRD-PARTY-NOTICES:
   https://github.com/xames3/kamiki/blob/main/THIRD-PARTY-NOTICES
.. _issue: https://github.com/xames3/kamiki/issues
.. _myself: https://xa.mes3.dev/
.. _pip: https://pip.pypa.io/en/stable/getting-started/

.. |pypi| image:: https://img.shields.io/pypi/v/kamiki-sphinx-theme
       ?style=flat-square&label=pypi&color=black
    :target: https://pypi.org/project/kamiki-sphinx-theme/
    :alt: Version on PyPI
.. |python| image:: https://img.shields.io/pypi/pyversions/kamiki-sphinx-theme
       ?style=flat-square&label=python&color=black
    :target: https://pypi.org/project/kamiki-sphinx-theme/
    :alt: Python versions
.. |ci| image:: https://img.shields.io/github/actions/workflow/status/xames3/
       kamiki/ci.yml?branch=main&style=flat-square&label=ci
    :target: https://github.com/xames3/kamiki/actions/workflows/ci.yml
    :alt: Status of the checks on main
