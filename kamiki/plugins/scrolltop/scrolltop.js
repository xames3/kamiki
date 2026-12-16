/*
Kamiki Scroll to Top
====================

Author: Akshay Mestry <xa@mes3.dev>
Created on: 14 December 2026
Last updated on: 14 December 2026

The button that leads back to the top. It shows when the reader scrolls up
more than 200 px down the page, or at the end of the page, and it glides to
the top. The ring follows the place of the reader.
*/

(() => {
    'use strict';

    const AFTER_PX = 200;
    const RING = 'http://www.w3.org/2000/svg';
    const { attempt, clamp, glideTo, rafThrottle } = window.Kamiki;
    const root = document.documentElement;

    function initScrolltop() {
        const button = document.querySelector('[data-km-scrolltop]');
        if (!button) return;
        const ring = document.createElementNS(RING, 'svg');
        ring.setAttribute('class', 'km-scrolltop__ring');
        ring.setAttribute('viewBox', '0 0 44 44');
        ring.setAttribute('aria-hidden', 'true');
        ring.innerHTML = '<circle class="km-scrolltop__track" cx="22" cy="22" '
            + 'r="20.5" /><circle class="km-scrolltop__bar" cx="22" cy="22" '
            + 'r="20.5" pathLength="100" />';
        button.append(ring);
        let last = window.scrollY;
        const update = () => {
            const y = window.scrollY;
            const far = Math.max(1, root.scrollHeight - window.innerHeight);
            button.style.setProperty(
                '--km-scroll-progress',
                (clamp(y / far, 0, 1) * 100).toFixed(1),
            );
            if (y !== last) {
                const end = y + window.innerHeight
                    >= root.scrollHeight - AFTER_PX;
                button.classList.toggle(
                    'km-scrolltop--hidden',
                    !(y > AFTER_PX && (y < last || end)),
                );
            }
            last = Math.max(0, y);
        };
        button.addEventListener('click', () => glideTo(0));
        update();
        window.addEventListener('scroll', rafThrottle(update), {
            passive: true,
        });
    }

    attempt(initScrolltop);
})();
