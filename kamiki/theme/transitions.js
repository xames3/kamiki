/*
Kamiki Transitions
==================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The script of the theme for page transitions, in the head of each page of a site
with kamiki.conf.motion.leave on. It runs before the head script of the theme.
While the old page leaves, it holds the new page with data-km-handing, so the
entrance of the new page waits. It lets the page go when the old content has
left, or after 4.5 s. It gives each part that the old page named its delay and
its blur, so the parts leave one by one. It cuts a part at the edge of its strip
before the blur, so the cut goes soft with the part. It cuts the part at the
window after the blur. A page that the reader opens from the history shows at
once, with no transition.
*/

(() => {
    'use strict';

    if (!('PageRevealEvent' in window)) return;

    const root = document.documentElement;
    const HANDING = 'data-km-handing';
    const HOLD_MS = 4500;
    const LEAVE_KEY = 'km-leave';
    const LEFT = '::view-transition-old(root)';
    const CONTENT = '::view-transition-old(km-content)';
    const LEAVING = '::view-transition-image-pair(km-leave-';
    const MENUS = new Map([
        ['km-dropdown', '--km-nav-out'],
        ['km-sidebar', '--km-motion-sidebar'],
    ]);
    const NAME = /^km-leave-(\d+|card)$/;
    const INSET = /^(-?[\d.]+px|-100vmax)( (-?[\d.]+px|-100vmax)){3}$/;
    const BLUR = /^[\d.]+[a-z]+$/;
    const CLOSING = Array.from(MENUS.keys(), (name) => (
        `::view-transition-old(${name})`
    ));
    let revealed = false;
    let timer = 0;

    function release() {
        revealed = true;
        window.clearTimeout(timer);
        root.removeAttribute(HANDING);
    }

    function hold() {
        window.clearTimeout(timer);
        timer = window.setTimeout(release, HOLD_MS);
    }

    function told() {
        const entry = performance.getEntriesByType('navigation')[0];
        const none = { parts: [] };
        if (entry?.type !== 'navigate') return none;
        try {
            const found = JSON.parse(sessionStorage.getItem(LEAVE_KEY));
            sessionStorage.removeItem(LEAVE_KEY);
            if (found?.url !== location.href || !Array.isArray(found.parts)) {
                return none;
            }
            return {
                closing: MENUS.get(found.menu),
                blur: BLUR.test(found.blur) ? found.blur : '',
                parts: found.parts.filter(({ name, at, blur, cut, edge }) => (
                    NAME.test(name) && Number.isInteger(at) && BLUR.test(blur)
                        && INSET.test(cut) && INSET.test(edge)
                )),
            };
        } catch {
            return none;
        }
    }

    function stagger({ closing, blur: rest, parts }) {
        if (!parts.length) return;
        const sheet = document.createElement('style');
        const end = `calc(var(--km-leave-step) * ${parts.length - 1} `
            + '+ var(--km-motion-unfocus))';
        const rules = parts.map(({ name, at, under, blur, cut, edge }) => (
            `::view-transition-group(${name}) { z-index: ${under ? 1 : 3}; `
            + `clip-path: inset(${edge}); }\n`
            + `::view-transition-image-pair(${name}) { `
            + `--km-leave-blur: ${blur}; animation: `
            + 'km-nav-unfocus var(--km-motion-unfocus) '
            + 'var(--km-ease-unfocus) '
            + `calc(var(--km-leave-step) * ${at}) both; }\n`
            + `::view-transition-old(${name}) { animation: none; `
            + `mix-blend-mode: normal; clip-path: inset(${cut}); }`
        ));
        rules.push(
            `:root { --km-leave-end: ${end}; }`,
            `:root:not(.km-document--revealing)${LEFT} { animation: `
            + 'km-nav-fade var(--km-leave-close, 0.01ms) '
            + 'var(--km-ease-smooth) var(--km-leave-end) both; }',
            rest && `:root { --km-leave-blur: ${rest}; }`,
            closing && `:root { --km-leave-close: var(${closing}); }`,
        );
        sheet.textContent = rules.filter(Boolean).join('\n');
        document.head.append(sheet);
    }

    function playing(fn) {
        return document.getAnimations().filter((animation) => (
            fn(animation.effect?.pseudoElement ?? '')
        ));
    }

    function lift() {
        const gone = playing((pseudo) => (
            pseudo === CONTENT || pseudo.startsWith(LEAVING)
                || CLOSING.includes(pseudo)
        ));
        if (!gone.length) return;
        const easing = getComputedStyle(root)
            .getPropertyValue('--km-ease-smooth').trim();
        playing((pseudo) => pseudo === LEFT).forEach((animation) => (
            animation.effect.updateTiming({ easing })
        ));
        Promise.allSettled(gone.map((animation) => animation.finished))
            .then(release);
    }

    const leaving = told();
    root.setAttribute(HANDING, '');
    hold();

    window.addEventListener('pagereveal', (event) => {
        const change = event.viewTransition;
        const history = revealed
            || root.getAttribute('data-km-arrival') === 'history';
        if (change && history) {
            change.ready.catch(() => {});
            change.skipTransition();
        }
        if (!change || history) {
            release();
            return;
        }
        revealed = true;
        hold();
        stagger(leaving);
        change.ready.then(lift, () => {});
        change.finished.catch(() => {}).then(release);
    });
})();
