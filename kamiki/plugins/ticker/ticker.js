/*
Kamiki Ticker
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 29 December 2026

Each number gets its wheels at the start, and they roll when it comes into view.
*/

(() => {
    'use strict';

    const {
        countUp,
        launch,
        motion,
        onVisible,
        prefersReducedMotion,
    } = window.Kamiki;

    launch(() => {
        if (prefersReducedMotion()) return;
        const fields = document.querySelectorAll('.km-ticker');
        const counts = new Map(Array.from(fields, (field) => [
            field,
            countUp(
                field,
                motion.time('--km-motion-count', field, 'duration'),
            ),
        ]));
        onVisible(
            fields,
            (field) => counts.get(field)(),
            { rootMargin: '0px' },
        );
    });
})();
