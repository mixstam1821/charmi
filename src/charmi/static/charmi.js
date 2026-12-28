/* charmi browser runtime. Python sends plain specs; everything interactive happens here. */
(function () {
  'use strict';
  const charts = {};                       // id -> {el, inst, option, sig}
  const C = window.Charmi = { charts, theme: 'light', themes: {} };

  /* ---------- small helpers ---------- */
  const $ = id => document.getElementById(id);
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'class') el.className = v;
      else if (k === 'value') el.value = v;
      else if (k === 'checked') el.checked = v;
      else el.setAttribute(k, v === true ? '' : v);
    }
    el.append(...kids.filter(k => k != null));
    return el;
  }
  function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const list = v => Array.isArray(v) ? v : v == null ? [] : [v];

  /* Readable number: thousands separators, up to 5 significant digits, never scientific unless tiny/huge. */
  C.fmt = function (v) {
    if (v == null || v === '' || v === '-') return '–';
    if (typeof v !== 'number') return String(v);
    if (!isFinite(v)) return '–';
    const a = Math.abs(v);
    if (a !== 0 && (a < 1e-4 || a >= 1e15)) return v.toExponential(3);
    return Number.isInteger(v) ? v.toLocaleString('en-US')
      : v.toLocaleString('en-US', { maximumSignificantDigits: a >= 1e5 ? Math.ceil(Math.log10(a)) : 5 });
  };
  C.esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');

  /* ---------- theme ---------- */
  C.setup = function (cfg) {
    C.themes = cfg.themes; glSrc = cfg.gl;
    let name = cfg.theme;
    if (name === 'auto') name = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    C.theme = name;
    document.documentElement.dataset.theme = name;
    if (window.echarts) for (const [n, t] of Object.entries(C.themes)) echarts.registerTheme('charmi-' + n, t.echarts);
  };
  C.setTheme = function (name) {
    C.theme = name;
    document.documentElement.dataset.theme = name;
    for (const [id, r] of Object.entries(charts)) {
      if (r.gl) { const o = r.option; dispose(id); if (ensure(id, null, true)) C.apply(id, o); continue; }   // WebGL scenes keep old colours otherwise
      r.inst.setTheme('charmi-' + name);
      if (r.option) { r.sig = null; C.apply(r.el.id, r.option); }
    }
  };
  C.toggleTheme = function () {
    const names = Object.keys(C.themes);
    C.setTheme(names[(names.indexOf(C.theme) + 1) % names.length]);
  };

  /* Values like "charmi:surface" or "charmi:c0/0.3" follow the active theme. */
  function token(s) {
    const t = C.themes[C.theme].tokens;
    const [name, alpha] = s.slice(7).split('/');
    const m = /^c(\d+)$/.exec(name);
    const col = m ? t.palette[m[1] % t.palette.length] : t[name];
    if (alpha === undefined || col === undefined) return col;
    const c = echarts.color.parse(col);
    return `rgba(${c[0]},${c[1]},${c[2]},${alpha})`;
  }
  const isTok = v => typeof v === 'string' && v.startsWith('charmi:');
  function resolve(v) {
    if (isTok(v)) return token(v);
    if (Array.isArray(v)) {
      const f = v.find(x => x != null);
      if ((typeof f === 'number' && !(v.length < 5 && v.some(isTok))) || (Array.isArray(f) && !f.some(isObj) && !f.some(isTok))) return v;   // raw data
      return v.map(resolve);
    }
    if (isObj(v) && Object.getPrototypeOf(v) === Object.prototype) {
      const o = {};
      for (const k in v) o[k] = resolve(v[k]);
      return o;
    }
    return v;
  }

  /* ---------- drawing ---------- */
  const MORPH = new Set(['line', 'bar', 'scatter', 'pie', 'gauge', 'radar', 'boxplot', 'candlestick', 'heatmap', 'funnel']);
  function signature(opt) {          // same shape -> merge, so values animate instead of redrawing
    if (!list(opt.series).every(s => MORPH.has(s.type))) return null;
    const walk = (v, k) => k === 'data' ? '' : Array.isArray(v) ? '[' + (v.length && isObj(v[0]) ? v.map(x => walk(x)).join() : '') + ']'
      : isObj(v) ? '{' + Object.keys(v).sort().map(q => q + walk(v[q], q) + (q === 'type' ? v[q] : '')).join() + '}' : '';
    return walk(opt);
  }
  C.apply = function (id, option) {
    const r = charts[id];
    if (!r && watched[id]) watched[id].option = option;   // drawn once it is on screen
    if (!r || !option) return;
    const sig = signature(option);
    r.option = option;
    const o = resolve(option);
    if (o.aria === undefined) o.aria = { enabled: true };
    if (r.gl && o.grid3D?.viewControl?.distance) {          // step back in narrow cards, so the scene is not cropped
      const ratio = (r.el.clientWidth - (o.grid3D.right || 0)) / r.el.clientHeight;
      o.grid3D.viewControl = Object.assign({}, o.grid3D.viewControl, { distance: o.grid3D.viewControl.distance * Math.max(1, (1.3 / ratio) ** 0.7) });
    }
    r.inst.setOption(o, { notMerge: !(sig && sig === r.sig) });
    r.sig = sig;
  };
  /* Charts that wait to be on screen: lazy ones draw once, 3D ones are also released when they
     leave, because browsers allow only about 16 WebGL scenes at a time. */
  const watched = {};                      // id -> {el, option, io}
  let glSrc = '', glLoading = null;
  function loadGL() {
    if (window['echarts-gl']) return Promise.resolve();
    return glLoading ||= new Promise((ok, bad) => document.head.append(h('script', { src: glSrc, onload: ok, onerror: () => bad(new Error('3D charts need ECharts GL, which could not be loaded. Save with offline=True to include it.')) })));
  }
  function watch(id, spec) {
    const el = $(id);
    if (watched[id] && watched[id].el === el) return;
    watched[id]?.io.disconnect();
    const w = watched[id] = { el, option: null, on: false };
    const show = () => { if (w.on && watched[id] === w && !charts[id] && ensure(id, spec.group, spec.gl)) C.apply(id, w.option); };
    w.show = () => { w.on = true; if (spec.gl) loadGL().then(show, e => { el.innerHTML = ''; el.append(h('div', { class: 'ec-error' }, e.message)); }); else show(); };
    w.io = new IntersectionObserver(es => {
      if (es[es.length - 1].isIntersecting) { w.show(); if (!spec.gl) w.io.disconnect(); }
      else if (spec.gl) { w.on = false; if (charts[id]) { w.option = charts[id].option; dispose(id); } }
    }, { rootMargin: spec.gl ? '100px' : '250px' });
    w.io.observe(el);
  }
  window.addEventListener('beforeprint', () => { for (const w of Object.values(watched)) if (!w.on) w.show(); });

  /* The wheel scrolls the page until a chart is clicked; then it zooms, until the pointer leaves. */
  function guardWheel(el) {
    if (el.dataset.wheel) return;
    el.dataset.wheel = 'page';
    el.addEventListener('pointerdown', () => { el.dataset.wheel = 'chart'; }, true);
    el.addEventListener('pointerleave', () => { el.dataset.wheel = 'page'; });
    for (const t of ['wheel', 'mousewheel']) el.addEventListener(t, e => { if (el.dataset.wheel === 'page') e.stopPropagation(); }, { capture: true, passive: true });
  }

  function ensure(id, group, gl) {
    const el = $(id);
    if (!window.echarts) {
      el.innerHTML = '<div class="ec-error">ECharts could not be loaded (no internet access?). ' +
        'Save with offline=True, or call ch.set_assets("inline").</div>';
      return false;
    }
    let r = charts[id];
    if (!r || r.el !== el) {
      if (r) dispose(id);
      const inst = echarts.init(el, 'charmi-' + C.theme, { renderer: 'canvas' });
      const ro = new ResizeObserver(() => inst.resize());
      ro.observe(el);
      guardWheel(el);
      r = charts[id] = { el, inst, ro, gl };
    }
    if (group) { r.inst.group = group; echarts.connect(group); }
    return true;
  }
  function dispose(id) { const r = charts[id]; if (r) { r.ro.disconnect(); r.inst.dispose(); delete charts[id]; } }

  C.mount = function (id, spec) {
    if ((spec.gl || spec.lazy) && window.echarts) watch(id, spec);
    else if (!ensure(id, spec.group)) return;
    const ctl = $(id + '-ctl');
    ctl.replaceChildren();
    KINDS[spec.kind](id, spec, ctl);
  };

  /* Run user-supplied JS; show the error in the card instead of failing silently. */
  function guarded(id, ctl, fn) {
    return (...a) => {
      ctl.querySelector('.ec-error')?.remove();
      try { C.apply(id, fn(...a)); }
      catch (e) { ctl.append(h('div', { class: 'ec-error' }, String(e))); console.error(e); }
    };
  }

  /* ---------- built-in client-side filters (no JavaScript needed from the user) ---------- */
  const val = d => { const v = isObj(d) ? d.value : d; return typeof v === 'number' ? v : -Infinity; };
  function keepIndices(opt, pick) {
    const out = Object.assign({}, opt);
    for (const ax of ['xAxis', 'yAxis']) {
      const a = list(opt[ax])[0];
      if (a && a.type === 'category' && a.data) {
        const idx = pick(a.data.map((n, i) => ({ name: isObj(n) ? n.value : n, i, value: val((list(opt.series).find(s => !s.silent) || {}).data?.[i]) })));
        const na = Object.assign({}, a, { data: idx.map(i => a.data[i]) });
        out[ax] = Array.isArray(opt[ax]) ? [na, ...opt[ax].slice(1)] : na;
        out.series = list(opt.series).map(s => Object.assign({}, s, { data: idx.map(i => s.data[i]) }));
        return out;
      }
    }
    out.series = list(opt.series).map(s => {
      if (!s.data || !isObj(s.data[0])) return s;
      const idx = pick(s.data.map((d, i) => ({ name: d.name, i, value: val(d) })));
      return Object.assign({}, s, { data: idx.map(i => s.data[i]) });
    });
    return out;
  }
  C.filter = (opt, text) => keepIndices(opt, r => r.filter(d => String(d.name).toLowerCase().includes(text.trim().toLowerCase())).map(d => d.i));
  C.topN = (opt, n) => keepIndices(opt, r => r.slice().sort((a, b) => b.value - a.value).slice(0, n).map(d => d.i));

  /* ---------- control widgets, shared by static charts and live apps ---------- */
  const W = C.widgets = {
    select: (keys, cur, cb, label) => h('select', { class: 'ec-select', 'aria-label': label, onchange: e => cb(+e.target.value) },
      ...keys.map((k, i) => h('option', { value: i, selected: i === cur }, String(k)))),
    tabs(keys, cur, cb) {
      const box = h('div', { class: 'ec-tabs', role: 'tablist' });
      keys.forEach((k, i) => box.append(h('button', {
        type: 'button', role: 'tab', class: 'ec-tab' + (i === cur ? ' active' : ''), 'aria-selected': String(i === cur),
        onclick: e => {
          for (const b of box.children) { b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); }
          e.currentTarget.classList.add('active'); e.currentTarget.setAttribute('aria-selected', 'true');
          cb(i);
        }
      }, String(k))));
      return box;
    },
    number(o, cb) {
      const clamp = v => Math.min(o.max, Math.max(o.min, v));
      const inp = h('input', { type: 'number', class: 'ec-num-input', 'aria-label': o.label, min: o.min, max: o.max, step: o.step, value: o.value });
      const set = v => { if (isNaN(v)) return; v = clamp(+v.toFixed(10)); inp.value = v; cb(v); };
      inp.addEventListener('change', () => set(parseFloat(inp.value)));
      const btn = (s, d) => h('button', { type: 'button', class: 'ec-btn', 'aria-label': d > 0 ? 'Increase' : 'Decrease', onclick: () => set((parseFloat(inp.value) || 0) + d) }, s);
      return h('span', { class: 'ec-ctrl' }, btn('−', -o.step), inp, btn('+', o.step), o.unit ? h('span', { class: 'ec-ctrl-label' }, o.unit) : null);
    },
    text: (o, cb) => h('input', { type: 'search', class: 'ec-text-input', 'aria-label': o.label, placeholder: o.placeholder, value: o.value || '', oninput: debounce(e => cb(e.target.value), o.debounce ?? 250) }),
  };
  const lab = t => t ? h('span', { class: 'ec-ctrl-label' }, t) : null;

  const KINDS = {
    plain: (id, s) => C.apply(id, s.options[0]),
    select(id, s, ctl) {
      ctl.append(h('label', { class: 'ec-ctrl' }, lab(s.label), W.select(s.keys, 0, i => C.apply(id, s.options[i]), s.label)));
      C.apply(id, s.options[0]);
    },
    tabs(id, s, ctl) {
      ctl.append(W.tabs(s.keys, 0, i => C.apply(id, s.options[i])));
      C.apply(id, s.options[0]);
    },
    slider(id, s, ctl) {
      const out = h('output', { class: 'ec-slider-val' }, String(s.keys[0]));
      const inp = h('input', { type: 'range', class: 'ec-slider wide', min: 0, max: s.keys.length - 1, step: 1, value: 0, 'aria-label': s.label });
      const go = i => { out.textContent = s.keys[i]; inp.setAttribute('aria-valuetext', s.keys[i]); C.apply(id, s.options[i]); };
      let timer = null;
      const stop = () => { clearInterval(timer); timer = null; play.textContent = '▶'; play.setAttribute('aria-label', 'Play'); };
      const play = h('button', { type: 'button', class: 'ec-btn', 'aria-label': 'Play', onclick: () => {
        if (timer) return stop();
        play.textContent = '❚❚'; play.setAttribute('aria-label', 'Pause');
        timer = setInterval(() => {
          if (!document.contains(inp)) return clearInterval(timer);
          inp.value = (+inp.value + 1) % s.keys.length; go(+inp.value);
        }, s.interval || 1100);
      } }, '▶');
      inp.addEventListener('input', () => { if (timer) stop(); go(+inp.value); });
      ctl.append(h('div', { class: 'ec-ctrl wide' }, lab(s.label), play, inp, out));
      C.apply(id, s.options[0]);
    },
    series(id, s, ctl) {
      const on = s.keys.map(() => true);
      const draw = () => C.apply(id, Object.assign({}, s.base, { series: s.series.filter((_, i) => on[i]) }));
      if (s.ui === 'checkbox') {
        s.keys.forEach((k, i) => ctl.append(h('label', { class: 'ec-cb-label' },
          h('input', { type: 'checkbox', class: 'ec-cb', checked: true, onchange: e => { on[i] = e.target.checked; draw(); } }), String(k))));
      } else {
        const wrap = h('div', { class: 'ec-tagsel-wrap' });
        const render = () => {
          const off = s.keys.map((_, i) => i).filter(i => !on[i]);
          const drop = h('div', { class: 'ec-tagsel-drop', hidden: true }, ...off.map(i =>
            h('button', { type: 'button', class: 'ec-tagsel-opt', onclick: () => { on[i] = true; render(); draw(); } }, String(s.keys[i]))));
          wrap.replaceChildren(...s.keys.map((k, i) => on[i] ? h('span', { class: 'ec-tag' }, String(k),
            h('button', { type: 'button', class: 'ec-tag-x', 'aria-label': 'Remove ' + k, onclick: () => { on[i] = false; render(); draw(); } }, '✕')) : null).filter(Boolean),
            ...(off.length ? [h('button', { type: 'button', class: 'ec-tagsel-add', onclick: () => { drop.hidden = !drop.hidden; } }, '+ Add')] : []), drop);
        };
        document.addEventListener('click', e => { if (!wrap.contains(e.target) && document.contains(e.target)) { const d = wrap.querySelector('.ec-tagsel-drop'); if (d) d.hidden = true; } });
        render();
        ctl.append(lab(s.label) || '', wrap);
      }
      draw();
    },
    text(id, s, ctl) {
      const run = guarded(id, ctl, s.fn || (t => C.filter(s.options[0], t)));
      ctl.append(h('label', { class: 'ec-ctrl' }, lab(s.label), W.text(s, run)));
      run(s.value || '');
    },
    number(id, s, ctl) {
      const pick = n => s.options[Math.min(s.options.length - 1, Math.max(0, Math.round((n - s.min) / s.step)))];
      const run = guarded(id, ctl, s.fn || (s.snapshots ? pick : n => C.topN(s.options[0], n)));
      ctl.append(h('span', { class: 'ec-ctrl' }, lab(s.label), W.number(s, run)));
      run(s.value);
    },
    multi(id, s, ctl) {
      const sel = {};
      const run = guarded(id, ctl, () => s.fn(sel));
      s.dropdowns.forEach(d => {
        sel[d.key] = d.options[0];
        ctl.append(h('label', { class: 'ec-ctrl' }, lab(d.label), W.select(d.options, 0, i => { sel[d.key] = d.options[i]; run(); }, d.label)));
      });
      run();
    },
  };

  /* ---------- power table ---------- */
  const lum = hex => { const p = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); return (p[0] * 299 + p[1] * 587 + p[2] * 114) / 1000; };
  function mix(a, b, t) {
    const p = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)), x = p(a), y = p(b);
    return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, '0')).join('');
  }
  C.table = function (id, s) {
    const rows = s.rows.map((r, i) => ({ v: r, d: s.display ? s.display[i] : null }));
    let view = rows, sort = { c: -1, dir: 0 }, page = 0, size = s.page_size, q = '';
    const editable = new Set(s.editable);
    const show = (r, c) => r.d && r.d[c] != null ? r.d[c] : s.numeric[c] ? C.fmt(r.v[c]) : r.v[c] ?? '';
    function refresh() {
      view = q ? rows.filter(r => r.v.some((_, c) => String(show(r, c)).toLowerCase().includes(q) || String(r.v[c]).toLowerCase().includes(q))) : rows.slice();
      if (sort.dir) view.sort((a, b) => {
        const x = a.v[sort.c], y = b.v[sort.c];
        if (x == null || y == null) return (x == null) - (y == null);
        return sort.dir * (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true }));
      });
      render();
    }
    function bg(c, v) {
      const rule = s.colors[s.cols[c]];
      if (!rule || typeof v !== 'number') return null;
      if (rule.type === 'gradient') {
        const t = Math.max(0, Math.min(1, (v - rule.low) / ((rule.high - rule.low) || 1)));
        return mix(rule.low_color || '#f85149', rule.high_color || '#3fb950', t);
      }
      for (const [limit, col] of rule.rules) if (v <= limit) return col;
      return rule.rules[rule.rules.length - 1][1];
    }
    function edit(td, r, c) {
      if (td.querySelector('input')) return;
      const inp = h('input', { class: 'ec-pt-edit-inp', value: r.v[c] ?? '' });
      let done = false;
      const end = save => {
        if (done) return; done = true;
        if (save) { const n = Number(inp.value); r.v[c] = s.numeric[c] && inp.value.trim() !== '' && !isNaN(n) ? n : inp.value; if (r.d) r.d[c] = null; }
        refresh();
      };
      inp.addEventListener('blur', () => end(true));
      inp.addEventListener('keydown', e => { if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false); });
      td.replaceChildren(inp); inp.focus(); inp.select();
    }
    const thead = h('thead'), tbody = h('tbody'), pager = h('div', { class: 'ec-pt-pager' });
    function render() {
      const pages = Math.max(1, Math.ceil(view.length / size));
      page = Math.min(page, pages - 1);
      const start = page * size;
      thead.replaceChildren(h('tr', {}, ...s.cols.map((c, i) => h('th', {
        class: s.numeric[i] ? 'num' : null, 'aria-sort': sort.c === i && sort.dir ? (sort.dir > 0 ? 'ascending' : 'descending') : null,
        onclick: () => { sort = sort.c !== i ? { c: i, dir: 1 } : { c: i, dir: sort.dir === 1 ? -1 : sort.dir === -1 ? 0 : 1 }; page = 0; refresh(); }
      }, String(c) + (sort.c === i ? [' ↓', '', ' ↑'][sort.dir + 1] : '')))));
      tbody.replaceChildren(...view.slice(start, start + size).map(r => h('tr', {}, ...s.cols.map((_, c) => {
        const col = bg(c, r.v[c]);
        const td = h('td', { class: s.numeric[c] ? 'num' : null, style: col ? `background:${col};color:${lum(col) > 140 ? '#111' : '#fff'}` : null }, String(show(r, c)));
        if (editable.has(s.cols[c])) { td.title = 'Double-click to edit'; td.addEventListener('dblclick', () => edit(td, r, c)); }
        return td;
      }))));
      const go = (t, p, off) => h('button', { type: 'button', class: 'ec-btn', disabled: off, onclick: () => { page = p; render(); } }, t);
      pager.replaceChildren(h('span', {}, view.length ? `${start + 1}–${Math.min(start + size, view.length)} of ${view.length}` : 'No matching rows'),
        go('‹ Prev', page - 1, page === 0), go('Next ›', page + 1, page >= pages - 1));
    }
    function csv() {
      const cell = v => { v = v == null ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
      const text = [s.cols, ...view.map(r => r.v)].map(r => r.map(cell).join(',')).join('\n');
      const a = h('a', { href: URL.createObjectURL(new Blob(['\ufeff' + text], { type: 'text/csv' })), download: (s.name || 'table') + '.csv' });
      a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
    const sizes = [...new Set([5, 10, 20, 50, s.page_size])].sort((a, b) => a - b);
    $(id).replaceChildren(
      h('div', { class: 'ec-pt-toolbar' },
        h('input', { type: 'search', class: 'ec-text-input', placeholder: 'Search all columns', 'aria-label': 'Search all columns', oninput: e => { q = e.target.value.trim().toLowerCase(); page = 0; refresh(); } }),
        h('label', { class: 'ec-ctrl' }, lab('Rows'), W.select(sizes, sizes.indexOf(size), i => { size = sizes[i]; page = 0; render(); }, 'Rows per page')),
        h('button', { type: 'button', class: 'ec-btn', onclick: csv }, 'Download CSV')),
      h('div', { class: 'ec-table-wrap' }, h('table', { class: 'ec-table ec-pt' }, thead, tbody)), pager);
    refresh();
  };

  /* ---------- live apps (charmi.server) ---------- */
  C.app = function (cfg) {
    const state = {}, bar = $('cs-controls'), area = $('cs-chart-area');
    let ctrl = null;
    async function send() {
      ctrl?.abort();
      const mine = ctrl = new AbortController();
      document.body.classList.add('cs-busy');
      const url = new URL(location.href);
      for (const [k, v] of Object.entries(state)) url.searchParams.set(k, v);
      history.replaceState(null, '', url);
      try {
        const res = await fetch(cfg.url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(state), signal: mine.signal });
        if (!res.ok) throw new Error('Server error ' + res.status);
        swap(await res.json());
      } catch (e) {
        if (e.name === 'AbortError') return;
        for (const id in charts) dispose(id);
        area.replaceChildren(h('div', { class: 'ec-card ec-error' }, String(e.message || e)));
      }
      if (ctrl === mine) document.body.classList.remove('cs-busy');
    }
    function swap(frag) {
      const t = document.createElement('template');
      t.innerHTML = frag.html;
      for (const id of Object.keys(charts)) {       // keep live canvases so updates animate
        const el = t.content.getElementById(id), old = charts[id].el;
        if (el && el.classList.contains('ec-chart')) { old.style.height = el.style.height; el.replaceWith(old); } else dispose(id);
      }
      area.replaceChildren(t.content);
      for (const id in watched) if (!document.contains(watched[id].el)) { watched[id].io.disconnect(); delete watched[id]; }
      new Function(frag.script)();
    }
    const soon = debounce(send, 90);
    const set = (k, v, slow) => { state[k] = v; (slow ? soon : send)(); };
    for (const c of cfg.controls) {
      const body = h('div', { class: 'cs-ctrl-body' + (c.kind === 'range' ? ' cs-range' : '') });
      if (c.kind !== 'range') state[c.name] = c.value;
      if (c.kind === 'select' || c.kind === 'tabs') body.append(W[c.kind](c.options, Math.max(0, c.options.indexOf(c.value)), i => set(c.name, c.options[i]), c.label));
      else if (c.kind === 'text') body.append(W.text(c, v => set(c.name, v)));
      else if (c.kind === 'number') body.append(W.number(c, v => set(c.name, v)));
      else if (c.kind === 'checkbox') body.append(h('input', { type: 'checkbox', class: 'ec-cb', 'aria-label': c.label, checked: c.value, onchange: e => set(c.name, e.target.checked) }));
      else if (c.kind === 'slider') {
        const show = v => c.fmt.replace('{v}', C.fmt(+v).replace(/,/g, c.commas ? ',' : ''));
        const out = h('output', { class: 'ec-slider-val' }, show(c.value));
        body.append(h('input', { type: 'range', class: 'ec-slider', 'aria-label': c.label, min: c.min, max: c.max, step: c.step, value: c.value, oninput: e => { out.textContent = show(e.target.value); set(c.name, +e.target.value, true); } }), out);
      } else if (c.kind === 'range') {
        const lo = c.name + '_low', hi = c.name + '_high', out = h('output', { class: 'ec-slider-val' });
        [state[lo], state[hi]] = c.value;
        const paint = () => { out.textContent = `${state[lo]} – ${state[hi]}`; };
        const mk = (v, name, tag) => h('input', { type: 'range', class: 'ec-slider', 'aria-label': `${c.label} ${tag}`, min: c.min, max: c.max, step: c.step, value: v, oninput: () => {
          const x = +a.value, y = +b.value; state[lo] = Math.min(x, y); state[hi] = Math.max(x, y); paint(); soon();
        } });
        const a = mk(c.value[0], lo, 'from'), b = mk(c.value[1], hi, 'to');
        paint(); body.append(a, b, out);
      }
      bar.append(h('div', { class: 'cs-ctrl-group' }, lab(c.label), body));
    }
    if (!cfg.controls.length) bar.hidden = true;
    if (cfg.refresh) setInterval(() => { if (!document.hidden) send(); }, cfg.refresh * 1000);
  };

  C.copy = function (btn) {
    const text = btn.parentElement.querySelector('code').textContent;
    const done = () => { btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = 'Copy'; }, 1400); };
    const fallback = () => {               // clipboard access is blocked in many iframes
      const t = h('textarea', { value: text }); document.body.append(t); t.select();
      try { if (document.execCommand('copy')) done(); } finally { t.remove(); }
    };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
  };

  /* Inside a notebook iframe: grow to fit the content. */
  C.autosize = function () {
    let frame; try { frame = window.frameElement; } catch (e) { return; }
    if (!frame) return;
    const page = document.querySelector('.ec-page');
    new ResizeObserver(() => { frame.style.height = Math.ceil(page.getBoundingClientRect().height + 8) + 'px'; }).observe(page);
  };
})();
