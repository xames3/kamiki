/*
Kamiki Theme
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 12 December 2026

The script of the theme. The machinery puts it first in _static/kamiki.js,
before the scripts of the active plugins. It has these sections: core,
header, nav and sidebar. The core helpers are shared on window.Kamiki, so a
plugin reads them in its own script::

    const { rafThrottle } = window.Kamiki;
    window.addEventListener('resize', rafThrottle(fit), { passive: true });
*/

(() => {
    'use strict';

    const root = document.documentElement;
    const DROPDOWN_OPEN_DELAY_MS = 40;
    const DROPDOWN_CLOSE_DELAY_MS = 140;
    const DROPDOWN_SWITCH_DELAY_MS = 90;
    const DROPDOWN_AIM_WINDOW_MS = 120;
    const DROPDOWN_AIM_STEP_MS = 60;
    const DROPDOWN_AIM_MS = 450;
    const DROPDOWN_PIN_MS = 300;
    const DROPDOWN_EDGE_PX = 8;
    const NAV_WIDE_PX = 960;
    const NAV_WRAPPED = 'km-document--nav-wrapped';
    const SIDEBAR_WIDE_PX = 768;
    const FOCUSABLE = 'a[href], button, input, select, textarea, summary, '
        + 'iframe, [tabindex]';

    /* Core. */
    function isModifiedClick(event) {
        return event.button !== 0
            || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
    }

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

    /* Nav. */
    function initDropdowns() {
        const nav = document.querySelector('.km-header__nav');
        if (!nav) return;
        const { onPage } = window.Kamiki;

        let current = null;
        let leave = null;
        let timer = 0;
        const trail = [];
        const track = (event) => {
            const now = performance.now();
            trail.push({ x: event.clientX, y: event.clientY, time: now });
            while (trail.length > 1
                && now - trail[0].time > DROPDOWN_AIM_WINDOW_MS) trail.shift();
        };
        const aimed = () => {
            const to = trail[trail.length - 1];
            if (!current || !to
                || performance.now() - to.time > DROPDOWN_AIM_WINDOW_MS) {
                return false;
            }
            const box = current.list.getBoundingClientRect();
            if (to.y >= box.top) return false;
            if (trail.length < 2) return to.x >= box.left && to.x <= box.right;
            const from = trail[0];
            if (to.y <= from.y) return false;
            const side = (a, b, c) => (
                (a.x - c.x) * (b.y - c.y) - (b.x - c.x) * (a.y - c.y)
            );
            const left = { x: box.left, y: box.top };
            const right = { x: box.right, y: box.top };
            const signs = [
                side(to, left, from),
                side(to, right, left),
                side(to, from, right),
            ];
            return signs.every((sign) => sign >= 0)
                || signs.every((sign) => sign <= 0);
        };

        let hovered = 0;
        const mouse = (event) => event.pointerType === 'mouse';
        const outside = (event) => {
            if (current && !current.section.contains(event.target)) hide();
        };

        const place = ({ section, trigger, list }) => {
            section.style.setProperty('--km-dropdown-shift', '0px');
            const start = section.getBoundingClientRect().left
                + list.offsetLeft;
            const room = document.documentElement.clientWidth
                - DROPDOWN_EDGE_PX;
            const left = Math.max(
                DROPDOWN_EDGE_PX - start,
                Math.min(0, room - start - list.offsetWidth),
            );
            section.style.setProperty('--km-dropdown-shift', `${left}px`);
            section.style.setProperty(
                '--km-dropdown-origin',
                `${trigger.offsetLeft + trigger.offsetWidth / 2 - left}px`,
            );
        };
        const step = (list) => {
            list.addEventListener('keydown', (event) => {
                const by = { ArrowDown: 1, ArrowUp: -1 }[event.key];
                if (!by) return;
                const links = [...list.querySelectorAll('a[href]')];
                const at = links.indexOf(document.activeElement);
                if (at < 0) return;
                event.preventDefault();
                links[(at + by + links.length) % links.length].focus();
            });
        };
        const hide = () => {
            clearTimeout(timer);
            if (!current) return;
            current.section.classList.remove('km-header__section--open');
            current.trigger.setAttribute('aria-expanded', 'false');
            current = null;
            document.removeEventListener('mousemove', track);
            leave?.();
            trail.length = 0;
        };
        const show = (menu, hover = false) => {
            clearTimeout(timer);
            if (current === menu) return;
            hide();
            menu.section.classList.add('km-header__section--open');
            place(menu);
            menu.trigger.setAttribute('aria-expanded', 'true');
            current = menu;
            hovered = hover ? performance.now() : 0;
            document.addEventListener('mousemove', track, { passive: true });
            leave = onPage(document, 'pointerdown', outside);
        };
        const toggle = (menu) => {
            if (current !== menu) show(menu);
            else if (performance.now() - hovered > DROPDOWN_PIN_MS) hide();
        };
        const later = (fn, delay) => {
            clearTimeout(timer);
            timer = setTimeout(fn, delay);
        };

        const dropdown = (section, trigger, list) => {
            const menu = { section, trigger, list };
            step(list);

            section.addEventListener('pointerenter', (event) => {
                if (!mouse(event)) return;
                if (current === menu) {
                    clearTimeout(timer);
                } else if (!current) {
                    later(() => show(menu, true), DROPDOWN_OPEN_DELAY_MS);
                } else {
                    const until = performance.now()
                        + DROPDOWN_SWITCH_DELAY_MS + DROPDOWN_AIM_MS;
                    const attempt = () => {
                        if (aimed() && performance.now() < until) {
                            later(attempt, DROPDOWN_AIM_STEP_MS);
                        } else show(menu, true);
                    };
                    later(attempt, DROPDOWN_SWITCH_DELAY_MS);
                }
            }, { passive: true });
            section.addEventListener('pointerleave', (event) => {
                if (!mouse(event)) return;
                if (section.querySelector(':focus-visible')) return;
                const until = performance.now()
                    + DROPDOWN_CLOSE_DELAY_MS + DROPDOWN_AIM_MS;
                const attempt = () => {
                    if (aimed() && performance.now() < until) {
                        later(attempt, DROPDOWN_AIM_STEP_MS);
                    } else hide();
                };
                later(attempt, DROPDOWN_CLOSE_DELAY_MS);
            }, { passive: true });
            section.addEventListener('focusout', (event) => {
                if (current === menu
                    && !section.contains(event.relatedTarget)) hide();
            });
            if (trigger.tagName !== 'A') {
                trigger.addEventListener('click', () => toggle(menu));
            }
            trigger.addEventListener('keydown', (event) => {
                if (event.key === 'ArrowDown') {
                    event.preventDefault();
                    show(menu);
                    list.querySelector('a[href]')?.focus();
                }
            });
            section.addEventListener('keydown', (event) => {
                if (event.key !== 'Escape' || current !== menu) return;
                hide();
                trigger.focus();
            });
        };
        window.addEventListener('resize', hide, { passive: true });

        nav.querySelectorAll('.km-header__section').forEach((section) => {
            const list = section.querySelector(':scope > .km-header__dropdown');
            if (!list) return;
            dropdown(
                section,
                section.querySelector(':scope > .km-header__trigger'),
                list,
            );
        });
    }

    function initNavFit() {
        const sections = document.querySelector('.km-header__sections');
        if (!sections) return;
        const wraps = () => {
            const tops = new Set(Array.from(
                sections.querySelectorAll(':scope > .km-header__section'),
            ).map((item) => Math.round(item.getBoundingClientRect().top)));
            return tops.size > 1;
        };
        const fit = () => {
            root.classList.remove(NAV_WRAPPED);
            if (window.innerWidth >= NAV_WIDE_PX && wraps()) {
                root.classList.add(NAV_WRAPPED);
            }
        };
        const later = rafThrottle(fit);
        fit();
        window.addEventListener('resize', later, { passive: true });
        window.addEventListener('load', later, { once: true });
        document.fonts.ready.then(later);
    }

    /* Sidebar. */
    function initSidebar() {
        const sidebar = document.getElementById('km-sidebar');
        const toggle = document.querySelector('button.km-header__menu');
        const backdrop = document.querySelector('.km-sidebar__backdrop');
        if (!sidebar || !toggle) return;
        let open = false;
        const stops = () => Array.from(sidebar.querySelectorAll(FOCUSABLE))
            .filter((element) => (
                element.tabIndex >= 0 && element.getClientRects().length
            ));
        const show = (next, restore = true, keyed = false) => {
            const inside = sidebar.contains(document.activeElement);
            open = next;
            document.body.classList.toggle('km-body--locked', next);
            sidebar.classList.toggle('km-sidebar--open', next);
            toggle.setAttribute('aria-expanded', String(next));
            backdrop?.classList.toggle('km-sidebar__backdrop--open', next);
            if (next && keyed) stops()[0]?.focus({ preventScroll: true });
            else if (!next && restore && inside) {
                toggle.focus({ preventScroll: true });
            }
        };
        toggle.addEventListener('click', (event) => (
            show(!open, true, event.detail === 0)
        ));
        backdrop?.addEventListener('click', () => show(false));
        sidebar.addEventListener('click', (event) => {
            const spot = toggle.getBoundingClientRect();
            if (
                open
                && !event.target.closest?.('a, button, input')
                && event.clientX >= spot.left && event.clientX <= spot.right
                && event.clientY >= spot.top && event.clientY <= spot.bottom
            ) {
                show(false);
                return;
            }
            const link = event.target.closest?.('a[href^="#"]');
            if (open && link && !isModifiedClick(event)) show(false);
        });
        window.addEventListener('keydown', (event) => {
            if (!open) return;
            if (event.key === 'Escape') {
                show(false);
                return;
            }
            if (event.key !== 'Tab') return;
            const items = stops();
            if (!items.length) return;
            const at = items.indexOf(document.activeElement);
            const next = at < 0 ? 0 : at + (event.shiftKey ? -1 : 1);
            event.preventDefault();
            items[(next + items.length) % items.length].focus();
        });
        window.addEventListener('resize', () => {
            const nested = document.body.classList
                .contains('km-body--nav-in-header');
            const wide = nested ? NAV_WIDE_PX : SIDEBAR_WIDE_PX;
            if (open && window.innerWidth >= wide
                && !(nested && root.classList.contains(NAV_WRAPPED))) {
                show(false, false);
            }
        }, { passive: true });
    }

    window.Kamiki = {
        ...window.Kamiki,
        FOCUSABLE,
        headerHeight,
        isModifiedClick,
        rafThrottle,
    };
    for (const init of [
        initHeaderHeight,
        initLogoInvert,
        initNavFit,
        initDropdowns,
        initSidebar,
    ]) {
        try {
            init();
        } catch (error) {
            console.error(error);
        }
    }
})();
