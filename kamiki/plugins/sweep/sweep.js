/*
Kamiki Sweep
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

The band of light that changes a phrase into the next one.
*/

(() => {
    'use strict';

    const { attempt, motion, spoken, takeTurns } = window.Kamiki;

    const OLD_ENDS = 0.7;
    const NEW_STARTS = 0.4;
    const RESIZE_LAG = 0.25;
    const RESIZE_SHARE = 0.5;

    function part(stage, name, text) {
        const node = document.createElement('span');
        node.className = `km-sweep__${name}`;
        node.textContent = text;
        stage.append(node);
        return node;
    }

    async function sweep(field, current, next) {
        const stage = document.createElement('span');
        stage.className = 'km-sweep__stage';
        stage.setAttribute('aria-hidden', 'true');
        const old = part(stage, 'old', current);
        field.replaceChildren(spoken(next), stage);
        const from = stage.getBoundingClientRect();
        const fresh = part(stage, 'new', next);
        old.style.position = 'absolute';
        const to = stage.getBoundingClientRect();
        old.style.width = `${from.width}px`;
        fresh.style.width = `${to.width}px`;
        stage.style.width = `${from.width}px`;
        stage.style.height = `${from.height}px`;
        const duration = motion.ms('sweep');
        const band = (node, frames) => node.animate(
            frames,
            { duration, easing: motion.ease(duration), fill: 'both' },
        );
        const size = (name, lag, share) => stage.animate(
            [
                { [name]: `${from[name]}px` },
                { [name]: `${to[name]}px` },
            ],
            {
                duration: duration * share,
                delay: duration * lag,
                easing: motion.ease(duration * share),
                fill: 'both',
            },
        );
        const here = { backgroundPosition: '100% 0' };
        const gone = { backgroundPosition: '0% 0' };
        const moves = [
            band(old, [here, { ...gone, offset: OLD_ENDS }, gone]),
            band(fresh, [here, { ...here, offset: NEW_STARTS }, gone]),
            to.width > from.width
                ? size('width', 0, NEW_STARTS)
                : size('width', RESIZE_LAG, RESIZE_SHARE),
        ];
        if (Math.abs(to.height - from.height) > 1) {
            moves.push(to.height > from.height
                ? size('height', 0, NEW_STARTS)
                : size('height', OLD_ENDS, 1 - OLD_ENDS));
        }
        await Promise.all(moves.map((move) => move.finished));
    }

    attempt(() => takeTurns('.km-sweep', {
        hold: () => motion.time('--km-sweep-hold'),
        change: sweep,
    }));
})();
