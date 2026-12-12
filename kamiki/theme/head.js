/*
Kamiki Head
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 12 December 2026
Last updated on: 12 December 2026

The script of the theme in the head of each page. It runs before the first
paint, before the head scripts of the plugins. It marks the page as scripted,
so the CSS shows the parts that need a script, and it gives each script one
listener of the page for each event, on window.Kamiki::

    const leave = Kamiki.onPage(document, 'pointerdown', close);
    leave();
*/

(() => {
    'use strict';

    document.documentElement.classList.add('km-document--scripted');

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

    window.Kamiki = { ...window.Kamiki, onPage };
})();
