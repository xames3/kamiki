/*
Kamiki Accordion
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 27 December 2026
Last updated on: 28 December 2026

The accordions with a script. The content opens and closes with the spring of a
fold, and a second click turns it round. When an accordion opens, the others of
its group close, and the title that the reader pressed keeps its place. Content
that is taller than the screen folds behind a Show more button, with the core
Fold. Content that grows while the reader reads it stays open. An accordion
opens at once for a link, a hash or a search match in it (km:uncover), and when
the browser opens it. Each change sends km:fold on the document.
*/

(() => {
    'use strict';

    const SLACK_PX = 48;
    const LEAST_PX = 80;
    const MOVING = 'km-accordion--moving';
    const CLOSING = 'km-accordion--closing';
    const {
        Fold, headerHeight, holdPlace, launch, motion, rafThrottle,
    } = window.Kamiki;

    class Accordion {
        constructor(host) {
            this.host = host;
            this.title = host.querySelector(':scope > .km-accordion__title');
            this.content = host.querySelector(
                ':scope > .km-accordion__content',
            );
            this.group = host.getAttribute('name');
            host.removeAttribute('name');
            this.open = host.open;
            this.run = null;
            this.whole = false;
            this.fold = new Fold(this.content, 'fold', () => this.fit());
            this.watch = new ResizeObserver(rafThrottle(() => this.fit()));
            this.listen();
            if (this.open) this.settle();
        }

        get height() {
            return this.content.getBoundingClientRect().height;
        }

        get ready() {
            return this.open && !this.run && !this.fold.moving;
        }

        listen() {
            const { button } = this.fold;
            this.title.addEventListener('click', (event) => {
                event.preventDefault();
                this.toggle(!this.open);
            });
            this.host.addEventListener('toggle', () => {
                if (!this.run && this.host.open !== this.open) {
                    this.jump(this.host.open);
                }
            });
            this.host.addEventListener('km:uncover', ({ target }) => {
                if (!this.open || this.run) this.jump(true);
                this.reach(target);
            });
            if (!button) return;
            button.addEventListener('click', () => (
                this.fold.toggle(!this.fold.expanded)
            ));
            this.content.addEventListener('focusin', ({ target }) => (
                this.reach(target)
            ));
            this.fold.idle(() => this.open && this.fold.expanded);
        }

        reach(target) {
            const { fold } = this;
            if (fold.button && fold.buries(target)) fold.toggle(true, false);
        }

        fit() {
            const { fold } = this;
            if (!fold.button || !this.ready) return;
            fold.dock.hidden = false;
            const { top } = fold.content.getBoundingClientRect();
            const above = top - this.host.getBoundingClientRect().top;
            const room = Math.round(Math.max(
                LEAST_PX,
                fold.screen - headerHeight() - above - fold.tail,
            ));
            const { full } = fold;
            const long = full >= fold.screen && full - room >= SLACK_PX;
            if (long && this.whole && top < fold.view) {
                fold.dock.hidden = true;
                return;
            }
            this.whole = !long;
            fold.room = room;
            fold.dock.hidden = this.whole;
            fold.shut(long && !fold.expanded);
        }

        settle() {
            this.run?.cancel();
            this.run = null;
            this.host.classList.remove(MOVING, CLOSING);
            this.host.open = this.open;
            if (this.open) {
                Array.from(this.fold.content.children).forEach((child) => (
                    this.watch.observe(child)
                ));
                this.fit();
            } else {
                this.watch.disconnect();
                this.whole = false;
                if (this.fold.expanded) this.fold.jump(false);
            }
            document.dispatchEvent(new Event('km:fold'));
        }

        rivals() {
            return accordions.filter((other) => (
                other !== this && other.open && this.group
                    && other.group === this.group
            ));
        }

        jump(open) {
            this.open = open;
            if (open) this.rivals().forEach((other) => other.jump(false));
            this.settle();
        }

        toggle(open) {
            if (open) {
                const rivals = this.rivals();
                if (rivals.length) {
                    holdPlace(this.title, () => (
                        !rivals.some((other) => other.run)
                    ));
                }
                rivals.forEach((other) => other.toggle(false));
            }
            this.move(open);
        }

        move(open) {
            const { host, content, fold } = this;
            const from = host.open ? this.height : 0;
            this.run?.cancel();
            this.run = null;
            this.open = open;
            if (fold.still) {
                this.settle();
                return;
            }
            host.classList.add(MOVING);
            if (!host.open) {
                host.classList.add(CLOSING);
                host.open = true;
                this.fit();
            }
            const { top } = content.getBoundingClientRect();
            const room = Math.max(0, fold.view - top);
            const to = open
                ? Math.min(this.height, Math.max(from, room, fold.view))
                : 0;
            host.classList.toggle(CLOSING, !open);
            const run = motion.length(
                content,
                'height',
                open ? from : Math.min(from, room),
                to,
                'fold',
            );
            this.run = run;
            run.finished.then(() => {
                if (this.run === run) this.settle();
            }, () => {});
        }
    }

    const accordions = [];

    function initAccordions() {
        accordions.push(...Array.from(
            document.querySelectorAll('.km-accordion'),
            (host) => new Accordion(host),
        ));
        window.addEventListener('resize', rafThrottle(() => (
            accordions.forEach((accordion) => accordion.fit())
        )), { passive: true });
    }

    launch(initAccordions);
})();
