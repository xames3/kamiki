/*
Kamiki Carousel
===============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 28 December 2026
Last updated on: 28 December 2026

The dots, and the cards that move on their own. The strip of the theme moves
the cards. The pill stretches from its dot to the next one: the side in front
leaves first, and the other side follows. The cards wait while a reader points
at them, touches them or has the focus in them, and while they're out of view.
Each move of the strip starts the wait again. For a reader who asks for less
motion, the pill jumps and the cards don't move on their own.
*/

(() => {
    'use strict';

    const TRAIL = 0.35;
    const { launch, motion, rafThrottle, stripOf } = window.Kamiki;

    function markDots(host, strip) {
        const dots = Array.from(host.querySelectorAll('.km-carousel__dot'));
        const pill = host.querySelector('.km-carousel__pill');
        let marked = -1;
        const row = pill.parentElement;
        const mark = () => {
            const { stops, still, track } = strip;
            const away = stops.map((stop) => Math.abs(stop - track.scrollLeft));
            const index = away.indexOf(Math.min(...away));
            const dot = dots[index];
            row.hidden = strip.room <= 1;
            if (row.hidden) return;
            const from = getComputedStyle(pill);
            const { left, right } = from;
            const to = {
                left: `${dot.offsetLeft}px`,
                right: `${row.clientWidth
                    - dot.offsetLeft - dot.offsetWidth}px`,
            };
            const forward = index > marked;
            const moves = marked >= 0 && index !== marked && !still;
            const settled = index === marked && pill.getAnimations().length;
            marked = index;
            if (settled) return;
            pill.getAnimations().forEach((run) => run.cancel());
            Object.assign(pill.style, to);
            if (!moves) return;
            const time = motion.ms('surface', host);
            const slide = (side, start, leads) => pill.animate(
                [{ [side]: start }, { [side]: to[side] }],
                {
                    duration: leads ? time : time * (1 - TRAIL),
                    delay: leads ? 0 : time * TRAIL,
                    easing: motion.ease(time),
                    fill: 'backwards',
                },
            );
            slide('right', right, forward);
            slide('left', left, !forward);
        };
        dots.forEach((dot, index) => dot.addEventListener('click', () => (
            strip.goTo(strip.stops[index])
        )));
        const soon = rafThrottle(mark);
        strip.track.addEventListener('scroll', soon, { passive: true });
        new ResizeObserver(soon).observe(strip.track);
        mark();
    }

    function play(host, strip) {
        const way = host.dataset.kmPlay === 'left' ? -1 : 1;
        const wait = Number(host.dataset.kmInterval);
        const holds = new Set(['away']);
        let timer = 0;
        const turn = () => {
            const { at, room, still } = strip;
            later();
            if (still || document.hidden || room <= 1) return;
            if (way > 0 && at >= room - 1) strip.goTo(0);
            else if (way < 0 && at <= 1) strip.goTo(room);
            else strip.step(way);
        };
        const later = () => {
            window.clearTimeout(timer);
            if (!holds.size) timer = window.setTimeout(turn, wait);
        };
        const hold = (reason, on) => {
            if (on) holds.add(reason);
            else holds.delete(reason);
            later();
        };
        host.addEventListener('pointerenter', ({ pointerType }) => (
            hold('pointer', pointerType === 'mouse')
        ));
        host.addEventListener('pointerleave', () => hold('pointer', false));
        host.addEventListener('focusin', ({ target }) => (
            hold('focus', target.matches(':focus-visible'))
        ));
        host.addEventListener('focusout', () => hold('focus', false));
        ['touchstart', 'touchend', 'touchcancel'].forEach((type) => (
            host.addEventListener(type, () => (
                hold('touch', type === 'touchstart')
            ), { passive: true })
        ));
        strip.track.addEventListener('scroll', later, { passive: true });
        new IntersectionObserver((entries) => (
            hold('away', !entries.at(-1).isIntersecting)
        )).observe(host);
    }

    function initCarousels() {
        document.querySelectorAll('.km-carousel').forEach((host) => {
            const strip = stripOf(host);
            if (host.querySelector('.km-carousel__dots')) {
                markDots(host, strip);
            }
            if (host.dataset.kmPlay) play(host, strip);
        });
    }

    launch(initCarousels);
})();
