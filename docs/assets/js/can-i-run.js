/* "Can I run it" on /features/can-i-run-it/. The same rules as
   hck_gpt/game_check.py judge(), without the processor. Everything is
   compared in the browser; the list is /assets/data/games.json. */
(function () {
    'use strict';
    var form = document.getElementById('cir');
    if (!form) return;
    var pl = form.dataset.lang === 'pl', el = function (id) { return document.getElementById(id); };
    var inGame = el('cir-game'), inGpu = el('cir-gpu'), inRam = el('cir-ram'), out = el('cir-out');
    var games = null, cards = null, loading = false;
    var T = pl ? {
        rec: 'Pójdzie, na zalecanych ustawieniach.', min: 'Pójdzie, ale na niższych ustawieniach.', low: 'Raczej nie pójdzie.',
        gpu: 'Karta', ram: 'RAM', disk: 'Dysk', ok: 'zalecane spełnione', mid: 'minimum spełnione', bad: 'poniżej minimum',
        weakGpu: ' Decyduje karta graficzna.', weakRam: ' Decyduje pamięć RAM.', nmin: 'minimum', nrec: 'zalecane', none: 'nie podano',
        soon: 'Ta gra jeszcze nie wyszła, wymagania mogą się zmienić.', need: 'Gra zajmuje około ', light: 'lekka gra, bez podanej karty',
        noGame: 'Tej gry nie ma na liście, więc nie zgaduję.', noGpu: 'Nie znam takiej karty. Wpisz sam numer, na przykład 4060.',
        fail: 'Nie udało się wczytać listy gier. Odśwież stronę.', int: 'wbudowana w procesor', lap: 'laptop', unknown: 'Za mało danych, żeby to ocenić.'
    } : {
        rec: 'It will run, on recommended settings.', min: 'It will run, on lower settings.', low: 'Probably not.',
        gpu: 'Card', ram: 'RAM', disk: 'Disk', ok: 'recommended met', mid: 'minimum met', bad: 'below the minimum',
        weakGpu: ' The graphics card decides.', weakRam: ' The memory decides.', nmin: 'minimum', nrec: 'recommended', none: 'not stated',
        soon: 'This game is not out yet, the requirements may change.', need: 'The game takes about ', light: 'a light game, no card named',
        noGame: 'This game is not in the list, so I will not guess.', noGpu: 'I do not know that card. Type only the number, for example 4060.',
        fail: 'The list of games could not be loaded. Refresh the page.', int: 'built into the processor', lap: 'laptop', unknown: 'Not enough data to judge it.'
    };
    var ROMAN = { ii: '2', iii: '3', iv: '4', v: '5', vi: '6', vii: '7', viii: '8', xiv: '14', xv: '15', xvi: '16' };
    function fold(s) {
        return s.toLowerCase().replace(/[®™©]/g, '').replace(/ł/g, 'l').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim()
            .split(' ').map(function (w) { return ROMAN[w] || w; }).join(' ');
    }
    function load() {
        if (games || loading) return;
        loading = true;
        fetch('/assets/data/games.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
            games = d.games.map(function (g) { return { name: g[0], rmin: g[1], rrec: g[2], need: g[3], good: g[4], tmin: g[5], trec: g[6], disk: g[7], id: g[8], soon: g[9] & 1, has: g[9] & 2, f: fold(g[0]), aka: g[10].split('|').filter(Boolean) }; });
            cards = d.cards.map(function (c) { var n = c[0].replace('{I}', T.int).replace('{L}', T.lap); return { name: n, p: c[1], f: fold(c[0].replace('{I}', '').replace('{L}', T.lap)) }; });
            fill('cir-games', games); fill('cir-cards', cards); show();
        }).catch(function () { loading = false; out.textContent = T.fail; });
    }
    function fill(id, list) {
        var box = el(id);
        list.forEach(function (x) { var o = document.createElement('option'); o.value = x.name; box.appendChild(o); });
    }
    function findGame(q) {
        q = fold(q);
        if (!q) return null;
        var i, best = null;
        for (i = 0; i < games.length; i++) if (games[i].f === q || games[i].aka.indexOf(q) >= 0) return games[i];
        if (q.length < 3) return null;
        for (i = 0; i < games.length; i++) if ((' ' + games[i].f).indexOf(' ' + q) >= 0 && (!best || games[i].f.length < best.f.length)) best = games[i];
        return best;
    }
    function findCard(q) {
        q = fold(q).replace(/\b(nvidia|amd|intel|geforce|radeon|graphics|gpu)\b/g, ' ').replace(/\b(rtx|gtx|gts|gt|rx|hd|uhd|arc)(?=\d)/g, '$1 ').replace(/(\d)(ti|xt|xtx|super)\b/g, '$1 $2').replace(/\s+/g, ' ').trim();
        if (!q) return null;
        var words = q.split(' '), best = null;
        cards.forEach(function (c) {
            var have = c.f.split(' ');
            if (words.every(function (w) { return have.indexOf(w) >= 0; }) && (!best || have.length < best.f.split(' ').length)) best = c;
        });
        return best;
    }
    function judge(g, ram, p) {
        var r = null, c = null;
        if (g.rmin || g.rrec) r = ram < g.rmin * .9 ? 'low' : ram >= (g.rrec || g.rmin) * .9 ? 'rec' : 'min';
        if (g.need || g.good) {
            c = g.need && p < g.need * .9 ? 'low' : g.good && p >= g.good * .93 ? 'rec' : 'min';
            if (!g.need && p < g.good * .4) c = 'low';
            if (!g.good && p >= g.need * 1.8) c = 'rec';
        } else if (g.has) c = p >= 30 ? 'rec' : 'min';
        var rank = { low: 0, min: 1, rec: 2 }, weak = c === null ? (r === null ? null : 'ram') : r === null || rank[c] <= rank[r] ? 'gpu' : 'ram';
        if (weak === null) return { v: 'unknown' };
        var v = weak === 'gpu' ? c : r;
        if (c === null && v !== 'low') return { v: 'unknown', ram: r, gpu: c };
        return { v: v, weak: weak, ram: r, gpu: c };
    }
    window.__cirJudge = judge;                        /* used by tests/test_site_can_i_run.py */
    function row(label, state, mine, lo, hi) {
        var d = document.createElement('div');
        d.className = 'cir-row s-' + state;
        var b = document.createElement('b'); b.textContent = label; d.appendChild(b);
        var m = document.createElement('span'); m.className = 'm'; m.textContent = mine + ' · ' + { rec: T.ok, min: T.mid, low: T.bad }[state]; d.appendChild(m);
        var n = document.createElement('span'); n.className = 'n'; n.textContent = T.nmin + ': ' + (lo || T.none) + ' · ' + T.nrec + ': ' + (hi || T.none); d.appendChild(n);
        return d;
    }
    function say(text, cls) { var p = document.createElement('p'); p.className = cls || 'cir-note'; p.textContent = text; return p; }
    function show() {
        out.textContent = '';
        if (!games || !inGame.value.trim()) return;
        var g = findGame(inGame.value), typing = document.activeElement === inGame;
        if (!g) { if (!typing || inGame.value.length > 5) out.appendChild(say(T.noGame)); return; }
        if (!inGpu.value.trim()) return;
        var c = findCard(inGpu.value), ram = +inRam.value;
        if (!c) { if (inGpu.value.length > 2) out.appendChild(say(T.noGpu)); return; }
        var j = judge(g, ram, c.p), gb = function (v) { return v ? v + ' GB' : ''; };
        if (j.v === 'unknown') { out.appendChild(say(g.name + ': ' + T.unknown)); return; }
        var h = say(g.name + ': ' + T[j.v] + (j.v === 'rec' ? '' : j.weak === 'gpu' ? T.weakGpu : T.weakRam), 'cir-v s-' + j.v);
        out.appendChild(h);
        if (j.gpu) out.appendChild(row(T.gpu, j.gpu, c.name, g.tmin || (g.trec ? '' : T.light), g.trec));
        if (j.ram) out.appendChild(row(T.ram, j.ram, ram + ' GB', gb(g.rmin), gb(g.rrec)));
        if (g.disk) out.appendChild(say(T.need + g.disk + ' GB.'));
        if (g.soon) out.appendChild(say(T.soon));
    }
    [inGame, inGpu].forEach(function (x) { x.addEventListener('focus', load); x.addEventListener('input', function () { load(); show(); }); x.addEventListener('change', show); });
    inRam.addEventListener('change', function () { load(); show(); });
})();
