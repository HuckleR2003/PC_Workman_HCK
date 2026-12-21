/* "Is my temperature normal" on /guides/is-my-temperature-normal/. The numbers are in the page
   (#tmp-data, from scripts/answer_pages_text.py). Nothing is sent and nothing is stored. */
(function () {
    'use strict';
    var box = document.getElementById('tmp');
    if (!box) return;
    var el = function (id) { return document.getElementById(id); }, pl = box.dataset.lang === 'pl';
    var D = JSON.parse(el('tmp-data').textContent), part = el('tmp-part'), model = el('tmp-model'), kind = el('tmp-kind'), work = el('tmp-work'), inp = el('tmp-t'), out = el('tmp-out');
    var G = { cpu: '/guides/normal-cpu-temperature/', gpu: '/guides/gpu-dying-or-driver/', ssd: '/guides/is-my-ssd-dying-drive-health/' };
    var T = pl ? {
        ask: 'Wpisz temperaturę, a tu pojawi się odpowiedź.', limit: 'limit ', usual: 'Zwykle przy tej pracy: ', to: ' do ', left: 'Do limitu producenta zostaje ', over: 'Limit producenta: ',
        cool: 'Chłodno. Nic nie trzeba robić.', ok: 'Normalna.', warm: 'Trochę ciepło jak na tę pracę.', hot: 'Za gorąco jak na tę pracę.', max: 'Na granicy. Część sama zwalnia.', odd: 'To wygląda na zły odczyt, nie na gorącą część.',
        oddMore: 'Tyle nie pokazuje sprawna część w działającym komputerze. Sprawdź innym programem albo innym czujnikiem.',
        guess: ' Modelu nie ma na liście, więc limit jest ostrożnym założeniem.',
        okMore: 'Zapisz tę liczbę. Za pół roku w tej samej grze albo pracy powinna być prawie taka sama.',
        idle: 'Przy pustym pulpicie to znaczy, że coś pracuje w tle albo chłodzenie słabnie. Otwórz Menedżera zadań i zobacz, kto jest na górze.',
        warmMore: 'To nie awaria. Jeśli kiedyś było mniej przy tym samym, zacznij od kurzu i przepływu powietrza.',
        hotMore: { cpu: 'Sprawdź, czy wentylator procesora się kręci i czy nie ma kurzu, potem pastę.', gpu: 'Wyczyść kartę i filtry, zobacz, czy wentylatory karty się kręcą, i ustaw limit klatek.', ssd: 'Dysk NVMe potrzebuje radiatora albo powietrza. Sprawdź, czy radiator jest na miejscu i czy zdjęto z niego folię.' },
        full: 'Przy długim pełnym obciążeniu niektóre procesory dochodzą do limitu celowo. Ważne, czy zegar nie spada poniżej bazowego.',
        go: { cpu: 'Procesor: 20 kroków, od najprostszego', gpu: 'Karta graficzna: 20 kroków, od najprostszego', ssd: 'Dysk: jak sprawdzić jego stan' }
    } : {
        ask: 'Type a temperature and the answer appears here.', limit: 'limit ', usual: 'Usual for this work: ', to: ' to ', left: 'Room left to the maker\'s limit: ', over: 'The maker\'s limit: ',
        cool: 'Cool. Nothing to do.', ok: 'Normal.', warm: 'A bit warm for this work.', hot: 'Too hot for this work.', max: 'At the limit. The part slows itself down.', odd: 'This looks like a wrong reading, not a hot part.',
        oddMore: 'A working part in a running PC does not show that. Check with another program or another sensor.',
        guess: ' Your model is not on the list, so the limit is a careful assumption.',
        okMore: 'Write this number down. In half a year it should be almost the same in the same game or work.',
        idle: 'On an empty desktop this means that something works in the background or the cooling is getting weak. Open Task Manager and see who is on top.',
        warmMore: 'This is not a failure. If it used to be lower with the same work, start with dust and air flow.',
        hotMore: { cpu: 'Check that the processor fan turns and that there is no dust, then the paste.', gpu: 'Clean the card and the filters, see that its fans turn, and set a frame limit.', ssd: 'An NVMe drive needs a heatsink or some air. Check that the heatsink is in place and its film was taken off.' },
        full: 'In a long full load some processors go up to the limit on purpose. What matters is whether the clock falls below its base speed.',
        go: { cpu: 'Processor: 20 steps, the easiest first', gpu: 'Graphics card: 20 steps, the easiest first', ssd: 'Drive: how to check its health' }
    };
    function p(text, cls) { var x = document.createElement('p'); x.textContent = text; if (cls) x.className = cls; return x; }
    function models() {
        model.textContent = '';
        D.limit[part.value].forEach(function (m) { var o = document.createElement('option'); o.value = m[0]; o.textContent = m[1]; model.appendChild(o); });
        if (part.value !== 'ssd') model.value = '?';
        show();
    }
    function judge(t, lo, hi, max) {
        if (t < 10 || t > 115) return 'odd';
        if (t >= max) return 'max';
        if (t < lo) return 'cool';
        if (t <= hi) return 'ok';
        return t > hi + 10 || t > max - 4 ? 'hot' : 'warm';
    }
    function bar(t, lo, hi, max) {
        var b = document.createElement('div'), at = function (x) { return Math.max(1, Math.min(99, (x - 20) / 90 * 100)) + '%'; };
        b.className = 'tmp-bar'; b.setAttribute('aria-hidden', 'true');
        [['i'], ['u'], ['b'], ['span', 'lo', lo + '°', lo], ['span', 'hi', hi + '°', hi], ['span', 'mx', T.limit + max + '°', max]].forEach(function (d) {
            var x = document.createElement(d[0]); b.appendChild(x);
            if (d[1]) { x.className = d[1]; x.textContent = d[2]; x.style.left = at(d[3]); }
            if (d[0] === 'i') { x.style.left = at(lo); x.style.width = 'calc(' + at(hi) + ' - ' + at(lo) + ')'; }
            if (d[0] === 'u') x.style.left = at(max);
            if (d[0] === 'b') x.style.left = at(t);
        });
        return b;
    }
    function show() {
        out.textContent = ''; out.className = 'tmp-out';
        var t = parseFloat(inp.value);
        if (isNaN(t)) { out.appendChild(p(T.ask)); return; }
        var k = part.value, w = work.value, r = D.range[k][w], add = kind.value === 'l' ? D.laptop[k] : [0, 0];
        var m = D.limit[k].filter(function (x) { return x[0] === model.value; })[0], max = m[2], lo = r[0] + add[0], hi = Math.min(r[1] + add[1], max - 6), v = judge(t, lo, hi, max);
        out.className = 'tmp-out t-' + v;
        out.appendChild(p(t + ' °C. ' + T[v], 'v'));
        if (v === 'odd') { out.appendChild(p(T.oddMore)); return; }
        out.appendChild(p(T.usual + lo + T.to + hi + ' °C. ' + (t < max ? T.left + Math.round(max - t) + ' °C.' : T.over + max + ' °C.') + (m[0] === '?' ? T.guess : '')));
        out.appendChild(bar(t, lo, hi, max));
        if (v === 'ok' || v === 'cool') { if (v === 'ok') out.appendChild(p(T.okMore)); return; }
        out.appendChild(p(w === 'idle' && k !== 'ssd' ? T.idle : v === 'warm' ? T.warmMore : T.hotMore[k]));
        if (w === 'heavy' && k === 'cpu') out.appendChild(p(T.full));
        var a = document.createElement('a'), q = p('');
        a.href = G[k] + (pl ? 'index_pl.html' : '') + '#steps'; a.textContent = T.go[k] + ' →'; q.appendChild(a); out.appendChild(q);
    }
    part.addEventListener('change', models);
    [model, kind, work].forEach(function (x) { x.addEventListener('change', show); });
    inp.addEventListener('input', show);
    models();
})();
