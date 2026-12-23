/*
Kamiki Transitions
==================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 23 December 2026

The script of the theme for page transitions, in the head of each page of a site
with kamiki.conf.motion.leave on. It runs before the head script of the theme.
While the old page leaves, it holds the new page with data-km-handing, so the
entrance of the new page waits; it lets the page go when the old content has
left, or after 4.5 s. It gives each part that the old page named its delay and
its blur, so the parts leave one by one. It cuts a part at the edge of its strip
before the blur, so the cut goes soft with the part, and at the header after it.
A page that the reader opens from the history shows at once, with no transition.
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
    const NAME = /^km-leave-(\d+|card)$/;
    const INSET = /^(-?[\d.]+px|-100vmax)( (-?[\d.]+px|-100vmax)){3}$/;
    const BLUR = /^[\d.]+[a-z]+$/;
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
        if (entry?.type !== 'navigate') return [];
        try {
            const found = JSON.parse(sessionStorage.getItem(LEAVE_KEY));
            sessionStorage.removeItem(LEAVE_KEY);
            if (found?.url !== location.href || !Array.isArray(found.parts)) {
                return [];
            }
            return found.parts.filter(({ name, at, blur, cut, edge }) => (
                NAME.test(name) && Number.isInteger(at) && BLUR.test(blur)
                    && INSET.test(cut) && INSET.test(edge)
            ));
        } catch {
            return [];
        }
    }

    function stagger(parts) {
        if (!parts.length) return;
        const sheet = document.createElement('style');
        sheet.textContent = parts.map(({ name, at, blur, cut, edge }) => (
            `::view-transition-group(${name}) { z-index: 1; `
            + `clip-path: inset(${edge}); }\n`
            + `::view-transition-image-pair(${name}) { `
            + `--km-leave-blur: ${blur}; animation: `
            + 'km-nav-unfocus var(--km-motion-unfocus) '
            + 'var(--km-ease-unfocus) '
            + `calc(var(--km-leave-step) * ${at}) both; }\n`
            + `::view-transition-old(${name}) { animation: none; `
            + `mix-blend-mode: normal; clip-path: inset(${cut}); }`
        )).join('\n');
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

    const parts = told();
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
        stagger(parts);
        change.ready.then(lift, () => {});
        change.finished.catch(() => {}).then(release);
    });
})();
