/*
Kamiki Head
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 12 December 2026
Last updated on: 13 December 2026

The script of the theme in the head of each page. It runs before the first
paint, before the head scripts of the plugins. It marks the page as scripted,
so the CSS shows the parts that need a script, and on a page of mode system it
shows the colour mode that the reader keeps. It gives each script one listener
of the page for each event, and paint for a new colour mode, on window.Kamiki::

    const leave = Kamiki.onPage(document, 'pointerdown', close);
    leave();
    Kamiki.paint('light');
*/

(() => {
    'use strict';

    const root = document.documentElement;
    const MODES = ['dark', 'light', 'system'];

    root.classList.add('km-document--scripted');

    function paint(mode) {
        const { head } = document;
        head.querySelectorAll('meta[name="theme-color"]')
            .forEach((node) => node.remove());
        const add = (content, media) => {
            const node = document.createElement('meta');
            node.name = 'theme-color';
            node.content = content;
            if (media) node.media = media;
            head.append(node);
        };
        if (mode === 'system') {
            add('#ffffff', '(prefers-color-scheme: light)');
            add('#000000', '(prefers-color-scheme: dark)');
        } else {
            add(mode === 'light' ? '#ffffff' : '#000000');
        }
        const scheme = head.querySelector('meta[name="color-scheme"]');
        if (scheme) {
            scheme.content = mode === 'system' ? 'light dark' : mode;
        }
    }

    if (root.getAttribute('data-km-mode') === 'system') {
        try {
            const kept = window.localStorage.getItem('km-colour-mode');
            if (MODES.includes(kept)) {
                root.setAttribute('data-km-mode', kept);
                paint(kept);
            }
        } catch {}
    }

    const SLOTS = new Map([
        [document, ['pointerdown false']],
    ]);
    const handlers = new Map();

    SLOTS.forEach((slots, target) => {
        const types = new Map();
        handlers.set(target, types);
        slots.forEach((slot) => {
            const [type, phase] = slot.split(' ');
            const set = new Set();
            types.set(slot, set);
            target.addEventListener(type, (event) => {
                Array.from(set).forEach((fn) => {
                    if (!set.has(fn)) return;
                    try {
                        fn(event);
                    } catch (error) {
                        reportError(error);
                    }
                });
            }, { capture: phase === 'true' });
        });
    });

    function onPage(target, type, fn, capture = false) {
        const slot = `${type} ${capture}`;
        const set = handlers.get(target)?.get(slot);
        if (!set) throw new Error(`Kamiki: no page slot for "${slot}"`);
        set.add(fn);
        return () => set.delete(fn);
    }

    window.Kamiki = { ...window.Kamiki, onPage, paint };
})();
