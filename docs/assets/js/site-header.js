/* Site header behaviour. Markup: scripts/site_header.py, looks: site-header.css.
   Hides while you read down, comes back when you scroll up, opens the menu on small screens. */
(function () {
    'use strict';
    var h = document.getElementById('siteHeader');
    if (!h) return;

    var lastY = window.scrollY, ticking = false;
    function hide(on) {
        h.classList.toggle('is-hidden', on);
        document.documentElement.classList.toggle('hdr-off', on);   /* sticky bars on the page follow */
    }
    function onScroll() {
        var y = window.scrollY;
        ticking = false;
        if (h.classList.contains('is-open')) { lastY = y; return; }
        hide(y > lastY && y > 120);
        h.classList.toggle('is-slim', y > 60);
        lastY = y;
    }
    window.addEventListener('scroll', function () {
        if (!ticking) { ticking = true; window.requestAnimationFrame(onScroll); }
    }, { passive: true });

    var burger = h.querySelector('.hdr__burger');
    function setOpen(open) {
        h.classList.toggle('is-open', open);
        burger.setAttribute('aria-expanded', String(open));
        burger.setAttribute('aria-label', burger.getAttribute(open ? 'data-close' : 'data-open'));
    }
    if (burger) {
        burger.addEventListener('click', function () { setOpen(!h.classList.contains('is-open')); });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && h.classList.contains('is-open')) { setOpen(false); burger.focus(); }
        });
        document.addEventListener('click', function (e) {
            if (h.classList.contains('is-open') && !h.contains(e.target)) setOpen(false);
        });
        h.querySelector('.hdr__menu').addEventListener('click', function (e) {
            if (e.target.closest('a')) setOpen(false);      /* also covers links to a place on this page */
        });
    }

    /* keyboard: a focused link must never sit in a hidden header */
    h.addEventListener('focusin', function () { hide(false); });

    h.querySelectorAll('.hdr__lang a[data-lang]').forEach(function (a) {
        a.addEventListener('click', function () {
            try { localStorage.setItem('pcw_lang', a.getAttribute('data-lang')); } catch (e) {}
        });
    });
})();
