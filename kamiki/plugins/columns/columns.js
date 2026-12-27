/*
Kamiki Columns
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 25 December 2026
Last updated on: 26 December 2026

Columns with code. When the code of a column is wider than the column, a row
holds fewer columns, so each line of the code stays in view. Columns with a span
keep their count, and on a phone each column has the full width. The entrance of
the page takes the scroll box from the code, so the measure gives it back.
*/

(() => {
    'use strict';

    const COUNT = '--km-columns-count';
    const CODE = ':scope > .km-column > '
        + ':is([class*="highlight-"], .literal-block-wrapper) pre';
    const SPAN = ':scope > [class*="km-column--span-"]';
    const { launch, rafThrottle } = window.Kamiki;

    function countOf({ grid, blocks }) {
        const over = blocks.filter((pre) => (
            pre.scrollWidth > pre.clientWidth + 1
        ));
        if (!over.length) return 0;
        const gap = parseFloat(getComputedStyle(grid).columnGap);
        const widest = Math.max(...over.map((pre) => (
            pre.closest('.km-column').getBoundingClientRect().width
                + pre.scrollWidth - pre.clientWidth
        )));
        const room = grid.getBoundingClientRect().width;
        return Math.max(1, Math.floor((room + gap) / (widest + gap)));
    }

    function initColumns() {
        const sets = [...document.querySelectorAll('.km-columns')]
            .filter((grid) => !grid.querySelector(SPAN))
            .map((grid) => ({
                grid, blocks: [...grid.querySelectorAll(CODE)],
            }))
            .filter(({ blocks }) => blocks.length);
        if (!sets.length) return;
        const fit = () => {
            sets.forEach(({ grid, blocks }) => {
                grid.style.removeProperty(COUNT);
                blocks.forEach((pre) => {
                    pre.style.overflow = 'auto';
                });
            });
            const counts = sets.map(countOf);
            sets.forEach(({ grid, blocks }, index) => {
                if (counts[index]) grid.style.setProperty(COUNT, counts[index]);
                blocks.forEach((pre) => pre.style.removeProperty('overflow'));
            });
        };
        const soon = rafThrottle(fit);
        const watch = new ResizeObserver(soon);
        fit();
        sets.forEach(({ grid }) => watch.observe(grid));
        window.addEventListener('resize', soon, { passive: true });
        document.fonts.ready.then(fit);
    }

    launch(initColumns);
})();
