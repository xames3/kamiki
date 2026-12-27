/*
Kamiki Prefetch
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 20 December 2026
Last updated on: 26 December 2026

The script fetches the page that a reader is about to open, while the reader
reaches for its link. A pointer that rests on the link, focus or a finger on it
starts the fetch. When the page is calm, the script also fetches the next and
the previous pages, so each of them opens at once. A browser with speculation
rules gets a rule for each page, other browsers a prefetch link. The script
fetches nothing when the reader saves data or has a 2G connection.
*/

(() => {
    'use strict';

    const HOVER_MS = 65;
    const CALM_MS = 2500;
    const NEIGHBORS = 'link[rel="next"], link[rel="prev"]';
    const RULES = HTMLScriptElement.supports?.('speculationrules');
    const { attempt, calm, launch } = window.Kamiki;
    const fetched = new Set();
    let waiting = 0;

    function address(url) {
        return url.origin + url.pathname + url.search;
    }

    function hint(page) {
        if (RULES) {
            const rules = document.createElement('script');
            rules.type = 'speculationrules';
            rules.textContent = JSON.stringify({
                prefetch: [{ source: 'list', urls: [page] }],
            });
            document.head.append(rules);
            return;
        }
        const link = document.createElement('link');
        link.rel = 'prefetch';
        link.as = 'document';
        link.href = page;
        document.head.append(link);
    }

    function prefetch(href) {
        const url = attempt(() => new URL(href, location.href));
        if (!url || url.origin !== location.origin
            || !/^https?:$/.test(url.protocol)) return;
        if (/\.[a-z0-9]+$/i.test(url.pathname)
            && !/\.html?$/i.test(url.pathname)) return;
        const page = address(url);
        if (page === address(location) || fetched.has(page)) return;
        fetched.add(page);
        hint(page);
    }

    function reach(event) {
        const link = event.target.closest?.('a[href]');
        if (!link || link.target === '_blank') return;
        window.clearTimeout(waiting);
        waiting = window.setTimeout(
            () => prefetch(link.href),
            event.type === 'pointerover' ? HOVER_MS : 0,
        );
    }

    function initPrefetch() {
        const line = navigator.connection;
        if (line?.saveData || /(^|-)2g$/.test(line?.effectiveType || '')) {
            return;
        }
        for (const type of ['pointerover', 'focusin', 'touchstart']) {
            document.addEventListener(type, reach, { passive: true });
        }
        document.addEventListener(
            'pointerout',
            () => window.clearTimeout(waiting),
            { passive: true },
        );
        calm(() => document.querySelectorAll(NEIGHBORS).forEach(
            (link) => prefetch(link.href),
        ), CALM_MS);
    }

    launch(initPrefetch);
})();
