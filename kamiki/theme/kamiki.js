/*
Kamiki Theme
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 31 December 2026

The script of the theme. The machinery puts it first in _static/kamiki.js,
before the scripts of the active plugins. It has these sections: core, header,
nav, sidebar, colour modes, strip, table and code. The core also has the
entrance. At a load, the title comes in part by part, then the blocks in view.
Each block below comes in when it comes into view, but not before the block
above it. After a quick scroll it waits only a short time for the blocks that
the reader passed. Until then its entrance waits paused, so no animation runs
while the page is still. Near the end of the page the entrance gets quicker and
the blocks start earlier. Thus a reader at the bottom doesn't wait for the last
blocks. The first page of a visit waits for the text fonts for a short time, but
not for the icons. An image that still loads holds its block and the blocks
below it for a short time. Thus the page comes in from top to bottom. In a
strip, the texts come in first, then each card from left to right. A card
outside the strip shows at once. The script cuts a card at the strip before its
blur, so the cut goes soft with the card. A strip that waits has room for the
blur, and Firefox takes this room for a part of the strip in view. Thus the
script scrolls to a strip with the focus. The entrance looks into each Fold of a
plugin, so the title and the blocks of folded content come in one by one. When a
Fold opens, each block that waits in the window shows at once, so the text that
the fold uncovers is sharp. A glide finishes the entrance first, so the browser
keeps its frames for the glide. A link to a part of the page glides there, puts
the part below the fade of the header and gives it the focus. When a link opens
another page of the site, the page leaves with a view transition. Each part in
view goes out of focus in turn, from the bottom to the top. Then an open
dropdown or the sidebar closes. After a click on the logo, the parts only fade.
After a click on a pager card, the parts leave from the top and the card goes
last. The core also changes the words of a motion role in turn, while they're in
view. The core shares its helpers on window.Kamiki, so a plugin reads them in
its own script::

    const { rafThrottle } = window.Kamiki;
    window.addEventListener('resize', rafThrottle(fit), { passive: true });

A plugin reads its translated text with say and copies text with copyText. It
shows a short note above a control with flashTooltip, which also tells a screen
reader::

    copyText(url).then((copied) => flashTooltip(
        link, say(copied ? 'permalink.copied' : 'permalink.failed'),
    ));

A plugin starts its script with launch. An error then shows in the console, and
the next scripts still run::

    launch(initCopy);

A plugin that starts a motion when a part comes into view uses onVisible, which
also waits for the entrance of the part::

    onVisible([field], () => count(duration), { rootMargin: '0px' });

A number rolls up with countUp. It puts a wheel of digits in the place of each
digit and returns the function that starts them. The wheels run fast to a number
near the end, then the last digits come in one by one, each slower than the one
before. At the end, the field has its text again::

    const start = countUp(field, motion.ms('count', card));

A plugin whose motion is in its CSS uses markVisible. This gives each part of a
block the class km-sharpie--visible when the part comes into view::

    markVisible('km-sharpie');

A strip of cards has the attribute data-km-strip. A plugin gets its Strip with
stripOf, which moves the cards and gives the place where each one stops::

    const strip = stripOf(host);
    strip.goTo(strip.stops[2]);

A template puts data-km-parts on an element whose children come in one by one,
not as one block::

    <div class="km-release__body" data-km-parts>

A new colour mode sends km:colormode on the document::

    document.addEventListener('km:colormode', repaint);

Before the page goes to a link target, a hash or a search match, uncover sends
km:uncover on it. A plugin that hides content opens the part around the target::

    set.addEventListener('km:uncover', ({ target }) => open(target));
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
    const SPRING_SETTLED = 0.01;
    const SPRING_POINTS = 48;
    const SPRING_LINEAR = CSS.supports(
        'animation-timing-function',
        'linear(0, 1)',
    );
    const GLIDE_BASE_MS = 380;
    const GLIDE_PX_FACTOR = 0.12;
    const GLIDE_MIN_MS = 520;
    const GLIDE_MAX_MS = 1100;
    const GLIDE_STOPS = ['wheel', 'touchstart', 'pointerdown', 'keydown'];
    const GLIDE_KEYS = new Set([
        'ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' ',
    ]);
    const DRAG_START_PX = 10;
    const DRAG_CLOSE_SHARE = 0.4;
    const DRAG_FLICK_PX_PER_MS = 0.55;
    const DRAG_VELOCITY_WINDOW_MS = 90;
    const DRAG_COAST_MS = 120;
    const DRAG_FINISH_MIN_MS = 120;
    const CALM_TIMEOUT_MS = 1500;
    const HASH_SETTLE_MS = 2600;
    const HASH_STOPS = ['wheel', 'touchmove', 'keydown'];
    const FOLDED = 'km-fold--folded';
    const FOLDING = 'km-fold--folding';
    const DOCK_IDLE = 'km-fold__dock--idle';
    const FOLD_STIRS = [
        'pointermove', 'pointerdown', 'keydown', 'touchstart', 'focusin',
        'scroll',
    ];
    const GATE = ['km-document--loading', 'km-document--no-transitions'];
    const ENTRANCE_CAP_MS = 2000;
    const ENTRANCE_FONTS = ['--km-font-sans', '--km-font-mono'];
    const ENTRANCE_MARGIN = 0.1;
    const ENTRANCE_LEAD = 0.45;
    const ENTRANCE_END = 1.5;
    const ENTRANCE_HASTE = 0.5;
    const ENTRANCE_LAG_MS = 600;
    const ENTRANCE_FRAMES = [
        [
            { opacity: 0, easing: 'cubic-bezier(0.33, 0.1, 0.4, 1)' },
            { opacity: 1 },
        ],
        [
            {
                filter: 'blur(var(--km-focus-blur))',
                easing: 'cubic-bezier(0.2, 0.9, 0.2, 0.95)',
                composite: 'add',
            },
            { filter: 'blur(0)', composite: 'add' },
        ],
    ];
    const TITLE = 'section > h1';
    const TITLE_NEXT = '.km-text--lead';
    const TRACK = '.km-strip__track';
    const OPENED = 'section:not([class*="km-"]), .km-pager, .km-strip, '
        + `${TRACK}, [data-km-parts], :has(> [data-km-parts])`;
    const CARD = `${TRACK} > *`;
    const LOGO = '.km-header__home, .km-sidebar__home';
    const IMAGE = 'img.km-image';
    const HANDING = 'data-km-handing';
    const LEAVE_KEY = 'km-leave';
    const COLOR_KEY = 'km-color-mode';
    const COLOR_MODES = ['light', 'dark', 'system'];
    const SOLID_RATIO = 0.98;
    const REVEAL_FEATHER_SHARE = 0.5;
    const REVEAL_FEATHER_MIN_PX = 280;
    const REVEAL_FEATHER_MAX_PX = 900;
    const REVEAL_STRETCH = 2.2;
    const REVEAL_HIDDEN_SHARE = 0.035;
    const COUNT_DIGITS = '0123456789';
    const COUNT_TURNS = 2;
    const COUNT_LAST = 5;
    const COUNT_START = 0.08;
    const COUNT_BRAKE = 0.27;
    const COUNT_SLOW = 0.42;
    const COUNT_STEPS = 400;
    const COUNT_POINTS = 60;
    const COUNT_FAST = 36.6;
    const COUNT_BLUR_EM = 0.12;
    const COUNT_FRAME_MS = 1000 / 60;
    const STRINGS = attempt(() => JSON.parse(root.dataset.kmStrings)) ?? {};

    /* Core. */
    function attempt(fn) {
        try {
            return fn();
        } catch {
            return undefined;
        }
    }

    function launch(fn) {
        try {
            fn();
        } catch (error) {
            reportError(error);
        }
    }

    function span(name, text = '') {
        const node = document.createElement('span');
        if (name) node.className = name;
        node.textContent = text;
        return node;
    }

    function isModifiedClick(event) {
        return event.button !== 0
            || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
    }

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function prefersReducedMotion() {
        return root.getAttribute('data-km-motion') === 'reduce'
            || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }

    function reduced(part, node = root) {
        return prefersReducedMotion()
            || root.matches(`[data-km-reduced~="${part}"]`)
            || Boolean(node.closest('.km-motion--reduced'));
    }

    function isLightMode() {
        const mode = root.getAttribute('data-km-mode');
        return mode === 'light' || (
            mode === 'system'
            && window.matchMedia('(prefers-color-scheme: light)').matches
        );
    }

    function msOf(value) {
        const number = parseFloat(value);
        return value.trim().endsWith('ms') ? number : number * 1000;
    }

    let timeProbe = null;

    function lengthMs(value, node) {
        if (!timeProbe) {
            timeProbe = document.createElement('div');
            timeProbe.setAttribute('aria-hidden', 'true');
            timeProbe.style.cssText = 'position: absolute; width: 0; '
                + 'height: 0; visibility: hidden; pointer-events: none;';
        }
        node.append(timeProbe);
        timeProbe.style.setProperty(
            'transition-duration',
            value,
            'important',
        );
        const time = msOf(getComputedStyle(timeProbe).transitionDuration);
        timeProbe.remove();
        return time;
    }

    function durationMs(name, node = root) {
        return lengthMs(`var(${name}, 0ms)`, node);
    }

    function flatDecay(target) {
        let low = 0;
        let high = 30;
        for (let i = 0; i < 40; i += 1) {
            const middle = (low + high) / 2;
            if ((1 + middle) * Math.exp(-middle) > target) low = middle;
            else high = middle;
        }
        return high;
    }

    const SPRING_FLAT = flatDecay(SPRING_SETTLED);

    function makeSpring(settleMs) {
        return { settleMs, omega: SPRING_FLAT / settleMs };
    }

    function springAt(spring, time, from = 1, speed = 0) {
        const { omega } = spring;
        const gone = Math.exp(-omega * time);
        const carry = speed + omega * from;
        const wave = from + carry * time;
        return { left: wave * gone, speed: (carry - omega * wave) * gone };
    }

    function springProgressAt(spring, time) {
        return 1 - springAt(spring, time).left;
    }

    function springEasing(spring, until = 1) {
        if (!SPRING_LINEAR) {
            return getComputedStyle(root)
                .getPropertyValue('--km-ease-smooth').trim();
        }
        const time = spring.settleMs * until;
        const settled = springProgressAt(spring, time);
        const samples = [];
        for (let i = 0; i <= SPRING_POINTS; i += 1) {
            samples.push(springProgressAt(
                spring,
                (time * i) / SPRING_POINTS,
            ) / settled);
        }
        samples[0] = 0;
        samples[SPRING_POINTS] = 1;
        return `linear(${samples.map((value) => (
            Number(value.toFixed(4))
        )).join(', ')})`;
    }

    function motionCurve(settleMs) {
        const spring = makeSpring(Math.max(1, settleMs));
        const settled = springProgressAt(spring, spring.settleMs);
        return (share) => {
            if (share <= 0) return 0;
            if (share >= 1) return 1;
            return springProgressAt(spring, share * spring.settleMs) / settled;
        };
    }

    function motionEasing(settleMs, until = 1) {
        return springEasing(makeSpring(Math.max(1, settleMs)), until);
    }

    function motionWhen(settleMs, progress) {
        const curve = motionCurve(settleMs);
        let low = 0;
        let high = 1;
        for (let i = 0; i < 40; i += 1) {
            const middle = (low + high) / 2;
            if (curve(middle) < progress) low = middle;
            else high = middle;
        }
        return high;
    }

    function motionMs(name, node) {
        return durationMs(`--km-motion-${name}`, node);
    }

    function motionSpeed(node = root) {
        const time = lengthMs('calc(1000ms / var(--km-motion-speed))', node);
        return 1000 / (time || 1000);
    }

    const glideStops = new Map();

    function everyFrame(step, scroller = window) {
        glideStops.get(scroller)?.();
        return new Promise((resolve) => {
            let frame = 0;
            const finish = (arrived) => {
                cancelAnimationFrame(frame);
                GLIDE_STOPS.forEach((type) => (
                    scroller.removeEventListener(type, stop, true)
                ));
                glideStops.delete(scroller);
                resolve(arrived);
            };
            const stop = (event) => {
                if (event?.type === 'keydown'
                    && !GLIDE_KEYS.has(event.key)) return;
                if (event?.type === 'wheel'
                    && !event.deltaX && !event.deltaY) return;
                finish(false);
            };
            const tick = (now) => {
                if (step(now)) finish(true);
                else frame = requestAnimationFrame(tick);
            };
            glideStops.set(scroller, stop);
            GLIDE_STOPS.forEach((type) => scroller.addEventListener(
                type,
                stop,
                { capture: true, passive: true },
            ));
            frame = requestAnimationFrame(tick);
        });
    }

    function glide(scroller, side, start, far, target) {
        entrance.finish();
        const node = scroller === window ? root : scroller;
        const end = clamp(target, 0, Math.max(0, far));
        if (Math.abs(end - start) < 1) return Promise.resolve(true);
        if (reduced('glide', node)) {
            scroller.scrollTo({ [side]: end, behavior: 'instant' });
            return Promise.resolve(true);
        }
        const duration = clamp(
            GLIDE_BASE_MS + Math.abs(end - start) * GLIDE_PX_FACTOR,
            GLIDE_MIN_MS,
            GLIDE_MAX_MS,
        ) / motionSpeed(node);
        const spring = motionCurve(duration);
        const began = performance.now();
        return everyFrame((now) => {
            const share = clamp(
                spring(clamp((now - began) / duration, 0, 1)),
                0,
                1,
            );
            scroller.scrollTo({
                [side]: start + (end - start) * share,
                behavior: 'instant',
            });
            return share === 1;
        }, scroller);
    }

    function glideTo(targetY) {
        return glide(
            window,
            'top',
            window.scrollY,
            root.scrollHeight - window.innerHeight,
            targetY,
        );
    }

    function glideAcross(element, left) {
        element.style.scrollSnapType = 'none';
        return glide(
            element,
            'left',
            element.scrollLeft,
            element.scrollWidth - element.clientWidth,
            left,
        ).finally(() => {
            if (!glideStops.has(element)) {
                element.style.removeProperty('scroll-snap-type');
            }
        });
    }

    function holdPlace(anchor, settled, share = 0) {
        const point = () => {
            const box = anchor.getBoundingClientRect();
            return box.top + share * box.height;
        };
        const top = point();
        return everyFrame(() => {
            const drift = point() - top;
            if (Math.abs(drift) >= 0.5) {
                window.scrollBy({ top: drift, behavior: 'instant' });
            }
            return settled();
        });
    }

    function animateLength(element, property, from, to, part) {
        const duration = reduced(part, element)
            ? 1
            : motionMs('content', element);
        return element.animate(
            [{ [property]: `${from}px` }, { [property]: `${to}px` }],
            { duration, easing: motionEasing(duration), fill: 'both' },
        );
    }

    function markLoadedIcons() {
        const icons = (status) => Array.from(document.fonts).filter((face) => (
            face.status === status && /Font ?Awesome/.test(face.family)
        ));
        const mark = () => {
            if (!icons('loaded').length || icons('loading').length) return;
            root.classList.add('km-document--icons-loaded');
        };
        const later = () => {
            const faces = icons('loading').map((face) => face.loaded);
            Promise.allSettled(faces).then(mark);
            document.fonts.ready.then(mark);
        };
        later();
        document.fonts.addEventListener('loading', later);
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

    function calm(task, timeout = CALM_TIMEOUT_MS) {
        entrance.done.then(() => {
            if ('requestIdleCallback' in window) {
                window.requestIdleCallback(task, { timeout });
            } else {
                window.setTimeout(task, 1);
            }
        });
    }

    function say(key) {
        return STRINGS[key] ?? '';
    }

    function copyByHand(text) {
        const field = document.createElement('textarea');
        const active = document.activeElement;
        field.value = text;
        field.setAttribute('readonly', '');
        field.style.cssText = 'position: fixed; top: 0; left: 0; opacity: 0; '
            + 'pointer-events: none;';
        document.body.append(field);
        field.select();
        const copied = attempt(() => document.execCommand('copy')) ?? false;
        field.remove();
        active?.focus?.({ preventScroll: true });
        return copied;
    }

    function copyText(text) {
        if (window.isSecureContext && navigator.clipboard?.writeText) {
            return navigator.clipboard.writeText(text)
                .then(() => true, () => copyByHand(text));
        }
        return Promise.resolve(copyByHand(text));
    }

    const liveRegion = document.createElement('div');
    let announcing = 0;

    function initAnnounce() {
        liveRegion.className = 'km-sr-only';
        liveRegion.setAttribute('role', 'status');
        document.body.append(liveRegion);
    }

    function announce(message) {
        window.clearTimeout(announcing);
        liveRegion.textContent = message;
        announcing = window.setTimeout(() => {
            liveRegion.textContent = '';
        }, durationMs('--km-tooltip-hold'));
    }

    const tooltips = new WeakMap();

    function flashTooltip(element, message) {
        announce(message);
        window.clearTimeout(tooltips.get(element));
        element.setAttribute('data-km-tooltip', message);
        element.classList.add('km-tooltip');
        void element.offsetWidth;
        element.classList.add('km-tooltip--visible');
        tooltips.set(element, window.setTimeout(() => {
            element.classList.remove('km-tooltip--visible');
        }, durationMs('--km-tooltip-hold')));
    }

    const copies = new WeakMap();

    function showCopied(button, copied, message) {
        announce(message);
        window.clearTimeout(copies.get(button));
        button.toggleAttribute('data-km-copied', copied);
        copies.set(button, window.setTimeout(() => {
            button.removeAttribute('data-km-copied');
        }, durationMs('--km-tooltip-hold')));
    }

    class Moment {
        constructor() {
            this.passed = false;
            this.reached = new Promise((resolve) => {
                this.pass = () => {
                    this.passed = true;
                    resolve();
                };
            });
        }

        then(fn) {
            return this.reached.then(fn);
        }
    }

    const opened = new Set();
    const folds = new Set();
    const entrance = {
        started: new Moment(),
        done: new Moment(),
        blocks: new Map(),
        animations: [],
        later: new Map(),
        rate: 1,
        watch: null,
        finish() {
            entrance.watch?.disconnect();
            entrance.animations.forEach((animation) => attempt(
                () => animation.finish(),
            ));
            entrance.animations.length = 0;
            entrance.later.clear();
            entrance.blocks.forEach((moment) => moment.pass());
            entrance.started.pass();
            entrance.done.pass();
        },
        show(within, bottom) {
            entrance.later.forEach((parts, block) => {
                if (!within.contains(block)
                    || block.getBoundingClientRect().top >= bottom) return;
                parts.forEach((animation) => attempt(
                    () => animation.finish(),
                ));
                entrance.later.delete(block);
                entrance.watch?.unobserve(block);
                entrance.blocks.get(block).pass();
            });
            if (!entrance.later.size) entrance.watch?.disconnect();
        },
    };

    function arrival() {
        return root.getAttribute('data-km-arrival');
    }

    function screenHeight() {
        const probe = document.createElement('div');
        probe.style.cssText = 'position: absolute; top: 0; width: 0; '
            + 'height: 100lvh; visibility: hidden;';
        document.body.append(probe);
        const height = probe.getBoundingClientRect().height;
        probe.remove();
        return height || window.innerHeight;
    }

    function kept(node) {
        return arrival() === 'link' && node.matches('.km-header, .km-footer');
    }

    function flowing(node) {
        return getComputedStyle(node).position !== 'fixed';
    }

    function entranceBlocks(node) {
        return Array.from(node?.children ?? []).flatMap((child) => (
            child.matches(OPENED) || opened.has(child)
                ? entranceBlocks(child)
                : [child]
        ));
    }

    function titleParts() {
        const heading = entranceBlocks(document.querySelector('.km-page'))
            .find((block) => block.matches(TITLE));
        if (!heading) return [];
        return [
            document.querySelector('.km-header'),
            document.querySelector('.km-page__eyebrow'),
            heading,
            ...Array.from(heading.parentElement.children)
                .filter((child) => child.matches(TITLE_NEXT)),
        ].filter((part) => part && !kept(part));
    }

    function bodyBlocks(title) {
        return [
            document.querySelector('.km-header'),
            ...entranceBlocks(document.querySelector('.km-page')),
            document.querySelector('.km-footer'),
        ].filter((block) => block && !title.includes(block) && !kept(block)
            && flowing(block));
    }

    function clipper(fold, ceiling = 0) {
        const known = new Map();
        const clip = (node) => {
            if (!node || node === document.body) {
                return [ceiling, fold, -Infinity, Infinity];
            }
            if (!known.has(node)) {
                let [top, bottom, left, right] = clip(node.parentElement);
                const { overflowX, overflowY } = getComputedStyle(node);
                const box = node.getBoundingClientRect();
                if (overflowY !== 'visible') {
                    top = Math.max(top, box.top);
                    bottom = Math.min(bottom, box.bottom);
                }
                if (overflowX !== 'visible') {
                    left = Math.max(left, box.left);
                    right = Math.min(right, box.right);
                }
                known.set(node, [top, bottom, left, right]);
            }
            return known.get(node);
        };
        return clip;
    }

    function aside(block, clip) {
        const box = block.getBoundingClientRect();
        const [, , left, right] = clip(block.parentElement);
        return box.right <= left || box.left >= right;
    }

    function inView(block, clip) {
        const box = block.getBoundingClientRect();
        const [top, bottom] = clip(block.parentElement);
        return (box.width > 0 || box.height > 0)
            && box.bottom >= top && box.top < bottom && !aside(block, clip);
    }

    function inset(node, [top, bottom, left, right]) {
        const box = node.getBoundingClientRect();
        return [
            top - box.top,
            box.right - right,
            box.bottom - bottom,
            left - box.left,
        ].map((cut) => (cut > 0 ? `${cut}px` : '-100vmax')).join(' ');
    }

    function giveRoom(track) {
        const moving = entrance.animations.filter(({ effect }) => (
            track.contains(effect.target)
        ));
        if (!moving.length) return;
        const strip = track.parentElement;
        const area = clipper(Infinity, -Infinity)(track);
        const parts = Array.from(track.querySelectorAll(`${CARD} > *`))
            .map((part) => [part, inset(part, area)]);
        const at = track.scrollLeft;
        const width = window.innerWidth;
        const listening = new AbortController();
        const { signal } = listening;
        const release = () => {
            listening.abort();
            strip.classList.remove('km-strip--entering');
            parts.forEach(([part]) => part.style.removeProperty('clip-path'));
        };
        parts.forEach(([part, cut]) => {
            part.style.clipPath = `inset(${cut})`;
        });
        strip.classList.add('km-strip--entering');
        track.addEventListener('scroll', () => {
            if (Math.abs(track.scrollLeft - at) > 1) release();
        }, { passive: true, signal });
        track.addEventListener('focusin', ({ target }) => {
            release();
            if (target !== track) return;
            if (inView(track, clipper(window.innerHeight))) return;
            track.scrollIntoView({ block: 'center' });
        }, { capture: true, signal });
        window.addEventListener('resize', () => {
            if (window.innerWidth !== width) release();
        }, { signal });
        window.addEventListener('pageswap', release, {
            capture: true,
            signal,
        });
        Promise.allSettled(moving.map((animation) => animation.finished))
            .then(release);
    }

    function loadingImages(block) {
        return [block, ...block.querySelectorAll(IMAGE)].filter((node) => (
            node.matches(IMAGE) && !node.complete
                && node.getClientRects().length
        ));
    }

    function whenLoaded(images, waited) {
        const cap = new Promise((resolve) => window.setTimeout(
            resolve,
            Math.max(0, ENTRANCE_CAP_MS - waited),
        ));
        return Promise.race([cap, Promise.all(images.map((image) => (
            new Promise((resolve) => {
                image.addEventListener('load', resolve, { once: true });
                image.addEventListener('error', resolve, { once: true });
            })
        )))]);
    }

    function wait(block, step, cardStep) {
        return block.matches(CARD) ? cardStep : step;
    }

    function stage() {
        const duration = motionMs('focus');
        const step = durationMs('--km-title-step');
        const cardStep = durationMs('--km-card-step');
        const enter = (node) => {
            const parts = ENTRANCE_FRAMES.map((frames) => {
                const animation = node.animate(frames, {
                    duration,
                    fill: 'backwards',
                });
                animation.pause();
                entrance.animations.push(animation);
                return animation;
            });
            node.setAttribute('data-km-entering', '');
            Promise.allSettled(parts.map((part) => part.finished))
                .then(() => node.removeAttribute('data-km-entering'));
            return parts;
        };
        const title = titleParts();
        title.forEach((part, rank) => enter(part).forEach((animation) => (
            animation.effect.updateTiming({ delay: step * rank })
        )));
        const blocks = new Map(bodyBlocks(title).map((block) => (
            [block, enter(block)]
        )));
        for (const block of blocks.keys()) {
            entrance.blocks.set(block, new Moment());
        }
        return {
            blocks,
            since: document.timeline.currentTime ?? 0,
            fold: Math.max(window.innerHeight, screenHeight()),
            hold: step * title.length,
            step,
            cardStep,
        };
    }

    function place({ blocks, since, fold, hold, step, cardStep }) {
        const clip = clipper(fold);
        const seen = Array.from(blocks.keys())
            .filter((block) => inView(block, clip));
        const slow = seen.findIndex((block) => loadingImages(block).length);
        const ready = slow < 0 ? seen : seen.slice(0, slow);
        const later = new Map();
        blocks.forEach((parts, block) => {
            if (ready.includes(block)) return;
            if (!seen.includes(block)) entrance.blocks.get(block).pass();
            if (aside(block, clip)) {
                parts.forEach((animation) => animation.cancel());
            } else {
                later.set(block, parts);
            }
        });
        let at = hold - step;
        const delays = new Map(ready.map((block) => {
            at += wait(block, step, cardStep);
            return [block, at];
        }));
        delays.forEach((delay, block) => blocks.get(block).forEach(
            (animation) => animation.effect.updateTiming({ delay }),
        ));
        const waiting = new Set([...later.values()].flat());
        entrance.animations = entrance.animations.filter((animation) => (
            animation.playState !== 'idle'
        ));
        document.querySelectorAll(TRACK).forEach(giveRoom);
        return {
            live: entrance.animations.filter((animation) => (
                !waiting.has(animation)
            )),
            delays,
            later,
            first: new Set(seen),
            since,
            from: at + (slow < 0 ? 0 : wait(seen[slow], step, cardStep)),
            step,
            cardStep,
        };
    }

    function reveal({ later, first, since, from, step, cardStep }) {
        entrance.later = later;
        const due = new Set();
        const asked = new Set();
        const held = new Set();
        let next = document.timeline.currentTime + from;
        const reach = () => window.innerHeight
            * (1 + ENTRANCE_MARGIN + ENTRANCE_LEAD * nearEnd());
        const ask = (block) => {
            if (asked.has(block)) return;
            asked.add(block);
            const images = loadingImages(block);
            if (!images.length) return;
            held.add(block);
            const waited = first.has(block)
                ? document.timeline.currentTime - since
                : 0;
            whenLoaded(images, waited).then(() => {
                held.delete(block);
                start(reach());
            });
        };
        const start = (bottom = Infinity) => {
            const now = document.timeline.currentTime;
            const queue = Array.from(due)
                .filter((block) => later.has(block))
                .map((block) => [block, block.getBoundingClientRect()])
                .filter(([, box]) => box.bottom >= 0 && box.top < bottom)
                .sort(([, a], [, b]) => a.top - b.top || a.left - b.left);
            queue.forEach(([block]) => ask(block));
            let at = null;
            let own = 0;
            for (const [block] of queue) {
                const gap = at === null ? 0 : wait(block, step, cardStep);
                own += gap;
                const delay = at === null
                    ? Math.max(0, next - now)
                    : Math.max(at, Math.min(
                        at + gap,
                        Math.max(own, ENTRANCE_LAG_MS),
                    ));
                if (held.has(block)) {
                    next = now + delay;
                    return;
                }
                at = delay;
                later.get(block).forEach((animation) => {
                    animation.effect.updateTiming({ delay });
                    animation.playbackRate = entrance.rate;
                    animation.startTime = now;
                });
                later.delete(block);
                due.delete(block);
                entrance.watch.unobserve(block);
                entrance.blocks.get(block).pass();
            }
            if (at !== null) next = now + at;
        };
        entrance.watch = new IntersectionObserver((entries) => {
            entries.forEach(({ isIntersecting, target }) => (
                isIntersecting ? due.add(target) : due.delete(target)
            ));
            start();
        }, { rootMargin: `0px 0px ${ENTRANCE_MARGIN * 100}% 0px` });
        later.forEach((parts, block) => entrance.watch.observe(block));
        window.addEventListener('scroll', rafThrottle(() => {
            const near = nearEnd();
            hasten(1 + ENTRANCE_HASTE * near);
            if (!later.size || !(near || due.size)) return;
            const bottom = reach();
            const clip = clipper(bottom);
            later.forEach((parts, block) => {
                if (inView(block, clip)) due.add(block);
            });
            start(bottom);
        }), { passive: true });
    }

    function nearEnd() {
        const room = root.scrollHeight - window.innerHeight;
        const end = Math.min(ENTRANCE_END * window.innerHeight, room);
        if (end <= 0) return 0;
        const near = clamp(1 - (room - window.scrollY) / end, 0, 1);
        return near * near * (3 - 2 * near);
    }

    function hasten(rate) {
        if (rate === entrance.rate) return;
        entrance.rate = rate;
        entrance.animations
            .filter((animation) => animation.playState === 'running')
            .forEach((animation) => animation.updatePlaybackRate(rate));
    }

    function play({ live, delays, ...rest }) {
        if (entrance.done.passed) return;
        reveal(rest);
        const now = document.timeline.currentTime;
        live.forEach((animation) => {
            animation.startTime = now;
        });
        delays.forEach((delay, block) => window.setTimeout(
            () => entrance.blocks.get(block).pass(),
            delay,
        ));
        entrance.started.pass();
        Promise.allSettled(live.map((animation) => animation.finished))
            .then(() => entrance.done.pass());
    }

    function afterEntrance(node, fn) {
        entrance.started.then(() => {
            let block = node;
            while (block && !entrance.blocks.has(block)) {
                block = block.parentElement;
            }
            return entrance.blocks.get(block)?.reached;
        }).then(() => fn(node));
    }

    function onVisible(nodes, fn, options) {
        const observer = new IntersectionObserver((entries) => {
            entries.filter((entry) => entry.isIntersecting)
                .forEach(({ target }) => {
                    observer.unobserve(target);
                    afterEntrance(target, fn);
                });
        }, options);
        nodes.forEach((node) => observer.observe(node));
    }

    function markVisible(block) {
        onVisible(
            document.querySelectorAll(`.${block}`),
            (part) => part.classList.add(`${block}--visible`),
            { threshold: 0.1 },
        );
    }

    function abandon(error) {
        entrance.animations.forEach((animation) => animation.cancel());
        entrance.finish();
        reportError(error);
    }

    function whenReady(fn) {
        const fonts = arrival() ? null : Promise.allSettled(
            ENTRANCE_FONTS.map((name) => document.fonts.load(
                `1em ${getComputedStyle(root).getPropertyValue(name)}`,
            )),
        );
        const cap = new Promise((resolve) => window.setTimeout(
            resolve,
            Math.max(0, ENTRANCE_CAP_MS - performance.now()),
        ));
        requestAnimationFrame(() => Promise.race([fonts, cap]).then(
            () => whenHanded(fn),
        ));
    }

    function whenHanded(fn) {
        const held = () => root.hasAttribute(HANDING);
        if (!held()) {
            fn();
            return;
        }
        const watch = new MutationObserver(() => {
            if (held()) return;
            watch.disconnect();
            fn();
        });
        watch.observe(root, { attributes: true, attributeFilter: [HANDING] });
    }

    function enterPage() {
        let staged = null;
        try {
            if (root.classList.contains(GATE[0]) && !entrance.done.passed
                && !reduced('entrance') && arrival() !== 'history') {
                staged = stage();
            }
        } catch (error) {
            abandon(error);
        } finally {
            root.classList.remove(...GATE);
        }
        if (!staged) {
            entrance.finish();
            return;
        }
        const guarded = (fn) => () => {
            try {
                fn();
            } catch (error) {
                abandon(error);
            }
        };
        window.addEventListener('beforeprint', entrance.finish, { once: true });
        whenReady(guarded(() => {
            if (entrance.done.passed) return;
            const placed = place(staged);
            requestAnimationFrame(guarded(() => play(placed)));
        }));
    }

    function initEntrance() {
        const entry = performance.getEntriesByType('navigation')[0];
        const loaded = entry ? entry.domContentLoadedEventStart > 0
            : document.readyState === 'complete';
        if (loaded) enterPage();
        else {
            document.addEventListener('DOMContentLoaded', enterPage, {
                once: true,
            });
        }
    }

    function shown(node, clip) {
        const box = node.getBoundingClientRect();
        const around = clip(node.parentElement);
        const [above, below, left, right] = around;
        const area = {
            top: Math.max(above, 0),
            right: Math.min(right, window.innerWidth),
            bottom: Math.min(below, window.innerHeight),
            left: Math.max(left, 0),
        };
        if (!(box.width || box.height)
            || box.right <= area.left || box.left >= area.right
            || box.bottom <= area.top || box.top >= area.bottom
            || getComputedStyle(node).visibility === 'hidden') return null;
        return {
            top: box.top,
            left: box.left,
            blur: getComputedStyle(node).getPropertyValue('--km-leave-blur'),
            cut: inset(node, around),
            edge: inset(node, [0, window.innerHeight, 0, window.innerWidth]),
        };
    }

    function leave(link, url, menu) {
        const card = link?.matches(CARD) ? link : null;
        const way = card ? 1 : -1;
        root.classList.toggle('km-document--rising', !card);
        root.classList.toggle('km-document--homing', !!link?.matches(LOGO));
        const clip = clipper(Infinity, -Infinity);
        const found = [
            ...entranceBlocks(document.querySelector('.km-page')),
            document.querySelector('.km-footer'),
        ].filter((node) => node && node !== card && flowing(node))
            .map((node) => ({ node, seen: shown(node, clip) }))
            .filter(({ seen }) => seen)
            .sort((a, b) => way * (a.seen.top - b.seen.top
                || a.seen.left - b.seen.left));
        const covered = Array.from(folds, ({ content }) => content);
        const parts = found.map(({ node, seen }, at) => ({
            node,
            name: `km-leave-${at}`,
            at,
            seen,
            under: covered.some((content) => content?.contains(node)),
        }));
        const own = card && shown(card, clip);
        if (own) {
            parts.push({
                node: card,
                name: 'km-leave-card',
                at: found.length,
                seen: own,
                under: false,
            });
        }
        const told = attempt(() => {
            sessionStorage.setItem(LEAVE_KEY, JSON.stringify({
                url,
                menu,
                blur: getComputedStyle(root)
                    .getPropertyValue('--km-leave-blur').trim(),
                parts: parts.map(({ name, at, under, seen }) => ({
                    name,
                    at,
                    under,
                    blur: seen.blur.trim(),
                    cut: seen.cut,
                    edge: seen.edge,
                })),
            }));
            return true;
        });
        if (!told) return [];
        Array.from(folds).forEach(({ content, dock }, index) => {
            if (!found.some(({ node }) => content?.contains(node))) return;
            dock?.style.setProperty('--km-leave-cover', `km-cover-${index}`);
        });
        parts.forEach(({ node, name }) => {
            node.style.viewTransitionName = name;
        });
        return parts.map(({ node }) => node);
    }

    function initLeave() {
        const content = document.querySelector('.km-layout__content');
        let picked = null;
        let named = [];
        document.addEventListener('click', (event) => {
            picked = event.target.closest?.('a[href]') ?? null;
        });
        window.addEventListener('pageswap', (event) => {
            const change = event.viewTransition;
            if (!change) return;
            if (event.activation?.navigationType === 'traverse') {
                change.ready.catch(() => {});
                change.skipTransition();
                return;
            }
            const url = event.activation?.entry?.url;
            const link = picked?.href === url ? picked : null;
            picked = null;
            const sidebar = document.querySelector('.km-sidebar--open');
            const menu = sidebar ?? Array.from(document.querySelectorAll(
                '.km-header__dropdown',
            )).find((list) => getComputedStyle(list).visibility !== 'hidden');
            const name = sidebar ? 'km-sidebar' : 'km-dropdown';
            named = leave(link, url, menu && name);
            if (menu) {
                menu.style.viewTransitionName = name;
                named.push(menu);
            }
            if (content) {
                const box = content.getBoundingClientRect();
                const top = Math.max(0, -box.top);
                const bottom = Math.max(0, box.bottom - window.innerHeight);
                content.style.clipPath = `inset(${top}px -100vmax `
                    + `${bottom}px -100vmax)`;
            }
            root.classList.add('km-document--leaving');
        });
        window.addEventListener('pageshow', (event) => {
            if (!event.persisted) return;
            root.classList.remove(
                'km-document--leaving',
                'km-document--rising',
                'km-document--homing',
            );
            content?.style.removeProperty('clip-path');
            named.forEach((node) => (
                node.style.removeProperty('view-transition-name')
            ));
            named = [];
        });
    }

    const fades = [];
    let fadeWatch = null;

    function fadeSpan({ scroller, axis }) {
        const across = axis === 'x';
        const room = across
            ? scroller.scrollWidth - scroller.clientWidth
            : scroller.scrollHeight - scroller.clientHeight;
        const at = Math.abs(across ? scroller.scrollLeft : scroller.scrollTop);
        return { room, at };
    }

    function fadeMark({ host }, { room, at }) {
        host.classList.toggle('km-fade--start', room > 1 && at > 1);
        host.classList.toggle('km-fade--end', room > 1 && at < room - 1);
    }

    function updateFades() {
        const spans = fades.map(fadeSpan);
        fades.forEach((item, index) => fadeMark(item, spans[index]));
    }

    const soonFades = rafThrottle(updateFades);

    function fade(scroller, axis, host = scroller) {
        if (!scroller) return;
        const item = { scroller, axis, host };
        host.classList.add('km-fade', `km-fade--${axis}`);
        fades.push(item);
        fadeMark(item, fadeSpan(item));
        if (!fadeWatch) {
            fadeWatch = new ResizeObserver(soonFades);
            window.addEventListener('resize', soonFades, { passive: true });
            document.addEventListener('km:fold', soonFades);
            document.fonts.ready.then(soonFades);
        }
        fadeWatch.observe(scroller);
        scroller.addEventListener('scroll', soonFades, { passive: true });
        calm(() => host.classList.add('km-fade--live'));
    }

    function reachable(scroller, scrolls, name) {
        const values = { tabindex: '0', role: 'group', 'aria-label': name };
        Object.entries(values).forEach(([key, value]) => (
            scrolls
                ? scroller.setAttribute(key, value)
                : scroller.removeAttribute(key)
        ));
    }

    function headerHeight() {
        const header = document.querySelector('.km-header');
        return header ? Math.ceil(header.getBoundingClientRect().height) : 0;
    }

    function decodeId(value) {
        return attempt(() => decodeURIComponent(value)) ?? value;
    }

    function layoutTop(element) {
        let top = 0;
        for (let node = element; node; node = node.offsetParent) {
            top += node.offsetTop;
        }
        return top;
    }

    function anchorTop(element) {
        const top = element.offsetParent
            ? layoutTop(element)
            : window.scrollY + element.getBoundingClientRect().top;
        const margin = parseFloat(getComputedStyle(element).scrollMarginTop);
        return Math.max(0, top - Math.max(headerHeight(), margin || 0));
    }

    let unsettle = () => {};

    function uncover(target) {
        target.dispatchEvent(new Event('km:uncover', { bubbles: true }));
    }

    function settleHash() {
        unsettle();
        if (location.hash.length <= 1) return;
        const target = document.getElementById(
            decodeId(location.hash.slice(1)),
        );
        if (!target) return;
        let stopped = false;
        const apply = () => {
            if (stopped) return;
            window.scrollTo({ top: anchorTop(target), behavior: 'instant' });
        };
        const watch = new ResizeObserver(() => requestAnimationFrame(apply));
        const stop = () => {
            stopped = true;
            watch.disconnect();
        };
        unsettle = stop;
        HASH_STOPS.forEach((type) => window.addEventListener(type, stop, {
            passive: true,
            once: true,
        }));
        requestAnimationFrame(() => {
            uncover(target);
            apply();
        });
        watch.observe(root);
        const finish = () => {
            apply();
            document.fonts.ready.then(apply);
            window.setTimeout(stop, HASH_SETTLE_MS);
        };
        if (document.readyState === 'complete') finish();
        else window.addEventListener('load', finish, { once: true });
    }

    function revisited() {
        const entry = performance.getEntriesByType('navigation')[0];
        return entry?.type === 'reload' || entry?.type === 'back_forward';
    }

    function focusTarget(target) {
        if (!target.matches(FOCUSABLE)) target.setAttribute('tabindex', '-1');
        target.focus({ preventScroll: true });
    }

    function initAnchors() {
        document.addEventListener('click', (event) => {
            const link = event.target.closest?.('a[href^="#"]');
            if (!link || event.defaultPrevented || isModifiedClick(event)) {
                return;
            }
            const href = link.getAttribute('href');
            const target = document.getElementById(decodeId(href.slice(1)));
            if (!target) return;
            event.preventDefault();
            unsettle();
            attempt(() => history.pushState(history.state, '', href));
            uncover(target);
            glideTo(anchorTop(target)).then((arrived) => {
                if (arrived && !target.contains(link)) focusTarget(target);
            });
        });
        if (!revisited()) settleHash();
    }

    const stirred = new Set();
    let stableProbe = null;

    function stirFolds() {
        stirred.forEach((fold) => fold.stir());
    }

    function lengthOf(value) {
        const number = parseFloat(value);
        return value.trim().endsWith('rem')
            ? number * parseFloat(getComputedStyle(root).fontSize)
            : number;
    }

    class Fold {
        constructor(host, part, settled) {
            this.host = host;
            this.part = part;
            this.settled = settled;
            this.content = host.querySelector(':scope > .km-fold__content');
            this.dock = host.querySelector(':scope > .km-fold__dock');
            this.button = this.dock?.querySelector('.km-fold__button');
            this.label = this.button?.querySelector('.km-fold__label');
            if (this.button) {
                this.content.id ||= `km-fold-${folds.size}`;
                this.button.setAttribute('aria-controls', this.content.id);
            }
            [host, this.content, this.dock].forEach((node) => opened.add(node));
            folds.add(this);
            this.awake = () => false;
            this.run = null;
            this.frame = 0;
            this.timer = 0;
            this.moved = 0;
            this.turn = 0;
            this.expanded = false;
            this.folded = host.classList.contains(FOLDED);
        }

        get still() {
            return reduced(this.part, this.host);
        }

        get moving() {
            return this.host.classList.contains(FOLDING);
        }

        get height() {
            return this.content.getBoundingClientRect().height;
        }

        get full() {
            const { classList } = this.host;
            const folded = classList.contains(FOLDED);
            this.content.style.maxHeight = '';
            classList.remove(FOLDED);
            const { height } = this;
            classList.toggle(FOLDED, folded);
            return height;
        }

        get room() {
            return parseFloat(this.token('room'));
        }

        set room(height) {
            this.host.style.setProperty('--km-fold-room', `${height}px`);
        }

        get view() {
            return window.visualViewport?.height || window.innerHeight;
        }

        get screen() {
            if (!stableProbe) {
                stableProbe = document.createElement('div');
                stableProbe.setAttribute('aria-hidden', 'true');
                stableProbe.style.cssText = 'position: absolute; top: 0; '
                    + 'width: 0; height: 100svh; visibility: hidden; '
                    + 'pointer-events: none;';
                document.body.append(stableProbe);
            }
            return stableProbe.offsetHeight || window.innerHeight;
        }

        token(name) {
            return getComputedStyle(this.host)
                .getPropertyValue(`--km-fold-${name}`);
        }

        get gap() {
            return lengthOf(this.token('dock'));
        }

        get tail() {
            return this.button.getBoundingClientRect().height + this.gap;
        }

        stop() {
            cancelAnimationFrame(this.frame);
            this.run?.cancel();
            this.run = null;
        }

        shut(folded) {
            this.host.classList.toggle(FOLDED, folded);
            if (folded === this.folded) return;
            this.folded = folded;
            document.dispatchEvent(new Event('km:fold'));
        }

        settle(open) {
            this.stop();
            if (open) entrance.show(this.content, this.view);
            this.host.classList.remove(FOLDING);
            this.shut(!open);
            this.settled(!open);
            this.content.style.maxHeight = '';
        }

        resize(open, from, to, frame) {
            this.stop();
            this.host.classList.toggle(FOLDED, !open);
            this.host.classList.add(FOLDING);
            const run = animateLength(
                this.content,
                'maxHeight',
                from,
                to,
                this.part,
            );
            this.run = run;
            const tick = () => {
                if (this.run !== run) return;
                frame();
                this.frame = requestAnimationFrame(tick);
            };
            if (frame) this.frame = requestAnimationFrame(tick);
            return run.finished.then(() => {
                if (this.run !== run) return;
                frame?.();
                this.settle(open);
            }, () => {});
        }

        open(from, to) {
            entrance.show(this.content, this.view);
            return this.resize(true, from, to);
        }

        close(to) {
            const box = this.content.getBoundingClientRect();
            const held = this.dock.getBoundingClientRect().top;
            const edge = Math.min(held, box.bottom);
            const top = window.scrollY + box.top;
            const from = Math.min(box.height, Math.max(to, edge - box.top));
            if (from - to < 1) {
                this.stop();
                this.host.classList.add(FOLDED);
                this.settle(false);
                return Promise.resolve();
            }
            return this.resize(false, from, to, () => {
                window.scrollTo({
                    top: Math.max(
                        0,
                        top + this.content.getBoundingClientRect().height
                            - edge,
                    ),
                    behavior: 'instant',
                });
                const drift = this.dock.getBoundingClientRect().top - held;
                if (Math.abs(drift) >= 0.5) {
                    window.scrollBy({ top: drift, behavior: 'instant' });
                }
            });
        }

        keep(folded) {
            const box = this.content.getBoundingClientRect();
            const top = window.scrollY + box.top;
            const target = Math.max(0, top + folded + this.tail - this.view);
            if (window.scrollY > target) glideTo(target);
        }

        mark(expanded) {
            this.expanded = expanded;
            this.turn += 1;
            this.button.setAttribute('aria-expanded', String(expanded));
            if (expanded) this.stir();
            else this.rest();
        }

        relabel() {
            const { kmLabelLess, kmLabelMore } = this.button.dataset;
            this.label.textContent = this.expanded ? kmLabelLess : kmLabelMore;
        }

        jump(expanded) {
            this.mark(expanded);
            this.settle(expanded);
            this.relabel();
        }

        toggle(expanded, animate = true) {
            if (expanded === this.expanded) return;
            const start = this.height;
            const folded = Math.min(start, this.room);
            this.stop();
            if (!animate || this.still) {
                if (!expanded) this.keep(folded);
                this.jump(expanded);
                return;
            }
            this.mark(expanded);
            const { turn } = this;
            const { top } = this.content.getBoundingClientRect();
            const shown = Math.max(start, this.view - top, this.view);
            const run = expanded
                ? this.open(start, Math.min(this.full, shown))
                : this.close(folded);
            run.then(() => {
                if (turn === this.turn) this.relabel();
            });
        }

        buries(node) {
            const element = node?.nodeType === Node.ELEMENT_NODE
                ? node
                : node?.parentElement;
            return !this.expanded && this.host.classList.contains(FOLDED)
                && this.content.contains(element ?? null)
                && element.getBoundingClientRect().bottom
                    > this.dock.getBoundingClientRect().top;
        }

        idle(awake) {
            this.awake = awake;
            if (!stirred.size) {
                FOLD_STIRS.forEach((type) => window.addEventListener(
                    type,
                    stirFolds,
                    { passive: true },
                ));
            }
            stirred.add(this);
        }

        rest() {
            window.clearTimeout(this.timer);
            this.timer = 0;
            this.dock.classList.remove(DOCK_IDLE);
        }

        doze() {
            this.timer = 0;
            if (!this.awake()) return;
            const hold = msOf(this.token('hold'));
            const quiet = performance.now() - this.moved;
            if (quiet < hold) {
                this.timer = window.setTimeout(() => this.doze(), hold - quiet);
                return;
            }
            if (this.button.matches(':hover, :focus-visible')) {
                this.timer = window.setTimeout(() => this.doze(), hold);
                return;
            }
            const riding = this.dock.getBoundingClientRect().bottom
                > this.view - this.gap - 1;
            if (riding) this.dock.classList.add(DOCK_IDLE);
        }

        stir() {
            if (!this.awake()) return;
            this.moved = performance.now();
            this.dock.classList.remove(DOCK_IDLE);
            if (!this.timer) {
                this.timer = window.setTimeout(
                    () => this.doze(),
                    msOf(this.token('hold')),
                );
            }
        }
    }

    function timeOf(variable, field, name) {
        const given = field?.dataset[`km${
            name.charAt(0).toUpperCase()}${name.slice(1)}`];
        if (given === undefined) return durationMs(variable);
        return variable.startsWith('--km-motion-')
            ? Number(given) / motionSpeed()
            : Number(given);
    }

    function pause(ms) {
        return new Promise((resolve) => window.setTimeout(resolve, ms));
    }

    function spoken(text) {
        return span('km-sr-only', text);
    }

    function countCurve(travel) {
        const last = Math.min(COUNT_LAST, travel * 0.4);
        const slow = (x) => (2 * last * (1 - x)) / (1 - COUNT_SLOW) ** 2;
        const run = (x) => {
            if (x < COUNT_START) {
                return Math.sin((x / COUNT_START) * (Math.PI / 2));
            }
            if (x < COUNT_BRAKE) return 1;
            if (x >= COUNT_SLOW) return 0;
            const at = (x - COUNT_BRAKE) / (COUNT_SLOW - COUNT_BRAKE);
            return 1 - at * at * (3 - 2 * at);
        };
        const rest = (x) => {
            if (x < COUNT_BRAKE) return 0;
            return x < COUNT_SLOW ? (1 - run(x)) * slow(COUNT_SLOW) : slow(x);
        };
        const places = Array.from({ length: COUNT_STEPS }, (_, i) => (
            (i + 0.5) / COUNT_STEPS
        ));
        const sum = (of) => places.reduce((all, x) => all + of(x), 0);
        const top = (travel * COUNT_STEPS - sum(rest)) / sum(run);
        const way = [0];
        places.forEach((x, i) => way.push(way[i] + run(x) * top + rest(x)));
        return (x) => {
            const at = clamp(x, 0, 1) * COUNT_STEPS;
            const low = Math.min(COUNT_STEPS - 1, Math.floor(at));
            return (way[low] + (way[low + 1] - way[low]) * (at - low))
                / way[COUNT_STEPS];
        };
    }

    function countPoints(of) {
        return Array.from(
            { length: COUNT_POINTS + 1 },
            (_, i) => of(i / COUNT_POINTS),
        );
    }

    function countEasing(curve) {
        const points = countPoints((x) => curve(x).toFixed(5));
        return `linear(${points.join(', ')})`;
    }

    function countPace(curve, travel, duration) {
        const step = 0.005;
        return (x) => {
            const low = Math.max(0, x - step);
            const high = Math.min(1, x + step);
            return (travel * (curve(high) - curve(low)))
                / ((high - low) * duration);
        };
    }

    function countTurns(duration) {
        for (let turns = COUNT_TURNS; turns > 0; turns -= 1) {
            const travel = 10 * turns + 9;
            const pace = countPace(countCurve(travel), travel, duration);
            const fastest = Math.max(...countPoints(pace));
            if (fastest * COUNT_FRAME_MS < 0.5) return turns;
        }
        return 0;
    }

    function countWheel(digit, index, turns, empty, width) {
        const box = span('km-count__digit');
        box.style.width = width;
        const reel = span('km-count__reel');
        const around = 10 * Math.min(index, turns);
        const travel = around + (digit || (index && !around ? 10 : 0));
        for (let i = 0; i <= travel; i += 1) {
            reel.append(span(
                'km-count__cell',
                empty && !i ? '\u00a0' : String(i % 10),
            ));
        }
        box.append(reel);
        return { box, reel, travel, empty };
    }

    function digitWidth(field) {
        const text = field.textContent;
        field.textContent = COUNT_DIGITS;
        const range = document.createRange();
        range.selectNodeContents(field);
        const { width } = range.getBoundingClientRect();
        field.textContent = text;
        const size = parseFloat(getComputedStyle(field).fontSize);
        return `${width / COUNT_DIGITS.length / size}em`;
    }

    async function runCount(field, text, wheels, duration) {
        const curve = countCurve(Math.max(1, wheels.at(-1).travel));
        const timing = { duration, easing: countEasing(curve), fill: 'both' };
        const moves = wheels.flatMap(({ box, reel, travel, empty }) => {
            const end = (travel / (travel + 1)) * 100;
            const pace = countPace(curve, travel, duration / 1000);
            const blurs = countPoints((x) => {
                const size = x < 1
                    ? (COUNT_BLUR_EM * pace(x)) / COUNT_FAST
                    : 0;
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

    function countUp(field, duration) {
        const text = field.textContent;
        const digits = text.replace(/\D/g, '');
        const turns = countTurns(duration);
        const least = text.includes('.') ? 2 : 1;
        const width = digitWidth(field);
        const wheels = span('km-count__wheels');
        wheels.setAttribute('aria-hidden', 'true');
        const all = [];
        for (const character of text) {
            if (/\d/.test(character)) {
                const index = all.length;
                const empty = digits.length - index > least;
                all.push(countWheel(
                    Number(character),
                    index,
                    turns,
                    empty,
                    width,
                ));
                wheels.append(all.at(-1).box);
            } else {
                wheels.append(span('', character));
            }
        }
        field.replaceChildren(spoken(text), wheels);
        return () => runCount(field, text, all, duration);
    }

    function blockOf(node) {
        let block = node.parentElement;
        while (/^(inline|contents)$/.test(getComputedStyle(block).display)) {
            block = block.parentElement;
        }
        return block;
    }

    function keepHeights(fields) {
        const blocks = new Map();
        fields.forEach((field) => {
            const block = blockOf(field);
            block.style.minHeight = '';
            blocks.set(block, [...(blocks.get(block) ?? []), field]);
        });
        for (const [block, inside] of blocks) {
            const still = inside.map((field) => field.textContent);
            const show = (field, word) => {
                field.textContent = `${word}\u2009`;
                return block.offsetHeight;
            };
            const words = inside.map((field) => (
                field.dataset.kmWords.split('|')
            ));
            const longest = words.map((each) => (
                each.reduce((a, b) => (b.length > a.length ? b : a))
            ));
            inside.forEach((field, at) => show(field, longest[at]));
            const heights = inside.flatMap((field, at) => {
                const found = words[at].map((word) => show(field, word));
                show(field, longest[at]);
                return found;
            });
            inside.forEach((field, at) => {
                field.textContent = still[at];
            });
            block.style.minHeight = `${Math.max(...heights)}px`;
        }
        return () => blocks.forEach((_, block) => {
            block.style.minHeight = '';
        });
    }

    function turn(field, { hold, open, begin, change }) {
        const still = field.textContent;
        const words = field.dataset.kmWords.split('|');
        const stop = new AbortController();
        const live = () => !stop.signal.aborted;
        let seen = false;
        let wake = null;
        const look = () => {
            if (seen && !document.hidden) wake?.();
        };
        const visible = () => new Promise((resolve) => {
            wake = resolve;
            look();
        });
        const watch = new IntersectionObserver((entries) => {
            seen = entries.at(-1).isIntersecting;
            look();
        });
        const run = async () => {
            await visible();
            if (live()) await begin?.(field, words[0], live);
            for (let at = 0; live(); at = (at + 1) % words.length) {
                const next = words[(at + 1) % words.length];
                await pause(hold(field));
                await visible();
                if (!live()) return;
                await change(field, words[at], next, live);
                if (live() && !open) field.textContent = next;
            }
        };
        open?.(field);
        watch.observe(field.parentElement);
        document.addEventListener(
            'visibilitychange',
            look,
            { signal: stop.signal },
        );
        afterEntrance(field, () => run().catch(reportError));
        return () => {
            stop.abort();
            watch.disconnect();
            field.textContent = still;
        };
    }

    function takeTurns(selector, role) {
        const fields = Array.from(document.querySelectorAll(selector));
        if (!fields.length) return;
        const quiet = window.matchMedia(
            '(prefers-reduced-motion: reduce), print',
        );
        let stops = [];
        let width = window.innerWidth;
        const start = () => {
            stops.forEach((stop) => stop());
            stops = [];
            if (quiet.matches || prefersReducedMotion()) return;
            const release = keepHeights(fields);
            stops = [
                ...fields.map((field) => turn(field, role)),
                release,
            ];
        };
        quiet.addEventListener('change', start);
        window.addEventListener('resize', rafThrottle(() => {
            if (window.innerWidth === width) return;
            width = window.innerWidth;
            start();
        }));
        start();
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
            let white = 0;
            for (let i = 0; i < data.length; i += 4) {
                if (data[i + 3] < 32) continue;
                opaque += 1;
                if (Math.max(data[i], data[i + 1], data[i + 2]) < 64) {
                    black += 1;
                } else if (Math.min(data[i], data[i + 1], data[i + 2]) > 191) {
                    white += 1;
                }
            }
            if (!opaque) return '';
            if (black / opaque >= SOLID_RATIO) return 'black';
            return white / opaque >= SOLID_RATIO ? 'white' : '';
        };

        const logos = document.querySelectorAll('.km-logo--single');
        const verdicts = new Map();
        const paint = () => {
            const hidden = isLightMode() ? 'white' : 'black';
            logos.forEach((image) => {
                const verdict = verdicts.get(image.currentSrc || image.src);
                image.classList.toggle('km-logo--invert', verdict === hidden);
            });
        };

        logos.forEach((image) => {
            const check = () => {
                const key = image.currentSrc || image.src;
                if (!verdicts.has(key)) {
                    verdicts.set(key, attempt(() => tone(image)) ?? '');
                }
                paint();
            };
            if (image.complete) check();
            else image.addEventListener('load', check, { once: true });
        });
        if (logos.length) document.addEventListener('km:colormode', paint);
    }

    /* Nav. */
    function initDropdowns() {
        const sections = document.querySelectorAll('.km-header__section');
        if (!sections.length) return;
        const { onPage } = window.Kamiki;

        let current = null;
        let release = null;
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

        const align = ({ section, trigger, list }) => {
            section.style.setProperty('--km-dropdown-shift', '0px');
            const inset = list.offsetLeft;
            const start = section.getBoundingClientRect().left + inset;
            const room = root.clientWidth - DROPDOWN_EDGE_PX;
            const left = Math.max(
                DROPDOWN_EDGE_PX - start,
                Math.min(0, room - start - list.offsetWidth),
            );
            section.style.setProperty('--km-dropdown-shift', `${left}px`);
            const middle = trigger.offsetLeft + trigger.offsetWidth / 2;
            section.style.setProperty(
                '--km-dropdown-origin',
                `${middle - inset - left}px`,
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
            window.clearTimeout(timer);
            if (!current) return;
            current.section.classList.remove('km-header__section--open');
            current.trigger.setAttribute('aria-expanded', 'false');
            current = null;
            document.removeEventListener('mousemove', track);
            release?.();
            trail.length = 0;
        };
        const show = (menu, hover = false) => {
            window.clearTimeout(timer);
            if (current === menu) return;
            hide();
            menu.section.classList.add('km-header__section--open');
            align(menu);
            menu.trigger.setAttribute('aria-expanded', 'true');
            current = menu;
            hovered = hover ? performance.now() : 0;
            document.addEventListener('mousemove', track, { passive: true });
            release = onPage(document, 'pointerdown', outside);
        };
        const toggle = (menu) => {
            if (current !== menu) show(menu);
            else if (performance.now() - hovered > DROPDOWN_PIN_MS) hide();
        };
        const later = (fn, delay) => {
            window.clearTimeout(timer);
            timer = window.setTimeout(fn, delay);
        };

        const dropdown = (section, trigger, list) => {
            const menu = { section, trigger, list };
            step(list);

            section.addEventListener('pointerenter', (event) => {
                if (!mouse(event)) return;
                if (current === menu) {
                    window.clearTimeout(timer);
                } else if (!current) {
                    later(() => show(menu, true), DROPDOWN_OPEN_DELAY_MS);
                } else {
                    const until = performance.now()
                        + DROPDOWN_SWITCH_DELAY_MS + DROPDOWN_AIM_MS;
                    const decide = () => {
                        if (aimed() && performance.now() < until) {
                            later(decide, DROPDOWN_AIM_STEP_MS);
                        } else show(menu, true);
                    };
                    later(decide, DROPDOWN_SWITCH_DELAY_MS);
                }
            }, { passive: true });
            section.addEventListener('pointerleave', (event) => {
                if (!mouse(event)) return;
                if (section.querySelector(':focus-visible')) return;
                const until = performance.now()
                    + DROPDOWN_CLOSE_DELAY_MS + DROPDOWN_AIM_MS;
                const decide = () => {
                    if (aimed() && performance.now() < until) {
                        later(decide, DROPDOWN_AIM_STEP_MS);
                    } else hide();
                };
                later(decide, DROPDOWN_CLOSE_DELAY_MS);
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

        sections.forEach((section) => {
            const list = section.querySelector(':scope > .km-header__dropdown');
            if (!list) return;
            dropdown(
                section,
                section.querySelector(':scope > [aria-controls]'),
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
        if (sidebar) fade(sidebar.querySelector('.km-sidebar__content'), 'y');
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
            if (!open || !link || isModifiedClick(event)) return;
            show(false);
            if (link.getAttribute('href') !== '#') return;
            event.preventDefault();
            glideTo(0);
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

        let drag = null;
        const dragging = (on) => {
            sidebar.classList.toggle('km-sidebar--dragging', on);
            backdrop?.classList.toggle('km-sidebar__backdrop--dragging', on);
        };
        const finishDrag = (close, from, width) => {
            const target = close ? width : 0;
            const duration = reduced('sidebar') ? 0 : Math.max(
                DRAG_FINISH_MIN_MS,
                motionMs('sidebar') * (Math.abs(target - from) / width),
            );
            const easing = motionEasing(duration);
            sidebar.style.visibility = 'visible';
            const frames = (key, a, b) => [
                { [key]: key === 'transform' ? `translateX(${a}px)` : a },
                { [key]: key === 'transform' ? `translateX(${b}px)` : b },
            ];
            const move = sidebar.animate(
                frames('transform', from, target),
                { duration, easing, fill: 'forwards' },
            );
            const dim = backdrop?.animate(
                frames('opacity', 1 - Math.min(1, from / width), close ? 0 : 1),
                { duration, easing, fill: 'forwards' },
            );
            const layers = [sidebar, backdrop].filter(Boolean);
            move.finished.then(() => {
                layers.forEach((layer) => {
                    layer.style.transition = 'none';
                });
                if (close) show(false);
                sidebar.style.visibility = '';
                dragging(false);
                if (backdrop) backdrop.style.opacity = '';
                move.cancel();
                dim?.cancel();
                requestAnimationFrame(() => layers.forEach((layer) => {
                    layer.style.transition = '';
                }));
            }).catch(() => {});
        };
        sidebar.addEventListener('pointerdown', (event) => {
            const secondary = event.pointerType === 'mouse'
                && event.button !== 0;
            if (!open || secondary) return;
            if (event.target.closest?.('input, textarea')) return;
            drag = {
                id: event.pointerId,
                x: event.clientX,
                y: event.clientY,
                live: false,
                offset: 0,
                samples: [[event.clientX, performance.now()]],
            };
        }, { passive: true });
        sidebar.addEventListener('pointermove', (event) => {
            if (!drag || event.pointerId !== drag.id) return;
            const across = event.clientX - drag.x;
            const down = event.clientY - drag.y;
            if (!drag.live) {
                if (Math.abs(down) > DRAG_START_PX
                    && Math.abs(down) > Math.abs(across)) {
                    drag = null;
                    return;
                }
                if (across < DRAG_START_PX
                    || across < Math.abs(down) * 1.2) return;
                drag.live = true;
                sidebar.setPointerCapture(event.pointerId);
                dragging(true);
            }
            drag.offset = Math.max(0, across - DRAG_START_PX);
            sidebar.style.transform = `translateX(${drag.offset}px)`;
            if (backdrop) {
                backdrop.style.opacity = String(
                    1 - Math.min(1, drag.offset / sidebar.offsetWidth),
                );
            }
            const now = performance.now();
            drag.samples.push([event.clientX, now]);
            while (drag.samples.length > 2
                && now - drag.samples[0][1] > DRAG_VELOCITY_WINDOW_MS) {
                drag.samples.shift();
            }
        });
        const letGo = (event) => {
            if (!drag || event.pointerId !== drag.id) return;
            const held = drag;
            drag = null;
            if (!held.live) return;
            const [from, began] = held.samples[0];
            const [to, ended] = held.samples[held.samples.length - 1];
            const speed = ended > began ? (to - from) / (ended - began) : 0;
            const width = sidebar.offsetWidth;
            const rest = held.offset + speed * DRAG_COAST_MS;
            sidebar.style.transform = '';
            finishDrag(
                event.type !== 'pointercancel'
                    && (rest > width * DRAG_CLOSE_SHARE
                        || speed > DRAG_FLICK_PX_PER_MS),
                held.offset,
                width,
            );
        };
        sidebar.addEventListener('pointerup', letGo);
        sidebar.addEventListener('pointercancel', letGo);
    }

    /* Colour modes. */
    function colorMode() {
        const mode = root.getAttribute('data-km-mode');
        return COLOR_MODES.includes(mode) ? mode : 'dark';
    }

    function initColorModes() {
        const group = document.querySelector('[data-km-color-modes]');
        const button = group?.querySelector('[data-km-color-cycle]');
        if (!button) return;
        const icons = Array.from(
            group.querySelectorAll('[data-km-color-mode]'),
        );
        const { paint } = window.Kamiki;

        const show = (mode) => {
            icons.forEach((icon) => {
                icon.hidden = icon.dataset.kmColorMode !== mode;
            });
            const chosen = icons.find((icon) => !icon.hidden);
            const label = chosen?.dataset.kmLabel ?? mode;
            const name = `${button.dataset.kmColorName}: ${label}`;
            button.setAttribute('aria-label', name);
            button.title = name;
        };

        const apply = (mode, still = true) => {
            const held = still
                && !root.classList.contains('km-document--recoloring');
            if (held) root.classList.add('km-document--recoloring');
            root.setAttribute('data-km-mode', mode);
            paint(mode);
            show(mode);
            document.dispatchEvent(new Event('km:colormode'));
            if (held) {
                requestAnimationFrame(() => requestAnimationFrame(() => (
                    root.classList.remove('km-document--recoloring')
                )));
            }
        };

        let turns = 0;
        const fadeTo = (mode) => {
            const round = ++turns;
            root.classList.add('km-document--fading');
            apply(mode, false);
            window.setTimeout(() => requestAnimationFrame(() => {
                if (round === turns) {
                    root.classList.remove('km-document--fading');
                }
            }), motionMs('recolor'));
        };

        const feather = (reach) => Math.round(clamp(
            reach * REVEAL_FEATHER_SHARE,
            REVEAL_FEATHER_MIN_PX,
            REVEAL_FEATHER_MAX_PX,
        ));
        const spread = (mode, event) => {
            if (reduced('reveal')) {
                fadeTo(mode);
                return;
            }
            if (!document.startViewTransition) {
                apply(mode);
                return;
            }
            const round = ++turns;
            const spot = button.getBoundingClientRect();
            const keyed = event.detail === 0;
            const x = keyed ? spot.left + spot.width / 2 : event.clientX;
            const y = keyed ? spot.top + spot.height / 2 : event.clientY;
            const reach = Math.hypot(
                Math.max(x, window.innerWidth - x),
                Math.max(y, window.innerHeight - y),
            );
            const soft = feather(reach);
            const across = 2 * (reach + soft);
            const total = motionMs('content') * REVEAL_STRETCH;
            const cut = motionWhen(
                total,
                1 - (soft * REVEAL_HIDDEN_SHARE) / (reach + soft / 2),
            );
            const end = soft + (across - soft) * motionCurve(total)(cut);
            root.style.setProperty('--km-reveal-feather', `${soft}px`);
            root.classList.add('km-document--revealing');
            const placeOf = (size, { left, top }) => (
                `0px 0px, ${x - left - size / 2}px ${y - top - size / 2}px`
            );
            const grow = (picture, box) => root.animate(
                {
                    maskSize: [
                        `100% 100%, ${soft}px ${soft}px`,
                        `100% 100%, ${end}px ${end}px`,
                    ],
                    maskPosition: [placeOf(soft, box), placeOf(end, box)],
                },
                {
                    duration: total * cut,
                    easing: motionEasing(total, cut),
                    fill: 'forwards',
                    pseudoElement: `::view-transition-${picture}`,
                },
            );
            const change = document.startViewTransition(() => apply(mode));
            change.ready.then(() => {
                grow('old(root)', { left: 0, top: 0 });
                const header = document.querySelector('.km-header__inner');
                if (!header) return;
                const { viewTransitionName } = getComputedStyle(header);
                if (viewTransitionName !== 'km-header') return;
                const box = header.getBoundingClientRect();
                grow('old(km-header)', box);
                grow('new(km-header)', box);
            }).catch(() => {});
            change.finished.catch(() => {}).finally(() => {
                if (round === turns) {
                    root.classList.remove('km-document--revealing');
                    root.style.removeProperty('--km-reveal-feather');
                }
            });
        };

        button.addEventListener('click', (event) => {
            const next = COLOR_MODES[
                (COLOR_MODES.indexOf(colorMode()) + 1) % COLOR_MODES.length
            ];
            spread(next, event);
            attempt(() => window.localStorage.setItem(COLOR_KEY, next));
        });

        window.addEventListener('storage', (event) => {
            if (event.key === COLOR_KEY
                && COLOR_MODES.includes(event.newValue)) {
                apply(event.newValue);
            }
        });

        show(colorMode());
    }

    function initDeviceScheme() {
        if (colorMode() !== 'system') return;
        window.matchMedia('(prefers-color-scheme: light)')
            .addEventListener('change', () => {
                if (colorMode() !== 'system') return;
                document.dispatchEvent(new Event('km:colormode'));
            });
    }

    /* Paper. A page prints in its light colours, then gets its mode back. */
    function initPaper() {
        let printing = false;
        let mode = null;
        window.addEventListener('beforeprint', () => {
            if (printing) return;
            printing = true;
            mode = root.getAttribute('data-km-mode');
            root.classList.add('km-document--recoloring');
            root.setAttribute('data-km-mode', 'light');
            document.dispatchEvent(new Event('km:colormode'));
        });
        window.addEventListener('afterprint', () => {
            if (!printing) return;
            printing = false;
            if (mode) root.setAttribute('data-km-mode', mode);
            else root.removeAttribute('data-km-mode');
            document.dispatchEvent(new Event('km:colormode'));
            root.classList.remove('km-document--recoloring');
        });
    }

    /* Strip. */
    class Strip {
        constructor(host) {
            this.host = host;
            this.track = host.querySelector('.km-strip__track');
            this.arrows = host.querySelectorAll('[data-km-strip-step]');
            this.aim = null;
            this.listen();
            const start = Number(host.dataset.kmStripStart) || 0;
            const { stops } = this;
            this.jump(stops[Math.min(start, stops.length - 1)] ?? 0);
            this.update();
            host.dataset.kmReady = '';
        }

        get cards() {
            return Array.from(this.track.children)
                .filter((card) => card.offsetWidth > 0);
        }

        get room() {
            return this.track.scrollWidth - this.track.clientWidth;
        }

        get stops() {
            const { room } = this;
            const first = this.track.firstElementChild?.offsetLeft;
            return this.cards.map((card) => (
                Math.min(card.offsetLeft - first, room)
            ));
        }

        get at() {
            return this.aim ?? this.track.scrollLeft;
        }

        get still() {
            return reduced('glide', this.track);
        }

        get name() {
            return this.host.getAttribute('aria-label')
                || document.getElementById(
                    this.host.getAttribute('aria-labelledby'),
                )?.textContent.trim() || '';
        }

        listen() {
            const { host, track, arrows } = this;
            arrows.forEach((arrow) => arrow.addEventListener('click', () => {
                if (arrow.getAttribute('aria-disabled') === 'true') return;
                this.step(Number(arrow.dataset.kmStripStep));
            }));
            track.addEventListener('keydown', (event) => {
                if (event.target !== track || event.altKey || event.ctrlKey
                    || event.metaKey || event.shiftKey) return;
                if (event.key === 'ArrowRight') this.step(1);
                else if (event.key === 'ArrowLeft') this.step(-1);
                else return;
                event.preventDefault();
            });
            track.addEventListener('focusin', ({ target }) => {
                if (target.matches(':focus-visible')) this.show(target);
            });
            host.addEventListener('km:uncover', ({ target }) => (
                this.show(target)
            ));
            const soon = rafThrottle(() => this.update());
            track.addEventListener('scroll', soon, { passive: true });
            new ResizeObserver(soon).observe(track);
            document.fonts.ready.then(() => this.update());
        }

        jump(left) {
            this.track.scrollTo({ left, behavior: 'instant' });
        }

        goTo(left) {
            this.aim = left;
            return glideAcross(this.track, left).then(() => {
                if (this.aim === left) this.aim = null;
            });
        }

        step(way) {
            const { at, room, stops } = this;
            return way > 0
                ? this.goTo(stops.find((stop) => stop > at + 1) ?? room)
                : this.goTo(stops.findLast((stop) => stop < at - 1) ?? 0);
        }

        show(node) {
            const { cards, stops, track } = this;
            const index = cards.findIndex((card) => card.contains(node));
            if (index < 0) return;
            const area = track.getBoundingClientRect();
            const box = cards[index].getBoundingClientRect();
            if (box.left < area.left - 1 || box.right > area.right + 1) {
                this.jump(stops[index]);
            }
        }

        update() {
            const { arrows, host, room, track } = this;
            const at = track.scrollLeft;
            const still = room <= 1;
            host.classList.toggle('km-strip--still', still);
            reachable(track, !still, this.name);
            arrows.forEach((arrow) => arrow.setAttribute(
                'aria-disabled',
                String(Number(arrow.dataset.kmStripStep) < 0
                    ? at <= 1
                    : at >= room - 1),
            ));
        }
    }

    const strips = new Map();

    function stripOf(host) {
        return strips.get(host);
    }

    function initStrips() {
        document.querySelectorAll('[data-km-strip]').forEach((host) => (
            strips.set(host, new Strip(host))
        ));
    }

    /* Table. */
    function initTables() {
        document.querySelectorAll('.km-table').forEach((box) => {
            const caption = box.querySelector(
                ':scope > table > caption > .caption-text',
            );
            const name = caption?.textContent.trim() || say('prose.table');
            const mark = () => reachable(
                box, box.scrollWidth > box.clientWidth + 1, name,
            );
            fade(box, 'x');
            new ResizeObserver(rafThrottle(mark)).observe(box);
            document.fonts.ready.then(mark);
        });
    }

    /* Code. */
    function initCodeBlocks() {
        document.querySelectorAll(
            '.highlight pre:not(.linenodiv *)',
        ).forEach((pre) => {
            const host = pre.closest('.code > div, .highlight');
            const caption = pre.closest('.literal-block-wrapper')
                ?.querySelector('.code-block-caption > .caption-text');
            const name = caption?.textContent.trim() || say('prose.code');
            const marked = pre.querySelector('.hll, .gi, .gd');
            const mark = () => {
                if (marked) {
                    pre.style.removeProperty('--km-code-width');
                    const { paddingLeft } = getComputedStyle(pre);
                    pre.style.setProperty(
                        '--km-code-width',
                        `${pre.scrollWidth - 2 * parseFloat(paddingLeft)}px`,
                    );
                }
                reachable(
                    pre,
                    pre.scrollWidth > pre.clientWidth + 1
                        || pre.scrollHeight > pre.clientHeight + 1,
                    name,
                );
            };
            host.classList.add('km-fade--code');
            fade(pre, 'x', host);
            new ResizeObserver(rafThrottle(mark)).observe(pre);
            document.fonts.ready.then(mark);
        });
    }

    window.Kamiki = {
        ...window.Kamiki,
        FOCUSABLE,
        Fold,
        anchorTop,
        announce,
        attempt,
        calm,
        clamp,
        copyText,
        countUp,
        decodeId,
        entrance,
        fade,
        flashTooltip,
        glideAcross,
        glideTo,
        headerHeight,
        holdPlace,
        isLightMode,
        isModifiedClick,
        launch,
        markVisible,
        motion: {
            ease: motionEasing,
            length: animateLength,
            ms: motionMs,
            time: timeOf,
            wait: pause,
        },
        onVisible,
        prefersReducedMotion,
        rafThrottle,
        say,
        settleHash,
        showCopied,
        span,
        spoken,
        stripOf,
        takeTurns,
        uncover,
    };
    [
        initAnnounce,
        markLoadedIcons,
        initHeaderHeight,
        initLogoInvert,
        initNavFit,
        initDropdowns,
        initSidebar,
        initColorModes,
        initDeviceScheme,
        initPaper,
        initStrips,
        initTables,
        initCodeBlocks,
        initAnchors,
        initEntrance,
        initLeave,
    ].forEach(launch);
})();
