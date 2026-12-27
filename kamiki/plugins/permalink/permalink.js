/*
Kamiki Permalink
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 26 December 2026

The link of each heading. A click on the text of a heading clicks its link. With
permalink.copy, the click copies the address of the part. It shows "Copied"
above the text at the place of the click and tells a screen reader. The page
stays where it is. Without permalink.copy, the link glides to the part.
*/

(() => {
    'use strict';

    const LINK = 'a.headerlink';
    const HEADING = 'h1, h2, h3, h4, h5, h6';
    const {
        FOCUSABLE,
        clamp,
        copyText,
        flashTooltip,
        isModifiedClick,
        launch,
        say,
    } = window.Kamiki;
    const root = document.documentElement;

    function address(link) {
        const page = document.querySelector('link[rel="canonical"]')?.href
            || window.location.href;
        return new URL(link.getAttribute('href'), page).href;
    }

    function copy(link, event) {
        event.preventDefault();
        const box = link.parentElement.getBoundingClientRect();
        const edge = 2 * parseFloat(getComputedStyle(root).fontSize);
        const x = event.detail ? event.clientX - box.left : 0;
        link.style.setProperty(
            '--km-tooltip-x',
            `${clamp(x, edge, box.width - edge)}px`,
        );
        copyText(address(link)).then((copied) => flashTooltip(
            link,
            say(copied ? 'permalink.copied' : 'permalink.failed'),
        ));
    }

    function fromText(event, block) {
        if (!block.matches(HEADING) || String(window.getSelection())) {
            return false;
        }
        const other = event.target.closest(FOCUSABLE);
        return !other || other === block
            || (!block.contains(other) && other.matches('[tabindex]'));
    }

    function follow(event) {
        if (isModifiedClick(event)) return;
        const block = event.currentTarget;
        const link = block.querySelector(`:scope > ${LINK}`);
        const onLink = event.target.closest(LINK) === link;
        if (!onLink && !fromText(event, block)) return;
        if (link.hasAttribute('data-km-copy')) copy(link, event);
        else if (!onLink) link.click();
    }

    function initPermalink() {
        document.querySelectorAll(LINK).forEach((link) => {
            const block = link.parentElement;
            block.classList.add('km-permalink');
            block.addEventListener('click', follow);
            if (!link.hasAttribute('data-km-copy')) return;
            link.removeAttribute('title');
            link.setAttribute('aria-label', say('permalink.copy'));
        });
    }

    launch(initPermalink);
})();
