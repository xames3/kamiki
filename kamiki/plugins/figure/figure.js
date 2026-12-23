/*
Kamiki Figure
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 22 December 2026
Last updated on: 22 December 2026

The colours of a grey picture on a touch screen. A tap shows them, and a tap on
the same picture or in a different place makes it grey again. A tap on a link
opens the link. WebKit sends no click from a picture or a text, so the script
reads the end of the touch, which a scroll cancels.
*/

(() => {
    'use strict';

    const GREY = '.km-figure--greyscale';
    const REVEALED = 'km-figure--revealed';
    const { attempt } = window.Kamiki;

    function initReveal() {
        const pictures = document.querySelectorAll(GREY);
        if (!pictures.length) return;
        document.addEventListener('pointerup', ({ target, pointerType }) => {
            const tapped = target.closest(GREY);
            if (pointerType === 'mouse' || (tapped && target.closest('a'))) {
                return;
            }
            pictures.forEach((picture) => picture.classList.toggle(
                REVEALED,
                picture === tapped && !picture.classList.contains(REVEALED),
            ));
        });
    }

    attempt(initReveal);
})();
