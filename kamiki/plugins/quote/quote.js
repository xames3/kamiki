/*
Kamiki Quote
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 22 December 2026

The words of an epigraph. They wait until the epigraph is 15% above the bottom
of the window, and until the block above it has come in. Then they come into
focus, and the block below waits until the last word is in focus. The number of
words gives the time between two of them.
*/

(() => {
    'use strict';

    const WAITING = 'km-quote--waiting';
    const {
        attempt,
        entranceDone,
        holdUntil,
        onVisible,
        prefersReducedMotion,
    } = window.Kamiki;

    function focus(quote) {
        quote.classList.replace(WAITING, 'km-quote--focusing');
        return Promise.allSettled(
            Array.from(quote.querySelectorAll('.km-quote__word'), (word) => (
                word.getAnimations().map((animation) => animation.finished)
            )).flat(),
        );
    }

    function initQuote() {
        if (prefersReducedMotion()) return;
        const quotes = document.querySelectorAll('.km-quote--epigraph');
        const ends = new Map();
        quotes.forEach((quote) => {
            const words = quote.querySelectorAll('.km-quote__word');
            quote.style.setProperty('--km-words', new Set(Array.from(
                words,
                (word) => word.style.getPropertyValue('--km-word'),
            )).size);
            quote.classList.add(WAITING);
            let ended = null;
            const over = new Promise((resolve) => {
                ended = resolve;
            });
            const below = quote.nextElementSibling;
            if (below) holdUntil(below, over);
            ends.set(quote, { above: quote.previousElementSibling, ended });
        });
        onVisible(quotes, (quote) => {
            const { above, ended } = ends.get(quote);
            const aboveDone = above ? entranceDone(above) : Promise.resolve();
            aboveDone.then(() => ended(focus(quote)));
        }, { rootMargin: '0px 0px -15% 0px' });
    }

    attempt(initQuote);
})();
