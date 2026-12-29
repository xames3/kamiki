/*
Kamiki Byline
=============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 29 December 2026
Last updated on: 29 December 2026

The copy button, the room of the row and the backdrop. The first picture comes
in with the byline, then each picture zooms and fades into the next one. The
first picture is always first, and the others are in a random order. When a
link opens another page of the site, the old page keeps its picture in
sessionStorage. The new page shows that picture in the same place until its text
is in. Then the old picture goes, and the picture of the new page comes in. With
less motion, the page has one still picture.
*/

(() => {
    'use strict';

    const root = document.documentElement;
    const NAME = 'km-byline';
    const BACKDROP = '.km-byline__backdrop';
    const PICTURE = '.km-byline__picture:last-child';
    const FRESH_MS = 10000;
    const TIGHT = 'km-byline--tight';
    const CROSSING = {
        easing: 'cubic-bezier(0.42, 0, 0.58, 1)',
        fill: 'both',
    };
    const {
        attempt,
        copyText,
        entrance,
        flashTooltip,
        launch,
        motion,
        onVisible,
        prefersReducedMotion,
        rafThrottle,
        say,
    } = window.Kamiki;

    function initCopy() {
        const button = document.querySelector('.km-byline__copy');
        button?.addEventListener('click', () => {
            const page = document.querySelector('link[rel="canonical"]')?.href
                || window.location.href.split('#')[0];
            copyText(page).then((copied) => flashTooltip(
                button,
                say(copied ? 'byline.copied' : 'byline.failed'),
            ));
        });
    }

    function initRoom() {
        const byline = document.querySelector('.km-byline');
        if (!byline?.querySelector('.km-byline__language')) return;
        const middle = (part) => {
            const box = part.getBoundingClientRect();
            return box.top + box.height / 2;
        };
        const fit = () => {
            byline.classList.remove(TIGHT);
            const middles = Array.from(byline.children)
                .filter((part) => part.getClientRects().length)
                .map(middle);
            const wraps = Math.max(...middles) - Math.min(...middles) > 12;
            byline.classList.toggle(TIGHT, wraps);
        };
        const watch = new ResizeObserver(rafThrottle(fit));
        [byline, ...byline.children].forEach((part) => watch.observe(part));
        fit();
    }

    function build() {
        const box = document.createElement('div');
        box.className = 'km-byline__backdrop';
        box.setAttribute('aria-hidden', 'true');
        const edge = document.createElement('div');
        edge.className = 'km-byline__edge';
        box.append(edge);
        return box;
    }

    function load(url) {
        const picture = new Image();
        picture.className = 'km-byline__picture';
        picture.alt = '';
        picture.src = url;
        return picture.decode().then(() => picture, () => null);
    }

    function fade(node, from, to, duration) {
        return node.animate(
            { opacity: [from, to] },
            { ...CROSSING, duration },
        ).finished.catch(() => {});
    }

    function zoom(picture, duration) {
        picture.animate({ scale: ['1', '1.1'] }, {
            duration,
            easing: getComputedStyle(root).getPropertyValue('--km-byline-ease'),
            fill: 'both',
        });
    }

    function shuffled(list) {
        return list.map((item) => [Math.random(), item])
            .sort(([a], [b]) => a - b)
            .map(([, item]) => item);
    }

    function seen() {
        return new Promise((resolve) => {
            if (!document.hidden) resolve();
            else {
                document.addEventListener('visibilitychange', resolve, {
                    once: true,
                });
            }
        });
    }

    async function change(edge, urls, times) {
        const next = [...urls.slice(1), urls[0]];
        await motion.wait(times.shown);
        while (next.length > 1) {
            const url = next.shift();
            const [picture] = await Promise.all([load(url), seen()]);
            if (!picture) continue;
            next.push(url);
            const last = edge.lastElementChild;
            edge.append(picture);
            zoom(picture, times.shown + times.fade * 2);
            fade(picture, 0, 1, times.fade);
            fade(last, 1, 0, times.fade).then(() => last.remove());
            await motion.wait(times.shown + times.fade);
        }
    }

    async function show(byline, main, urls, rise) {
        const [first, ...others] = urls;
        const picture = await load(first);
        if (!picture) return;
        const box = build();
        box.firstElementChild.append(picture);
        main.append(box);
        if (rise === 0) return;
        const times = {
            shown: motion.ms('byline-shown', byline),
            fade: motion.ms('byline-fade', byline),
        };
        fade(box, 0, getComputedStyle(box).opacity, rise);
        zoom(picture, times.shown + times.fade);
        if (others.length) {
            change(box.firstElementChild, [first, ...shuffled(others)], times);
        }
    }

    function carried() {
        const entry = performance.getEntriesByType('navigation')[0];
        return attempt(() => {
            const found = JSON.parse(sessionStorage.getItem(NAME));
            sessionStorage.removeItem(NAME);
            return entry?.type === 'navigate' && !prefersReducedMotion()
                && found?.url === window.location.href
                && Date.now() - found.at < FRESH_MS ? found : null;
        }) ?? null;
    }

    async function keep(main, { url, scale, place }) {
        const box = build();
        const home = main.getBoundingClientRect();
        Object.assign(box.style, {
            top: `${place.top - home.top}px`,
            left: `${place.left - home.left}px`,
            width: `${place.width}px`,
            height: `${place.height}px`,
            margin: '0',
        });
        main.append(box);
        const picture = await load(url);
        if (!picture) {
            box.remove();
            return null;
        }
        picture.style.scale = scale;
        box.firstElementChild.append(picture);
        return box;
    }

    function initCarry() {
        let named = null;
        window.addEventListener('pageswap', (event) => {
            const { activation, viewTransition } = event;
            const box = Array.from(document.querySelectorAll(BACKDROP)).at(-1);
            const picture = box?.querySelector(PICTURE);
            const url = activation?.entry?.url;
            if (!viewTransition || !picture || !url || url.includes('#')
                || activation.navigationType === 'traverse') return;
            const { top, left, width, height } = box.getBoundingClientRect();
            if (top + height <= 0 || top >= window.innerHeight) return;
            const told = attempt(() => {
                sessionStorage.setItem(NAME, JSON.stringify({
                    url,
                    at: Date.now(),
                    picture: picture.src,
                    scale: getComputedStyle(picture).scale,
                    place: { top, left, width, height },
                }));
                return true;
            });
            if (!told) return;
            named = box;
            named.style.viewTransitionName = NAME;
        });
        window.addEventListener('pageshow', (event) => {
            if (event.persisted) {
                named?.style.removeProperty('view-transition-name');
            }
        });
    }

    function initBackdrop() {
        const main = document.querySelector('#km-content');
        const byline = document.querySelector('.km-byline[data-km-backdrop]');
        const old = carried();
        const urls = byline?.dataset.kmBackdrop.split(' ');
        const still = prefersReducedMotion()
            || byline?.matches('.km-motion--reduced');
        const enter = (time) => byline && show(
            byline,
            main,
            urls,
            still ? 0 : motion.ms(time, byline),
        );
        if (!main) return;
        if (old) {
            const node = byline ?? main;
            const kept = keep(main, { ...old, url: old.picture });
            entrance.done
                .then(() => motion.wait(motion.ms('byline-rest', node)))
                .then(() => kept)
                .then((box) => {
                    enter('byline-fade');
                    if (!box) return;
                    if (still) {
                        box.remove();
                        return;
                    }
                    fade(
                        box,
                        getComputedStyle(box).opacity,
                        0,
                        motion.ms('byline-fade', node),
                    ).then(() => box.remove());
                });
        } else if (still) {
            enter();
        } else if (root.getAttribute('data-km-arrival') === 'link') {
            entrance.done.then(() => enter('byline-fade'));
        } else if (byline) {
            onVisible([byline], () => enter('byline-rise'));
        }
    }

    [initCopy, initRoom, initCarry, initBackdrop].forEach(launch);
})();
