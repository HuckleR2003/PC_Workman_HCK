/* The show on the home page. One clip plays, then the next window comes forward. */
(function () {
    'use strict';
    var root = document.getElementById('tour');
    if (!root) return;
    var wins = [].slice.call(root.querySelectorAll('.tour__win'));
    var caps = [].slice.call(root.querySelectorAll('.tour__cap > div'));
    var tabs = [].slice.call(root.querySelectorAll('.tour__tabs button'));
    var play = root.querySelector('.tour__play');
    var n = wins.length, cur = 0, inView = false;
    var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches ||
               !!(navigator.connection && navigator.connection.saveData);
    var paused = calm;                          /* with reduced motion nothing moves until asked */

    function video(i) { return wins[i].querySelector('video'); }
    function load(i) {
        var v = video(i);
        if (v.hasAttribute('data-poster')) { v.poster = v.getAttribute('data-poster'); v.removeAttribute('data-poster'); }
        if (!v.src) { v.src = v.getAttribute('data-src'); v.preload = 'auto'; }
        return v;
    }
    function label() {
        root.classList.toggle('is-paused', paused);
        play.setAttribute('aria-label', play.getAttribute(paused ? 'data-play' : 'data-pause'));
    }
    function run() {
        if (paused || !inView || document.hidden) { video(cur).pause(); return; }
        var p = load(cur).play();
        if (p && p.catch) p.catch(function (e) { if (e && e.name === 'NotAllowedError') { paused = true; label(); } });
        load((cur + 1) % n);                    /* the next one is ready before it is needed */
    }
    function show(i) {
        var old = cur;
        cur = (i + n) % n;
        wins.forEach(function (w, k) {
            w.classList.remove('is-on', 'is-next', 'is-out');
            if (k === cur) w.classList.add('is-on');
            else if (k === old) w.classList.add('is-out');
            else if (k === (cur + 1) % n) w.classList.add('is-next');
            if (k !== cur) { video(k).pause(); }
        });
        window.setTimeout(function () {         /* after it has left, the old window goes to the back of the deck */
            if (old === cur) return;
            wins[old].classList.remove('is-out');
            if (old === (cur + 1) % n) wins[old].classList.add('is-next');
        }, 650);
        caps.forEach(function (c, k) { c.classList.toggle('is-on', k === cur); });
        tabs.forEach(function (b, k) {
            b.classList.toggle('is-on', k === cur);
            b.classList.toggle('is-seen', k < cur);
            b.setAttribute('aria-pressed', String(k === cur));
            b.style.setProperty('--p', 0);
        });
        var v = load(cur);
        try { v.currentTime = 0; } catch (e) {}
        run();
    }

    wins.forEach(function (w, i) {
        var v = video(i);
        v.addEventListener('ended', function () {
            if (i !== cur) return;
            window.setTimeout(function () { if (i === cur && !paused) show(cur + 1); }, 700);   /* a moment on the last frame */
        });
        v.addEventListener('error', function () { if (i === cur && !paused && v.src) window.setTimeout(function () { if (i === cur) show(cur + 1); }, 2500); });
    });
    (function tick() {
        var v = video(cur);
        if (v.duration) tabs[cur].style.setProperty('--p', Math.min(1, v.currentTime / v.duration).toFixed(3));
        window.requestAnimationFrame(tick);
    })();
    tabs.forEach(function (b, i) { b.addEventListener('click', function () { paused = false; label(); show(i); }); });
    play.addEventListener('click', function () {
        paused = !paused; label();
        if (!paused && video(cur).ended) show(cur + 1); else run();
    });
    document.addEventListener('visibilitychange', run);
    if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (e) { inView = e[0].isIntersecting; run(); }, { threshold: 0.25 }).observe(root.querySelector('.tour__deck'));
    } else { inView = true; run(); }
    label();
})();
