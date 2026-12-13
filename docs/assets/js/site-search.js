/* Search over the whole site, in the browser. No server, nothing is sent.
   Index: /assets/data/search-en.json and search-pl.json, written by scripts/site_search.py.
   <input data-site-search="en|pl" data-into="id of the results box">. Opens its index on first focus. */
(function (root) {
    'use strict';

    function fold(s) {
        return String(s).toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }
    function words(s) { return fold(s).replace(/\.exe\b/g, '').split(/[^a-z0-9%+]+/).filter(Boolean); }

    /* Letters changed, missing, added or swapped; stops early above max. */
    function typos(a, b, max) {
        if (Math.abs(a.length - b.length) > max) return max + 1;
        var p2 = [], p = [], c, i, j, best;
        for (j = 0; j <= b.length; j++) p[j] = j;
        for (i = 1; i <= a.length; i++) {
            c = [i]; best = i;
            for (j = 1; j <= b.length; j++) {
                c[j] = Math.min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
                if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) c[j] = Math.min(c[j], p2[j - 2] + 1);
                best = Math.min(best, c[j]);
            }
            if (best > max) return max + 1;
            p2 = p; p = c;
        }
        return p[b.length];
    }

    /* How alike a typed word and a word of a page are, 0 to 1. */
    function alike(q, w) {
        if (q === w) return 1;
        if (q.length < 3 || /^\d+%?$/.test(q) || /^\d+%?$/.test(w)) return 0;
        if (w.indexOf(q) === 0) return q.length >= 4 ? 0.85 : 0.6;             /* still typing, or an ending */
        var n = 0, m = Math.min(q.length, w.length);
        while (n < m && q[n] === w[n]) n++;
        if (n >= 4 && n >= m - 1 && Math.abs(q.length - w.length) <= 4) return 0.8;        /* other ending: wentylator, wentylatory */
        if (n >= 5 && n >= 0.65 * Math.max(q.length, w.length)) return 0.65;
        if (q.length >= 5 && w.length >= 4) {
            var max = q.length >= 8 ? 2 : 1, d = typos(q, w, max);
            if (d <= max) return d === 1 ? (q.length >= 7 ? 0.75 : 0.6) : 0.5;
        }
        return 0;
    }

    function prepare(data) {
        var df = {}, N = data.pages.length;
        data.pages.forEach(function (p) {
            var f = {};
            [[p.x, 1.2], [p.d, 1.5], [p.k, 4], [p.t, 6]].forEach(function (x) {
                words(x[0]).forEach(function (w) { f[w] = Math.max(f[w] || 0, x[1]); });
            });
            p.f = f;
            Object.keys(f).forEach(function (w) { df[w] = (df[w] || 0) + 1; });
        });
        data.vocab = Object.keys(df);
        data.idf = function (w) { return Math.log(1 + N / (df[w] || 1)); };
        data.stopSet = {};
        data.stop.forEach(function (w) { data.stopSet[w] = 1; });
        data.sameOf = {};
        data.same.forEach(function (g) { g.forEach(function (w) { data.sameOf[w] = (data.sameOf[w] || []).concat(g); }); });
        data.ready = true;
    }

    /* Every word of the site that a typed word may stand for: {word: weight}. */
    function meanings(data, q) {
        var out = {}, best = 0;
        data.vocab.forEach(function (w) { var a = alike(q, w); if (a) { out[w] = a; best = Math.max(best, a); } });
        if (best >= 0.8) Object.keys(out).forEach(function (w) { if (out[w] < 0.65) delete out[w]; });   /* a real word needs no guessing */
        Object.keys(data.sameOf).forEach(function (w) {
            var a = alike(q, w);
            if (a < 0.6 || (best >= 0.8 && a < 0.8)) return;
            data.sameOf[w].forEach(function (s) { out[s] = Math.max(out[s] || 0, a * 0.7); });
        });
        return out;
    }

    /* guides first; pages about making games are for another reader, so they wait */
    var KIND = { g: 1, f: 0.85, a: 0.85, p: 1.2, b: 0.55, d: 0.55 };

    function find(data, query, limit) {
        if (!data.ready) prepare(data);
        var all = words(query), q = all.filter(function (w) { return w.length > 1 && !data.stopSet[w]; });
        var guessed = false, res = { pages: [], procs: [], guessed: false, empty: false };
        if (!q.length) q = all.filter(function (w) { return w.length > 2; });
        if (!q.length) return res;

        var maps = q.map(function (w) { return meanings(data, w); });
        var rows = data.pages.map(function (p) {
            var s = 0, hit = 0, sure = false;
            maps.forEach(function (m) {
                var top = 0, w, v;
                for (w in m) if (p.f[w] && (m[w] >= 0.7 || p.f[w] >= 4)) { v = m[w] * p.f[w] * data.idf(w); if (v > top) top = v; if (m[w] >= 0.6 && p.f[w] >= 4 || m[w] === 1 && maps.length === 1) sure = true; }
                if (top) { hit++; s += top; }
            });
            if (!sure) return [0, p];                     /* one odd word deep in the text is not an answer */
            return [s * Math.pow(hit / maps.length, 1.2) * (KIND[p.g] || 1), p];
        }).filter(function (r) { return r[0] > 0; });

        if (!rows.length) {                                                    /* nothing close: take the nearest word of the site */
            guessed = true;
            var near = null, score = 0;
            q.forEach(function (w) {
                if (w.length < 5) return;
                data.vocab.forEach(function (v) {
                    if (v.length < 3) return;
                    var max = Math.floor(0.45 * w.length), k = typos(w, v, max), d = k > max ? 0 : 1 - k / Math.max(w.length, v.length);
                    if (d > score) { score = d; near = v; }
                });
            });
            if (near && score >= 0.67) {
                res.near = near;
                rows = data.pages.filter(function (p) { return p.f[near]; }).map(function (p) { return [p.f[near] * (KIND[p.g] || 1), p]; });
            } else {
                res.empty = true;
            }
        }
        rows.sort(function (a, b) { return b[0] - a[0]; });
        res.guessed = guessed;
        res.pages = rows.filter(function (r) { return r[0] >= rows[0][0] * 0.22; }).slice(0, limit || 6).map(function (r) { return r[1]; });

        /* a process name leads to its card in the list */
        var exe = /\.exe\b/i.test(query);
        if (exe || all.length <= 2) {
            var name = fold(query).trim().replace(/\.exe$/, '');
            if (name.length >= 3) {
                res.procs = data.procs.map(function (p) {
                    var n = fold(p[0]).replace(/\.exe$/, '');
                    var s = n === name ? 3 : n.indexOf(name) === 0 && name.length >= 4 ? 2 : (exe || res.empty || guessed) && name.length >= 5 && typos(name, n, 2) <= 2 ? 1 : 0;
                    return [s, p];
                }).filter(function (r) { return r[0]; }).sort(function (a, b) { return b[0] - a[0]; });
                if (res.procs.length && res.procs[0][0] === 3) res.procs = res.procs.slice(0, 1);
                res.procs = res.procs.slice(0, 2).map(function (r) { return r[1]; });
                if (res.procs.length) { res.empty = false; if (guessed) { res.pages = []; } }
            }
        }
        return res;
    }

    if (typeof module !== 'undefined' && module.exports) { module.exports = { find: find }; return; }

    var T = {
        en: { none: 'Nothing on the site is close to that. Here is what people ask about most:', near: 'No exact match. Closest to', proc: 'Process', procd: 'What it does, how much CPU and RAM is normal.',
              all: 'All guides', allu: '/guides/', list: '/guides/windows-processes/', fail: 'The search could not load. All guides are here:' },
        pl: { none: 'Na stronie nie ma nic bliskiego. O to ludzie pytają najczęściej:', near: 'Nie ma dokładnie tego. Najbliżej jest', proc: 'Proces', procd: 'Co robi i ile procesora i RAM to normalnie.',
              all: 'Wszystkie poradniki', allu: '/guides/index_pl.html', list: '/guides/windows-processes/index_pl.html', fail: 'Wyszukiwarka się nie wczytała. Wszystkie poradniki są tutaj:' }
    };
    var POPULAR = ['why-is-my-ram-usage-so-high', 'why-is-my-disk-at-100-percent', 'why-are-my-pc-fans-so-loud', 'is-my-pc-healthy'];

    function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
    function row(u, t, d, c) {
        return '<a class="ssr__i" href="' + esc(u) + '"><span class="ssr__t"><b>' + esc(t) + '</b><small>' + esc(d) + '</small></span><em>' + esc(c) + '</em></a>';
    }

    document.querySelectorAll('input[data-site-search]').forEach(function (box) {
        var lang = box.getAttribute('data-site-search') === 'pl' ? 'pl' : 'en', t = T[lang];
        var out = document.getElementById(box.getAttribute('data-into')), data = null, loading = null;
        if (!out) return;

        function load() {
            loading = loading || fetch('/assets/data/search-' + lang + '.json?v=20261212').then(function (r) {
                if (!r.ok) throw new Error(r.status);
                return r.json();
            }).then(function (d) { data = d; });
            return loading;
        }
        function render() {
            var q = box.value.trim();
            if (q.length < 2 || !data) { out.innerHTML = ''; return; }
            var r = find(data, q, 5), h = '';
            if (r.empty) {
                h = '<p class="ssr__n">' + t.none + '</p>';
                r.pages = POPULAR.map(function (s) { return data.pages.filter(function (p) { return p.u.indexOf('/' + s + '/') > 0; })[0]; }).filter(Boolean);
            } else if (r.near && r.pages.length) {
                h = '<p class="ssr__n">' + t.near + ' <b>' + esc(r.near) + '</b>:</p>';
            }
            r.procs.forEach(function (p) { h += row(t.list + '#' + p[1], p[0] + (p[2] ? ', ' + p[2] : ''), t.procd, t.proc); });
            r.pages.forEach(function (p) { h += row(p.u, p.t, p.d, p.c); });
            if (h) h += '<a class="ssr__all" href="' + t.allu + '">' + t.all + ' \u2192</a>';
            out.innerHTML = h;
        }
        function run() {
            load().then(render, function () {
                loading = null;
                out.innerHTML = '<p class="ssr__n">' + t.fail + ' <a href="' + t.allu + '">' + t.all + '</a></p>';
            });
        }
        box.addEventListener('focus', function () { load().catch(function () { loading = null; }); });
        box.addEventListener('input', run);
        function open(e) {
            e.preventDefault();
            load().then(function () {
                render();
                var a = out.querySelector('.ssr__i');
                if (a && box.value.trim()) window.location.href = a.href;
            }, run);
        }
        if (box.form) box.form.addEventListener('submit', open);
        else box.addEventListener('keydown', function (e) { if (e.key === 'Enter') open(e); });

        var asked = new URLSearchParams(window.location.search).get('q');           /* /guides/?q=loud+fans */
        if (asked) { box.value = asked.slice(0, 120); run(); }
    });
})(this);
