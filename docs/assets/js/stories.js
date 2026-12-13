/* Stories on the home page: one after another with a loading bar, a click opens the whole text.
   The bar is a CSS animation and its end moves to the next story, so pausing the bar pauses everything. */
(function () {
    'use strict';
    var root = document.getElementById('stories');
    if (!root) return;
    var all = function (s) { return [].slice.call(root.querySelectorAll(s)); };
    var arts = all('.st-a'), tabs = all('.st-tabs button'), stage = root.querySelector('.st-stage'),
        strip = root.querySelector('.st-tabs'), no = root.querySelector('.st-no'), play = root.querySelector('.st-play');
    var n = arts.length, cur = 0, open = false, seen = false, hover = false;
    var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var paused = calm;                          /* with reduced motion nothing moves until asked */

    function state() {
        root.classList.toggle('is-still', paused || open);
        root.classList.toggle('is-wait', !seen || hover || document.hidden);
        play.textContent = play.getAttribute(paused ? 'data-play' : 'data-pause');
        play.hidden = open;
    }
    function keep() {                           /* the top of an open story stays on the screen */
        var top = stage.getBoundingClientRect().top, head = document.querySelector('.hdr');
        var h = head ? Math.max(0, head.getBoundingClientRect().bottom) : 0;
        if (top < h || top > window.innerHeight * 0.5) window.scrollBy({ top: top - h - 16, behavior: calm ? 'auto' : 'smooth' });
    }
    function show(i, byHand) {
        cur = (i + n) % n;
        arts.forEach(function (a, k) { a.classList.toggle('is-on', k === cur); });
        tabs.forEach(function (b, k) {
            b.classList.toggle('is-on', k === cur);
            b.setAttribute('aria-pressed', String(k === cur));
        });
        no.textContent = (cur + 1) + ' / ' + n;
        if (strip.scrollWidth > strip.clientWidth + 2) {    /* on a phone the names are one sliding row */
            var b = tabs[cur];
            strip.scrollTo({ left: b.offsetLeft - (strip.clientWidth - b.offsetWidth) / 2, behavior: calm ? 'auto' : 'smooth' });
        }
        if (byHand) keep();
    }
    function setOpen(v, i) {
        var go = function () { open = v; root.classList.toggle('is-open', v); show(i); state(); };
        if (v !== open && document.startViewTransition && !calm) {
            document.startViewTransition(go).finished.then(function () { if (v) keep(); });
        } else { go(); if (v) keep(); }
    }
    function close() { setOpen(false, cur); tabs[cur].focus({ preventScroll: true }); }

    tabs.forEach(function (b, i) {
        b.addEventListener('click', function () { if (open) show(i, true); else setOpen(true, i); });
        b.addEventListener('animationend', function () { if (i === cur && !open && !paused) show(cur + 1); });
    });
    arts.forEach(function (a, i) {
        a.querySelector('.st-open').addEventListener('click', function () { setOpen(true, i); });
        a.querySelector('.st-img').addEventListener('click', function () { if (!open) setOpen(true, i); });
    });
    root.querySelector('.prev').addEventListener('click', function () { show(cur - 1, true); });
    root.querySelector('.next').addEventListener('click', function () { show(cur + 1, true); });
    root.querySelector('.st-close').addEventListener('click', close);
    play.addEventListener('click', function () { paused = !paused; hover = false; state(); });
    document.addEventListener('keydown', function (e) {
        if (!open || !seen || /^(INPUT|TEXTAREA)$/.test(e.target.tagName) || e.altKey || e.ctrlKey || e.metaKey) return;
        if (e.key === 'ArrowRight') show(cur + 1, true);
        else if (e.key === 'ArrowLeft') show(cur - 1, true);
        else if (e.key === 'Escape') close();
    });
    root.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { hover = true; state(); } });
    root.addEventListener('pointerleave', function () { hover = false; state(); });

    var x = null, y = null;                     /* swipe on a phone */
    stage.addEventListener('touchstart', function (e) { x = e.touches[0].clientX; y = e.touches[0].clientY; }, { passive: true });
    stage.addEventListener('touchend', function (e) {
        if (x === null) return;
        var dx = e.changedTouches[0].clientX - x, dy = e.changedTouches[0].clientY - y;
        x = null;
        if (Math.abs(dx) > 50 && Math.abs(dx) > 2 * Math.abs(dy)) show(cur + (dx < 0 ? 1 : -1));
    }, { passive: true });

    function fromHash() {                       /* a link to one story, for example /#story-cleanup */
        for (var i = 0; i < n; i++) if (location.hash === '#' + arts[i].id) { setOpen(true, i); return; }
    }
    document.addEventListener('visibilitychange', state);
    window.addEventListener('hashchange', fromHash);
    if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (e) { seen = e[0].isIntersecting; state(); }, { threshold: 0.3 }).observe(stage);
    } else { seen = true; }
    state();
    fromHash();
})();
