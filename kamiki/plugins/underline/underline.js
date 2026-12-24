/*
Kamiki Underline
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

The start of the pencil, when the text comes into view.
*/

(() => {
    'use strict';

    const { attempt, onVisible } = window.Kamiki;

    attempt(() => onVisible(
        document.querySelectorAll('.km-underline'),
        (words) => words.classList.add('km-underline--visible'),
        { threshold: 0.1 },
    ));
})();
