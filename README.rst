.. Author: Akshay Mestry <xa@mes3.dev>
.. Created on: 08 December 2026
.. Last updated on: 31 December 2026

Kamiki
===============================================================================

Kamiki is a theme and an extension for `Sphinx`_. It gives a site its layout,
its styles, its directives and its roles.

The documentation is at https://xa.mes3.dev/docs/kamiki/.

Installation
-------------------------------------------------------------------------------

Kamiki needs Python 3.14 or newer and Sphinx 9.1 or newer.
Install Kamiki with pip:

.. code:: shell

    python -m pip install kamiki-sphinx-theme

Then turn Kamiki on in the ``conf.py`` of your site:

.. code:: python

    import kamiki

    extensions = ["kamiki"]
    html_theme = "kamiki"
    html_baseurl = "https://xa.mes3.dev/docs/kamiki/"

Change ``html_baseurl`` to the address of your site. The sitemap needs it. If
your site has no address, leave the line out and turn the sitemap off:

.. code:: python

    kamiki.conf.plugins.disabled = ["sitemap"]

Licence
-------------------------------------------------------------------------------

Kamiki is under the `MIT License`_. The third-party material that it includes
and the licence of each item are in `THIRD-PARTY-NOTICES`_.

.. _Sphinx: https://www.sphinx-doc.org/
.. _MIT License: https://github.com/xames3/kamiki/blob/main/LICENSE
.. _THIRD-PARTY-NOTICES:
   https://github.com/xames3/kamiki/blob/main/THIRD-PARTY-NOTICES
