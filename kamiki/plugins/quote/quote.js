/*
Kamiki Quote
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 21 December 2026

The words of an epigraph. They wait until the epigraph is 15% above the bottom
of the window and its part of the page has come in. Then they come into focus.
The number of words gives the time between two of them.
*/

(() => {
    'use strict';

    const WAITING = 'km-quote--waiting';
    const { attempt, onVisible, prefersReducedMotion } = window.Kamiki;

    function focus(quote) {
        quote.classList.replace(WAITING, 'km-quote--focusing');
    }

    function initQuote() {
        if (prefersReducedMotion()) return;
        const quotes = document.querySelectorAll('.km-quote--epigraph');
        quotes.forEach((quote) => {
            const words = quote.querySelectorAll('.km-quote__word');
            quote.style.setProperty('--km-words', new Set(Array.from(
                words,
                (word) => word.style.getPropertyValue('--km-word'),
            )).size);
            quote.classList.add(WAITING);
        });
        onVisible(quotes, focus, { rootMargin: '0px 0px -15% 0px' });
    }

    attempt(initQuote);
})();
