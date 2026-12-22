/*
Kamiki Quote
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 22 December 2026

The words of an epigraph. They wait until the epigraph is 15% above the bottom
of the window and its part of the page has come in. Then they come into focus.
The content below comes in when the first two words are clear, or when the
reader scrolls past the epigraph. The number of words gives the time between
two of them.
*/

(() => {
    'use strict';

    const WAITING = 'km-quote--waiting';
    const WORDS_FIRST = 2;
    const {
        attempt,
        entranceDone,
        holdBelow,
        onVisible,
        prefersReducedMotion,
    } = window.Kamiki;

    function focus(quote) {
        quote.classList.replace(WAITING, 'km-quote--focusing');
        const first = Array.from(quote.querySelectorAll('.km-quote__word'))
            .filter((word) => (
                word.style.getPropertyValue('--km-word') < WORDS_FIRST
            ));
        return Promise.allSettled(first.flatMap((word) => (
            word.getAnimations().map((animation) => animation.finished)
        )));
    }

    function initQuote() {
        if (prefersReducedMotion()) return;
        const quotes = document.querySelectorAll('.km-quote--epigraph');
        const releases = new Map();
        quotes.forEach((quote) => {
            const words = quote.querySelectorAll('.km-quote__word');
            quote.style.setProperty('--km-words', new Set(Array.from(
                words,
                (word) => word.style.getPropertyValue('--km-word'),
            )).size);
            quote.classList.add(WAITING);
            releases.set(quote, holdBelow(quote));
        });
        onVisible(quotes, (quote) => entranceDone(quote)
            .then(() => focus(quote))
            .then(releases.get(quote)), { rootMargin: '0px 0px -15% 0px' });
        const passed = new IntersectionObserver((entries) => {
            entries.filter(({ isIntersecting, boundingClientRect }) => (
                !isIntersecting && boundingClientRect.bottom <= 0
            )).forEach(({ target }) => {
                passed.unobserve(target);
                releases.get(target)();
            });
        });
        quotes.forEach((quote) => passed.observe(quote));
    }

    attempt(initQuote);
})();
