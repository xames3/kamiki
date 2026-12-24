/*
Kamiki Sharpie
==============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

The start of the highlighter, when the text comes into view.
*/

(() => {
    'use strict';

    const { attempt, onVisible } = window.Kamiki;

    attempt(() => onVisible(
        document.querySelectorAll('.km-sharpie'),
        (words) => words.classList.add('km-sharpie--visible'),
        { threshold: 0.1 },
    ));
})();
