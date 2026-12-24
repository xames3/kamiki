/*
Kamiki Ticker
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

A wheel for each digit. The wheels run fast to a number near the end, then the
last digits come in one by one, each slower than the one before.
*/

(() => {
    'use strict';

    const { attempt, motion, onVisible, prefersReducedMotion, spoken } = (
        window.Kamiki
    );

    const DIGITS = '0123456789';
    const TURNS = 2;
    const LAST = 5;
    const START = 0.08;
    const BRAKE = 0.27;
    const SLOW = 0.42;
    const STEPS = 400;
    const POINTS = 60;
    const FAST = 36.6;
    const BLUR_EM = 0.12;
    const FRAME_MS = 1000 / 60;

    function curveOf(travel) {
        const last = Math.min(LAST, travel * 0.4);
        const slow = (x) => (2 * last * (1 - x)) / (1 - SLOW) ** 2;
        const run = (x) => {
            if (x < START) return Math.sin((x / START) * (Math.PI / 2));
            if (x < BRAKE) return 1;
            if (x >= SLOW) return 0;
            const at = (x - BRAKE) / (SLOW - BRAKE);
            return 1 - at * at * (3 - 2 * at);
        };
        const rest = (x) => {
            if (x < BRAKE) return 0;
            return x < SLOW ? (1 - run(x)) * slow(SLOW) : slow(x);
        };
        const places = Array.from({ length: STEPS }, (_, i) => (
            (i + 0.5) / STEPS
        ));
        const sum = (of) => places.reduce((all, x) => all + of(x), 0);
        const top = (travel * STEPS - sum(rest)) / sum(run);
        const way = [0];
        places.forEach((x, i) => way.push(way[i] + run(x) * top + rest(x)));
        return (x) => {
            const at = Math.min(1, Math.max(0, x)) * STEPS;
            const low = Math.min(STEPS - 1, Math.floor(at));
            return (way[low] + (way[low + 1] - way[low]) * (at - low))
                / way[STEPS];
        };
    }

    const points = (of) => Array.from({ length: POINTS + 1 }, (_, i) => (
        of(i / POINTS)
    ));

    const easingOf = (curve) => (
        `linear(${points((x) => curve(x).toFixed(5)).join(', ')})`
    );

    function paceOf(curve, travel, duration) {
        const step = 0.005;
        return (x) => {
            const low = Math.max(0, x - step);
            const high = Math.min(1, x + step);
            return (travel * (curve(high) - curve(low)))
                / ((high - low) * duration);
        };
    }

    function turnsIn(duration) {
        for (let turns = TURNS; turns > 0; turns -= 1) {
            const travel = 10 * turns + 9;
            const pace = paceOf(curveOf(travel), travel, duration);
            if (Math.max(...points(pace)) * FRAME_MS < 0.5) return turns;
        }
        return 0;
    }

    function wheelOf(digit, index, turns, empty, width) {
        const box = document.createElement('span');
        box.className = 'km-ticker__digit';
        box.style.width = width;
        const reel = document.createElement('span');
        reel.className = 'km-ticker__reel';
        const around = 10 * Math.min(index, turns);
        const travel = around + (digit || (index && !around ? 10 : 0));
        for (let i = 0; i <= travel; i += 1) {
            const cell = document.createElement('span');
            cell.className = 'km-ticker__cell';
            cell.textContent = empty && !i ? '\u00a0' : String(i % 10);
            reel.append(cell);
        }
        box.append(reel);
        return { box, reel, travel, empty };
    }

    function widthOf(field) {
        const text = field.textContent;
        field.textContent = DIGITS;
        const range = document.createRange();
        range.selectNodeContents(field);
        const { width } = range.getBoundingClientRect();
        field.textContent = text;
        const size = parseFloat(getComputedStyle(field).fontSize);
        return `${width / DIGITS.length / size}em`;
    }

    function build(field) {
        const text = field.textContent;
        const duration = motion.time('--km-motion-ticker', field, 'duration');
        const digits = text.replace(/\D/g, '');
        const turns = turnsIn(duration);
        const least = text.includes('.') ? 2 : 1;
        const width = widthOf(field);
        const wheels = document.createElement('span');
        wheels.className = 'km-ticker__wheels';
        wheels.setAttribute('aria-hidden', 'true');
        const all = [];
        for (const character of text) {
            if (/\d/.test(character)) {
                const index = all.length;
                const empty = digits.length - index > least;
                all.push(wheelOf(
                    Number(character),
                    index,
                    turns,
                    empty,
                    width,
                ));
                wheels.append(all.at(-1).box);
            } else {
                const symbol = document.createElement('span');
                symbol.textContent = character;
                wheels.append(symbol);
            }
        }
        field.replaceChildren(spoken(text), wheels);
        return { text, duration, wheels: all };
    }

    async function count(field, { text, duration, wheels }) {
        const curve = curveOf(Math.max(1, wheels.at(-1).travel));
        const timing = { duration, easing: easingOf(curve), fill: 'both' };
        const moves = wheels.flatMap(({ box, reel, travel, empty }) => {
            const end = (travel / (travel + 1)) * 100;
            const pace = paceOf(curve, travel, duration / 1000);
            const blurs = points((x) => {
                const size = x < 1 ? (BLUR_EM * pace(x)) / FAST : 0;
                return { filter: `blur(${size.toFixed(4)}em)` };
            });
            const fade = [
                { opacity: 0 },
                { opacity: 1, offset: Math.min(0.9, 1 / travel) },
                { opacity: 1 },
            ];
            return [
                reel.animate(
                    [
                        { transform: 'translateY(0)' },
                        { transform: `translateY(-${end}%)` },
                    ],
                    timing,
                ),
                reel.animate(blurs, { duration }),
                ...(empty ? [box.animate(fade, timing)] : []),
            ];
        });
        await Promise.all(moves.map((move) => move.finished));
        field.textContent = text;
    }

    attempt(() => {
        if (prefersReducedMotion()) return;
        const fields = document.querySelectorAll('.km-ticker');
        const counts = new Map(
            Array.from(fields, (field) => [field, build(field)]),
        );
        onVisible(
            fields,
            (field) => count(field, counts.get(field)),
            { rootMargin: '0px' },
        );
    });
})();
