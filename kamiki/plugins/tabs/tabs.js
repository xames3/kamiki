/*
Kamiki Tabs
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 27 December 2026
Last updated on: 27 December 2026

The tabs with a script. Each label becomes a tab for a screen reader, and the
arrow keys, Home and End go from tab to tab. The pill slides to the selected
title, and a title outside the row scrolls into it. The sets of a group show the
same tab on the page, on the next page and in the other open windows. A link, a
hash or a search match in a closed tab opens it (km:uncover).
*/

(() => {
    'use strict';

    const KEPT = 'km-tabs-';
    const MOVES = {
        ArrowLeft: (at) => at - 1,
        ArrowRight: (at) => at + 1,
        Home: () => 0,
        End: () => -1,
    };
    const { attempt, fade, glideAcross, launch, span } = window.Kamiki;

    function titleOf(input, panel) {
        const label = input.nextElementSibling;
        const title = span(label.className);
        title.replaceChildren(...label.childNodes);
        title.id = `${input.id}-title`;
        title.setAttribute('role', 'tab');
        panel.id ||= `${input.id}-panel`;
        title.setAttribute('aria-controls', panel.id);
        panel.setAttribute('role', 'tabpanel');
        panel.setAttribute('aria-labelledby', title.id);
        input.tabIndex = -1;
        input.setAttribute('aria-hidden', 'true');
        label.replaceWith(title);
        return title;
    }

    function setOf(set) {
        const bar = set.querySelector('.km-tabs__bar');
        const inputs = Array.from(bar.querySelectorAll('.km-tabs__input'));
        const panels = Array.from(set.querySelectorAll(':scope > .km-tab'));
        const titles = inputs.map((input, at) => titleOf(input, panels[at]));
        const still = Boolean(set.closest('.km-motion--reduced'));
        bar.setAttribute('role', 'tablist');

        const reveal = (title, slide) => {
            const inset = parseFloat(getComputedStyle(bar).paddingLeft);
            const start = title.offsetLeft - inset;
            const end = start + title.offsetWidth + 2 * inset - bar.clientWidth;
            const left = Math.min(Math.max(bar.scrollLeft, end), start);
            if (Math.abs(left - bar.scrollLeft) < 1) return;
            if (slide && !still) glideAcross(bar, left);
            else bar.scrollTo({ left, behavior: 'instant' });
        };
        const place = (slide = false) => {
            const at = inputs.findIndex((input) => input.checked);
            const title = titles[at];
            const put = (name, length) => (
                bar.style.setProperty(`--km-tabs-${name}`, `${length}px`)
            );
            titles.forEach((each) => {
                each.setAttribute('aria-selected', String(each === title));
                each.tabIndex = each === title ? 0 : -1;
            });
            bar.classList.toggle('km-tabs__bar--sliding', slide);
            put('x', title.offsetLeft);
            put('y', title.offsetTop);
            put('width', title.offsetWidth);
            put('height', title.offsetHeight);
            reveal(title, slide);
        };
        const open = (at, slide = false) => {
            if (!inputs[at] || inputs[at].checked) return false;
            inputs[at].checked = true;
            place(slide);
            return true;
        };
        const pick = (key, slide) => open(
            inputs.findIndex((input) => input.dataset.kmKey === key),
            slide,
        );
        place();
        return {
            set, bar, inputs, panels, titles, place, open, pick,
            group: set.dataset.kmGroup,
        };
    }

    function initTabs() {
        const sets = Array.from(document.querySelectorAll('.km-tabs'), setOf);
        const share = (group, key, slide) => sets.forEach((each) => {
            if (each.group === group) each.pick(key, slide);
        });

        sets.forEach(({
            set, bar, inputs, panels, titles, place, open, pick, group,
        }) => {
            const choose = (at) => {
                if (!open(at, true) || !group) return;
                const key = inputs[at].dataset.kmKey;
                share(group, key, true);
                attempt(() => window.localStorage.setItem(KEPT + group, key));
            };
            titles.forEach((title, at) => (
                title.addEventListener('click', () => choose(at))
            ));
            bar.addEventListener('keydown', (event) => {
                if (event.metaKey || event.ctrlKey || event.altKey) return;
                const move = MOVES[event.key];
                const here = titles.indexOf(event.target);
                if (!move || here < 0) return;
                event.preventDefault();
                const at = (move(here) + titles.length) % titles.length;
                choose(at);
                titles[at].focus({ preventScroll: true });
            });
            set.addEventListener('km:uncover', ({ target }) => (
                open(panels.findIndex((panel) => panel.contains(target)))
            ));
            if (group) {
                pick(attempt(() => window.localStorage.getItem(KEPT + group)));
            }
            const watch = new ResizeObserver(() => place());
            [bar, ...titles].forEach((part) => watch.observe(part));
            fade(bar, 'x');
        });

        window.addEventListener('storage', ({ key, newValue }) => {
            if (key?.startsWith(KEPT)) share(key.slice(KEPT.length), newValue);
        });
    }

    launch(initTabs);
})();
