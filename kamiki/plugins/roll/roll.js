/*
Kamiki Roll
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

Each letter of a word rolls into the letter of the next word, one after another
from the left. A letter is a whole mark, so an accent and an emoji roll in one
piece, and a script with joined letters rolls as a word.
*/

(() => {
    'use strict';

    const { attempt, motion, spoken, takeTurns } = window.Kamiki;

    const TURN_EASE = 'cubic-bezier(0.42, 0, 1, 1)';
    const SHIFT_EASE = 'cubic-bezier(0.8, 0, 0.4, 1)';
    const BLUR_EM = 0.07;
    const OVERLAP_EM = 0.12;
    const GLIDE_SHARE = 0.75;
    const QUICK_SHARE = 0.3;
    const APPEAR_SHARE = 0.25;
    const GONE_SHARE = 0.8;
    const FRAME_MS = 1000 / 60;
    const GLIDE_END_PX = 1.5;
    const SPRING_END = 6.6384;
    const SPRING_LEAST = 2.5;
    const JOINED = new RegExp(
        `[${[
            'Arabic', 'Syriac', 'Mongolian', 'Nko', 'Devanagari', 'Bengali',
            'Gurmukhi', 'Gujarati', 'Oriya', 'Tamil', 'Telugu', 'Kannada',
            'Malayalam', 'Sinhala', 'Thai', 'Lao', 'Khmer', 'Myanmar',
            'Tibetan',
        ].map((script) => `\\p{Script=${script}}`).join('')}]`,
        'u',
    );
    const marks = typeof Intl.Segmenter === 'function'
        ? new Intl.Segmenter(undefined, { granularity: 'grapheme' })
        : null;

    const joined = (word) => !marks || JOINED.test(word);

    function lettersOf(word) {
        if (joined(word)) return [word];
        return Array.from(marks.segment(word), (mark) => mark.segment);
    }

    function measure(field, word) {
        field.textContent = word;
        const range = document.createRange();
        const text = field.firstChild;
        const boxOf = (start, end) => {
            range.setStart(text, start);
            range.setEnd(text, end);
            return range.getBoundingClientRect();
        };
        const parts = lettersOf(word);
        const first = boxOf(0, parts[0].length);
        let at = 0;
        const letters = parts.map((part) => {
            const box = boxOf(at, at + part.length);
            at += part.length;
            return { part, x: box.left - first.left, width: box.width };
        });
        range.selectNodeContents(field);
        const tops = Array.from(range.getClientRects(), (box) => box.top);
        return {
            letters,
            left: first.left,
            height: first.height,
            width: range.getBoundingClientRect().width,
            wrapped: Math.max(...tops) - Math.min(...tops) > first.height / 2,
        };
    }

    function faceOf(slot, name, letter, left) {
        const face = document.createElement('span');
        face.className = `km-roll__face km-roll__face--${name}`;
        face.textContent = letter.part;
        face.style.left = `${letter.x - left}px`;
        slot.append(face);
        return face;
    }

    function glideEase(distance, duration) {
        let reach = SPRING_END;
        const speed = (x) => (
            (Math.abs(distance) * x * x * Math.exp(-x))
            / (duration * (1 - (1 + x) * Math.exp(-x)))
        ) * FRAME_MS;
        while (reach > SPRING_LEAST && speed(reach) < GLIDE_END_PX) {
            reach -= 0.1;
        }
        return motion.ease(duration, reach / SPRING_END);
    }

    async function roll(field, current, next) {
        const was = measure(field, current);
        const now = measure(field, next);
        if (was.wrapped || now.wrapped) return;
        const stage = document.createElement('span');
        stage.className = 'km-roll__stage';
        stage.setAttribute('aria-hidden', 'true');
        stage.style.setProperty('--km-roll-edge', `${was.height}px`);
        const ghost = document.createElement('span');
        ghost.className = 'km-roll__ghost';
        ghost.textContent = current;
        stage.append(ghost);
        field.replaceChildren(spoken(next), stage);
        const held = ghost.getBoundingClientRect().width;

        const turn = motion.time('--km-motion-roll', field, 'duration');
        const gap = motion.ms('roll-gap');
        const count = Math.max(was.letters.length, now.letters.length);
        const step = joined(current) || joined(next)
            ? 0
            : motion.time('--km-motion-roll-step', field, 'stagger');
        const size = parseFloat(getComputedStyle(field).fontSize);
        const up = { transform: 'rotateX(0deg)', filter: 'blur(0em)' };
        const flat = {
            transform: 'rotateX(90deg)',
            filter: `blur(${BLUR_EM}em)`,
        };
        const moves = [];
        const fold = (face, frames, delay) => moves.push(face.animate(
            frames,
            { duration: turn, delay, easing: TURN_EASE, fill: 'both' },
        ));
        const slots = document.createDocumentFragment();
        let room = Infinity;
        for (let i = 0; i < count; i += 1) {
            const pair = [was.letters[i], now.letters[i]];
            const both = pair.filter(Boolean);
            const left = Math.min(...both.map(({ x }) => x));
            const right = Math.max(...both.map(({ x, width }) => x + width));
            const slot = document.createElement('span');
            slot.className = 'km-roll__slot';
            slot.style.left = `${left}px`;
            slot.style.width = `${right - left}px`;
            slots.append(slot);
            const [old, fresh] = pair;
            const start = i * step;
            if (old) fold(faceOf(slot, 'old', old, left), [up, flat], start);
            if (!fresh) continue;
            fold(faceOf(slot, 'new', fresh, left), [flat, up], start + gap);
            if (fresh.x + fresh.width > was.width + OVERLAP_EM * size) {
                room = Math.min(room, start + gap + turn * APPEAR_SHARE);
            }
        }
        stage.prepend(slots);
        const range = document.createRange();
        range.selectNodeContents(stage.querySelector('.km-roll__face--old'));
        const drift = was.left - range.getBoundingClientRect().left;
        stage.style.setProperty('--km-roll-drift', `${drift}px`);

        const distance = now.width - was.width;
        const quick = Math.min(
            turn * GLIDE_SHARE,
            Math.max(room, turn * QUICK_SHARE),
        );
        moves.push(stage.animate(
            [
                { marginRight: `${was.width - held}px` },
                { marginRight: `${now.width - held}px` },
            ],
            distance < 0
                ? {
                    delay: (count - 1) * step + turn * GONE_SHARE,
                    duration: turn,
                    easing: SHIFT_EASE,
                    fill: 'both',
                }
                : {
                    duration: quick,
                    easing: glideEase(distance, quick),
                    fill: 'both',
                },
        ));
        await Promise.all(moves.map((move) => move.finished));
    }

    attempt(() => takeTurns('.km-roll', {
        hold: (field) => motion.time('--km-roll-hold', field, 'interval'),
        change: roll,
    }));
})();
