/*
Kamiki Github
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 29 December 2026
Last updated on: 29 December 2026

The counts of a repository. The script asks GitHub when a card comes into view,
one time for each repository. Without an answer, the counts stay hidden.
*/

(() => {
    'use strict';

    const API = 'https://api.github.com/repos/';
    const TIMEOUT_MS = 8000;
    const {
        countUp,
        launch,
        motion,
        onVisible,
    } = window.Kamiki;
    const short = new Intl.NumberFormat('en', {
        notation: 'compact',
        maximumFractionDigits: 1,
    });
    const answers = new Map();

    async function ask(repository) {
        try {
            const response = await fetch(`${API}${repository}`, {
                signal: AbortSignal.timeout(TIMEOUT_MS),
            });
            return response.ok ? await response.json() : {};
        } catch {
            return {};
        }
    }

    function answerFor(repository) {
        if (!answers.has(repository)) {
            answers.set(repository, ask(repository));
        }
        return answers.get(repository);
    }

    async function show(card, fields) {
        const answer = await answerFor(card.dataset.kmRepository);
        const duration = motion.ms('count', card);
        fields.forEach((field) => {
            const count = answer[field.dataset.kmCount];
            if (!Number.isInteger(count)) return;
            field.textContent = short.format(count).toLowerCase();
            field.parentElement.hidden = false;
            if (duration > 1) countUp(field, duration)();
        });
    }

    launch(() => {
        const cards = new Map(Array.from(
            document.querySelectorAll('.km-github'),
            (card) => [card, card.querySelectorAll('[data-km-count]')],
        ).filter(([, fields]) => fields.length));
        onVisible(
            [...cards.keys()],
            (card) => show(card, cards.get(card)),
        );
    });
})();
