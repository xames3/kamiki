/*
Kamiki Typewrite
================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 24 December 2026
Last updated on: 24 December 2026

The keys of a person: an uneven rhythm, a wait after a space, and a wrong letter
now and then that is put right.
*/

(() => {
    'use strict';

    const { attempt, clamp, motion, spoken, takeTurns } = window.Kamiki;

    const ROWS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];
    const SLIP = 0.03;
    const SOLID_MS = 350;

    const between = (low, high) => low + Math.random() * (high - low);

    function nearKey(letter) {
        const lower = letter.toLowerCase();
        const near = [];
        ROWS.forEach((row, y) => {
            const x = row.indexOf(lower);
            if (x === -1) return;
            near.push(row[x - 1], row[x + 1]);
            near.push(ROWS[y - 1]?.[x], ROWS[y + 1]?.[x]);
        });
        const keys = near.filter(Boolean);
        const key = keys[Math.floor(Math.random() * keys.length)] ?? '';
        return letter === lower ? key : key.toUpperCase();
    }

    function waitFor(previous, key, drift) {
        const noise = between(-1, 1) + between(-1, 1) + between(-1, 1);
        let wait = drift * Math.exp(noise * 0.3);
        if (previous === ' ') wait += between(0.3, 1);
        if (previous === ',' || previous === '-') wait += between(0.8, 2);
        if (Math.random() < 0.05) wait += between(2, 5);
        return key * wait;
    }

    function* typing(word, key, back) {
        let shown = '';
        let drift = 1;
        let careful = false;
        while (shown !== word) {
            const at = shown.length;
            drift = clamp(drift + between(-0.1, 0.1), 0.8, 1.25);
            const wrong = at && !careful && Math.random() < SLIP
                ? nearKey(word[at])
                : '';
            careful = Boolean(wrong);
            shown += wrong || word[at];
            yield [shown, waitFor(word[at - 1], key, drift)];
            if (!wrong) continue;
            const more = word.slice(at + 1, at + 1 + Math.floor(between(0, 3)));
            for (const letter of more) {
                shown += letter;
                yield [shown, waitFor(word[at], key, drift)];
            }
            for (let left = shown.length - at; left > 0; left -= 1) {
                const first = shown.length === at + 1 + more.length;
                shown = shown.slice(0, -1);
                yield [
                    shown,
                    first ? key * between(2, 4) : back * between(0.8, 1.2),
                ];
            }
        }
    }

    function* deleting(word, back) {
        for (let left = word.length - 1; left >= 0; left -= 1) {
            const held = word.length - 1 - left;
            const pace = [1.5, 4][held] ?? between(0.85, 1.15);
            yield [word.slice(0, left), back * pace];
        }
    }

    async function show(field, steps, live) {
        const [, typed, cursor] = field.children;
        for (const [text, wait] of steps) {
            await motion.wait(wait);
            if (!live()) return;
            typed.textContent = text;
            cursor.classList.add('km-typewrite__cursor--typing');
        }
        motion.wait(SOLID_MS).then(() => (
            cursor.classList.remove('km-typewrite__cursor--typing')
        ));
    }

    const keyOf = (field) => (
        motion.time('--km-motion-typewrite-key', field, 'key')
    );
    const backOf = (field) => (
        motion.time('--km-motion-typewrite-delete', field, 'delete')
    );

    function open(field) {
        const typed = document.createElement('span');
        typed.setAttribute('aria-hidden', 'true');
        const cursor = document.createElement('span');
        cursor.className = 'km-typewrite__cursor';
        cursor.setAttribute('aria-hidden', 'true');
        field.replaceChildren(spoken(field.textContent), typed, cursor);
    }

    function type(field, word, live) {
        return show(field, typing(word, keyOf(field), backOf(field)), live);
    }

    async function change(field, current, next, live) {
        await show(field, deleting(current, backOf(field)), live);
        await motion.wait(motion.time('--km-typewrite-rest', field, 'rest'));
        if (live()) await type(field, next, live);
    }

    attempt(() => takeTurns('.km-typewrite', {
        hold: (field) => motion.time('--km-typewrite-hold', field, 'interval'),
        open,
        begin: type,
        change,
    }));
})();
