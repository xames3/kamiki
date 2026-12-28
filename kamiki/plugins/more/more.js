/*
Kamiki Show More
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 19 December 2026
Last updated on: 27 December 2026

The fold of a long page. The content fills the room from its top to the end of
the first screen. The button opens or folds the rest with the core Fold. A page
that isn't much longer than its room on this screen stays open. The history
keeps the state of the fold and the place of the reader, so Back, Forward and a
reload come back to them. The fold opens at once for a link or a hash into the
folded text. It also opens for focus or a selection below the dock, and for the
first search match below it (km:uncover). Each change of the fold sends km:fold
on the document.
*/

(() => {
    'use strict';

    const SLACK_PX = 48;
    const LEAST_PX = 320;
    const LEAST_SCREEN_PX = 480;
    const PLACE_BLOCKS = 'section > :not(section)';
    const PLACE_SETTLE_MS = 500;
    const PLACE_SAVE_MS = 150;
    const {
        Fold,
        attempt,
        calm,
        decodeId,
        entrance,
        holdPlace,
        launch,
        rafThrottle,
        settleHash,
    } = window.Kamiki;

    function initMore() {
        const host = document.querySelector('.km-more');
        if (!host) return;
        let refit = () => {};
        const fold = new Fold(host, 'fold', () => refit());
        const { content, dock, button } = fold;
        if (!content || !dock || !button) return;
        if (getComputedStyle(dock).display === 'none') {
            fold.shut(false);
            return;
        }
        content.querySelectorAll('img[loading="lazy"]').forEach((image) => {
            image.loading = 'eager';
        });

        let whole = false;

        const fit = () => {
            const top = window.scrollY + content.getBoundingClientRect().top;
            const room = Math.round(Math.max(
                LEAST_PX,
                fold.screen - top - fold.tail,
            ));
            fold.room = room;
            return { top, room };
        };

        const judge = (first = false) => {
            if (fold.moving) return;
            dock.hidden = false;
            const { top, room } = fit();
            const { full } = fold;
            const long = fold.screen >= LEAST_SCREEN_PX
                && full - room >= SLACK_PX;
            const reading = window.scrollY + fold.view
                > top + room + fold.tail + 1;
            if (long && whole && !first && !fold.expanded && reading) {
                dock.hidden = true;
                return;
            }
            whole = !long;
            dock.hidden = whole;
            fold.shut(long && !fold.expanded);
        };

        refit = rafThrottle(() => judge());

        let deferred = false;
        const refitCalm = () => {
            if (entrance.done.passed) {
                refit();
                return;
            }
            if (deferred) return;
            deferred = true;
            calm(() => {
                deferred = false;
                refit();
            });
        };

        judge(true);
        fold.idle(() => fold.expanded && !whole);

        const toggle = (next, animate = true) => {
            if (next === fold.expanded || whole) return;
            attempt(() => {
                history.replaceState({ ...history.state, kmOpen: next }, '');
                history.scrollRestoration = next ? 'manual' : 'auto';
            });
            fold.toggle(next, animate);
        };

        const blocks = () => content.querySelectorAll(PLACE_BLOCKS);

        const mark = () => {
            const all = Array.from(blocks());
            const index = all.findIndex((block) => {
                const box = block.getBoundingClientRect();
                return box.bottom > 0 && box.height > 0;
            });
            if (index < 0) return null;
            const box = all[index].getBoundingClientRect();
            return { index, share: -box.top / box.height };
        };

        const keep = (place) => {
            const block = blocks()[place?.index];
            if (!block) return;
            const box = block.getBoundingClientRect();
            window.scrollBy({
                top: box.top + place.share * box.height,
                behavior: 'instant',
            });
            let height = 0;
            let changed = 0;
            holdPlace(block, () => {
                const now = content.getBoundingClientRect().height;
                if (now !== height) {
                    height = now;
                    changed = performance.now();
                }
                return document.readyState === 'complete'
                    && performance.now() - changed > PLACE_SETTLE_MS;
            }, place.share);
        };

        const save = () => {
            if (!fold.expanded) return;
            attempt(() => history.replaceState(
                { ...history.state, kmPlace: mark() },
                '',
            ));
        };
        let saving = 0;

        const holds = (href) => {
            if (!href.startsWith('#') || href.length < 2) return false;
            const target = document.getElementById(decodeId(href.slice(1)));
            return !!target && target !== content && content.contains(target);
        };

        button.addEventListener('click', () => toggle(!fold.expanded));

        document.addEventListener('click', (event) => {
            if (fold.expanded || whole) return;
            const link = event.target.closest?.('a[href]');
            if (link && holds(link.getAttribute('href') || '')) {
                toggle(true, false);
            }
        }, true);

        window.addEventListener('hashchange', () => {
            if (fold.expanded || whole || !holds(location.hash)) return;
            toggle(true, false);
            settleHash();
        });

        document.addEventListener('focusin', (event) => {
            if (fold.buries(event.target)) toggle(true, false);
        });

        document.addEventListener('selectionchange', () => {
            const selection = document.getSelection();
            if (selection && !selection.isCollapsed
                && fold.buries(selection.focusNode)) {
                toggle(true, false);
            }
        });

        document.addEventListener('km:uncover', (event) => {
            if (fold.buries(event.target)) toggle(true, false);
        });

        window.addEventListener('resize', refit, { passive: true });
        window.addEventListener('load', refitCalm, { once: true });
        new ResizeObserver(refitCalm).observe(document.body);
        document.fonts.ready.then(refitCalm);
        document.fonts.addEventListener('loadingdone', refitCalm);

        window.addEventListener('scroll', () => {
            window.clearTimeout(saving);
            saving = window.setTimeout(save, PLACE_SAVE_MS);
        }, { passive: true });
        window.addEventListener('pagehide', save);

        const hashed = holds(location.hash);
        if (hashed || history.state?.kmOpen) toggle(true, false);
        const place = history.state?.kmPlace;
        if (place && fold.expanded) keep(place);
        else if (hashed) settleHash();
        host.classList.add('km-more--ready');
    }

    launch(initMore);
})();
