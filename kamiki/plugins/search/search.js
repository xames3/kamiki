/*
Kamiki Search
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 12 December 2026
Last updated on: 12 December 2026

The search box in the header opens on a click and closes when it loses the
focus with no words in it, on Escape or on a click outside it. Cmd+K on an
Apple device, else Ctrl+K, opens it from any place on the page. On the search
page, the text of each result leaves out the byline and each part marked with
data-km-search-skip.
*/

/* global Search */
(() => {
    'use strict';

    const SKIP = '.km-byline, [data-km-search-skip]';
    const BLOCKS = 'p, li, h1, h2, h3, h4, h5, h6, label, div, figcaption, '
        + 'dt, dd';

    function initHeaderSearch() {
        const search = document.querySelector('.km-search--header');
        if (!search) return;
        const input = search.querySelector('.km-search__input');
        const submit = search.querySelector('.km-search__submit');

        const open = () => {
            search.classList.add('km-search--open');
            input?.focus({ preventScroll: true });
        };
        const close = () => {
            if (input?.value.trim()) return;
            search.classList.remove('km-search--open');
        };

        submit?.addEventListener('mousedown', (event) => {
            event.preventDefault();
        });
        submit?.addEventListener('click', (event) => {
            const opened = search.classList.contains('km-search--open');
            if (opened && input?.value.trim()) return;
            event.preventDefault();
            if (!opened) {
                open();
                return;
            }
            close();
            if (document.activeElement === input) input.blur();
        });
        input?.addEventListener('focus', () => (
            search.classList.add('km-search--open')
        ));
        search.addEventListener('focusout', (event) => {
            if (!search.contains(event.relatedTarget)) close();
        });
        input?.addEventListener('keydown', (event) => {
            if (event.key !== 'Escape') return;
            close();
            input.blur();
        });

        const apple = /Mac|iPhone|iPad|iPod/.test(
            navigator.userAgentData?.platform || navigator.platform || '',
        );
        window.addEventListener('keydown', (event) => {
            if (!input || String(event.key).toLowerCase() !== 'k') return;
            if (!(apple ? event.metaKey : event.ctrlKey)
                || event.altKey || event.shiftKey) return;
            event.preventDefault();
            input.focus();
        });
        document.addEventListener('click', (event) => {
            if (!search.contains(event.target)) close();
        });
    }

    function initResultText() {
        if (typeof Search === 'undefined') return;
        const original = Search.htmlToText;
        Search.htmlToText = (htmlString, anchor) => {
            const page = new DOMParser().parseFromString(
                htmlString,
                'text/html',
            );
            if (!page.querySelector('[role="main"]')) {
                return original(htmlString, anchor);
            }
            page.querySelectorAll(SKIP).forEach((element) => element.remove());
            page.querySelectorAll(BLOCKS).forEach((element) => (
                element.append(' ')
            ));
            return original(page.documentElement.outerHTML, anchor);
        };
    }

    for (const init of [initHeaderSearch, initResultText]) {
        try {
            init();
        } catch (error) {
            console.error(error);
        }
    }
})();
