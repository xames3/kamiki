/*
Kamiki Theme
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 10 December 2026

The script of the theme. The machinery puts it first in _static/kamiki.js,
before the scripts of the active plugins. It has these sections: core and
header. The core helpers are shared on window.Kamiki, so a plugin reads them
in its own script::

    const { rafThrottle } = window.Kamiki;
    window.addEventListener('resize', rafThrottle(fit), { passive: true });
*/

(() => {
    'use strict';

    const root = document.documentElement;

    /* Core. */
    function rafThrottle(fn) {
        let queued = false;
        return function throttled(...args) {
            if (queued) return;
            queued = true;
            requestAnimationFrame(() => {
                queued = false;
                fn.apply(this, args);
            });
        };
    }

    function headerHeight() {
        const header = document.querySelector('.km-header');
        return header ? Math.ceil(header.getBoundingClientRect().height) : 0;
    }

    /* Header. */
    function initHeaderHeight() {
        const header = document.querySelector('.km-header');
        if (!header) return;
        const fit = () => root.style.setProperty(
            '--km-header-height',
            `${headerHeight()}px`,
        );
        fit();
        new ResizeObserver(rafThrottle(fit)).observe(header);
    }

    function initLogoInvert() {
        const SOLID_RATIO = 0.98;
        const tone = (image) => {
            if (!image.naturalWidth) return '';
            const scale = Math.min(
                1,
                64 / Math.max(image.naturalWidth, image.naturalHeight),
            );
            const canvas = document.createElement('canvas');
            canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
            canvas.height = Math.max(
                1,
                Math.round(image.naturalHeight * scale),
            );
            const context = canvas
                .getContext('2d', { willReadFrequently: true });
            context.drawImage(image, 0, 0, canvas.width, canvas.height);
            const { data } = context
                .getImageData(0, 0, canvas.width, canvas.height);
            let opaque = 0;
            let black = 0;
            for (let i = 0; i < data.length; i += 4) {
                if (data[i + 3] < 32) continue;
                opaque += 1;
                if (Math.max(data[i], data[i + 1], data[i + 2]) < 64) {
                    black += 1;
                }
            }
            return opaque && black / opaque >= SOLID_RATIO ? 'black' : '';
        };

        document.querySelectorAll('.km-logo--single').forEach((image) => {
            const check = () => {
                let verdict = '';
                try {
                    verdict = tone(image);
                } catch {
                    verdict = '';
                }
                image.classList.toggle('km-logo--invert', verdict === 'black');
            };
            if (image.complete) check();
            else image.addEventListener('load', check, { once: true });
        });
    }

    window.Kamiki = { ...window.Kamiki, headerHeight, rafThrottle };
    for (const init of [initHeaderHeight, initLogoInvert]) {
        try {
            init();
        } catch (error) {
            console.error(error);
        }
    }
})();
