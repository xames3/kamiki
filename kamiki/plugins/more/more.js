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
    const FOLDED = 'km-more--folded';
    const FOLDING = 'km-more--folding';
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
        const fold = new Fold(host, 'fold', (folded) => {
            shut(folded);
            refit();
        });
        const { content, dock, button } = fold;
        if (!content || !dock || !button) return;
        if (getComputedStyle(dock).display === 'none') {
            host.classList.remove(FOLDED);
            return;
        }
        const label = button.querySelector('.km-more__label');
        content.querySelectorAll('img[loading="lazy"]').forEach((image) => {
            image.loading = 'eager';
        });

        let open = false;
        let whole = false;
        let folded = true;

        function shut(next) {
            host.classList.toggle(FOLDED, next);
            if (next === folded) return;
            folded = next;
            document.dispatchEvent(new Event('km:fold'));
        }

        const fit = () => {
            const top = window.scrollY + content.getBoundingClientRect().top;
            const room = Math.round(Math.max(
                LEAST_PX,
                fold.screen - top - fold.tail,
            ));
            host.style.setProperty('--km-more-room', `${room}px`);
            return { top, room };
        };

        const measure = () => {
            content.style.maxHeight = '';
            host.classList.remove(FOLDED);
            const full = content.getBoundingClientRect().height;
            host.classList.add(FOLDED);
            return full;
        };

        const judge = (first = false) => {
            if (host.classList.contains(FOLDING)) return;
            dock.hidden = false;
            const { top, room } = fit();
            const full = host.classList.contains(FOLDED)
                ? measure()
                : content.getBoundingClientRect().height;
            const long = fold.screen >= LEAST_SCREEN_PX
                && full - room >= SLACK_PX;
            const reading = window.scrollY + fold.view
                > top + room + fold.tail + 1;
            if (long && whole && !first && !open && reading) {
                dock.hidden = true;
                return;
            }
            whole = !long;
            dock.hidden = whole;
            shut(long && !open);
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
        fold.idle(() => open && !whole);
        let turn = 0;

        const toggle = (next, animate = true) => {
            if (next === open || whole) return;
            open = next;
            attempt(() => {
                history.replaceState({ ...history.state, kmOpen: next }, '');
                history.scrollRestoration = next ? 'manual' : 'auto';
            });
            button.setAttribute('aria-expanded', String(next));
            const current = ++turn;
            const relabel = () => {
                if (!label || current !== turn) return;
                label.textContent = next
                    ? button.dataset.kmLabelLess
                    : button.dataset.kmLabelMore;
            };
            if (next) fold.stir();
            else fold.rest();
            const start = content.getBoundingClientRect().height;
            fold.stop();
            const now = !animate || fold.still;
            if (next) {
                const full = measure();
                host.classList.remove(FOLDED);
                if (now) {
                    fold.settle(true);
                    relabel();
                    return;
                }
                const room = fold.view - content.getBoundingClientRect().top;
                fold.open(
                    start,
                    Math.min(full, Math.max(start, room, fold.view)),
                ).then(relabel);
                return;
            }
            const room = parseFloat(host.style.getPropertyValue(
                '--km-more-room',
            ));
            const to = Math.min(start, room);
            if (now) {
                fold.keep(to);
                fold.settle(false);
                relabel();
                return;
            }
            fold.close(to).then(relabel);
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
            if (!open) return;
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

        const buried = (node) => {
            const element = node?.nodeType === Node.ELEMENT_NODE
                ? node
                : node?.parentElement;
            if (open || whole || !element || !content.contains(element)) {
                return false;
            }
            return element.getBoundingClientRect().bottom
                > dock.getBoundingClientRect().top;
        };

        button.addEventListener('click', () => toggle(!open));

        document.addEventListener('click', (event) => {
            if (open || whole) return;
            const link = event.target.closest?.('a[href]');
            if (link && holds(link.getAttribute('href') || '')) {
                toggle(true, false);
            }
        }, true);

        window.addEventListener('hashchange', () => {
            if (open || whole || !holds(location.hash)) return;
            toggle(true, false);
            settleHash();
        });

        document.addEventListener('focusin', (event) => {
            if (buried(event.target)) toggle(true, false);
        });

        document.addEventListener('selectionchange', () => {
            const selection = document.getSelection();
            if (selection && !selection.isCollapsed
                && buried(selection.focusNode)) {
                toggle(true, false);
            }
        });

        document.addEventListener('km:uncover', (event) => {
            if (buried(event.target)) toggle(true, false);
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
        if (history.state?.kmPlace && open) keep(history.state.kmPlace);
        else if (hashed) settleHash();
        host.classList.add('km-more--ready');
    }

    launch(initMore);
})();
