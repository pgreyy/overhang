/* Overhang page behaviour. Pages are complete HTML without this file; it only adds interaction and updates
   the elements that change, never a whole page. */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var mqDesk = window.matchMedia('(min-width: 768px)');
  var mqHover = window.matchMedia('(hover: hover) and (pointer: fine)');

  function money(x) {
    var a = Math.abs(x);
    if (a >= 1e9) return '$' + (x / 1e9).toFixed(2) + 'B';
    if (a >= 1e6) return '$' + (x / 1e6).toFixed(2) + 'M';
    if (a >= 1e3) return '$' + Math.round(x / 1e3) + 'K';
    return '$' + Math.round(x).toLocaleString('en-US');
  }
  function full(x) { return '$' + Math.round(x).toLocaleString('en-US'); }

  /* old-data state: driven by the data time; the footer button only previews it, tagged Example */
  (function () {
    var b = document.body, banner = $('#stale'), status = $('#status');
    if (!banner) return;
    var t = Date.parse(b.getAttribute('data-updated'));
    var h = parseFloat(b.getAttribute('data-stale-h')) || 2;
    var real = !banner.hidden;
    if (!isNaN(t) && Date.now() - t > h * 3600e3) {
      banner.hidden = false; real = true;
      if (status) {
        status.classList.add('is-stale');
        $('#status-card').textContent = 'Data is old. Showing last full update at ' + status.getAttribute('data-hhmm');
      }
    }
    var btn = $('#preview-stale'), tag = $('#stale-example');
    if (!btn) return;
    btn.addEventListener('click', function () {
      if (real) { document.documentElement.classList.remove('nd-stale'); banner.scrollIntoView({ block: 'start' }); return; }
      var on = banner.hidden;
      banner.hidden = !on; tag.hidden = !on;
      if (on) document.documentElement.classList.remove('nd-stale');
      btn.textContent = on ? 'Hide old-data preview' : 'Preview old-data state';
      if (on) window.scrollTo(0, 0);
    });
  })();

  /* theme: dark by default, the footer button switches and remembers */
  (function () {
    var d = document.documentElement, btn = $('#theme-btn'), meta = $('meta[name="theme-color"]');
    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
    function sync() {
      var dark = d.getAttribute('data-theme') !== 'light';
      if (btn) btn.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
      if (meta) meta.setAttribute('content', getComputedStyle(d).getPropertyValue('--canvas').trim());
    }
    sync();
    if (!btn) return;
    var t = null;
    btn.addEventListener('click', function () {
      var next = d.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      if (!reduce.matches) { d.classList.add('theme-fade'); clearTimeout(t); t = setTimeout(function () { d.classList.remove('theme-fade'); }, 200); }
      d.setAttribute('data-theme', next);
      try { localStorage.setItem('ov-theme', next); } catch (e) { /* storage off: applies to this page only */ }
      sync();
      document.dispatchEvent(new CustomEvent('ov-theme'));
    });
  })();

  /* notices: close with X, reopen with the i button; remembered per notice */
  document.addEventListener('click', function (e) {
    var x = e.target.closest && e.target.closest('[data-dismiss], [data-reopen]');
    if (!x) return;
    var close = x.hasAttribute('data-dismiss'), key = x.getAttribute(close ? 'data-dismiss' : 'data-reopen');
    document.documentElement.classList.toggle('nd-' + key, close);
    try { if (close) localStorage.setItem('ov-notice-' + key, 'closed'); else localStorage.removeItem('ov-notice-' + key); } catch (err) { /* storage off: still works for this page */ }
    var box = x.closest('.notice'), other = box && $(close ? '.notice-i' : '.notice-x', box);
    if (other) other.focus();
  });

  /* small cards opened by tap: header status dot and the Depth source header */
  (function () {
    var openers = $$('.status-btn, .tip-btn');
    function host(b) { return b.closest('.status, .th-tip'); }
    function closeAll(except) {
      openers.forEach(function (b) { if (host(b) !== except) { host(b).classList.remove('is-open'); b.setAttribute('aria-expanded', 'false'); } });
    }
    openers.forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        var h = host(b), on = !h.classList.contains('is-open');
        closeAll(h); h.classList.toggle('is-open', on); b.setAttribute('aria-expanded', on ? 'true' : 'false');
      });
    });
    document.addEventListener('click', function () { closeAll(null); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeAll(null); });
    /* place a tooltip card inside the viewport: below its trigger, or above when there is no room */
    function place(h) {
      var card = $('.tip-card', h), btn = $('.tip-btn', h);
      if (!card || getComputedStyle(card).display === 'none') return;
      var r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth, gap = 8;
      /* usable band: below the sticky header, above the phone tab bar */
      var hdr = $('.hdr'), bar = $('.tabbar');
      var lo = hdr ? Math.max(0, hdr.getBoundingClientRect().bottom) : 0;
      var hi = window.innerHeight;
      if (bar && getComputedStyle(bar).display !== 'none') hi = Math.min(hi, bar.getBoundingClientRect().top);
      var w = card.offsetWidth, ht = card.offsetHeight;
      var left = Math.max(gap, Math.min(r.left, vw - w - gap));
      var top = r.bottom + gap;
      if (top + ht > hi - gap) top = r.top - gap - ht >= lo + gap ? r.top - gap - ht : Math.max(lo + gap, hi - ht - gap);
      card.style.left = left + 'px'; card.style.top = top + 'px';
    }
    $$('.th-tip').forEach(function (h) {
      var go = function () { requestAnimationFrame(function () { place(h); }); };
      h.addEventListener('mouseenter', go); h.addEventListener('focusin', go); h.addEventListener('click', go);
    });
    var rq = 0;
    function replace() { rq = 0; $$('.th-tip').forEach(function (h) { if (h.matches(':hover, :focus-within, .is-open')) place(h); }); }
    window.addEventListener('scroll', function () { if (!rq) rq = requestAnimationFrame(replace); }, { passive: true, capture: true });
    window.addEventListener('resize', function () { if (!rq) rq = requestAnimationFrame(replace); });
  })();

  /* stat card carousel: slides one card every 5 seconds when the cards do not all fit */
  (function () {
    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
    $$('.car').forEach(function (car) {
      var vp = $('.car-vp', car), track = $('.car-track', car), cards = $$('.car-track > .stat', car), dots = $$('.car-dot', car);
      var n = cards.length, k = 1, i = 0, timer = null, clones = [], hold = { hover: false, focus: false, touch: false };
      function step() { return cards[0].getBoundingClientRect().width + (parseFloat(getComputedStyle(track).columnGap) || 0); }
      function mark() { var a = i % n; dots.forEach(function (d, j) { d.classList.toggle('is-on', j === a); d.setAttribute('aria-current', j === a ? 'true' : 'false'); }); }
      function go(to, anim) {
        i = to; track.classList.toggle('is-anim', !!anim);
        track.style.transform = i ? 'translateX(' + (-i * step()) + 'px)' : '';
        mark();
      }
      function stop() { if (timer) { clearInterval(timer); timer = null; } }
      function start() {
        stop();
        if (n <= k || reduce.matches) return;
        timer = setInterval(function () { if (!hold.hover && !hold.focus && !hold.touch && !document.hidden) go(i + 1, true); }, 5000);
      }
      function setup() {
        stop();
        clones.forEach(function (c) { c.remove(); }); clones = [];
        k = Math.max(1, parseInt(getComputedStyle(track).getPropertyValue('--k'), 10) || 1);
        car.classList.toggle('is-moving', n > k);
        if (n <= k || reduce.matches) { go(0, false); return; }
        for (var j = 0; j < k; j++) {
          var c = cards[j].cloneNode(true);
          c.setAttribute('aria-hidden', 'true'); c.setAttribute('inert', '');
          $$('a, button', c).forEach(function (a) { a.tabIndex = -1; });
          track.appendChild(c); clones.push(c);
        }
        go(i % n, false); start();
      }
      track.addEventListener('transitionend', function (e) { if (e.target === track && i >= n) go(i - n, false); });
      function holdOn(k2) { return function () { hold[k2] = true; }; }
      function holdOff(k2) { return function () { hold[k2] = false; start(); }; }
      car.addEventListener('mouseenter', holdOn('hover')); car.addEventListener('mouseleave', holdOff('hover'));
      car.addEventListener('focusin', holdOn('focus')); car.addEventListener('focusout', holdOff('focus'));
      car.addEventListener('touchstart', holdOn('touch'), { passive: true });
      car.addEventListener('touchend', holdOff('touch')); car.addEventListener('touchcancel', holdOff('touch'));
      dots.forEach(function (d, j) {
        d.addEventListener('click', function () {
          if (reduce.matches) { vp.scrollTo({ left: j * step() }); i = j; mark(); return; }
          go(j, true); start();
        });
      });
      vp.addEventListener('scroll', function () { if (reduce.matches) { i = Math.min(n - 1, Math.round(vp.scrollLeft / step())); mark(); } }, { passive: true });
      var rt = null;
      window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(setup, 150); });
      reduce.addEventListener('change', setup);
      setup();
    });
  })();

  /* header nav: shared sliding pill and underline, plus one dropdown that moves between items */
  (function () {
    var track = $('#nav');
    if (!track) return;
    var items = $$('.nav-item', track), pill = $('.nav-pill', track), line = $('.nav-line', track);
    var active = $('.nav-item.is-active', track);
    var dd = $('#dd'), hdr = $('.hdr'), leaveTimer = null, openKey = null;
    function put(el) {
      if (!el) { pill.style.opacity = '0'; line.style.opacity = '0'; return; }
      var x = 'translateX(' + el.offsetLeft + 'px)', w = el.offsetWidth + 'px';
      pill.style.transform = x; pill.style.width = w; pill.style.opacity = '1';
      line.style.transform = x; line.style.width = w; line.style.opacity = '1';
    }
    function snap() {
      track.classList.remove('is-ready');
      put(active);
      void track.offsetWidth;
      requestAnimationFrame(function () { track.classList.add('is-ready'); });
    }
    snap();
    window.addEventListener('resize', snap);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(snap);

    var panes = {};
    if (dd) { $$('.dd-pane', dd).forEach(function (p) { panes[p.getAttribute('data-for')] = p; }); dd.hidden = false; }

    function openDd(key, item) {
      var pane = panes[key];
      if (!pane || !mqDesk.matches) { closeDd(true); return; }
      var w = pane.offsetWidth, h = pane.offsetHeight;
      var hr = hdr.getBoundingClientRect(), ir = item.getBoundingClientRect();
      var x = ir.left - hr.left + ir.width / 2 - w / 2;
      x = Math.max(8, Math.min(x, hr.width - w - 8));
      var wasOpen = dd.classList.contains('is-open');
      dd.classList.toggle('is-moving', wasOpen);
      dd.style.width = w + 'px'; dd.style.height = h + 'px'; dd.style.transform = 'translateX(' + x + 'px)';
      Object.keys(panes).forEach(function (k) { panes[k].classList.toggle('is-on', k === key); });
      dd.classList.add('is-open');
      openKey = key;
    }
    function closeDd(now) {
      if (!dd) return;
      dd.classList.remove('is-open', 'is-moving');
      openKey = null;
      if (now) Object.keys(panes).forEach(function (k) { panes[k].classList.remove('is-on'); });
    }
    function enter(item) {
      clearTimeout(leaveTimer);
      put(item);
      var key = item.getAttribute('data-key');
      if (panes[key]) openDd(key, item); else closeDd(false);
    }
    function leave() {
      clearTimeout(leaveTimer);
      leaveTimer = setTimeout(function () { put(active); closeDd(false); }, 110);
    }
    items.forEach(function (it) {
      it.addEventListener('mouseenter', function () { if (mqHover.matches && mqDesk.matches) enter(it); else put(it); });
      it.addEventListener('focus', function () { if (mqDesk.matches) enter(it); });
    });
    track.addEventListener('mouseleave', leave);
    if (dd) {
      dd.addEventListener('mouseenter', function () { clearTimeout(leaveTimer); });
      dd.addEventListener('mouseleave', leave);
    }
    document.addEventListener('focusin', function (e) {
      if (!track.contains(e.target) && !(dd && dd.contains(e.target))) { put(active); closeDd(false); }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && openKey) {
        var cur = $('.nav-item[data-key="' + openKey + '"]', track);
        closeDd(false); put(active);
        if (dd.contains(document.activeElement) && cur) cur.focus();
      }
    });
    mqDesk.addEventListener('change', function () { closeDd(true); snap(); });
  })();

  /* token search: symbol or name, up to 6 results; only the result list is redrawn */
  (function () {
    var input = $('#q'), list = $('#q-list'), src = $('#search-data');
    if (!input || !src) return;
    var data = JSON.parse(src.textContent), sel = -1, shown = [];
    function fmtR(r) { return r == null ? 'n/a' : r.toFixed(1) + 'x'; }
    function find(q) {
      q = q.trim().toLowerCase();
      if (!q) return [];
      var a = [], b = [];
      data.forEach(function (d) {
        var s = d.s.toLowerCase(), n = d.id.toLowerCase();
        if (s.indexOf(q) === 0) a.push(d); else if (s.indexOf(q) > 0 || n.indexOf(q) >= 0) b.push(d);
      });
      return a.concat(b).slice(0, 6);
    }
    function draw() {
      shown = find(input.value);
      list.textContent = '';
      if (!input.value.trim()) { list.hidden = true; input.setAttribute('aria-expanded', 'false'); return; }
      if (!shown.length) {
        var li = document.createElement('li'); li.className = 'q-none'; li.textContent = 'No tokens match.'; list.appendChild(li);
      }
      shown.forEach(function (d, i) {
        var li = document.createElement('li'); li.setAttribute('role', 'option'); li.id = 'q-o' + i;
        li.setAttribute('aria-selected', i === sel ? 'true' : 'false');
        var a = document.createElement('a'); a.href = '/token/' + encodeURIComponent(d.s) + '/'; a.tabIndex = -1;
        var s = document.createElement('span'); s.className = 'q-sym'; s.textContent = d.s;
        var n = document.createElement('span'); n.className = 'q-name'; n.textContent = d.id;
        var r = document.createElement('span'); r.className = 'q-r'; r.textContent = fmtR(d.r);
        a.appendChild(s); a.appendChild(n); a.appendChild(r); li.appendChild(a); list.appendChild(li);
      });
      list.hidden = false; input.setAttribute('aria-expanded', 'true');
      input.setAttribute('aria-activedescendant', sel >= 0 ? 'q-o' + sel : '');
    }
    function mark() {
      $$('li[role="option"]', list).forEach(function (li, i) { li.setAttribute('aria-selected', i === sel ? 'true' : 'false'); });
      input.setAttribute('aria-activedescendant', sel >= 0 ? 'q-o' + sel : '');
    }
    function closeSheet() { document.body.classList.remove('sheet-open'); }
    input.addEventListener('input', function () { sel = 0; draw(); if (!shown.length) sel = -1; mark(); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' && shown.length) { e.preventDefault(); sel = (sel + 1) % shown.length; mark(); }
      else if (e.key === 'ArrowUp' && shown.length) { e.preventDefault(); sel = (sel - 1 + shown.length) % shown.length; mark(); }
      else if (e.key === 'Enter') {
        var d = shown[sel >= 0 ? sel : 0];
        if (d) { e.preventDefault(); location.href = '/token/' + encodeURIComponent(d.s) + '/'; }
      } else if (e.key === 'Escape') {
        input.value = ''; draw(); input.blur(); closeSheet();
      }
    });
    document.addEventListener('click', function (e) {
      if (!$('#search').contains(e.target) && e.target !== $('#q-open') && !$('#q-open').contains(e.target)) { list.hidden = true; }
    });
    input.addEventListener('focus', function () { if (input.value.trim()) draw(); });
    var openBtn = $('#q-open'), closeBtn = $('#q-close');
    if (openBtn) openBtn.addEventListener('click', function () { document.body.classList.add('sheet-open'); input.focus(); });
    if (closeBtn) closeBtn.addEventListener('click', function () { closeSheet(); input.value = ''; draw(); });
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        if (!mqDesk.matches) document.body.classList.add('sheet-open');
        input.focus(); input.select();
      }
    });
    if (/Mac|iPhone|iPad/.test(navigator.platform || '')) { var k = $('.kbd'); if (k) k.textContent = '⌘K'; }
  })();

  /* board: level tabs, depth source, filter and sort; rows are moved and hidden, never rebuilt */
  (function () {
    var table = $('#board');
    if (!table) return;
    var body = table.tBodies[0], rows = $$('tr.row', body), empty = $('tr.empty', body);
    var pager = $('#pager'), prev = $('#pg-prev'), next = $('#pg-next'), pgl = $('#pg-l'), PAGE = 20;
    var st = { level: 'all', src: 'all', q: '', key: 'ratio', dir: -1, page: 0 };
    function num(r, k) { var v = r.getAttribute('data-' + k); return v === '' || v == null ? null : parseFloat(v); }
    function apply() {
      var q = st.q, shown = [];
      $$('tr.row', body).forEach(function (r) {
        var ok = (st.level === 'all' || r.getAttribute('data-level') === st.level)
          && (st.src === 'all' || r.getAttribute('data-sol') === st.src)
          && (!q || r.getAttribute('data-sym').indexOf(q) >= 0 || r.getAttribute('data-name').indexOf(q) >= 0);
        r.hidden = !ok; if (ok) shown.push(r);
      });
      var n = shown.length, last = Math.max(0, Math.ceil(n / PAGE) - 1);
      st.page = Math.min(st.page, last);
      var a = st.page * PAGE, b = Math.min(n, a + PAGE);
      shown.forEach(function (r, j) { r.classList.toggle('is-off', j < a || j >= b); });
      empty.hidden = n > 0;
      if (!pager) return;
      pager.hidden = n <= PAGE;
      pgl.textContent = (a + 1) + ' to ' + b + ' of ' + n;
      prev.disabled = st.page === 0; next.disabled = st.page >= last;
    }
    function reset() { st.page = 0; apply(); }
    function turn(d) {
      st.page += d; apply();
      var box = table.closest('.table-card') || table;
      box.scrollIntoView({ block: 'start' });
      (d > 0 && next.disabled ? prev : d < 0 && prev.disabled ? next : d > 0 ? next : prev).focus();
    }
    if (pager) {
      prev.addEventListener('click', function () { turn(-1); });
      next.addEventListener('click', function () { turn(1); });
    }
    function sort() {
      var k = st.key, d = st.dir;
      rows.slice().sort(function (a, b) {
        var x = num(a, k), y = num(b, k);
        if (x === null && y === null) return 0;
        if (x === null) return 1;
        if (y === null) return -1;
        return (x - y) * d;
      }).forEach(function (r) { body.insertBefore(r, empty); });
      reset();
      $$('th[aria-sort]', table).forEach(function (th) {
        var b = $('.sort', th);
        th.setAttribute('aria-sort', b && b.getAttribute('data-key') === k ? (d < 0 ? 'descending' : 'ascending') : 'none');
      });
    }
    $$('#lv-tabs .seg-b').forEach(function (b, _, all) {
      b.addEventListener('click', function () {
        all.forEach(function (x) { x.classList.toggle('is-on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        st.level = b.getAttribute('data-level'); reset();
      });
    });
    var srcSel = $('#f-src'), fq = $('#f-q');
    if (srcSel) srcSel.addEventListener('change', function () { st.src = srcSel.value; reset(); });
    if (fq) fq.addEventListener('input', function () { st.q = fq.value.trim().toLowerCase(); reset(); });
    $$('.sort', table).forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-key');
        st.dir = st.key === k ? -st.dir : -1; st.key = k; sort();
      });
    });
  })();

  /* copy a full signature */
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.copy');
    if (!b || !navigator.clipboard) return;
    navigator.clipboard.writeText(b.getAttribute('data-copy')).then(function () {
      b.classList.add('is-done'); b.title = 'Copied';
      setTimeout(function () { b.classList.remove('is-done'); b.title = 'Copy signature'; }, 1500);
    });
  });

  /* token history chart: range buttons and a crosshair with a tooltip kept inside the card */
  (function () {
    var charts = $$('.chart');
    if (!charts.length) return;
    charts.forEach(function (c) {
      var data = JSON.parse($('.chart-data', c).textContent);
      var hv = $('.hover', c), cross = $('.cross', hv), dot = $('.hdot', hv), tip = $('.tip', hv), plot = $('.plot-r .pa', c);
      function at(clientX) {
        var r = hv.getBoundingClientRect(), f = (clientX - r.left) / r.width, best = 0, bd = 2;
        for (var i = 0; i < data.length; i++) { var dd = Math.abs(data[i][0] - f); if (dd < bd) { bd = dd; best = i; } }
        var p = data[best], x = p[0] * r.width;
        cross.style.left = x + 'px';
        dot.style.left = x + 'px'; dot.style.top = ((1 - p[1]) * plot.offsetHeight) + 'px';
        tip.innerHTML = '';
        var head = document.createElement('b'); head.textContent = p[2]; tip.appendChild(head);
        [['Ratio', p[3]], ['Open interest', p[4]], ['Depth (2%)', p[5]]].forEach(function (kv) {
          var s = document.createElement('span'), a = document.createElement('span'), v = document.createElement('span');
          a.textContent = kv[0]; v.textContent = kv[1]; v.className = 'mono'; s.appendChild(a); s.appendChild(v); tip.appendChild(s);
        });
        var tw = tip.offsetWidth, left = x + 12;
        if (left + tw > r.width) left = x - tw - 12;
        tip.style.left = Math.max(0, Math.min(left, r.width - tw)) + 'px';
        hv.classList.add('is-on');
      }
      hv.addEventListener('pointermove', function (e) { at(e.clientX); });
      hv.addEventListener('pointerdown', function (e) { at(e.clientX); });
      hv.addEventListener('pointerleave', function () { hv.classList.remove('is-on'); });
    });
    $$('#ranges .seg-b').forEach(function (b, _, all) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-range');
        all.forEach(function (x) { x.classList.toggle('is-on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        charts.forEach(function (c) { c.hidden = c.getAttribute('data-range') !== k; });
      });
    });
  })();

  /* stress example: three outputs updated in place */
  (function () {
    var s = $('#stress');
    if (!s) return;
    var oi = parseFloat(s.getAttribute('data-oi')), depth = { down: parseFloat(s.getAttribute('data-down')), up: parseFloat(s.getAttribute('data-up')) };
    var side = 'down', u = $('#st-u'), p = $('#st-p');
    function run() {
      var uf = u.value / 100, pf = p.value / 100, forced = oi * uf, left = depth[side] * (1 - pf);
      $('#st-u-v').textContent = u.value + '%';
      $('#st-p-v').textContent = p.value + '%';
      $('#st-f').textContent = money(forced);
      $('#st-l').textContent = money(left);
      $('#st-m').textContent = left > 0 ? (forced / left).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + 'x' : '–';
    }
    $$('#st-side .seg-b').forEach(function (b, _, all) {
      b.addEventListener('click', function () {
        all.forEach(function (x) { x.classList.toggle('is-on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        side = b.getAttribute('data-side'); run();
      });
    });
    u.addEventListener('input', run); p.addEventListener('input', run);
    run();
  })();

  /* scorecard ledger tabs, also opened from the header dropdown with ?tab= */
  (function () {
    var tabs = $$('#led-tabs .seg-b');
    if (!tabs.length) return;
    var rows = $$('.ledger tbody tr[data-state]'), empty = $('.ledger tr.empty');
    function show(k) {
      var n = 0;
      tabs.forEach(function (x) { var on = x.getAttribute('data-tab') === k; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      rows.forEach(function (r) { var ok = k === 'all' || r.getAttribute('data-state') === k; r.hidden = !ok; if (ok) n++; });
      empty.hidden = n > 0;
    }
    tabs.forEach(function (b) { b.addEventListener('click', function () { show(b.getAttribute('data-tab')); }); });
    var m = /[?&]tab=(scored|open)/.exec(location.search);
    if (m) show(m[1]);
  })();

  /* method: section list, phone select, and the in-browser recompute from the real snapshot file */
  (function () {
    var sel = $('#toc-sel');
    if (sel) sel.addEventListener('change', function () { location.hash = sel.value; });
    var links = $$('.toc li a');
    var secs = $$('.doc section[id]');
    if (secs.length) {
      var raf = 0;
      var mark = function () {
        raf = 0;
        var line = window.innerHeight * 0.3, cur = secs[0], best = -Infinity;
        secs.forEach(function (s) { var t = Math.round(s.getBoundingClientRect().top); if (t <= line && t > best) { best = t; cur = s; } });
        if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2) cur = secs[secs.length - 1];
        links.forEach(function (a) { a.classList.toggle('is-on', a.getAttribute('href') === '#' + cur.id); });
        if (sel) sel.value = '#' + cur.id;
      };
      window.addEventListener('scroll', function () { if (!raf) raf = requestAnimationFrame(mark); }, { passive: true });
      window.addEventListener('hashchange', mark);
      mark();
    }
    var box = $('#recompute');
    if (!box) return;
    var go = $('#rc-go'), tok = $('#rc-tok'), out = $('#rc-out'), snap = null;
    function line(text, cls) { var d = document.createElement('div'); d.textContent = text; if (cls) d.className = cls; out.appendChild(d); }
    function load() {
      if (snap) return Promise.resolve(snap);
      if (!('DecompressionStream' in window)) return Promise.reject(new Error('This browser cannot unpack the snapshot file.'));
      return fetch(box.getAttribute('data-snap')).then(function (r) {
        if (!r.ok) throw new Error('Snapshot file not found.');
        return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).json();
      }).then(function (j) { snap = j; return j; });
    }
    go.addEventListener('click', function () {
      out.textContent = ''; go.disabled = true;
      var sym = tok.value, shown = parseFloat(tok.options[tok.selectedIndex].getAttribute('data-ratio'));
      load().then(function (s) {
        var r = null;
        for (var i = 0; i < s.rows.length; i++) if (s.rows[i].symbol === sym) { r = s.rows[i]; break; }
        if (!r) throw new Error(sym + ' is not in this snapshot.');
        var oi = 0, up = 0, dn = 0;
        (r.perps || []).forEach(function (l) { oi += l.oi_usd || 0; });
        Object.keys(r.cex || {}).forEach(function (k) { up += r.cex[k].up; dn += r.cex[k].down; });
        var j = r.jup || {};
        up += j.up_usd || 0; dn += j.down_usd || 0;
        var thin = Math.min(up, dn), ratio = thin > 0 ? oi / thin : null;
        var ok = ratio !== null && Math.abs(ratio - shown) <= 1e-9 * Math.max(1, Math.abs(shown));
        line('Snapshot ' + s.taken_at + ', run ' + ((s.run || {}).run_id || 'n/a'));
        line('Open interest ' + full(oi) + ' over ' + (r.perps || []).length + ' perpetuals');
        line('Depth up ' + full(up) + ', down ' + full(dn) + ', thinner ' + full(thin));
        line('Recomputed in your browser: ' + (ratio === null ? 'n/a' : ratio.toFixed(4) + 'x'));
        line('Published on the board: ' + shown.toFixed(4) + 'x');
        line('Match: ' + (ok ? 'TRUE' : 'FALSE'), ok ? 'rc-ok' : 'rc-bad');
      }).catch(function (e) { line(e.message, 'rc-bad'); }).then(function () { go.disabled = false; });
    });
  })();
})();
