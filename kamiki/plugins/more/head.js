/*
Kamiki Show More
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 19 December 2026
Last updated on: 19 December 2026

The fold timer in the head of each page. When the script of the fold has not
set up the fold 1 s after the load, the fold fails, and the page shows its full
text with no button.
*/

(() => {
    'use strict';

    const FAIL_MS = 1000;

    window.addEventListener('load', () => window.setTimeout(() => {
        document.querySelector('.km-more:not(.km-more--ready)')
            ?.classList.add('km-more--failed');
    }, FAIL_MS), { once: true });
})();
