'use strict';
/* Yoraito Reporting: budget analysis app. No build step; all text is added as text nodes, never as raw HTML. */

/* ============================== helpers ============================== */
// The DOM prints null and false as the words "null" and "false". Optional parts of a page are written as `cond ? node : null`, so drop those here, once, for every call.
for (const name of ['append', 'prepend', 'replaceChildren']) {
  const original = Element.prototype[name];
  Element.prototype[name] = function (...kids) { return original.apply(this, kids.flat(Infinity).filter(k => k != null && k !== false)); };
}
const $ = id => document.getElementById(id);
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v; else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k === 'value') n.value = v; else if (v === true) n.setAttribute(k, ''); else n.setAttribute(k, v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  return n;
}
const SVGNS = 'http://www.w3.org/2000/svg';
function svg(tag, attrs, ...kids) {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
  for (const kid of kids) if (kid != null) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  return n;
}
function icon(paths) { return svg('svg', {viewBox: '0 0 24 24'}, ...paths.map(d => svg('path', {d}))); }
let toastTimer;
function toast(msg, isErr) {
  const t = $('toast'); t.textContent = msg; t.style.background = isErr ? '#c0392b' : '#222'; t.style.display = 'block';
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.style.display = 'none', isErr ? 8000 : 3200);
}
function dialog(title, text, {input, password, okLabel = 'OK', danger = false, placeholder = ''} = {}) {
  return new Promise(resolve => {
    const field = input ? el('input', {type: password ? 'password' : 'text', placeholder, maxlength: 300, autocomplete: password ? 'new-password' : 'off'}) : null;
    const dlg = el('dialog', {}, el('h3', {}, title), text ? el('p', {}, text) : null, field,
      el('div', {class: 'row'}, el('button', {class: 'btn sec', type: 'button', onclick: () => dlg.close('cancel')}, 'Cancel'),
        el('button', {class: 'btn' + (danger ? ' danger' : ''), type: 'button', onclick: () => dlg.close('ok')}, okLabel)));
    dlg.addEventListener('close', () => { const ok = dlg.returnValue === 'ok', v = field ? field.value : ''; dlg.remove(); resolve(ok ? (input ? v : true) : null); });
    if (field) field.addEventListener('keydown', e => { if (e.key === 'Enter') dlg.close('ok'); });
    document.body.append(dlg); dlg.showModal(); if (field) field.focus();
  });
}
const stateBox = (title, hint, action) => el('div', {class: 'state'}, el('b', {}, title), hint || '', action ? el('div', {style: 'margin-top:14px'}, action) : null);
const loadingBox = label => el('div', {class: 'state'}, el('span', {class: 'spin'}), label || 'Loading…');
const errorBox = (msg, retry) => el('div', {class: 'banner err'}, el('b', {}, 'Something went wrong. '), msg || 'Unknown error.',
  retry ? el('button', {class: 'btn small sec', style: 'margin-left:10px', onclick: retry}, 'Try again') : null);

/* ============================== state & api ============================== */
const UNITS = {units: [1, ''], thousands: [1e3, ' K'], lakhs: [1e5, ' L'], millions: [1e6, ' M'], crores: [1e7, ' Cr']};
const store = {get(k, d) { try { return localStorage.getItem('yoraito.' + k) ?? d; } catch (e) { return d; } }, set(k, v) { try { localStorage.setItem('yoraito.' + k, v); } catch (e) {} }};
const S = {me: null, user: null, ws: null, data: null, res: null, review: null, period: [], unit: store.get('unit', 'units'), collapsed: store.get('collapsed', '0') === '1',
           pl: {q: '', section: 'all', status: 'all', sort: 'impact', dir: -1}, analysisTab: 'drivers', dataTab: 'tb', error: null};

async function api(path, {method = 'GET', body, form, quiet} = {}) {
  let res;
  try {
    res = await fetch(path, form ? {method, body: form} : {method, headers: body ? {'Content-Type': 'application/json'} : {}, body: body ? JSON.stringify(body) : undefined});
  } catch (e) { throw new Error('Cannot reach the app. Is the server still running?'); }
  let j = null; try { j = await res.json(); } catch (e) {}
  if (!res.ok) { const d = j && j.detail, err = new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => x.msg).join('; ') : 'HTTP ' + res.status); err.status = res.status; throw err; }
  return j;
}
const can = () => true;                       // one local user: everything is allowed
async function copyText(text) {
  try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; } } catch (e) {}
  const ta = el('textarea', {style: 'position:fixed;left:-9999px;top:0', 'aria-hidden': 'true'}); ta.value = text; document.body.append(ta); ta.select();      // plain-http pages have no clipboard API
  let ok = false; try { ok = document.execCommand('copy'); } catch (e) {} ta.remove(); return ok;
}
const csvCell = v => { let t = v == null ? '' : String(v); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(t) && isNaN(Number(t))) t = "'" + t; return /[",\n\r]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; };
function downloadCSV(name, rows) {
  const blob = new Blob(['\ufeff' + rows.map(r => r.map(csvCell).join(',')).join('\r\n')], {type: 'text/csv;charset=utf-8'});
  const a = el('a', {href: URL.createObjectURL(blob), download: name}); document.body.append(a); a.click(); a.remove();
}
const exportBtn = (name, build) => el('button', {class: 'btn sec small no-print', onclick: () => { try { downloadCSV(name, build()); } catch (e) { toast(e.message, true); } }}, '⬇ CSV');
const sym = () => (S.data && S.data.symbol) || '';
function fmt(v) {
  if (v == null || v === '') return '—';
  const [div, suffix] = UNITS[S.unit] || UNITS.units, n = Number(v) / div;
  return (n < 0 ? '-' : '') + sym() + Math.abs(n).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + suffix;
}
const short = v => { const n = Number(v), a = Math.abs(n); return a >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : a >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : n.toFixed(0); };
const signed = v => v == null || v === '' ? '—' : (Number(v) > 0 ? '+' : '') + fmt(v);
const pct = v => v == null ? '—' : (Number(v) > 0 ? '+' : '') + Number(v).toFixed(1) + '%';
const label = s => String(s || '').replace(/_/g, ' ');
const pill = (s, text) => el('span', {class: 'pill ' + s}, text || label(s));
const when = iso => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleString(undefined, {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'}); };
const reportId = () => ((S.ws.active_id || 'report') + ':' + (S.period.join('_') || 'all')).replace(/[^\w.:\-]+/g, '-').slice(0, 120);
const analysisInput = () => ({...S.data, period_months: S.period, months_elapsed: Math.max(1, S.period.length || (S.data.months || []).length || 1)});

/* ============================== boot ============================== */
async function boot() {
  try { S.me = await api('/api/auth/me', {quiet: true}); } catch (e) { $('root').replaceChildren(errorBox(e.message, boot)); return; }
  S.user = S.me.user;
  await loadWorkspace();
}

async function loadWorkspace() {
  $('root').replaceChildren(loadingBox('Opening your workspace…'));
  try { S.ws = await api('/api/insights/workspace'); } catch (e) { if (S.user) $('root').replaceChildren(errorBox(e.message, loadWorkspace)); return; }
  S.data = S.ws.data;
  const months = S.data.months || [], saved = JSON.parse(store.get('period:' + S.ws.active_id, 'null') || 'null');
  S.period = saved && saved.length && saved.every(m => months.includes(m)) ? saved : (S.data.period_months && S.data.period_months.length ? S.data.period_months : months.slice(-1));
  renderShell();
  await analyze();
}

let analyzeSeq = 0;
async function analyze(retry = true) {
  const mine = ++analyzeSeq;                                                             // a slower, older answer must never replace a newer one
  S.error = null;
  const view = $('view'); if (view) view.replaceChildren(loadingBox('Analysing…'));
  let res, review, error = null;
  try {
    res = await api('/api/insights/analyze', {method: 'POST', body: analysisInput()});
    review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/status`, {method: 'POST', body: {}});
  } catch (e) {
    if (!S.user) return;
    if (retry && /unknown period month/.test(e.message) && (S.data.months || []).length) {                  // the saved period is not in this dataset (it was rebuilt, or the server restarted): use the latest month
      S.period = S.data.months.slice(-1); store.set('period:' + S.ws.active_id, JSON.stringify(S.period)); return analyze(false);
    }
    error = e.message;
  }
  if (mine !== analyzeSeq) return;
  if (error) { S.error = error; S.res = null; } else { S.res = res; S.review = review; }
  renderTopbar(); renderNav(); route();
}

/* ============================== shell ============================== */
const NAV = [
  ['overview', 'Overview', ['M4 12 12 4l8 8', 'M6 10v9h12v-9'], 'view'],
  ['score', 'Scorecard', ['M4 17a8 8 0 0 1 16 0', 'M12 17l4-5', 'M4 20h16'], 'view'],
  ['pl', 'P&L: budget vs actual', ['M5 19V10', 'M12 19V5', 'M19 19v-6'], 'view'],
  ['analysis', 'Analysis', ['M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12z', 'M15.5 15.5 20 20'], 'view'],
  ['bs', 'Balance sheet', ['M5 20V9', 'M10 20V5', 'M15 20v-8', 'M20 20V7'], 'view'],
  ['cf', 'Cash flow', ['M4 8h13l-3-3', 'M20 16H7l3 3'], 'view'],
  ['surplus', 'Surplus', ['M12 4v16', 'M16 7.5H10a2.3 2.3 0 0 0 0 4.6h4a2.3 2.3 0 0 1 0 4.6H8'], 'view'],
  ['fx', 'Revenue FX', ['M4 17 10 11l4 4 6-7', 'M15 8h5v5'], 'view'],
  ['checks', 'Checks', ['M5 5h14v14H5z', 'M8.5 12.3l2.2 2.2 4.3-4.8'], 'view'],
  ['reports', 'Reports', ['M7 3.5h7l4 4V20H6V3.5z', 'M9 13h6M9 16.5h6'], 'view'],
  ['review', 'Review & sign-off', ['M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z', 'M8.5 12.2l2.3 2.3 4.7-5'], 'view'],
  ['data', 'Data', ['M12 4v11', 'M8 11.5 12 15.5l4-4', 'M5 18v1h14v-1'], 'view'],
];
const TITLES = {overview: 'Overview', score: 'Business scorecard', pl: 'P&L: budget vs actual', analysis: 'Analysis', fx: 'Revenue: volume vs exchange rate', bs: 'Balance sheet', cf: 'Cash flow', surplus: 'Surplus', checks: 'Reliability checks',
                reports: 'Reports', review: 'Review & sign-off', data: 'Data'};

function renderShell() {
  document.title = 'Yoraito Reporting';
  $('root').replaceChildren(el('div', {class: 'app' + (S.collapsed ? ' collapsed' : ''), id: 'app'},
    el('aside', {class: 'side', 'aria-label': 'Main'}, el('div', {class: 'top'}, el('a', {class: 'brand', href: '#/overview', 'aria-label': 'Yoraito Reporting: overview', style: 'text-decoration:none'},
      el('img', {src: '/insights/brand/reporting-lockup-paper-transparent.svg', alt: 'Yoraito Reporting'})), el('img', {class: 'mark', src: '/insights/brand/mark-paper.svg', alt: 'Yoraito Reporting'}),
      el('button', {class: 'toggle', title: 'Collapse or expand the menu', 'aria-label': 'Collapse or expand the menu', onclick: () => { S.collapsed = !S.collapsed; store.set('collapsed', S.collapsed ? '1' : '0'); $('app').classList.toggle('collapsed', S.collapsed); }}, '‹')),
      el('div', {class: 'dataset', id: 'ds'}), el('nav', {class: 'nav', id: 'nav'}),
      aiToggle()),
    el('div', {class: 'main'}, el('header', {class: 'topbar', id: 'topbar'}), el('main', {id: 'view', tabindex: '-1'}),
      el('div', {class: 'footer'}, el('span', {}, 'Yoraito Reporting · all figures computed by code, never by AI')))));
  window.removeEventListener('hashchange', route); window.addEventListener('hashchange', route);
  aiLoad();
}

function renderNav() {
  const nav = $('nav'); if (!nav) return;
  const checks = S.res ? S.res.checks : null, issues = checks ? checks.warn + checks.fail : 0;
  const cur = parseHash().name;
  nav.replaceChildren(...NAV.filter(n => can(n[3])).flatMap(([id, text, paths]) => [
    el('a', {href: '#/' + id, 'aria-current': cur === id ? 'page' : null, title: text}, icon(paths), el('span', {class: 'label'}, text),
      id === 'checks' && issues ? el('span', {class: 'badge label', style: checks.critical ? '' : 'background:#d99a00'}, issues) : null)]).filter(Boolean));
  const ds = $('ds'); if (ds) ds.replaceChildren(el('b', {}, S.ws.title), S.ws.demo ? el('span', {}, 'Sample data') : null);
}

function renderTopbar() {
  const bar = $('topbar'); if (!bar) return;
  const months = S.data.months || [], hasMonths = months.length && S.data.lines.some(l => l.months);
  const sel = new Set(S.period);
  const setPeriod = list => { if (!list.length) { toast('Pick at least one month.', true); return; } S.period = list; store.set('period:' + S.ws.active_id, JSON.stringify(list)); analyze(); };
  const boxes = months.map(m => el('label', {}, el('input', {type: 'checkbox', checked: sel.has(m), value: m}), m));
  const menu = hasMonths ? el('details', {class: 'menu', id: 'pmenu'}, el('summary', {}, 'Period: ' + (S.period.length === months.length && months.length > 1 ? 'all months' : S.period.join(', '))),
    el('div', {class: 'pop'}, ...boxes,
      el('div', {class: 'row'}, el('button', {class: 'btn small sec', onclick: () => setPeriod(months.slice(-1))}, 'Latest month'), el('button', {class: 'btn small sec', onclick: () => setPeriod([...months])}, 'All months')),
      el('button', {class: 'btn small', onclick: () => setPeriod(boxes.map(b => b.querySelector('input')).filter(i => i.checked).map(i => i.value))}, 'Apply'))) : null;
  const unit = el('label', {class: 'ctl'}, 'Units', el('select', {'aria-label': 'Units', onchange: e => { S.unit = e.target.value; store.set('unit', S.unit); renderTopbar(); route(); }},
    Object.keys(UNITS).map(u => el('option', {value: u, selected: u === S.unit}, u))));
  const name = parseHash().name, general = name === 'data';       // period and units do not apply to these pages
  bar.replaceChildren(...[el('div', {}, el('h1', {}, TITLES[name] || 'Overview'), el('div', {class: 'sub'}, S.ws.title + (S.res && !general ? ' · ' + (S.res.period_months.join(', ') || 'all periods') : ''))),
    el('span', {class: 'grow'}), general ? null : menu, general ? null : unit,
    hasMonths ? el('button', {class: 'btn small no-print', title: 'Complete MIS: Summary P&L, Summary BS with a check row, cash flow, metrics and adjustments for every month, with live formulas', onclick: ev => downloadPack(ev.currentTarget)}, '⬇ Download MIS') : null].filter(Boolean));
}

function parseHash() {
  const [name, ...rest] = (location.hash.replace(/^#\/?/, '') || 'overview').split('/');
  return {name: name || 'overview', param: rest.length ? decodeURIComponent(rest.join('/')) : null};
}

const VIEWS = () => ({overview: viewOverview, score: viewScore, pl: viewPL, analysis: viewAnalysis, fx: viewFX, bs: viewBS, cf: viewCF, surplus: viewSurplus, checks: viewChecks, reports: viewReports, review: viewReview, data: viewData});
function route() {
  if (!S.user || !$('view')) return;
  let {name, param} = parseHash();
  if (!VIEWS()[name]) { location.hash = '#/overview'; return; }
  closeDrawer();
  renderNav(); renderTopbar();
  if (AI.open && !AI.msgs.length && !AI.busy) aiRender();
  const needsData = name !== 'data';
  const host = $('view');
  if (needsData && S.error) { host.replaceChildren(errorBox(S.error, analyze)); return; }
  if (needsData && !S.res) { host.replaceChildren(loadingBox('Analysing…')); return; }
  try { host.replaceChildren(VIEWS()[name](param)); } catch (e) { console.error(e); host.replaceChildren(errorBox(e.message)); }
  if (name === 'pl' && param) openLine(param);
  host.scrollTop = 0;
}

/* ============================== charts ============================== */
function barChart(items, {a = 'Actual', b = 'Budget', height = 190} = {}) {
  const W = 560, H = height, L = 40, R = 10, T = 12, B = 26, w = W - L - R, h = H - T - B;
  const root = svg('svg', {class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${a} against ${b} by month`});
  const vals = items.flatMap(i => [Number(i.a), Number(i.b)]), max = Math.max(0, ...vals), min = Math.min(0, ...vals), span = (max - min) || 1;
  const y = v => T + h - ((v - min) / span) * h, zero = y(0);
  for (const g of [min, (min + max) / 2, max]) root.append(svg('line', {x1: L, x2: W - R, y1: y(g), y2: y(g), stroke: '#e3e5f0'}), svg('text', {x: 2, y: y(g) + 3}, short(g)));
  root.append(svg('line', {x1: L, x2: W - R, y1: zero, y2: zero, stroke: '#9a9484'}));
  const slot = w / items.length, bw = Math.min(34, slot / 2.6);
  items.forEach((it, i) => {
    const cx = L + slot * i + slot / 2;
    for (const [off, v, fill, nm] of [[-bw / 2 - 1, Number(it.a), '#26407f', a], [bw / 2 + 1, Number(it.b), '#d3cdbd', b]])
      root.append(svg('rect', {x: cx + off - bw / 2, y: Math.min(y(v), zero), width: bw, height: Math.max(1, Math.abs(y(v) - zero)), fill, rx: 2}, svg('title', {}, `${it.label}: ${nm} ${fmt(v)}`)));
    root.append(svg('text', {x: cx, y: H - 8, 'text-anchor': 'middle'}, it.label));
  });
  return root;
}
const legend = (...pairs) => el('div', {class: 'legend'}, pairs.map(([c, t]) => el('span', {}, el('b', {style: 'background:' + c}), t)));

function driverBars(drivers) {
  if (!drivers.length) return el('p', {class: 'muted'}, 'No line is away from its budget.');
  const max = Math.max(1, ...drivers.map(d => Math.abs(Number(d.profit_impact))));
  return el('div', {}, drivers.map(d => el('div', {class: 'hbar'}, el('a', {class: 'l', href: '#/pl/' + encodeURIComponent(d.line), title: d.line}, d.line),
    el('div', {class: 'track'}, el('i', {style: `width:${Math.abs(Number(d.profit_impact)) / max * 100}%;background:${Number(d.profit_impact) >= 0 ? 'var(--ok)' : 'var(--bad)'}`})),
    el('span', {class: 'v'}, fmt(d.profit_impact)))));
}

/* ============================== Overview ============================== */
function kpi(l, v, sub, cls, href) { return el(href ? 'a' : 'div', {class: 'kpi ' + (cls || ''), href}, el('span', {}, l), el('b', {}, v), el('small', {}, sub || '')); }

function viewOverview() {
  const r = S.res, b = r.bva, c = r.checks, rev = S.review, inc = Number(b.income.actual), margin = inc ? Number(b.net.actual) / inc * 100 : null;
  const attn = [];
  for (const k of c.checks.filter(k => k.status === 'fail')) attn.push(['var(--bad)', k.check + ': ' + k.detail, '#/checks', 'Fix']);
  for (const k of c.checks.filter(k => k.status === 'warn')) attn.push(['var(--amber)', k.check + ': ' + k.detail, '#/checks', 'Review']);
  if (b.counts.unbudgeted) attn.push(['var(--amber)', `${b.counts.unbudgeted} line(s) have amounts but no budget.`, '#/pl', 'See lines']);
  const tbp = (S.data.tb_periods || {})[(r.period_months || []).slice(-1)[0]], left = tbp && tbp.unmapped_accounts || [];
  if (left.length) attn.push(['var(--bad)', `${left.length} ledger(s) are not placed in the MIS and are left out: ${left.slice(0, 4).join(', ')}${left.length > 4 ? ' …' : ''}.`, '#/data', 'Place them']);
  const worst = b.drivers.find(d => Number(d.profit_impact) < 0);
  if (worst) attn.push(['var(--bad)', `Biggest drag on profit: ${worst.line}, ${fmt(Math.abs(Number(worst.variance)))} ${worst.section === 'expense' ? 'over' : 'below'} budget.`, '#/pl/' + encodeURIComponent(worst.line), 'Drill down']);
  if (rev.status !== 'approved') attn.push(['var(--brand)', rev.stale ? rev.reset_reason + ' It needs review again.' : `This report is ${rev.status}: nobody has signed it off yet.`, '#/review', 'Review']);
  const counts = b.counts, total = counts.favourable + counts.adverse + counts.on_track + counts.unbudgeted || 1;
  const seg = (n, c, t) => n ? el('i', {style: `width:${n / total * 100}%;background:${c}`, title: `${n} ${t}`}) : null;
  return el('div', {},
    S.ws.demo ? el('div', {class: 'banner info'}, el('b', {}, 'You are looking at sample data. '), 'Go to ', el('a', {href: '#/data'}, 'Data'), ' to upload a trial balance and build your own MIS, or import a budget from Excel.') : null,
    el('div', {class: 'kpis'},
      kpi('Income', fmt(b.income.actual), `budget ${fmt(b.income.budget)} · ${pct(b.income.variance_pct)}`, b.income.status, '#/pl'),
      kpi('Expenses', fmt(b.expenses.actual), `budget ${fmt(b.expenses.budget)} · ${pct(b.expenses.variance_pct)}`, b.expenses.status, '#/pl'),
      kpi('Net profit', fmt(b.net.actual), `budget ${fmt(b.net.budget)} · ${pct(b.net.variance_pct)}`, b.net.status, '#/pl'),
      kpi('Net margin', margin == null ? '—' : margin.toFixed(1) + '%', 'net profit as a share of income', margin == null ? '' : margin >= 10 ? 'ok' : margin >= 0 ? 'warn' : 'bad', '#/analysis'),
      kpi('Checks', `${c.pass}/${c.total}`, c.critical ? `${c.critical} critical: sign-off blocked` : `${c.warn} warning(s) · gate open`, c.critical ? 'bad' : c.warn ? 'warn' : 'ok', '#/checks'),
      kpi('Review', rev.status[0].toUpperCase() + rev.status.slice(1), rev.stale ? 'data changed since review' : rev.approved_by ? 'by ' + rev.approved_by : rev.prepared_by ? 'prepared by ' + rev.prepared_by : 'nobody has reviewed it', rev.status === 'approved' ? 'ok' : rev.status === 'rejected' ? 'bad' : '', '#/review')),
    el('div', {class: 'grid2'},
      el('div', {class: 'card'}, el('h2', {}, 'Net profit by month'), el('p', {class: 'sub'}, 'Actual against budget, from the monthly figures.'),
        r.trend.length ? [barChart(r.trend.map(t => ({label: t.month, a: t.net_actual, b: t.net_budget}))), legend(['#26407f', 'Actual'], ['#d3cdbd', 'Budget'])]
          : stateBox('No monthly figures', 'Add per-month actual and budget on the Data page to see a trend.')),
      el('div', {class: 'card'}, el('h2', {}, 'What moved profit'), el('p', {class: 'sub'}, 'Lines ranked by their effect on profit. Click one to drill down.'), driverBars(b.drivers))),
    el('div', {class: 'grid2'},
      el('div', {class: 'card'}, el('h2', {}, 'Needs attention'), el('p', {class: 'sub'}, 'Everything a reviewer should look at before signing off.'),
        attn.length ? attn.map(([colour, text, href, cta]) => el('div', {class: 'attn'}, el('span', {class: 'dot', style: 'background:' + colour}), el('span', {}, text), el('a', {href}, cta + ' →')))
          : el('p', {class: 'muted'}, 'Nothing needs attention. ✓')),
      el('div', {class: 'card'}, el('h2', {}, 'In short'), el('p', {class: 'sub'}, 'Written by code from the figures: repeatable, nothing estimated.'),
        el('pre', {class: 'narr'}, cleanNarrative(r.narrative)),
        el('div', {class: 'stack', style: 'margin-top:14px'}, seg(counts.favourable, 'var(--ok)', 'favourable'), seg(counts.on_track, '#b9bed6', 'on track'), seg(counts.unbudgeted, 'var(--amber)', 'unbudgeted'), seg(counts.adverse, 'var(--bad)', 'adverse')),
        legend(['var(--ok)', counts.favourable + ' favourable'], ['#b9bed6', counts.on_track + ' on track'], ['var(--amber)', counts.unbudgeted + ' unbudgeted'], ['var(--bad)', counts.adverse + ' adverse']))));
}
const cleanNarrative = t => String(t || '').replace(/\*\*/g, '').replace(/^_|_$/gm, '');

/* ============================== P&L ============================== */
function viewPL() {
  const b = S.res.bva, st = S.pl;
  const body = el('tbody'), search = el('input', {type: 'search', placeholder: 'Search lines…', value: st.q, 'aria-label': 'Search lines', oninput: e => { st.q = e.target.value; draw(); }});
  const mkSel = (key, opts) => el('select', {'aria-label': key, onchange: e => { st[key] = e.target.value; draw(); }}, opts.map(([v, t]) => el('option', {value: v, selected: st[key] === v}, t)));
  const sorts = {impact: r => Math.abs(Number(r.profit_impact)), variance: r => Math.abs(Number(r.variance)), actual: r => Number(r.actual), budget: r => Number(r.budget), name: r => r.line.toLowerCase()};
  const head = (key, text, num) => el('th', {class: 'sortable' + (num ? ' num' : ''), 'aria-sort': st.sort === key ? (st.dir > 0 ? 'ascending' : 'descending') : 'none', onclick: () => { st.dir = st.sort === key ? -st.dir : -1; st.sort = key; draw(); }}, text + (st.sort === key ? (st.dir > 0 ? ' ▲' : ' ▼') : ''));
  const row = r => el('tr', {class: 'click', tabindex: '0', onclick: () => { location.hash = '#/pl/' + encodeURIComponent(r.line); }, onkeydown: e => { if (e.key === 'Enter') location.hash = '#/pl/' + encodeURIComponent(r.line); }},
    el('td', {}, r.line, r.group ? el('span', {class: 'hint'}, '  ' + r.group) : null), el('td', {class: 'num'}, fmt(r.budget)), el('td', {class: 'num'}, fmt(r.actual)), el('td', {class: 'num'}, fmt(r.variance)), el('td', {class: 'num'}, pct(r.variance_pct)),
    el('td', {class: 'num', style: 'color:' + (Number(r.profit_impact) > 0 ? 'var(--ok)' : Number(r.profit_impact) < 0 ? 'var(--bad)' : 'inherit'), title: Number(r.profit_impact) >= 0 ? 'helps profit' : 'hurts profit'}, signed(r.profit_impact)),
    el('td', {style: 'width:110px'}, el('div', {class: 'bar', title: 'Effect on profit: ' + fmt(r.profit_impact)}, el('i', {class: Number(r.profit_impact) >= 0 ? 'pos' : 'neg', style: `width:${Math.abs(Number(r.profit_impact)) / (max || 1) * 100}%`}))), el('td', {}, pill(r.status)));
  const tot = (t, s, effect) => el('tr', {class: 'total'}, el('td', {}, t), el('td', {class: 'num'}, fmt(s.budget)), el('td', {class: 'num'}, fmt(s.actual)), el('td', {class: 'num'}, fmt(s.variance)), el('td', {class: 'num'}, pct(s.variance_pct)), el('td', {class: 'num'}, signed(effect)), el('td', {}), el('td', {}, pill(s.status)));
  const max = Math.max(1, ...b.rows.map(r => Math.abs(Number(r.profit_impact))));
  function draw() {
    const q = st.q.trim().toLowerCase(), pick = sec => b.rows.filter(r => r.section === sec && (st.section === 'all' || st.section === sec) && (st.status === 'all' || r.status === st.status) && (!q || (r.line + ' ' + r.group).toLowerCase().includes(q)))
      .sort((x, y) => { const f = sorts[st.sort], a = f(x), c = f(y); return (a < c ? -1 : a > c ? 1 : 0) * st.dir; });
    const inc = pick('income'), exp = pick('expense'), kids = [];
    if (inc.length) kids.push(...inc.map(row), tot('Total income', b.income, b.income.variance));
    if (exp.length) kids.push(...exp.map(row), tot('Total expenses', b.expenses, -Number(b.expenses.variance)));
    if (inc.length || exp.length) kids.push(tot('Net profit', b.net, b.net.variance));
    body.replaceChildren(...(kids.length ? kids : [el('tr', {}, el('td', {colspan: 8}, stateBox('No lines match', 'Clear the search or the filters.'))) ]));
  }
  draw();
  return el('div', {}, el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:10px'}, search,
      mkSel('section', [['all', 'Income and expenses'], ['income', 'Income only'], ['expense', 'Expenses only']]), mkSel('status', [['all', 'Any status'], ['adverse', 'Adverse'], ['favourable', 'Favourable'], ['unbudgeted', 'Unbudgeted'], ['on_track', 'On track']]),
      el('span', {class: 'grow'}), el('span', {class: 'hint'}, `Judged for profit; within ${b.tolerance_pct}% is on track. Profit effect: positive helps profit. Totals ignore the filters.`),
      exportBtn((S.ws.active_id || 'report') + '-pl.csv', () => [['Line', 'Section', 'Group', 'Budget', 'Actual', 'Variance', 'Variance %', 'Profit effect', 'Status'],
        ...b.rows.map(r => [r.line, r.section, r.group, r.budget, r.actual, r.variance, r.variance_pct, r.profit_impact, r.status])])),
    el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, head('name', 'Line'), head('budget', 'Budget', 1), head('actual', 'Actual', 1), head('variance', 'Variance', 1), el('th', {class: 'num'}, 'Var %'), head('impact', 'Profit effect', 1), el('th', {}, ''), el('th', {}, 'Status'))), body))));
}

/* line drill-down drawer */
function closeDrawer() { document.querySelectorAll('.scrim,.drawer').forEach(n => n.remove()); document.removeEventListener('keydown', escClose); }
const escClose = e => { if (e.key === 'Escape' && document.querySelector('.drawer')) location.hash = '#/pl'; };
function openLine(name) {
  const r = S.res.bva.rows.find(x => x.line === name);
  if (!r) { toast('That line is not in this period.', true); location.hash = '#/pl'; return; }
  const months = (S.res.line_months || {})[name] || [], thread = el('div', {class: 'thread'}), input = el('input', {type: 'text', placeholder: 'Add a comment on this line…', maxlength: 300, style: 'flex:1'});
  const drawThread = () => { const cs = (S.review.comments || []).filter(c => c.line === name);
    thread.replaceChildren(...(cs.length ? cs.map(c => el('div', {class: 'c'}, el('b', {}, c.author), ' ', el('small', {}, when(c.at)), el('div', {}, c.text))) : [el('p', {class: 'muted'}, 'No comments on this line yet.')])); };
  const send = async () => { if (!input.value.trim()) return;
    try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/comment`, {method: 'POST', body: {text: input.value, line: name}}); input.value = ''; drawThread(); }
    catch (e) { toast(e.message, true); } };
  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  drawThread();
  const close = () => { location.hash = '#/pl'; };
  document.body.append(el('div', {class: 'scrim', onclick: close}), el('aside', {class: 'drawer', role: 'dialog', 'aria-label': name},
    el('button', {class: 'x', 'aria-label': 'Close', onclick: close}, '×'), el('h2', {}, name), el('div', {class: 'row', style: 'margin:4px 0 14px'}, pill(r.status), el('span', {class: 'muted'}, `${label(r.section)}${r.group ? ' · ' + r.group : ''}`)),
    el('div', {class: 'kpis', style: 'grid-template-columns:repeat(2,1fr)'}, kpi('Budget', fmt(r.budget)), kpi('Actual', fmt(r.actual)), kpi('Variance', fmt(r.variance), pct(r.variance_pct), r.status), kpi('Effect on profit', fmt(r.profit_impact), Number(r.profit_impact) >= 0 ? 'helps profit' : 'hurts profit', Number(r.profit_impact) >= 0 ? 'favourable' : 'adverse')),
    months.length ? el('div', {}, el('h3', {style: 'font-size:.95rem;margin-bottom:6px'}, 'Month by month'), barChart(months.map(m => ({label: m.month, a: m.actual, b: m.budget}))), legend(['#26407f', 'Actual'], ['#d3cdbd', 'Budget']),
      el('div', {class: 'tablewrap', style: 'margin-top:8px'}, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, 'Month'), el('th', {class: 'num'}, 'Budget'), el('th', {class: 'num'}, 'Actual'), el('th', {class: 'num'}, 'Variance'))),
        el('tbody', {}, months.map(m => el('tr', {}, el('td', {}, m.month), el('td', {class: 'num'}, fmt(m.budget)), el('td', {class: 'num'}, fmt(m.actual)), el('td', {class: 'num'}, fmt(m.variance)))))))) : el('p', {class: 'muted'}, 'No monthly figures for this line.'),
    el('h3', {style: 'font-size:.95rem;margin:18px 0 6px'}, 'Comments'), thread,
    can('comment') ? el('div', {class: 'row', style: 'margin-top:8px'}, input, el('button', {class: 'btn small', onclick: send}, 'Add')) : el('p', {class: 'hint'}, 'Your role cannot add comments.')));
  document.addEventListener('keydown', escClose);
}

/* ============================== Analysis, FX, Checks ============================== */
function viewAnalysis() {
  const r = S.res, tabs = [['drivers', 'Drivers'], ['ratios', '% of revenue'], ['mom', 'Month on month'], ['rate', 'Run-rate']], body = el('div');
  const show = k => { S.analysisTab = k; tabBar.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.k === k)); body.replaceChildren(pane(k)); };
  const tabBar = el('div', {class: 'tabs', role: 'tablist'}, tabs.map(([k, t]) => el('button', {class: 'tab', role: 'tab', 'data-k': k, 'aria-selected': S.analysisTab === k, onclick: () => show(k)}, t)));
  const th = (cols) => el('thead', {}, el('tr', {}, cols.map((c, i) => el('th', {class: i ? 'num' : ''}, c))));
  function pane(k) {
    if (k === 'drivers') return el('div', {class: 'tablewrap'}, el('table', {}, th(['Group / line', 'Budget', 'Actual', 'Variance', 'Effect on profit']), el('tbody', {}, r.groups.flatMap(g => [
      el('tr', {class: 'total'}, el('td', {}, `${g.group} (${g.section})`), el('td', {class: 'num'}, fmt(g.budget)), el('td', {class: 'num'}, fmt(g.actual)), el('td', {class: 'num'}, fmt(g.variance)), el('td', {class: 'num'}, fmt(g.profit_impact))),
      ...g.drivers.map(d => el('tr', {class: 'click', onclick: () => { location.hash = '#/pl/' + encodeURIComponent(d.line); }}, el('td', {style: 'padding-left:28px'}, d.line), el('td', {class: 'num'}, fmt(d.budget)), el('td', {class: 'num'}, fmt(d.actual)), el('td', {class: 'num'}, fmt(d.variance)), el('td', {class: 'num'}, fmt(d.profit_impact))))]))));
    if (k === 'ratios') { const max = Math.max(1, ...r.ratios.map(x => Math.abs(Number(x.pct_of_revenue || 0))));
      return el('div', {class: 'tablewrap'}, el('table', {}, th(['Line', 'Actual', '% of revenue', '']), el('tbody', {}, r.ratios.map(x => el('tr', {}, el('td', {}, x.line, el('span', {class: 'hint'}, '  ' + x.section)), el('td', {class: 'num'}, fmt(x.actual)),
        el('td', {class: 'num'}, x.pct_of_revenue == null ? '—' : Number(x.pct_of_revenue).toFixed(1) + '%'), el('td', {style: 'width:200px'}, el('div', {class: 'bar'}, el('i', {class: x.section === 'income' ? 'pos' : 'neg', style: `width:${Math.abs(Number(x.pct_of_revenue || 0)) / max * 100}%`}))))))));
    }
    if (k === 'mom') { if (!r.mom.length) return stateBox('No monthly figures', 'Month-on-month needs per-month actuals on each line (Data page).');
      const months = (r.mom.find(x => x.deltas.length) || {deltas: []}).deltas.map(d => d.month);
      return el('div', {class: 'tablewrap'}, el('table', {}, th(['Line', ...months]), el('tbody', {}, r.mom.map(x => el('tr', {}, el('td', {}, x.line), ...x.deltas.map(d => el('td', {class: 'num', title: pct(d.pct)}, fmt(d.delta), el('div', {class: 'hint'}, pct(d.pct)))))))));
    }
    const rr = r.run_rate; if (!rr) return stateBox('No run-rate', 'Pick a period first.');
    return el('div', {class: 'kpis'}, kpi('Income per month', fmt(rr.income.monthly_run_rate), `over ${rr.income.months_elapsed} month(s)`), kpi('Income per year at this pace', fmt(rr.income.annualised)),
      kpi('Expenses per month', fmt(rr.expenses.monthly_run_rate), `over ${rr.expenses.months_elapsed} month(s)`), kpi('Expenses per year at this pace', fmt(rr.expenses.annualised)));
  }
  show(S.analysisTab);
  return el('div', {class: 'card'}, tabBar, body);
}

function viewFX() {
  const fx = S.res.fx; if (!fx) return el('div', {class: 'card'}, stateBox('No foreign-currency revenue', 'Add fx_lines on the Data page (budget and actual amount and rate per line).'));
  const t = fx.total;
  return el('div', {}, el('div', {class: 'banner info'}, `Of the ${fmt(t.total_variance)} revenue variance, ${fmt(t.volume_variance)} is volume (you sold more or less) and ${fmt(t.fx_variance)} is the exchange rate (${Number(t.fx_share_pct).toFixed(0)}% of the movement).`),
    el('div', {class: 'card'}, el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Line', 'Budget (foreign)', 'Actual (foreign)', 'Budget rate', 'Actual rate', 'Total variance', 'Volume', 'FX'].map((h, i) => el('th', {class: i ? 'num' : ''}, h)))),
      el('tbody', {}, ...fx.lines.map(l => el('tr', {}, el('td', {}, l.name), el('td', {class: 'num'}, Number(l.budget_foreign).toLocaleString()), el('td', {class: 'num'}, Number(l.actual_foreign).toLocaleString()), el('td', {class: 'num'}, l.budget_rate), el('td', {class: 'num'}, l.actual_rate),
        el('td', {class: 'num'}, fmt(l.total_variance)), el('td', {class: 'num'}, fmt(l.volume_variance)), el('td', {class: 'num'}, fmt(l.fx_variance)))),
        el('tr', {class: 'total'}, el('td', {}, 'Total'), el('td', {colspan: 4}), el('td', {class: 'num'}, fmt(t.total_variance)), el('td', {class: 'num'}, fmt(t.volume_variance)), el('td', {class: 'num'}, fmt(t.fx_variance))))))));
}

function viewChecks() {
  const c = S.res.checks;
  return el('div', {}, el('div', {class: 'banner ' + (c.gate_open ? 'ok' : 'err')}, c.gate_open ? el('b', {}, 'Sign-off gate open ✓ ') : el('b', {}, 'Sign-off gate closed. '), c.gate_open ? 'No critical check is failing.' : c.blockers.join(' · ')),
    el('div', {class: 'row', style: 'margin-bottom:12px'}, pill('pass', c.pass + ' pass'), pill('warn', c.warn + ' warn'), pill('fail', c.fail + ' fail'), el('span', {class: 'grow'}),
      el('button', {class: 'btn sec small', onclick: analyze}, 'Run checks again')),
    ...c.checks.map(k => el('div', {class: 'check ' + k.status}, el('span', {class: 'ic'}, {pass: '✓', warn: '⚠', fail: '✕'}[k.status]),
      el('div', {}, el('div', {}, el('b', {}, k.check), el('span', {class: 'sev ' + k.severity}, k.severity)), el('div', {class: 'd'}, k.detail)))));
}

/* ============================== Balance sheet and cash flow ============================== */
const sumOf = (list, f = x => x.amount) => list.reduce((a, x) => a + Number(f(x) || 0), 0);
/* ============================== scorecard: the view a CEO opens first ============================== */
const KPI_FMT = {percent: v => Number(v).toFixed(1) + '%', ratio: v => Number(v).toFixed(2), days: v => Number(v).toFixed(1) + ' days', months: v => Number(v).toFixed(1) + ' months', currency: v => fmt(v)};
const showKpi = (c, v) => v == null ? '—' : KPI_FMT[c.unit](v);
const deltaKpi = c => c.change == null ? 'no earlier month to compare' : (Number(c.change) === 0 ? 'unchanged' : (Number(c.change) > 0 ? '+' : '') + (c.unit === 'currency' ? fmt(c.change) : c.unit === 'percent' ? Number(c.change).toFixed(1) + ' pts' : c.unit === 'ratio' ? Number(c.change).toFixed(2) : Number(c.change).toFixed(1)) + ' vs last month');
const toneKpi = c => c.status === 'good' ? 'ok' : c.status === 'bad' ? 'bad' : c.status === 'watch' ? 'warn' : c.better === true ? 'ok' : c.better === false ? 'warn' : '';
function spark(values) {
  const pts = values.map((v, i) => v == null ? null : [i, Number(v)]).filter(Boolean);
  if (pts.length < 2) return null;
  const W = 120, H = 30, lo = Math.min(...pts.map(p => p[1])), hi = Math.max(...pts.map(p => p[1])), x = i => 3 + i / (values.length - 1) * (W - 6), y = v => hi === lo ? H / 2 : H - 4 - (v - lo) / (hi - lo) * (H - 8);
  const root = svg('svg', {class: 'spark', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'trend over the months'});
  root.append(svg('polyline', {points: pts.map(p => x(p[0]) + ',' + y(p[1])).join(' '), fill: 'none', stroke: '#26407f', 'stroke-width': 2, 'stroke-linejoin': 'round'}),
    svg('circle', {cx: x(pts[pts.length - 1][0]), cy: y(pts[pts.length - 1][1]), r: 3, fill: '#26407f'}));
  return root;
}

function viewScore() {
  const sc = S.res.scorecard;
  if (!sc) return el('div', {class: 'card'}, stateBox('No monthly figures yet', 'The scorecard compares months. Upload a trial balance for each month on the Data page.', el('a', {class: 'btn', href: '#/data'}, 'Go to Data')));
  const by = code => sc.cards.find(c => c.code === code), pctF = v => Number(v).toFixed(1) + '%', daysF = v => Number(v).toFixed(1) + ' d', hasAny = code => by(code).series.some(v => v != null);
  const num = (code, i) => by(code).series[i] == null ? 0 : Number(by(code).series[i]);
  const tile = (code, label, sub) => { const c = by(code); return el('div', {class: 'kpi ' + toneKpi(c), title: c.meaning + (c.rule ? ' · Rule of thumb: ' + c.rule : '')},
    el('span', {}, label || c.name), el('b', {}, showKpi(c, c.value)), el('small', {}, sub || deltaKpi(c)), spark(c.series)); };
  const cash = by('cash'), cover = by('cash_cover');
  const steps = sc.bridge.slice(0, 6), rest = sc.bridge.slice(6).reduce((a, s) => a + Number(s.value), 0);
  const bridge = sc.previous_month && sc.previous_profit != null ? [{label: sc.previous_month + ' profit', value: sc.previous_profit, kind: 'total'}, ...steps.map(s => ({label: s.label, value: s.value})),
    ...(Math.abs(rest) > 0.004 ? [{label: 'Everything else', value: rest}] : []), {label: sc.month + ' profit', value: sc.profit, kind: 'total'}] : null;
  const exp = new Map();
  for (const l of S.data.lines) { const cell = (l.months || {})[sc.month]; if (l.section === 'expense' && cell && Number(cell.actual) > 0) exp.set(l.group || 'Other expenses', (exp.get(l.group || 'Other expenses') || 0) + Number(cell.actual)); }
  const sections = [...new Set(sc.cards.map(c => c.section))];
  return el('div', {},
    el('div', {class: 'banner info'}, el('b', {}, sc.month + (sc.previous_month ? ' compared with ' + sc.previous_month : '') + '. '),
      'Every figure is worked out by code from your trial balances. Colours follow common rules of thumb, shown on hover and in the table below; they are a prompt to look, not a verdict.'),
    sc.has_balance_sheet ? null : el('div', {class: 'banner warn'}, 'No balance sheet for this month, so the cash, liquidity and working-capital measures are blank. Upload this month’s trial balance on the Data page.'),
    el('div', {class: 'kpis'},
      tile('revenue_growth', 'Revenue growth'), tile('gross_margin', 'Gross margin'), tile('ebitda', 'EBITDA', by('ebitda_margin').value == null ? deltaKpi(by('ebitda')) : pctF(by('ebitda_margin').value) + ' of revenue'),
      tile('net_profit_margin', 'Net profit margin'),
      el('div', {class: 'kpi ' + toneKpi(cover), title: cover.meaning + ' · Rule of thumb: ' + cover.rule}, el('span', {}, 'Cash and bank'), el('b', {}, showKpi(cash, cash.value)),
        el('small', {}, cover.value == null ? deltaKpi(cash) : 'pays ' + Number(cover.value).toFixed(1) + ' months of costs'), spark(cash.series)),
      tile('current_ratio', 'Current ratio')),
    el('div', {class: 'grid2'},
      chartCard('What changed profit', sc.previous_month ? `${sc.previous_month} profit to ${sc.month} profit, one step per kind of income or cost.` : 'Needs two months.',
        bridge && sc.bridge.length ? chartWaterfall(bridge) : stateBox('Nothing to compare yet', 'Add the next month’s trial balance to see what moved profit.')),
      chartCard('Margins over time', 'Gross, EBITDA and net profit as a share of revenue.', sc.months.length > 1 ? [chartBars({labels: sc.months, vf: pctF, series: [
        ...(hasAny('gross_margin') ? [{name: 'Gross margin', kind: 'line', color: '#26407f', values: sc.months.map((_, i) => num('gross_margin', i))}] : []),
        {name: 'EBITDA margin', kind: 'line', color: '#0aa3c2', values: sc.months.map((_, i) => num('ebitda_margin', i))},
        {name: 'Net profit margin', kind: 'line', color: '#8e44ad', values: sc.months.map((_, i) => num('net_profit_margin', i))}]}),
        legend(...[hasAny('gross_margin') ? ['#26407f', 'Gross margin'] : null, ['#0aa3c2', 'EBITDA margin'], ['#8e44ad', 'Net profit margin']].filter(Boolean))] : stateBox('One month so far', 'A trend needs at least two months.'))),
    el('div', {class: 'grid2'},
      chartCard('Cash and working capital', 'Cash and bank balance (bars) and working capital (line) at each month end.', sc.has_balance_sheet && hasAny('cash') ? [chartBars({labels: sc.months, series: [
        {name: 'Cash and bank', color: '#26407f', values: sc.months.map((_, i) => num('cash', i))}, {name: 'Working capital', kind: 'line', color: '#8e44ad', values: sc.months.map((_, i) => num('working_capital', i))}]}),
        legend(['#26407f', 'Cash and bank'], ['#8e44ad', 'Working capital'])] : stateBox('No balance sheets yet', 'Upload trial balances to see cash and working capital.')),
      chartCard('Days to collect and pay', 'How long customers take to pay, how long you take to pay suppliers, and how long stock sits.', hasAny('dso') && sc.months.length > 1 ? [chartBars({labels: sc.months, vf: daysF, series: [
        {name: 'Days to collect', kind: 'line', color: '#26407f', values: sc.months.map((_, i) => num('dso', i))}, {name: 'Days to pay suppliers', kind: 'line', color: '#0aa3c2', values: sc.months.map((_, i) => num('dpo', i))},
        ...(hasAny('dio') ? [{name: 'Days of stock', kind: 'line', color: '#e67e22', values: sc.months.map((_, i) => num('dio', i))}] : [])]}),
        legend(['#26407f', 'Days to collect'], ['#0aa3c2', 'Days to pay suppliers'], ...(hasAny('dio') ? [['#e67e22', 'Days of stock']] : []))] : stateBox('Not enough data', 'Needs receivables and payables in at least two months of trial balances.'))),
    el('div', {class: 'grid2'},
      chartCard('Where the money went', sc.month + ' costs by group.', exp.size ? chartDonut([...exp].map(([label, value]) => ({label, value}))) : stateBox('No costs this month', 'There are no expense amounts for this month.')),
      el('div', {class: 'card'}, el('h2', {}, 'How to read this'), el('p', {class: 'sub'}, 'A short guide for someone who is not an accountant.'),
        el('ul', {class: 'guide'},
          el('li', {}, el('b', {}, 'Growth '), 'says whether sales are rising or falling against last month.'),
          el('li', {}, el('b', {}, 'Margins '), 'say how much of each rupee or dollar of sales is left after costs. Falling margin with rising sales means costs are growing faster than sales.'),
          el('li', {}, el('b', {}, 'Cash cover '), 'is how many months of running costs the bank balance would pay if sales stopped.'),
          el('li', {}, el('b', {}, 'Current ratio '), 'compares what you can turn into cash soon with what you owe soon. Below 1 means bills due are bigger than the money coming.'),
          el('li', {}, el('b', {}, 'Days to collect '), 'is how long customers take to pay. If it climbs, profit is turning into unpaid invoices instead of cash.')))),
    el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:8px'}, el('h2', {class: 'grow'}, 'Every measure'),
      exportBtn((S.ws.active_id || 'report') + '-scorecard-' + sc.month + '.csv', () => [['Section', 'Measure', 'Unit', sc.month, sc.previous_month || '', 'Change', 'How it is worked out'], ...sc.cards.map(c => [c.section, c.name, c.unit, c.value ?? '', c.previous ?? '', c.change ?? '', c.formula])])),
      el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, 'Measure'), el('th', {class: 'num'}, sc.month), el('th', {class: 'num'}, sc.previous_month || 'Last month'), el('th', {class: 'num'}, 'Change'), el('th', {}, 'Signal'), el('th', {}, 'What it means and how it is worked out'))),
        el('tbody', {}, sections.flatMap(sec => [el('tr', {class: 'total'}, el('td', {colspan: 6}, sec)), ...sc.cards.filter(c => c.section === sec).map(c => el('tr', {},
          el('td', {style: 'padding-left:28px'}, c.name), el('td', {class: 'num'}, showKpi(c, c.value)), el('td', {class: 'num'}, showKpi(c, c.previous)), el('td', {class: 'num'}, c.change == null ? '—' : (Number(c.change) > 0 ? '+' : '') + (c.unit === 'currency' ? fmt(c.change) : Number(c.change).toFixed(c.unit === 'ratio' ? 2 : 1))),
          el('td', {}, c.status !== 'none' ? pill(c.status === 'good' ? 'ok' : c.status === 'bad' ? 'fail' : 'warn', c.status === 'good' ? 'Good' : c.status === 'bad' ? 'Weak' : 'Watch') : c.better == null ? '' : pill(c.better ? 'ok' : 'warn', c.better ? 'Better' : 'Worse')),
          el('td', {class: 'muted', style: 'font-size:.82rem'}, c.meaning + (c.meaning.endsWith('.') ? '' : '.'), c.rule ? ' Rule of thumb: ' + c.rule + '.' : '', el('code', {style: 'display:block;color:#6b7090'}, c.formula))))]))))));
}

function notFromTB(what) {
  return el('div', {class: 'card'}, stateBox('No ' + what, 'This is built from trial balances: upload one for each month on the Data page.'), el('p', {style: 'text-align:center'}, el('a', {class: 'btn', href: '#/data'}, 'Go to Data')));
}

function viewBS() {
  const b = S.res.balance_sheet; if (!b) return notFromTB('balance sheet');
  const prev = new Map((b.previous_lines || []).map(l => [l.section + '|' + l.line, Number(l.amount)]));
  const by = sec => b.lines.filter(l => l.section === sec), assets = by('asset'), liabs = by('liability'), eq = by('equity');
  const A = Number(b.totals.assets), L = Number(b.totals.liabilities), E = Number(b.totals.equity), diff = A - (L + E), profitIn = E - sumOf(eq);
  // the previous month's totals come from its own trial balance: its equity includes the profit not yet closed, as this month's does
  const PT = b.previous_lines && b.previous_totals ? {asset: Number(b.previous_totals.assets), liability: Number(b.previous_totals.liabilities), equity: Number(b.previous_totals.equity)} : null;
  const prevTotal = sec => !b.previous_lines ? null : PT ? PT[sec] : sumOf(b.previous_lines.filter(l => l.section === sec));
  const prevProfitIn = PT ? PT.equity - sumOf(b.previous_lines.filter(l => l.section === 'equity')) : null;
  const block = (title, rows, extra) => {
    const groups = [...new Set(rows.map(r => r.group || 'Other'))], out = [];
    for (const g of groups) {
      const items = rows.filter(r => (r.group || 'Other') === g);
      out.push(el('tr', {class: 'total'}, el('td', {}, g), el('td', {class: 'num'}, fmt(sumOf(items))), b.previous_lines ? el('td', {class: 'num'}, fmt(sumOf(items, x => prev.get(x.section + '|' + x.line)))) : null, b.previous_lines ? el('td', {class: 'num'}, signed(sumOf(items) - sumOf(items, x => prev.get(x.section + '|' + x.line)))) : null));
      for (const r of items) { const was = prev.get(r.section + '|' + r.line);
        out.push(el('tr', {}, el('td', {style: 'padding-left:28px'}, r.line), el('td', {class: 'num'}, fmt(r.amount)), b.previous_lines ? el('td', {class: 'num'}, was == null ? '—' : fmt(was)) : null, b.previous_lines ? el('td', {class: 'num'}, signed(Number(r.amount) - (was || 0))) : null)); }
    }
    if (extra) out.push(extra);
    return out;
  };
  const head = el('thead', {}, el('tr', {}, el('th', {}, 'As at ' + b.period), el('th', {class: 'num'}, b.period), b.previous_lines ? el('th', {class: 'num'}, b.previous_period) : null, b.previous_lines ? el('th', {class: 'num'}, 'Change') : null));
  const subtotal = (t, v, p) => el('tr', {class: 'total'}, el('td', {}, el('b', {}, t)), el('td', {class: 'num'}, el('b', {}, fmt(v))), b.previous_lines ? el('td', {class: 'num'}, p == null ? '—' : fmt(p)) : null, b.previous_lines ? el('td', {class: 'num'}, p == null ? '' : signed(v - p)) : null);
  const profitRow = Math.abs(profitIn) > 0.005 || Math.abs(prevProfitIn || 0) > 0.005 ? el('tr', {}, el('td', {style: 'padding-left:28px'}, 'Profit in the trial balance (not yet closed to equity)'), el('td', {class: 'num'}, fmt(profitIn)),
    b.previous_lines ? el('td', {class: 'num'}, prevProfitIn == null ? '' : fmt(prevProfitIn)) : null, b.previous_lines ? el('td', {class: 'num'}, prevProfitIn == null ? '' : signed(profitIn - prevProfitIn)) : null) : null;
  const funding = [...liabs, ...eq].reduce((m, r) => m.set(r.group || 'Other', (m.get(r.group || 'Other') || 0) + Number(r.amount)), new Map());
  if (Math.abs(profitIn) > 0.005) funding.set('Profit for the period', profitIn);
  const owns = assets.reduce((m, r) => m.set(r.group || 'Other', (m.get(r.group || 'Other') || 0) + Number(r.amount)), new Map());
  const toItems = m => [...m].filter(([, v]) => v > 0).map(([label, value]) => ({label, value}));
  return el('div', {},
    el('div', {class: 'banner ' + (Math.abs(diff) <= 0.5 ? 'ok' : 'err')}, Math.abs(diff) <= 0.5 ? el('b', {}, 'The balance sheet balances ✓ ') : el('b', {}, 'The balance sheet does not balance. '),
      `Assets ${fmt(A)} · liabilities ${fmt(L)} · equity ${fmt(E)}` + (Math.abs(diff) <= 0.5 ? '.' : ` · out by ${fmt(Math.abs(diff))}. A ledger is probably missing or placed in the wrong section.`)),
    b.basis === 'ytd' ? el('div', {class: 'banner info'}, 'This month was loaded from a year-to-date file. Balance sheet figures are closing balances either way.') : null,
    el('div', {class: 'grid2'}, chartCard('What the business owns', 'Assets by group.', chartDonut(toItems(owns))), chartCard('How it is funded', 'Liabilities, equity and profit by group.', chartDonut(toItems(funding)))),
    el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:8px'}, el('h2', {class: 'grow'}, 'Balance sheet'), exportBtn((S.ws.active_id || 'report') + '-balance-sheet-' + b.period + '.csv',
        () => [['Section', 'Group', 'Line', b.period, ...(b.previous_lines ? [b.previous_period] : [])], ...b.lines.map(l => [l.section, l.group, l.line, l.amount, ...(b.previous_lines ? [prev.get(l.section + '|' + l.line) ?? ''] : [])]),
          ['total', '', 'Profit in the trial balance', profitIn.toFixed(2), ...(b.previous_lines ? [prevProfitIn == null ? '' : prevProfitIn.toFixed(2)] : [])],
          ['total', '', 'Total assets', A.toFixed(2), ...(b.previous_lines ? [prevTotal('asset').toFixed(2)] : [])],
          ['total', '', 'Total liabilities and equity', (L + E).toFixed(2), ...(b.previous_lines ? [(prevTotal('liability') + prevTotal('equity')).toFixed(2)] : [])]])),
      el('div', {class: 'tablewrap'}, el('table', {}, head, el('tbody', {},
        ...block('Assets', assets), subtotal('Total assets', A, prevTotal('asset')),
        ...block('Liabilities', liabs), subtotal('Total liabilities', L, prevTotal('liability')),
        ...block('Equity', eq, profitRow), subtotal('Total equity', E, b.previous_lines ? prevTotal('equity') : null))))));
}

function viewCF() {
  const bs = S.res.balance_sheet, c = S.res.cash_flow;
  if (!bs) return notFromTB('cash flow statement');
  if (!c) {
    const months = S.data.months || [], later = months.length > 1 && bs.period === months[0] ? months[months.length - 1] : null;      // the file has later months: the first one just has nothing before it
    if (later) return el('div', {class: 'card'}, stateBox('Cash flow starts from the second month', `Cash flow is the change between two balance sheets. ${bs.period} is the first month in this file, so there is nothing before it to compare with. Choose ${months[1]} or any later month in the Period menu.`),
      el('p', {style: 'text-align:center'}, el('button', {class: 'btn', onclick: () => { S.period = [later]; store.set('period:' + S.ws.active_id, JSON.stringify(S.period)); analyze(); }}, 'Show ' + later)));
    return el('div', {class: 'card'}, stateBox('A cash flow statement needs a previous month', `Cash flow is the change between two balance sheets. ${bs.period} is the earliest month with a trial balance, so there is nothing to compare it with. Add the next month's trial balance on the Data page.`),
      el('p', {style: 'text-align:center'}, el('a', {class: 'btn', href: '#/data'}, 'Go to Data')));
  }
  const un = Number(c.unexplained), ok = Math.abs(un) <= 0.5, sec = k => c.rows.filter(r => r.section === k);
  const steps = [{label: 'Opening cash', value: c.opening_cash, kind: 'total'}, {label: 'Operating', value: c.operating}, {label: 'Investing', value: c.investing}, {label: 'Financing', value: c.financing},
    ...(ok ? [] : [{label: 'Unexplained', value: un}]), {label: 'Closing cash', value: c.closing_cash, kind: 'total'}];
  const part = (title, key, total) => [el('tr', {class: 'total'}, el('td', {}, title), el('td', {class: 'num'}, fmt(total))), ...sec(key).map(r => el('tr', {}, el('td', {style: 'padding-left:28px'}, r.label), el('td', {class: 'num'}, signed(r.amount))))];
  return el('div', {},
    el('div', {class: 'banner ' + (ok ? 'ok' : 'warn')}, ok ? el('b', {}, 'The cash flow explains the whole change in cash ✓ ') : el('b', {}, `${fmt(Math.abs(un))} of the change in cash is not explained. `),
      `Cash went from ${fmt(c.opening_cash)} (${c.previous_period}) to ${fmt(c.closing_cash)} (${c.period}), a change of ${signed(c.actual_change)}.` + (ok ? '' : ' That usually means a ledger is in the wrong section or group, or a month is missing between these two trial balances.')),
    el('div', {class: 'kpis'}, kpi('Operating', signed(c.operating), 'from running the business', Number(c.operating) >= 0 ? 'ok' : 'warn'), kpi('Investing', signed(c.investing), 'fixed assets bought or sold'), kpi('Financing', signed(c.financing), 'loans and equity'),
      kpi('Net change in cash', signed(c.net_change), 'as the statement explains it', Number(c.net_change) >= 0 ? 'ok' : 'warn')),
    el('div', {class: 'grid2'}, chartCard('Cash bridge', `Opening cash to closing cash, ${c.previous_period} to ${c.period}.`, chartWaterfall(steps), legend(['#9a9484', 'Opening and closing cash'], ['#1e8e4a', 'Cash in'], ['#c0392b', 'Cash out'])),
      el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:8px'}, el('h2', {class: 'grow'}, 'Cash flow statement'), exportBtn((S.ws.active_id || 'report') + '-cash-flow-' + c.period + '.csv',
        () => [['Section', 'Line', 'Amount'], ...c.rows.map(r => [r.section, r.label, r.amount]), ['total', 'Operating', c.operating], ['total', 'Investing', c.investing], ['total', 'Financing', c.financing], ['total', 'Net change', c.net_change],
          ['cash', 'Opening cash', c.opening_cash], ['cash', 'Closing cash', c.closing_cash], ['cash', 'Actual change in cash', c.actual_change], ['cash', 'Not explained', c.unexplained]])),
        el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, c.period), el('th', {class: 'num'}, 'Amount'))), el('tbody', {},
          ...part('Operating activities', 'operating', c.operating), ...part('Investing activities', 'investing', c.investing), ...part('Financing activities', 'financing', c.financing),
          el('tr', {class: 'total'}, el('td', {}, 'Net change in cash'), el('td', {class: 'num'}, fmt(c.net_change))), el('tr', {}, el('td', {}, 'Opening cash'), el('td', {class: 'num'}, fmt(c.opening_cash))),
          el('tr', {}, el('td', {}, 'Closing cash (from the balance sheet)'), el('td', {class: 'num'}, fmt(c.closing_cash))), ok ? null : el('tr', {}, el('td', {}, 'Not explained'), el('td', {class: 'num'}, fmt(c.unexplained)))))))),
    el('p', {class: 'hint'}, 'Indirect method: profit, plus depreciation, adjusted for the change in receivables, stock, payables and other current items. Worked out by code from the two balance sheets: nothing is estimated.'));
}

/* ============================== Reports ============================== */
const SURPLUS_KINDS = [['commitment', 'Commitments not in the P&L'], ['outflow', 'Less: cash paid that is not in the P&L'], ['inflow', 'Add: cash received that is not in the P&L'], ['noncash', 'Add: costs in the P&L that used no cash']];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
function viewSurplus() {
  const s = S.res.surplus;
  if (!s) return notFromTB('surplus');
  const saved = (S.data.surplus || {})[s.period] || {}, host = el('div'), range = s.months.length > 1 ? `${s.months[0]} to ${s.period}` : s.period;
  async function save(record) {
    const data = {...S.data, surplus: {...(S.data.surplus || {}), [s.period]: record}};
    try {
      await api(`/api/insights/datasets/${S.ws.active_id}`, {method: 'PUT', body: {data, expected_updated_at: S.ws.updated_at}});
      toast(`Surplus saved for ${s.period}.`); await loadWorkspace();
    } catch (e) { toast(e.message, true); if (e.status === 409) await loadWorkspace(); }
  }
  const file = el('input', {type: 'file', accept: '.xlsx', hidden: true, onchange: async () => {
    const f = file.files[0]; if (!f) return; const fd = new FormData(); fd.append('file', f); file.value = '';
    try {
      const r = await api('/api/insights/surplus/upload', {method: 'POST', form: fd}), off = Number(r.stated_profit) - Number(s.profit);
      if (Math.abs(off) > Math.max(100, Math.abs(Number(s.profit)) / 1e5) && !await dialog('Is this the right month?', `The sheet starts from a profit of ${num2(r.stated_profit)}, but this report has ${num2(s.profit)} for ${range}. It may be for another month.`, {okLabel: 'Use it anyway'})) return;
      if (r.period && r.period !== s.period) { toast(`This workbook's balance sheet ends in ${r.period}, but the page shows ${s.period}. Choose ${r.period} at the top, or another file.`, true); return; }
      await save({...r, fy_start: s.fy_start});
    } catch (e) { toast(e.message, true); }
  }});
  const upload = el('button', {class: 'btn sec small no-print', onclick: () => file.click()}, 'Read from Excel…');

  function show() {
    const edit = el('button', {class: 'btn sec small no-print', onclick: change}, s.entered ? 'Edit figures' : 'Type the figures');
    const steps = [{label: 'Profit after tax', value: s.profit, kind: 'total'}, ...s.sections.filter(x => Number(x.total)).map(x => ({label: {commitment: 'Commitments', outflow: 'Cash paid', inflow: 'Cash received', noncash: 'Non-cash costs'}[x.kind], value: x.total})), {label: 'Surplus', value: s.total, kind: 'total'}];
    host.replaceChildren(...[
      !s.entered ? el('div', {class: 'banner warn'}, el('b', {}, 'The cash items are not entered yet, so this is not the surplus. '), 'Profit, depreciation and deferred tax come from the report. Deposits, purchases of assets and tax refunds are not in a monthly trial balance: read them from the accountant’s workbook (its “Surplus” sheet, or its “Summary BS” sheet with last March beside the months) or type them in.')
        : s.stated_total != null ? el('div', {class: 'banner ' + (s.agrees ? 'ok' : 'warn')}, el('b', {}, s.agrees ? 'Agrees with the accountant’s sheet ✓ ' : 'Does not agree with the accountant’s sheet. '), `Sheet “${s.sheet}”: ${num2(s.stated_total)}. This report: ${num2(s.total)}. Difference: ${num2(s.difference)}` + (s.agrees && Number(s.difference) ? ' (rounding).' : '.')) : null,
      ...s.notes.map(n => el('div', {class: 'banner warn'}, n)),
      el('div', {class: 'kpis'}, kpi('Profit after tax', fmt(s.profit), range), kpi(s.entered ? 'Surplus available' : 'Before the cash items', fmt(s.total), s.entered ? 'can be paid out' : 'cash items not entered', s.entered ? (Number(s.total) >= 0 ? 'ok' : 'bad') : 'warn')),
      el('div', {class: 'grid2'}, chartCard('From profit to surplus', range + '.', chartWaterfall(steps), legend(['#9a9484', 'Profit and surplus'], ['#1e8e4a', 'Adds'], ['#c0392b', 'Takes away'])),
        el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:8px'}, el('h2', {class: 'grow'}, 'Surplus statement'), upload, edit, exportBtn((S.ws.active_id || 'report') + '-surplus-' + s.period + '.csv',
          () => [['Section', 'Line', 'Amount', 'Source'], ['', 'Profit after tax', s.profit, 'P&L'], ...s.sections.flatMap(x => x.lines.map(l => [x.title, l.name, l.amount, l.source === 'report' ? 'P&L' : 'entered'])), ['', s.entered ? 'Surplus available' : 'Before the cash items', s.total, '']])),
          el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, range), el('th', {class: 'num'}, 'Amount'))), el('tbody', {},
            el('tr', {class: 'total'}, el('td', {}, 'Profit after tax'), el('td', {class: 'num'}, fmt(s.profit))),
            ...s.sections.flatMap(x => [el('tr', {class: 'total'}, el('td', {}, x.title), el('td', {class: 'num'}, signed(x.total))),
              ...x.lines.map(l => el('tr', {}, el('td', {style: 'padding-left:28px'}, l.name, el('span', {class: 'hint'}, l.source === 'report' ? '  from the P&L' : '')), el('td', {class: 'num'}, signed(l.amount))))]),
            el('tr', {class: 'total'}, el('td', {}, el('b', {}, s.entered ? 'Surplus available' : 'Before the cash items')), el('td', {class: 'num'}, el('b', {}, fmt(s.total)))))))) ),
      el('p', {class: 'hint'}, 'Surplus is profit adjusted for cash: money spent that is not a cost in the P&L is taken off, and costs that used no cash are added back. Added up by code: nothing is estimated.'), file].filter(Boolean));
  }

  function change() {
    const rows = s.sections.flatMap(x => x.lines.filter(l => l.source === 'entered').map(l => ({kind: l.kind, name: l.name, amount: l.amount}))), body = el('tbody');
    const fy = el('select', {'aria-label': 'Month the financial year starts in'}, MONTH_NAMES.map((m, i) => el('option', {value: i + 1, selected: i + 1 === s.fy_start}, m)));
    const draw = () => body.replaceChildren(...rows.map((r, i) => el('tr', {},
      el('td', {}, el('select', {'aria-label': 'Type', onchange: e => { r.kind = e.target.value; }}, SURPLUS_KINDS.map(([k, t]) => el('option', {value: k, selected: r.kind === k}, t)))),
      el('td', {}, el('input', {type: 'text', 'aria-label': 'Name', maxlength: 120, value: r.name, oninput: e => { r.name = e.target.value; }})),
      el('td', {class: 'num'}, el('input', {type: 'text', inputmode: 'decimal', 'aria-label': 'Amount for ' + (r.name || 'new line'), style: 'text-align:right', value: String(r.amount), oninput: e => { r.amount = e.target.value; }})),
      el('td', {}, el('button', {class: 'btn small sec', onclick: () => { rows.splice(i, 1); draw(); }}, 'Remove')))));
    draw();
    host.replaceChildren(el('div', {class: 'card'}, el('h2', {}, `Surplus figures, ${range}`),
      el('p', {class: 'sub'}, 'Amounts in full units, for the financial year up to this month. Money out is negative (−3,000,000), money in is positive. Profit, depreciation and deferred tax are not here: they come from the report.'),
      el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, 'Type'), el('th', {}, 'Name'), el('th', {class: 'num'}, 'Amount'), el('th', {}, ''))), body)),
      el('div', {class: 'row', style: 'margin-top:10px'}, el('button', {class: 'btn sec', onclick: () => { rows.push({kind: 'outflow', name: '', amount: 0}); draw(); }}, 'Add a line'), el('label', {class: 'inline'}, 'Financial year starts in ', fy)),
      el('div', {class: 'row', style: 'margin-top:14px'}, el('button', {class: 'btn', onclick: () => {
        let lines; try { lines = rows.filter(r => r.name.trim() || num(r.amount)).map(r => ({...r, amount: num(String(r.amount).replace('−', '-'))})); } catch (e) { toast(e.message, true); return; }
        if (lines.some(l => !l.name.trim())) { toast('Give every line a name.', true); return; }
        save({...saved, lines, fy_start: Number(fy.value)});
      }}, 'Save'), el('button', {class: 'btn sec', onclick: show}, 'Cancel'))));
  }
  show();
  return host;
}

async function downloadMis(btn) {
  btn.disabled = true;
  try {
    const r = await fetch('/api/insights/report/mis', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(analysisInput())});
    if (!r.ok) throw new Error((await r.json()).detail || 'HTTP ' + r.status);
    const a = el('a', {href: URL.createObjectURL(await r.blob()), download: (S.ws.active_id || 'mis') + '-mis-report.xlsx'}); document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.message, true); } finally { btn.disabled = false; }
}
async function downloadPack(btn) {
  btn.disabled = true;
  try {
    const r = await fetch('/api/insights/report/mis-pack', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({dataset_id: S.ws.active_id})});
    if (!r.ok) throw new Error((await r.json()).detail || 'HTTP ' + r.status);
    const a = el('a', {href: URL.createObjectURL(await r.blob()), download: (S.ws.active_id || 'mis') + '-mis-pack.xlsx'}); document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.message, true); } finally { btn.disabled = false; }
}
/* ============================== charts ============================== */
const PALETTE = ['#26407f', '#8e44ad', '#0aa3c2', '#e67e22', '#34495e', '#e84393', '#7f8c8d', '#6c5ce7'];       // never green, amber or red: those only ever mean good, caution, bad
const axisFmt = v => { const [div, suffix] = UNITS[S.unit] || UNITS.units; return S.unit === 'units' ? short(v) : (v / div).toLocaleString('en-US', {maximumFractionDigits: 1}) + suffix.trim(); };
const trunc = (t, n) => String(t).length > n ? String(t).slice(0, n - 1) + '…' : String(t);
function niceScale(min, max, n = 4) {
  if (min === max) max = min + 1;
  const raw = (max - min) / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= raw) || 10 * mag;
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
  return {lo, hi, ticks};
}
const legendOf = series => legend(...series.map(s => [s.color, s.name]));
const chartCard = (title, sub, ...kids) => el('div', {class: 'card chartcard'}, el('h2', {}, title), sub ? el('p', {class: 'sub'}, sub) : null, ...kids);

/* bars (grouped or stacked), lines and areas on a shared axis */
function chartBars({labels, series, stacked = false, height = 250, vf = null}) {
  const f = vf || fmt, ax = vf || axisFmt;                                      // vf formats the axis and the tooltips: percentages and days are not money
  const W = 640, H = height, L = 56, R = 14, T = 16, B = 30, w = W - L - R, h = H - T - B;
  const root = svg('svg', {class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': series.map(s => s.name).join(', ') + ' by ' + labels.join(', ')});
  const bars = series.filter(s => (s.kind || 'bar') === 'bar'), lines = series.filter(s => s.kind === 'line' || s.kind === 'area');
  let lo = 0, hi = 0;
  labels.forEach((_, i) => {
    let pos = 0, neg = 0;
    for (const s of bars) { const v = Number(s.values[i] || 0); if (stacked) { v >= 0 ? pos += v : neg += v; } else { lo = Math.min(lo, v); hi = Math.max(hi, v); } }
    if (stacked) { lo = Math.min(lo, neg); hi = Math.max(hi, pos); }
    for (const s of lines) { const v = Number(s.values[i] || 0); lo = Math.min(lo, v); hi = Math.max(hi, v); }
  });
  const sc = niceScale(lo, hi), y = v => T + h - ((v - sc.lo) / (sc.hi - sc.lo)) * h, zero = y(0);
  for (const t of sc.ticks) root.append(svg('line', {x1: L, x2: W - R, y1: y(t), y2: y(t), stroke: t === 0 ? '#9a9484' : '#e3e5f0'}), svg('text', {x: L - 6, y: y(t) + 3, 'text-anchor': 'end'}, ax(t)));
  const slot = w / Math.max(1, labels.length), cx = i => L + slot * i + slot / 2, groupW = Math.min(slot * 0.74, stacked ? 56 : 40 * Math.max(1, bars.length));
  const posAcc = labels.map(() => 0), negAcc = labels.map(() => 0);
  bars.forEach((s, si) => labels.forEach((lab, i) => {
    const v = Number(s.values[i] || 0); if (!v) return;
    const bw = stacked ? groupW : groupW / bars.length, x = stacked ? cx(i) - groupW / 2 : cx(i) - groupW / 2 + si * bw;
    let top, bottom;
    if (stacked) { if (v >= 0) { bottom = y(posAcc[i]); posAcc[i] += v; top = y(posAcc[i]); } else { top = y(negAcc[i]); negAcc[i] += v; bottom = y(negAcc[i]); } }
    else { top = Math.min(y(v), zero); bottom = Math.max(y(v), zero); }
    root.append(svg('rect', {x: x + 0.5, y: top, width: Math.max(1, bw - 1), height: Math.max(1, bottom - top), fill: s.color, rx: 2}, svg('title', {}, `${lab} · ${s.name}: ${f(v)}`)));
  }));
  lines.forEach(s => {
    const pts = labels.map((_, i) => [cx(i), y(Number(s.values[i] || 0))]);
    if (s.kind === 'area') root.append(svg('path', {d: `M${pts[0][0]} ${zero} ` + pts.map(p => `L${p[0]} ${p[1]}`).join(' ') + ` L${pts[pts.length - 1][0]} ${zero} Z`, fill: s.color, 'fill-opacity': 0.14}));
    root.append(svg('polyline', {points: pts.map(p => p.join(',')).join(' '), fill: 'none', stroke: s.color, 'stroke-width': 2.5, 'stroke-linejoin': 'round'}));
    pts.forEach((p, i) => root.append(svg('circle', {cx: p[0], cy: p[1], r: 3.6, fill: '#fff', stroke: s.color, 'stroke-width': 2}, svg('title', {}, `${labels[i]} · ${s.name}: ${f(s.values[i])}`))));
  });
  const every = Math.ceil(labels.length / 9);
  labels.forEach((lab, i) => { if (i % every === 0) root.append(svg('text', {x: cx(i), y: H - 10, 'text-anchor': 'middle'}, trunc(lab, 12))); });
  return root;
}

/* a ring with a legend that shows each share */
function chartDonut(items, {size = 200} = {}) {
  const pos = items.filter(i => Number(i.value) > 0).sort((a, b) => b.value - a.value), total = pos.reduce((a, i) => a + Number(i.value), 0);
  if (!total) return stateBox('Nothing to show', 'There are no positive amounts for this chart.');
  const shown = pos.length > 7 ? [...pos.slice(0, 6), {label: `Other (${pos.length - 6})`, value: pos.slice(6).reduce((a, i) => a + Number(i.value), 0)}] : pos;
  const R = size / 2 - 6, r = R * 0.62, c = size / 2, pt = (ang, rad) => [c + rad * Math.cos(ang), c + rad * Math.sin(ang)];
  const root = svg('svg', {class: 'chart', viewBox: `0 0 ${size} ${size}`, role: 'img', 'aria-label': shown.map(i => i.label).join(', ')});
  let a = -Math.PI / 2;
  shown.forEach((it, i) => {
    const frac = Number(it.value) / total, a1 = a + frac * 2 * Math.PI, color = PALETTE[i % PALETTE.length], tip = svg('title', {}, `${it.label}: ${fmt(it.value)} (${(frac * 100).toFixed(1)}%)`);
    if (frac > 0.9999) root.append(svg('circle', {cx: c, cy: c, r: (R + r) / 2, fill: 'none', stroke: color, 'stroke-width': R - r}, tip));
    else { const [x0, y0] = pt(a, R), [x1, y1] = pt(a1, R), [x2, y2] = pt(a1, r), [x3, y3] = pt(a, r), big = frac > 0.5 ? 1 : 0;
      root.append(svg('path', {d: `M${x0} ${y0} A${R} ${R} 0 ${big} 1 ${x1} ${y1} L${x2} ${y2} A${r} ${r} 0 ${big} 0 ${x3} ${y3} Z`, fill: color, stroke: '#fff', 'stroke-width': 1.5}, tip)); }
    a = a1;
  });
  root.append(svg('text', {x: c, y: c - 1, 'text-anchor': 'middle', style: 'font-size:14px;font-weight:700;fill:#10192E'}, axisFmt(total)), svg('text', {x: c, y: c + 15, 'text-anchor': 'middle'}, 'total'));
  return el('div', {class: 'donut'}, el('div', {class: 'ring'}, root), el('div', {class: 'dlegend'}, shown.map((it, i) => el('div', {class: 'drow'}, el('b', {style: 'background:' + PALETTE[i % PALETTE.length]}),
    el('span', {title: it.label}, trunc(it.label, 26)), el('span', {class: 'v'}, `${(Number(it.value) / total * 100).toFixed(0)}% · ${fmt(it.value)}`)))));
}

/* budget profit -> each driver -> actual profit */
function chartWaterfall(steps, {height = 270} = {}) {
  const W = 640, H = height, L = 56, R = 14, T = 24, B = 50, w = W - L - R, h = H - T - B;
  const root = svg('svg', {class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Profit bridge: ' + steps.map(s => s.label).join(', ')});
  let run = 0;
  const bars = steps.map(s => { if (s.kind === 'total') { run = Number(s.value); return {from: 0, to: run, s}; } const from = run; run += Number(s.value); return {from, to: run, s}; });
  const sc = niceScale(Math.min(0, ...bars.flatMap(b => [b.from, b.to])), Math.max(0, ...bars.flatMap(b => [b.from, b.to]))), y = v => T + h - ((v - sc.lo) / (sc.hi - sc.lo)) * h;
  for (const t of sc.ticks) root.append(svg('line', {x1: L, x2: W - R, y1: y(t), y2: y(t), stroke: t === 0 ? '#9a9484' : '#e3e5f0'}), svg('text', {x: L - 6, y: y(t) + 3, 'text-anchor': 'end'}, axisFmt(t)));
  const slot = w / bars.length, bw = Math.min(56, slot * 0.62);
  bars.forEach((b, i) => {
    const x = L + slot * i + slot / 2, top = Math.min(y(b.from), y(b.to)), bottom = Math.max(y(b.from), y(b.to));
    const fill = b.s.kind === 'total' ? (i === 0 ? '#9a9484' : '#26407f') : (b.to >= b.from ? '#1e8e4a' : '#c0392b');
    root.append(svg('rect', {x: x - bw / 2, y: top, width: bw, height: Math.max(1.5, bottom - top), fill, rx: 2}, svg('title', {}, `${b.s.label}: ${b.s.kind === 'total' ? fmt(b.s.value) : (Number(b.s.value) > 0 ? '+' : '') + fmt(b.s.value)}`)));
    root.append(svg('text', {x, y: top - 5, 'text-anchor': 'middle', style: 'font-weight:600;fill:#10192E'}, (b.s.kind !== 'total' && Number(b.s.value) > 0 ? '+' : '') + axisFmt(b.s.value)));
    if (i < bars.length - 1) root.append(svg('line', {x1: x + bw / 2, x2: x + slot - bw / 2, y1: y(b.to), y2: y(b.to), stroke: '#9a9484', 'stroke-dasharray': '3 3'}));
    const words = String(b.s.label).split(' '), l1 = trunc(words.slice(0, Math.ceil(words.length / 2)).join(' '), 14), l2 = trunc(words.slice(Math.ceil(words.length / 2)).join(' '), 14);
    root.append(svg('text', {x, y: H - 30, 'text-anchor': 'middle'}, l1), svg('text', {x, y: H - 18, 'text-anchor': 'middle'}, l2));
  });
  return root;
}

/* horizontal grouped bars: one row per category, actual over budget */
function chartHBars(rows, {a = 'Actual', b = 'Budget'} = {}) {
  const rh = 38, L = 150, R = 96, T = 6, W = 640, H = rows.length * rh + T + 6, w = W - L - R;
  const root = svg('svg', {class: 'chart', viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${a} against ${b} by ${rows.map(r => r.label).join(', ')}`});
  const max = Math.max(1, ...rows.flatMap(r => [Math.abs(Number(r.a)), Math.abs(Number(r.b))])), x = v => (Math.abs(Number(v)) / max) * w;
  rows.forEach((r, i) => {
    const y0 = T + i * rh;
    root.append(svg('text', {x: L - 8, y: y0 + 18, 'text-anchor': 'end', style: 'fill:#10192E;font-size:11px'}, trunc(r.label, 22)),
      svg('rect', {x: L, y: y0 + 5, width: Math.max(1, x(r.a)), height: 12, fill: '#26407f', rx: 2}, svg('title', {}, `${r.label} · ${a}: ${fmt(r.a)}`)),
      svg('rect', {x: L, y: y0 + 19, width: Math.max(1, x(r.b)), height: 9, fill: '#d3cdbd', rx: 2}, svg('title', {}, `${r.label} · ${b}: ${fmt(r.b)}`)),
      svg('text', {x: L + Math.max(x(r.a), x(r.b)) + 6, y: y0 + 17, style: 'fill:#3f4760'}, `${axisFmt(r.a)} / ${axisFmt(r.b)}`));
  });
  return root;
}
const pctBars = rows => el('div', {}, rows.map(r => el('div', {class: 'hbar'}, el('span', {class: 'l', title: r.label}, r.label), el('div', {class: 'track'}, el('i', {style: `width:${Math.min(100, Math.abs(r.pct))}%;background:var(--brand)`})), el('span', {class: 'v'}, r.pct.toFixed(1) + '%'))));

/* ============================== Reports ============================== */
const TYPES = [['bar', 'Bars'], ['stacked', 'Stacked bars'], ['line', 'Line'], ['area', 'Area'], ['donut', 'Donut']];
const tilesKey = () => 'tiles:' + S.ws.active_id;
function defaultTiles() {
  const rows = S.res.bva.rows, inc = rows.filter(r => r.section === 'income').map(r => r.line), exp = rows.filter(r => r.section === 'expense').sort((a, b) => Number(b.actual) - Number(a.actual)).slice(0, 5).map(r => r.line);
  return [inc.length ? {id: 'd1', title: 'Income by month', type: 'stacked', metric: 'actual', lines: inc.slice(0, 4)} : null, exp.length ? {id: 'd2', title: 'Top 5 expenses', type: 'donut', metric: 'actual', lines: exp} : null].filter(Boolean);
}
const loadTiles = () => { const raw = store.get(tilesKey(), null); try { return raw ? JSON.parse(raw) : defaultTiles(); } catch (e) { return defaultTiles(); } };
const saveTiles = t => store.set(tilesKey(), JSON.stringify(t));

function tileChart(t) {
  const r = S.res, rows = r.bva.rows, names = new Set(rows.map(x => x.line)), lines = t.lines.filter(l => names.has(l));
  if (!lines.length) return stateBox('Lines not found', 'The lines chosen for this chart are not in this dataset.');
  const pick = l => rows.find(x => x.line === l), metric = t.metric === 'budget' ? 'budget' : 'actual';
  if (t.type === 'donut') return chartDonut(lines.map(l => ({label: l, value: pick(l)[metric]})), {size: 190});
  const lm = r.line_months || {}, withMonths = lines.every(l => lm[l] && lm[l].length > 1);
  const kind = t.type === 'line' ? 'line' : t.type === 'area' ? 'area' : 'bar';
  if (!withMonths) return el('div', {}, chartBars({labels: lines, series: t.metric === 'both' ? [{name: 'Actual', color: '#26407f', values: lines.map(l => pick(l).actual), kind}, {name: 'Budget', color: '#d3cdbd', values: lines.map(l => pick(l).budget), kind}]
      : [{name: label(metric), color: '#26407f', values: lines.map(l => pick(l)[metric]), kind}], height: 220}), el('p', {class: 'hint'}, 'Only one period is available, so lines are compared side by side.'));
  const labels = lm[lines[0]].map(m => m.month), series = [];
  lines.forEach((l, i) => {
    const color = PALETTE[i % PALETTE.length];
    if (t.metric === 'both' && t.type !== 'stacked') { series.push({name: l + ' (actual)', color, kind, values: lm[l].map(m => m.actual)}, {name: l + ' (budget)', color: color + '66', kind, values: lm[l].map(m => m.budget)}); }
    else series.push({name: l, color, kind: t.type === 'stacked' ? 'bar' : kind, values: lm[l].map(m => m[metric])});
  });
  return el('div', {}, chartBars({labels, series, stacked: t.type === 'stacked', height: 240}), legendOf(series));
}

function tileDialog() {
  return new Promise(resolve => {
    const rows = S.res.bva.rows, title = el('input', {type: 'text', placeholder: 'Chart title', maxlength: 60, value: ''}), type = el('select', {}, TYPES.map(([v, t]) => el('option', {value: v}, t))),
      metric = el('select', {}, [['actual', 'Actual'], ['budget', 'Budget'], ['both', 'Actual and budget']].map(([v, t]) => el('option', {value: v}, t))), q = el('input', {type: 'search', placeholder: 'Find a line…'});
    const boxes = rows.map(r => el('label', {class: 'pick', 'data-n': r.line.toLowerCase()}, el('input', {type: 'checkbox', value: r.line}), r.line, el('span', {class: 'hint'}, '  ' + label(r.section))));
    const list = el('div', {class: 'picklist'}, boxes);
    q.addEventListener('input', () => boxes.forEach(b => { b.hidden = !!q.value && !b.dataset.n.includes(q.value.toLowerCase()); }));
    const dlg = el('dialog', {style: 'max-width:520px'}, el('h3', {}, 'Add a chart'), el('p', {}, 'Choose the lines to show and how to draw them. Charts are saved in this browser for this dataset.'),
      el('div', {style: 'display:flex;flex-direction:column;gap:10px'}, el('label', {class: 'f'}, 'Title', title), el('div', {class: 'row'}, el('label', {class: 'f grow'}, 'Chart type', type), el('label', {class: 'f grow'}, 'Show', metric)), el('label', {class: 'f'}, 'Lines', q), list),
      el('div', {class: 'row'}, el('button', {class: 'btn sec', type: 'button', onclick: () => dlg.close('cancel')}, 'Cancel'), el('button', {class: 'btn', type: 'button', onclick: () => {
        const chosen = boxes.map(b => b.querySelector('input')).filter(i => i.checked).map(i => i.value);
        if (!chosen.length) { toast('Pick at least one line.', true); return; }
        dlg.close('ok'); resolve({id: 't' + Date.now(), title: title.value.trim() || chosen.slice(0, 2).join(', '), type: type.value, metric: metric.value, lines: chosen});
      }}, 'Add chart')));
    dlg.addEventListener('close', () => { dlg.remove(); if (dlg.returnValue !== 'ok') resolve(null); });
    document.body.append(dlg); dlg.showModal(); title.focus();
  });
}

function viewReports() {
  const r = S.res, b = r.bva, inc = Number(b.income.actual), margin = inc ? Number(b.net.actual) / inc * 100 : null, trend = r.trend, host = el('div');
  const monthly = trend.length > 1
    ? [chartBars({labels: trend.map(t => t.month), series: [{name: 'Income', color: '#26407f', values: trend.map(t => t.income_actual)}, {name: 'Expenses', color: '#d3cdbd', values: trend.map(t => t.expenses_actual)}, {name: 'Net profit', color: '#8e44ad', kind: 'line', values: trend.map(t => t.net_actual)}]}),
       legend(['#26407f', 'Income'], ['#d3cdbd', 'Expenses'], ['#8e44ad', 'Net profit'])]
    : [chartBars({labels: ['Income', 'Expenses', 'Net profit'], series: [{name: 'Actual', color: '#26407f', values: [b.income.actual, b.expenses.actual, b.net.actual]}, {name: 'Budget', color: '#d3cdbd', values: [b.income.budget, b.expenses.budget, b.net.budget]}]}), legend(['#26407f', 'Actual'], ['#d3cdbd', 'Budget'])];
  const drivers = b.drivers.slice(0, 5), explained = drivers.reduce((a, d) => a + Number(d.profit_impact), 0), other = Number(b.net.variance) - explained;
  const steps = [{label: 'Budget profit', value: b.net.budget, kind: 'total'}, ...drivers.map(d => ({label: d.line, value: d.profit_impact})), ...(Math.abs(other) > 0.005 ? [{label: 'All other lines', value: other}] : []), {label: 'Actual profit', value: b.net.actual, kind: 'total'}];
  const groups = r.groups, expG = groups.filter(g => g.section === 'expense').map(g => ({label: g.group, value: g.actual})), incG = groups.filter(g => g.section === 'income').map(g => ({label: g.group, value: g.actual}));
  const ratios = r.ratios.filter(x => x.section === 'expense' && x.pct_of_revenue != null).map(x => ({label: x.line, pct: Number(x.pct_of_revenue)})).sort((x, y) => y.pct - x.pct).slice(0, 8);
  const fx = r.fx ? chartCard('Revenue variance: volume vs exchange rate', 'How much of the revenue variance is selling more or less, and how much is the currency.', chartBars({labels: [...r.fx.lines.map(l => l.name), 'Total'], stacked: true, height: 230,
      series: [{name: 'Volume', color: '#26407f', values: [...r.fx.lines.map(l => l.volume_variance), r.fx.total.volume_variance]}, {name: 'Exchange rate', color: '#0aa3c2', values: [...r.fx.lines.map(l => l.fx_variance), r.fx.total.fx_variance]}]}),
    legend(['#26407f', 'Volume'], ['#0aa3c2', 'Exchange rate'])) : null;
  const tilesBox = el('div', {class: 'tiles'});
  let tiles = loadTiles();
  const drawTiles = () => tilesBox.replaceChildren(...(tiles.length ? tiles.map(t => el('div', {class: 'card chartcard'}, el('div', {class: 'row', style: 'margin-bottom:4px'}, el('h2', {class: 'grow'}, t.title), el('span', {class: 'hint'}, TYPES.find(x => x[0] === t.type)[1]),
    el('button', {class: 'btn link small no-print', title: 'Remove this chart', 'aria-label': 'Remove ' + t.title, onclick: () => { tiles = tiles.filter(x => x.id !== t.id); saveTiles(tiles); drawTiles(); }}, '✕')), tileChart(t)))
    : [stateBox('No custom charts', 'Add one to compare any lines you like.')]));
  drawTiles();
  host.append(...[
    el('div', {class: 'card'}, el('div', {class: 'row'}, el('div', {class: 'grow'}, el('h2', {style: 'font-size:1.15rem'}, S.ws.title), el('p', {class: 'sub', style: 'margin:0'}, `${r.period_months.join(', ') || 'all periods'} · ${S.review.status === 'approved' ? 'approved by ' + S.review.approved_by : 'not yet approved'}`)),
        pill(S.review.status), el('div', {class: 'row no-print'}, (S.data.months || []).length ? el('button', {class: 'btn', title: 'Summary P&L, Summary BS with a check row, cash flow, metrics, budget and adjustments, every month, with live formulas', onclick: ev => downloadPack(ev.currentTarget)}, '⬇ Complete MIS (.xlsx)') : null, el('button', {class: 'btn sec', title: 'Only the period chosen at the top: budget vs actual, what explains the variance, checks and commentary', onclick: ev => downloadMis(ev.currentTarget)}, '⬇ Budget variance (.xlsx)'), el('button', {class: 'btn sec', onclick: () => window.print()}, 'Print / PDF')))),
    el('div', {class: 'kpis'}, kpi('Income', fmt(b.income.actual), `budget ${fmt(b.income.budget)} · ${pct(b.income.variance_pct)}`, b.income.status), kpi('Expenses', fmt(b.expenses.actual), `budget ${fmt(b.expenses.budget)} · ${pct(b.expenses.variance_pct)}`, b.expenses.status),
      kpi('Net profit', fmt(b.net.actual), `budget ${fmt(b.net.budget)} · ${pct(b.net.variance_pct)}`, b.net.status), kpi('Net margin', margin == null ? '—' : margin.toFixed(1) + '%', 'net profit as a share of income', margin == null ? '' : margin >= 10 ? 'ok' : margin >= 0 ? 'warn' : 'bad')),
    el('div', {class: 'grid2'}, chartCard(trend.length > 1 ? 'Income, expenses and profit by month' : 'Income, expenses and net profit', trend.length > 1 ? 'Actual by month; the line is net profit.' : 'Actual against budget for the period.', ...monthly),
      chartCard('Profit bridge: budget to actual', 'How profit got from the budget to the actual: the biggest drivers, in order.', chartWaterfall(steps), legend(['#9a9484', 'Budget'], ['#1e8e4a', 'Helped profit'], ['#c0392b', 'Hurt profit'], ['#26407f', 'Actual']))),
    el('div', {class: 'grid2'}, chartCard('Where the money goes', 'Expenses by group.', chartDonut(expG)), chartCard('Where the money comes from', 'Income by group.', chartDonut(incG))),
    el('div', {class: 'grid2'}, chartCard('Budget vs actual by group', 'Each group, actual (dark) over budget (light).', chartHBars(groups.slice(0, 9).map(g => ({label: g.group, a: g.actual, b: g.budget}))), legend(['#26407f', 'Actual'], ['#d3cdbd', 'Budget'])),
      chartCard('Costs as a share of revenue', 'The eight biggest cost lines.', ratios.length ? pctBars(ratios) : stateBox('No cost lines', 'Nothing to compare.'))),
    fx,
    el('div', {class: 'row no-print', style: 'margin:6px 0 10px'}, el('h2', {class: 'grow', style: 'font-size:1.05rem'}, 'Your charts'),
      el('button', {class: 'btn', onclick: async () => { const t = await tileDialog(); if (t) { tiles = [...tiles, t]; saveTiles(tiles); drawTiles(); } }}, '＋ Add chart')),
    tilesBox,
    el('div', {class: 'card'}, el('h2', {}, 'Commentary'), el('p', {class: 'sub'}, 'Written by code from the figures: repeatable, nothing estimated.'), el('pre', {class: 'narr'}, cleanNarrative(r.narrative)),
      el('div', {class: 'row no-print', style: 'margin-top:10px'}, el('button', {class: 'btn sec small', onclick: async () => { (await copyText(cleanNarrative(r.narrative))) ? toast('Copied.') : toast('Copy failed: select the text instead.', true); }}, 'Copy text'))),
    el('div', {class: 'card'}, el('h2', {}, 'Checks and sign-off'), el('div', {class: 'row'}, pill(r.checks.gate_open ? 'pass' : 'fail', r.checks.gate_open ? 'Sign-off gate open' : 'Sign-off gate closed'), pill(r.checks.warn ? 'warn' : 'pass', r.checks.warn === 1 ? '1 warning' : r.checks.warn + ' warnings'), pill(S.review.status),
      el('span', {class: 'muted'}, S.review.status === 'approved' ? `Approved by ${S.review.approved_by}${S.review.prepared_by ? ', prepared by ' + S.review.prepared_by : ''}.` : 'Not approved yet.'), el('a', {href: '#/review', class: 'no-print'}, 'Review →')))].filter(Boolean));
  return host;
}

/* ============================== Review ============================== */
function viewReview() {
  const s = S.review, c = S.res.checks, comment = el('input', {type: 'text', placeholder: 'Comment (required to reject, reopen, or approve with warnings)', maxlength: 300, class: 'grow'});
  const act = (a, text, cls, perm) => el('button', {class: 'btn ' + cls, disabled: !s.can[a] || !can(perm) || (a === 'approve' && !c.gate_open),
    title: a === 'approve' && !c.gate_open ? 'A critical check is failing: see Checks' : !s.can[a] ? 'Not available in the current state' : '',
    onclick: async () => { try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/${a}`, {method: 'POST', body: {comment: comment.value}}); toast(text + ': recorded.'); route(); }
      catch (e) { toast(e.message, true); } }}, text);
  const add = el('input', {type: 'text', placeholder: 'Add a comment to the discussion…', maxlength: 300, class: 'grow'});
  const send = async () => { try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/comment`, {method: 'POST', body: {text: add.value}}); route(); } catch (e) { toast(e.message, true); } };
  add.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  return el('div', {},
    s.stale ? el('div', {class: 'banner warn'}, '⚠ ' + s.reset_reason + ' It needs to be reviewed again.') : null,
    !c.gate_open ? el('div', {class: 'banner err'}, el('b', {}, 'Approval is blocked: '), c.blockers.join(' · ')) : null,
    el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:12px'}, el('span', {class: 'hint'}, 'Status'), pill(s.status), el('span', {class: 'muted'}, `prepared by ${s.prepared_by || '—'} · approved by ${s.approved_by || '—'}`),
        s.four_eyes === false ? pill('warn', 'same person prepared and approved') : null, s.four_eyes === true ? pill('pass', 'two people') : null),
      can('submit') || can('decide') ? el('div', {class: 'row', style: 'margin-bottom:8px'}, comment) : null,
      el('div', {class: 'row'}, act('submit', 'Submit for review', 'sec', 'submit'), act('approve', 'Approve', '', 'decide'), act('reject', 'Reject', 'danger', 'decide'), act('reopen', 'Reopen', 'sec', 'decide')),
      el('p', {class: 'hint', style: 'margin-top:10px'}, `Decisions are recorded as "${S.user.username}" in a tamper-evident log. An approval is dropped automatically if the data changes afterwards. Because this app has one user, the same person can prepare and approve.`)),
    el('div', {class: 'card'}, el('h2', {}, 'Comments'), can('comment') ? el('div', {class: 'row', style: 'margin:8px 0'}, add, el('button', {class: 'btn small', onclick: send}, 'Add')) : null,
      s.comments.length ? el('ul', {class: 'audit'}, s.comments.map(x => el('li', {}, el('span', {class: 't'}, when(x.at)), el('span', {class: 's'}, x.author), el('span', {}, x.line ? el('b', {}, x.line + ': ') : null, x.text)))) : el('p', {class: 'muted'}, 'No comments yet.')),
    el('div', {class: 'card'}, el('h2', {}, 'Audit trail'),
      s.audit.length ? el('ul', {class: 'audit'}, s.audit.map(a => el('li', {}, el('span', {class: 't'}, when(a.at)), el('span', {class: 's'}, a.actor), el('span', {}, el('b', {}, a.action), a.comment || a.text ? '  “' + (a.comment || a.text) + '”' : '')))) : el('p', {class: 'muted'}, 'Nothing recorded yet.')));
}

/* ============================== Data ============================== */
function parseCSV(text) {
  const rows = []; let row = [], cell = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += ch; }
    else if (ch === '"') q = true; else if (ch === ',') { row.push(cell); cell = ''; }
    else if (ch === '\n' || ch === '\r') { if (ch === '\r' && text[i + 1] === '\n') i++; row.push(cell); cell = ''; if (row.some(c => c.trim() !== '')) rows.push(row); row = []; }
    else cell += ch;
  }
  row.push(cell); if (row.some(c => c.trim() !== '')) rows.push(row);
  return rows;
}
const num = s => { const t = String(s ?? '').trim(); if (!t) return 0; const neg = /^\(.*\)$/.test(t), n = parseFloat(t.replace(/[(),\s$€£₹]/g, '')); if (isNaN(n)) throw new Error(`"${s}" is not a number`); return neg ? -n : n; };
function linesFromCSV(text) {
  const rows = parseCSV(text); if (rows.length < 2) throw new Error('The file needs a header row and at least one line.');
  const head = rows[0].map(h => h.trim().toLowerCase()), col = (...names) => head.findIndex(h => names.includes(h));
  const iL = col('line', 'name', 'account'), iS = col('section', 'type'), iG = col('group', 'category'), iA = col('actual'), iB = col('budget');
  if (iL < 0 || iS < 0 || iA < 0) throw new Error('Needed columns: line, section, actual (and optionally group, budget). Found: ' + rows[0].join(', '));
  const lines = [], problems = [];
  rows.slice(1).forEach((r, i) => {
    const sec = (r[iS] || '').trim().toLowerCase(), section = /^(income|revenue|sales)$/.test(sec) ? 'income' : /^(expense|expenses|cost|costs)$/.test(sec) ? 'expense' : null;
    if (!(r[iL] || '').trim()) return;
    if (!section) { problems.push(`Row ${i + 2} (${r[iL]}): section must be income or expense, not "${r[iS] || ''}"`); return; }
    try { lines.push({line: r[iL].trim(), section, group: iG >= 0 ? (r[iG] || '').trim() : '', actual: num(r[iA]), budget: iB >= 0 ? num(r[iB]) : 0}); } catch (e) { problems.push(`Row ${i + 2} (${r[iL]}): ${e.message}`); }
  });
  return {lines, problems};
}
async function saveDataset(title, data) {
  const res = await api('/api/insights/datasets', {method: 'POST', body: {title, data}});
  toast(`Saved “${res.title}” and made it active.`); await loadWorkspace(); location.hash = '#/overview';
}

function viewData() {
  const editable = can('edit'), host = el('div'), pane = el('div');
  const tabs = [['tb', 'Trial balance → MIS'], ['budget', 'Import budget (Excel)'], ['csv', 'Upload P&L CSV'], ['json', 'Paste JSON'], ['sample', 'Load sample']];
  const tabBar = el('div', {class: 'tabs', role: 'tablist'}, tabs.map(([k, t]) => el('button', {class: 'tab', role: 'tab', 'data-k': k, 'aria-selected': S.dataTab === k, onclick: () => { S.dataTab = k; tabBar.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.k === k)); pane.replaceChildren(dataPane(k)); }}, t)));
  function dataPane(k) {
    if (k === 'tb') return tbPane();
    if (k === 'csv') {
      const title = el('input', {type: 'text', placeholder: 'Name for this dataset', value: 'My report', maxlength: 100}), out = el('div', {style: 'margin-top:12px'});
      const file = el('input', {type: 'file', accept: '.csv,text/csv', hidden: true, onchange: async () => {
        const f = file.files[0]; if (!f) return; let parsed;
        try { parsed = linesFromCSV(await f.text()); } catch (e) { out.replaceChildren(errorBox(e.message)); return; }
        const {lines, problems} = parsed;
        out.replaceChildren(problems.length ? el('div', {class: 'banner warn'}, el('b', {}, `${problems.length} row(s) skipped: `), problems.slice(0, 5).join(' · ')) : null,
          lines.length ? el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:8px'}, `${lines.length} line(s) ready: ${lines.filter(l => l.section === 'income').length} income, ${lines.filter(l => l.section === 'expense').length} expense.`),
            el('button', {class: 'btn', onclick: async ev => { ev.currentTarget.disabled = true; try { await saveDataset(title.value || 'My report', {title: title.value, client_name: title.value, currency: '', symbol: '', tolerance_pct: 5, lines}); } catch (e) { out.prepend(errorBox(e.message)); ev.target.disabled = false; } }}, 'Save as new dataset'))
            : errorBox('No usable lines found in that file.'));
      }});
      const template = 'line,section,group,actual,budget\nProduct sales,income,Revenue,120000,110000\nSalaries,expense,Employee cost,52000,52000\nMarketing,expense,Marketing,9000,8000\n';
      return el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:10px'}, 'One row per line. Columns: line, section (income or expense), group (optional), actual, budget (optional).'),
        el('div', {class: 'row'}, title, el('button', {class: 'btn', onclick: () => file.click()}, 'Choose a CSV file…'), file,
          el('a', {class: 'btn sec', download: 'report-template.csv', href: 'data:text/csv;charset=utf-8,' + encodeURIComponent(template)}, 'Download a template')), out);
    }
    if (k === 'budget') return budgetPane();
    if (k === 'json') {
      const ta = el('textarea', {spellcheck: 'false'}), title = el('input', {type: 'text', placeholder: 'Name for this dataset', value: 'Imported data', maxlength: 100}), out = el('div', {style: 'margin-top:10px'});
      ta.value = JSON.stringify({lines: [{line: 'Sales', section: 'income', group: 'Revenue', actual: 1000, budget: 900}, {line: 'Costs', section: 'expense', group: 'Costs', actual: 600, budget: 650}]}, null, 2);
      return el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:8px'}, 'Advanced: the full report object, including per-month figures, trial balance, balance sheet and fx_lines.'), ta,
        el('div', {class: 'row', style: 'margin-top:8px'}, title, el('button', {class: 'btn', onclick: async () => { let d; try { d = JSON.parse(ta.value); } catch (e) { out.replaceChildren(errorBox('Not valid JSON: ' + e.message)); return; }
          try { await saveDataset(title.value || 'Imported data', d); } catch (e) { out.replaceChildren(errorBox(e.message)); } }}, 'Validate and save')), out);
    }
    return el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:10px'}, 'Adds the sample company again as a new dataset (useful for trying things out).'),
      el('div', {class: 'row'}, el('button', {class: 'btn', onclick: async () => { try { await saveDataset('Sample company', await api('/api/insights/demo')); } catch (e) { toast(e.message, true); } }}, 'Load sample data'),
        el('button', {class: 'btn sec', onclick: async () => { try { await saveDataset('Sample with a data error', await api('/api/insights/demo?broken=true')); } catch (e) { toast(e.message, true); } }}, 'Sample with a data error')));
  }
  function budgetPane() {
    const out = el('div', {style: 'margin-top:12px'}), file = el('input', {type: 'file', accept: '.xlsx', hidden: true, onchange: async () => {
      const f = file.files[0]; if (!f) return; const fd = new FormData(); fd.append('file', f); fd.append('actual_names', JSON.stringify(S.data.lines.map(l => l.line)));
      let r; try { r = await api('/api/insights/budget/upload', {method: 'POST', form: fd}); } catch (e) { out.replaceChildren(errorBox(e.message)); return; }
      const sel = new Map(), monthBoxes = r.months.map(m => el('label', {class: 'inline'}, el('input', {type: 'checkbox', checked: true, value: m}), m));
      const empty = new Set(r.rows.filter(x => !Object.values(x.amounts).some(v => Number(v))).map(x => x.line)), shown = r.proposals.filter(p => !empty.has(p.budget_line)).sort((x, y) => !!x.match - !!y.match), open = shown.filter(p => !p.match).length;
      out.replaceChildren(el('div', {class: 'banner ' + (open ? 'warn' : 'info')}, `Found ${shown.length} budget row(s) across ${r.months.length} month(s)` + (empty.size ? ` (${empty.size} more have no amount)` : '') + '. ' + (open ? `${open} could not be matched: choose a line for them, or they are left out of the budget. ` : '') + 'Check the proposed matches, then apply. Nothing is saved until you do.'),
        el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Budget row', 'Match to your line', 'Confidence'].map(h => el('th', {}, h)))), el('tbody', {}, shown.map(p => {
          const s = el('select', {}, el('option', {value: ''}, '— skip —'), ...S.data.lines.map(l => el('option', {value: l.line, selected: l.line === p.match}, l.line))); sel.set(p.budget_line, s);
          return el('tr', {}, el('td', {}, p.budget_line, p.shared_with.length ? el('div', {class: 'hint'}, 'shares a target with: ' + p.shared_with.join(', ')) : null), el('td', {}, s), el('td', {}, p.method === 'none' ? 'no match' : `${p.method} (${Math.round(p.confidence * 100)}%)`)); })))),
        !S.data.lines.some(l => l.months) && r.months.length > 1 ? el('div', {style: 'margin-top:10px'}, el('b', {style: 'font-size:.88rem'}, 'Months to add up into the budget'), el('div', {class: 'row'}, ...monthBoxes),
          el('p', {class: 'hint'}, 'This report has one set of figures, so the budget is the total of the months you tick (for the months the report covers).')) : null,
        el('div', {style: 'margin-top:10px'}, el('button', {class: 'btn', onclick: async () => {
          const confirmed = {}; for (const p of r.proposals) if (empty.has(p.budget_line) && p.match) confirmed[p.budget_line] = p.match; for (const [k, s] of sel) if (s.value) confirmed[k] = s.value;
          try {
            if (S.data.lines.some(l => l.months)) {                                       // a report with monthly figures: budgets go month by month
              const a = await api('/api/insights/budget/apply-monthly', {method: 'POST', body: {data: S.data, rows: r.rows, confirmed}});
              if (!a.months_filled.length) { toast('No month in that file matches a month in this report. Check the headings (like Aug-26).', true); return; }
              if (S.ws.demo) { await saveDataset((S.ws.title + ' + budget').slice(0, 100), a.data); return; }
              await api(`/api/insights/datasets/${S.ws.active_id}`, {method: 'PUT', body: {data: a.data, expected_updated_at: S.ws.updated_at}});
              toast(`Budget loaded for ${a.months_filled.join(', ')}.` + (a.ignored_months && a.ignored_months.length ? ` Not in this report, so ignored: ${a.ignored_months.join(', ')}.` : '') + (a.not_months.length ? ` Not months: ${a.not_months.join(', ')}.` : '')); await loadWorkspace(); location.hash = '#/pl'; return;
            }
            const chosen = monthBoxes.map(b => b.querySelector('input')).filter(i => i.checked).map(i => i.value);
            if (!chosen.length) { toast('Tick at least one month.', true); return; }
            const a = await api('/api/insights/budget/apply', {method: 'POST', body: {rows: r.rows, lines: S.data.lines, confirmed, months: chosen}});
            const data = {...S.data, lines: a.lines.map(l => { const {months, ...rest} = l; return rest; }), months: [], period_months: []};
            await saveDataset((S.ws.title + ' + budget').slice(0, 100), data);
          } catch (e) { toast(e.message, true); if (e.status === 409) await loadWorkspace(); } }}, 'Apply the matched budget')));
    }});
    return el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:10px'}, 'Upload your finance team’s budget workbook. We find the month columns and line names, propose which of your lines each row belongs to, and you confirm. For a report built from trial balances the budget is loaded month by month into the current report (months in the file that match months in the report); otherwise the result is saved as a new dataset.'),
      el('button', {class: 'btn', onclick: () => file.click()}, 'Choose an Excel budget…'), file, out);
  }
  pane.replaceChildren(dataPane(S.dataTab));
  const rows = S.ws.datasets;
  host.append(...[
    S.ws.demo ? el('div', {class: 'banner info'}, 'The active dataset is the built-in sample. Add your own below.') : null,
    el('div', {class: 'card'}, el('h2', {}, 'Saved datasets'), el('p', {class: 'sub'}, 'The active dataset is what everyone sees on every page.'),
      el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Name', 'Lines', 'Months', 'Updated', ''].map((h, i) => el('th', {class: i === 1 ? 'num' : ''}, h)))),
        el('tbody', {}, rows.map(d => el('tr', {}, el('td', {}, d.title, ' ', d.id === S.ws.active_id ? pill('active') : null, d.demo ? ' ' : null, d.demo ? pill('demo', 'sample') : null), el('td', {class: 'num'}, d.lines), el('td', {}, d.months.join(', ') || '—'), el('td', {}, when(d.updated_at)),
          el('td', {}, el('div', {class: 'row'}, d.id !== S.ws.active_id && editable ? el('button', {class: 'btn small', onclick: async () => { try { await api(`/api/insights/datasets/${d.id}/activate`, {method: 'POST'}); await loadWorkspace(); location.hash = '#/overview'; } catch (e) { toast(e.message, true); } }}, 'Use this') : null,
            d.id !== S.ws.active_id && editable ? el('button', {class: 'btn small danger', onclick: async () => { if (await dialog('Delete this dataset?', `“${d.title}” will be removed. This cannot be undone.`, {okLabel: 'Delete', danger: true})) { try { await api(`/api/insights/datasets/${d.id}`, {method: 'DELETE'}); await loadWorkspace(); location.hash = '#/data'; } catch (e) { toast(e.message, true); } } }}, 'Delete') : null)))))))),
    el('div', {class: 'card'}, el('h2', {}, 'Add data'), tabBar, pane)].filter(Boolean));
  return host;
}

/* ============================== Trial balance -> MIS ============================== */
const num2 = v => v == null || v === '' ? '—' : Number(v).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const SECTION_LABEL = {income: 'Income', expense: 'Expense', asset: 'Asset', liability: 'Liability', equity: 'Equity', ignore: 'Leave out'};
const DEFAULT_GROUP = {income: 'Revenue', expense: 'Other expenses', asset: 'Current assets', liability: 'Current liabilities', equity: 'Equity', ignore: ''};

function tbPane() {
  const host = el('div'), st = {parsed: null, mapping: {}, rows: [], period: '', title: '', mode: 'new', q: '', onlyReview: true, file: null, strip: true, basis: 'month', fy: Number(store.get('fy_start', S.data.currency === 'INR' ? '4' : '1')), touched: new Set(), multi: false, picked: new Set(), adjs: [], gross: true};
  const groups = [...new Set((S.data.lines || []).map(l => l.group).filter(Boolean)), 'Revenue', 'Other income', 'Cost of sales', 'Employee cost', 'Marketing', 'Premises', 'Technology', 'Admin', 'Finance cost', 'Depreciation', 'Tax', 'Other expenses'].filter((g, i, a) => a.indexOf(g) === i);
  const canAdd = !S.ws.demo && !!(S.data.tb_periods && Object.keys(S.data.tb_periods).length);        // the sample has trial balances too, but nothing can be added to it
  const needsReview = a => !st.mapping[a.name].section || (!st.touched.has(a.name) && a.confidence < 0.8);
  const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

  async function upload(file, keep, sheet) {
    const fd = new FormData(); fd.append('file', file); fd.append('strip_rollups', st.strip ? 'true' : 'false'); if (sheet) fd.append('sheet', sheet); st.file = file;
    host.replaceChildren(loadingBox('Reading ' + file.name + '…'));
    try { begin(await api('/api/insights/tb/parse', {method: 'POST', form: fd}), keep); } catch (e) { start(); host.prepend(errorBox(e.message)); }
  }
  async function useSample() {
    try { const r = await fetch('/api/insights/tb/sample?period=Aug-26'); if (!r.ok) throw new Error('HTTP ' + r.status); upload(new File([await r.blob()], 'trial-balance-Aug-26.csv', {type: 'text/csv'})); }
    catch (e) { toast(e.message, true); }
  }
  function begin(p, keep) {
    const was = {period: st.period, mode: st.mode, title: st.title, basis: st.basis};
    st.parsed = p; st.mapping = {}; st.rows = []; st.touched = new Set();
    for (const a of p.accounts) {                                                       // one row per ledger name (repeated names are placed together)
      if (!st.mapping[a.name]) { st.mapping[a.name] = {section: a.section || '', group: a.group || '', line: a.line, ...(a.net ? {net: true} : {})}; st.rows.push({...a, debit: Number(a.debit), credit: Number(a.credit)}); }
      else { const r = st.rows.find(x => x.name === a.name); r.debit += Number(a.debit); r.credit += Number(a.credit); }
    }
    st.period = p.period_guess || ''; st.mode = canAdd ? 'add' : 'new'; st.title = canAdd || (S.data.tb_periods && !S.ws.demo) ? S.ws.title : (S.data.client_name && !S.ws.demo ? S.data.client_name : 'My company');
    st.basis = p.cumulative_hint && p.cumulative_hint.likely ? 'ytd' : 'month';
    st.multi = !!p.multi;
    if (st.multi) { st.picked = new Set(p.periods.map(x => x.period)); st.adjs = []; st.fullIncome = !!p.full_income; st.gross = true; st.title = canAdd ? S.ws.title : (S.data.client_name && !S.ws.demo ? S.data.client_name : 'My company'); }
    if (keep) Object.assign(st, was);                                                     // re-reading the same file keeps what was typed, not the ledger choices
    st.onlyReview = st.rows.some(needsReview); drawAll();
  }

  /* step 1: choose a file */
  function start() {
    const file = el('input', {type: 'file', accept: '.csv,.xlsx,text/csv', hidden: true, onchange: () => { if (file.files[0]) upload(file.files[0]); }});
    const drop = el('div', {class: 'dropzone', tabindex: '0', role: 'button', 'aria-label': 'Choose a trial balance file', onclick: () => file.click(), onkeydown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); file.click(); } },
      ondragover: e => { e.preventDefault(); drop.classList.add('over'); }, ondragleave: () => drop.classList.remove('over'), ondrop: e => { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]); }},
      el('b', {}, 'Drop a trial balance here'), ' or click to choose a file', el('div', {class: 'hint'}, 'CSV or Excel (.xlsx) · one file per month, or a Tally export with several months side by side'));
    host.replaceChildren(
      el('p', {class: 'muted', style: 'margin-bottom:12px'}, 'Upload your trial balance and we build the MIS: we find the columns, propose where each ledger goes (income, expense, asset ...), you check it, and the P&L, balance sheet and checks are created. Add each month the same way to get trends.'),
      drop, file,
      el('div', {class: 'row', style: 'margin-top:12px'}, el('button', {class: 'btn sec', onclick: useSample}, 'Try the sample trial balance'), el('a', {class: 'btn sec', href: '/api/insights/tb/sample', download: 'trial-balance-template.csv'}, 'Download the sample as a template')),
      el('details', {style: 'margin-top:14px'}, el('summary', {style: 'cursor:pointer;font-weight:600'}, 'What the file should look like'),
        el('ul', {class: 'muted', style: 'margin:8px 0 0 20px;font-size:.88rem;line-height:1.7'}, el('li', {}, 'A header row with the account name (Account, Ledger, Particulars …) and either Debit and Credit columns or a single Amount or Balance column.'),
          el('li', {}, 'Optional: an account Code column and a Group or Type column (they help place the ledgers).'),
          el('li', {}, 'Balances may be written 1,200.00 Dr, or in brackets for negatives. Title rows above the table and a Total row below it are fine.'),
          el('li', {}, 'One file is one month: the movement for that month on income and expense accounts, and the closing balance on the others. If your system only gives year-to-date figures, say so after uploading and we work out each month.'),
          el('li', {}, 'A Tally-style Excel export with several months side by side (Debit and Credit for each month, group rows with their own totals) is read in one go: every month is built together.'))));
  }

  /* steps 2-4: check, place, build */
  function drawAll() {
    const p = st.parsed, multi = st.multi, t = p.totals, lay = p.layout, tbody = el('tbody'), preview = el('div', {class: 'tbpreview'});
    const period = el('input', {type: 'text', value: st.period, placeholder: 'e.g. Aug-26', maxlength: 20, 'aria-label': 'Month of this trial balance', oninput: e => { st.period = e.target.value; }});
    const title = el('input', {type: 'text', value: st.title, maxlength: 100, 'aria-label': 'Report name', disabled: st.mode === 'add', oninput: e => { st.title = e.target.value; }});
    const search = el('input', {type: 'search', placeholder: 'Find a ledger…', value: st.q, 'aria-label': 'Find a ledger', oninput: e => { st.q = e.target.value; rows(); }});
    const only = el('label', {class: 'inline'}, el('input', {type: 'checkbox', checked: st.onlyReview, onchange: e => { st.onlyReview = e.target.checked; rows(); }}), 'Show only ledgers that need a decision');
    function calc() {
      let inc = 0, exp = 0, unplaced = 0, unplacedValue = 0;
      const latest = multi ? ([...p.periods].reverse().find(x => st.picked.has(x.period)) || p.periods[p.periods.length - 1]) : null;      // a ledger with no balance in the latest month must not count
      const source = multi ? latest.accounts.map(a => ({name: a.name, debit: Number(a.debit), credit: Number(a.credit)})) : st.rows;
      for (const a of source) { const m = st.mapping[a.name] || {}, net = a.debit - a.credit;
        if (m.section === 'income') inc += -net; else if (m.section === 'expense') exp += net; else if (!m.section) { unplaced++; unplacedValue += Math.abs(net); } }
      if (multi && st.fullIncome) { const f = p.full_income.totals.find(x => x.period === latest.period); if (f) { inc += Number(f.deducted); exp += Number(f.deducted); } }      // the same amount on both sides: profit does not move
      preview.replaceChildren(el('div', {class: 'kpis', style: 'margin:0'}, kpi('Income', num2(inc), multi ? 'preview: ' + latest.period : st.basis === 'ytd' ? 'year to date in this file' : 'preview'), kpi('Expenses', num2(exp), st.basis === 'ytd' ? 'year to date in this file' : 'preview'), kpi('Profit', num2(inc - exp), st.basis === 'ytd' ? 'year to date in this file' : 'preview', inc - exp >= 0 ? 'ok' : 'bad'),
        kpi('Not placed', String(unplaced), unplaced ? `${num2(unplacedValue)} left out until placed` : 'every ledger is placed', unplaced ? 'warn' : 'ok')));
    }
    function rows() {
      const q = st.q.trim().toLowerCase(), order = {income: 0, expense: 1, asset: 2, liability: 3, equity: 4, ignore: 5};
      const list = st.rows.filter(a => (!st.onlyReview || needsReview(a)) && (!q || (a.name + ' ' + a.code + ' ' + a.tb_group).toLowerCase().includes(q)))
        .sort((x, y) => (needsReview(y) - needsReview(x)) || ((order[st.mapping[x.name].section] ?? 9) - (order[st.mapping[y.name].section] ?? 9)) || x.name.localeCompare(y.name));
      tbody.replaceChildren(...(list.length ? list.map(a => {
        const m = st.mapping[a.name], review = needsReview(a);
        const sec = el('select', {'aria-label': 'Section for ' + a.name, onchange: e => { m.section = e.target.value; st.touched.add(a.name); const known = (st.parsed && st.parsed.section_groups) || {}; if (m.section && (!m.group || Object.values(DEFAULT_GROUP).includes(m.group) || (known[m.group] && known[m.group] !== m.section))) m.group = DEFAULT_GROUP[m.section]; grp.value = m.group; grp.disabled = !m.section || m.section === 'ignore'; calc(); }},
          el('option', {value: ''}, '— not placed —'), ...Object.entries(SECTION_LABEL).map(([v, t2]) => el('option', {value: v, selected: m.section === v}, t2)));
        const grp = el('input', {type: 'text', list: 'tb-groups', value: m.group, maxlength: 40, 'aria-label': 'Group for ' + a.name, disabled: !m.section || m.section === 'ignore', oninput: e => { m.group = e.target.value; }});
        const netBox = multi && st.gross ? el('td', {}, ['asset', 'liability'].includes(m.section) ? el('input', {type: 'checkbox', checked: !!m.net, title: 'Keep one signed figure instead of splitting by side', 'aria-label': 'Net ' + a.name, onchange: e => { m.net = e.target.checked; }}) : null) : null;
        return el('tr', {class: review ? 'review' : ''}, el('td', {}, a.name, a.code ? el('span', {class: 'hint'}, '  ' + a.code) : null, a.tb_group ? el('div', {class: 'hint'}, a.tb_group) : null),
          el('td', {class: 'num'}, a.debit ? num2(a.debit) : ''), el('td', {class: 'num'}, a.credit ? num2(a.credit) : ''), el('td', {}, sec), el('td', {}, grp),
          el('td', {}, m.section && a.flag === 'sign' && !st.touched.has(a.name) ? pill('warn', 'check: balance on the unusual side') : m.section && a.flag === 'code' && !st.touched.has(a.name) ? pill('warn', 'check: name and account code disagree') : m.section ? pill(a.confidence >= 0.8 || st.touched.has(a.name) ? 'ok' : 'warn', st.touched.has(a.name) ? 'you chose' : a.method === 'saved' ? 'remembered' : a.method === 'tb-type' ? 'from file' : a.method === 'name-rule' ? 'by name' : a.method === 'group-hint' ? 'by group · check' : a.method === 'code' ? 'by code · check' : 'you chose') : pill('fail', 'needs you')), netBox);
      }) : [el('tr', {}, el('td', {colspan: 6}, stateBox('Nothing to show', st.onlyReview ? 'Every ledger has a confident placement. Untick the filter to see them all.' : 'No ledger matches.'))) ]));
      calc();
    }

    function multiTop() {
      const sumAdj = per => st.adjs.filter(a => a.period === per).reduce((a, x) => a + (Number(x.debit) || 0) - (Number(x.credit) || 0), 0);
      const names = [...new Set(st.rows.map(r => r.name))].sort();
      const suggest = (st.rows.find(r => /profit|retained|surplus|reserve/i.test(r.name) && st.mapping[r.name].section === 'equity') || st.rows.find(r => st.mapping[r.name].section === 'equity') || {name: ''}).name;
      const month = el('select', {'aria-label': 'Month of the adjustment'}, p.periods.map(x => el('option', {value: x.period}, x.period)));
      const ledger = el('input', {type: 'text', list: 'tb-ledgers', placeholder: 'Ledger', maxlength: 150, 'aria-label': 'Ledger to adjust', value: suggest});
      const side = el('select', {'aria-label': 'Debit or credit'}, el('option', {value: 'debit'}, 'Debit'), el('option', {value: 'credit'}, 'Credit'));
      const amount = el('input', {type: 'number', step: '0.01', min: '0', placeholder: 'Amount', 'aria-label': 'Amount of the adjustment'});
      const memo = el('input', {type: 'text', placeholder: 'Why (required)', maxlength: 300, 'aria-label': 'Reason for the adjustment', style: 'min-width:260px'});
      const prefill = (per, diff) => { month.value = per; side.value = diff > 0 ? 'credit' : 'debit'; amount.value = Math.abs(diff).toFixed(2); memo.focus(); };
      const add = () => {
        const v = Number(amount.value);
        if (!ledger.value.trim()) { toast('Name the ledger to adjust.', true); ledger.focus(); return; }
        if (!(v > 0)) { toast('Enter an amount above zero.', true); amount.focus(); return; }
        if (!memo.value.trim()) { toast('Give the reason: an adjustment nobody can explain makes a report untrustworthy.', true); memo.focus(); return; }
        st.adjs.push({period: month.value, name: ledger.value.trim(), [side.value]: v.toFixed(2), memo: memo.value.trim()}); drawAll();
      };
      const unbalanced = p.periods.filter(x => st.picked.has(x.period) && Math.abs(Number(x.difference) + sumAdj(x.period)) > 0.5);
      return [
        el('div', {class: 'banner ok'}, el('b', {}, 'Tally trial balance with ' + p.periods.length + ' months '), `(${p.periods[0].period} to ${p.periods[p.periods.length - 1].period}) · sheet “${p.sheet}” · ${p.accounts.length} ledgers. All the months you tick are built in one step.`),
        ...p.warnings.map(w => el('div', {class: 'banner warn'}, w)),
        (p.sheets || []).length > 1 ? el('label', {class: 'f', style: 'margin:0 0 10px;display:block;max-width:420px'}, 'Sheet to read ', el('select', {'aria-label': 'Sheet of the workbook to read', onchange: e => upload(st.file, false, e.target.value)},
          p.sheets.map(n => el('option', {value: n, selected: n === p.sheet}, n))), el('span', {class: 'hint', style: 'display:block'}, 'A sheet with a Codes column (the accountant’s own mapping) is chosen first. Your ledger choices are reset when you change sheet.')) : null,
        el('div', {class: 'row', style: 'margin:6px 0 14px;align-items:flex-end'}, el('label', {class: 'f grow'}, canAdd && st.mode === 'new' || !canAdd ? 'Report name' : 'Report',
          el('input', {type: 'text', value: st.title, maxlength: 100, disabled: st.mode === 'add', 'aria-label': 'Report name', oninput: e => { st.title = e.target.value; }})),
          canAdd ? el('div', {class: 'row'}, el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbmode', checked: st.mode === 'add', onchange: () => { st.mode = 'add'; st.title = S.ws.title; drawAll(); }}), `Add to “${S.ws.title}”`),
            el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbmode', checked: st.mode === 'new', onchange: () => { st.mode = 'new'; st.title = 'My company'; drawAll(); }}), 'Start a new report')) : null),
        el('h3', {style: 'font-size:1rem;margin-bottom:4px'}, 'Months in this file'),
        el('p', {class: 'muted', style: 'margin-bottom:8px;font-size:.88rem'}, 'Each month must balance (debits equal credits). Income and expense figures are taken as that month’s movement, which is what a monthly Tally trial balance shows.'),
        el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Build', 'Month', 'Ledgers', 'Debit', 'Credit', 'Out by (after adjustments)', ''].map((h, i) => el('th', {class: i > 1 && i < 6 ? 'num' : ''}, h)))),
          el('tbody', {}, p.periods.map(x => { const eff = Number(x.difference) + sumAdj(x.period), ok = Math.abs(eff) <= 0.5;
            return el('tr', {class: ok ? '' : 'review'}, el('td', {}, el('input', {type: 'checkbox', checked: st.picked.has(x.period), 'aria-label': 'Build ' + x.period, onchange: e => { e.target.checked ? st.picked.add(x.period) : st.picked.delete(x.period); drawAll(); }})),
              el('td', {}, x.period), el('td', {class: 'num'}, String(x.count)), el('td', {class: 'num'}, num2(x.debit)), el('td', {class: 'num'}, num2(x.credit)), el('td', {class: 'num'}, ok ? '—' : num2(eff)),
              el('td', {}, ok ? pill('ok', 'balanced') : el('button', {class: 'btn small sec', title: 'Fill the adjustment form below with the amount that would balance this month', onclick: () => prefill(x.period, eff)}, 'Adjust by ' + num2(Math.abs(eff)))));
          })))),
        p.full_income ? el('div', {class: 'banner info'}, el('label', {class: 'inline'}, el('input', {type: 'checkbox', checked: st.fullIncome, onchange: e => { st.fullIncome = e.target.checked; drawAll(); }}), el('b', {}, ' Show full income')),
          (f => el('div', {}, `“${p.full_income.ledger}” was booked after costs were deducted from it. The sheet “${p.full_income.sheet}” shows those costs, and they explain the difference in every month. ${f.period}: full income ${num2(f.full)} − deducted costs ${num2(f.deducted)} = ${num2(f.net)} in the trial balance. Ticked, the report shows the full income and lists those costs as expenses. Profit is the same either way.`))(p.full_income.totals[p.full_income.totals.length - 1])) : null,
        unbalanced.length ? el('div', {class: 'banner warn'}, `${unbalanced.map(x => x.period).join(', ')} ${unbalanced.length > 1 ? 'do' : 'does'} not balance. You can build it, but the balance-sheet check will fail and sign-off will stay blocked until it is fixed. If the system’s figures are right and the file was edited, record an adjusting entry below with the reason.`) : null,
        el('h3', {style: 'font-size:1rem;margin:16px 0 4px'}, 'Adjusting entries'),
        el('p', {class: 'muted', style: 'margin-bottom:8px;font-size:.88rem'}, 'What an accountant changes between the system’s trial balance and the reported figures. Each entry needs a month, a ledger, one side, an amount and a reason. It is added to that ledger before the statements are built, is kept with the report (who and when), and appears in the Excel pack.'),
        st.adjs.length ? el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Month', 'Ledger', 'Debit', 'Credit', 'Reason', ''].map((h, i) => el('th', {class: i === 2 || i === 3 ? 'num' : ''}, h)))),
          el('tbody', {}, st.adjs.map((a, i) => el('tr', {}, el('td', {}, a.period), el('td', {}, a.name), el('td', {class: 'num'}, a.debit ? num2(a.debit) : ''), el('td', {class: 'num'}, a.credit ? num2(a.credit) : ''), el('td', {}, a.memo),
            el('td', {}, el('button', {class: 'btn small sec', 'aria-label': 'Remove this adjustment', onclick: () => { st.adjs.splice(i, 1); drawAll(); }}, 'Remove'))))))) : null,
        el('div', {class: 'row', style: 'margin:8px 0 14px;align-items:flex-end;flex-wrap:wrap'}, el('label', {class: 'f'}, 'Month', month), el('label', {class: 'f'}, 'Ledger', ledger), el('label', {class: 'f'}, 'Side', side), el('label', {class: 'f'}, 'Amount', amount), el('label', {class: 'f grow'}, 'Reason', memo),
          el('button', {class: 'btn sec', onclick: add}, 'Add entry')),
        el('datalist', {id: 'tb-ledgers'}, names.map(n => el('option', {value: n}))),
        el('label', {class: 'inline', style: 'margin:0 0 14px;display:block'}, el('input', {type: 'checkbox', checked: st.gross, onchange: e => { st.gross = e.target.checked; drawAll(); }}),
          ' Show a debit balance inside a liability (GST input credit, a supplier paid in advance) as an asset, and a credit balance inside an asset as a liability, as statutory accounts do. Untick to net them off. Use the “Net” box on a ledger to keep one signed figure, for example a tax provision netted against advance tax.')];
    }

    async function buildMulti(btn) {
      const periods = p.periods.filter(x => st.picked.has(x.period)).map(x => ({period: x.period, accounts: x.accounts}));
      if (!periods.length) { toast('Tick at least one month to build.', true); return; }
      btn.disabled = true; btn.textContent = 'Building…';
      try {
        const res = await api('/api/insights/tb/build-multi', {method: 'POST', body: {periods, adjustments: [...st.adjs, ...(st.fullIncome ? p.full_income.entries : [])].filter(a => st.picked.has(a.period)), ...(p.surplus && st.picked.has(p.periods[p.periods.length - 1].period) ? {surplus: p.surplus} : {}), title: st.title, mode: st.mode, presentation: st.gross ? 'gross' : 'net',
          mapping: Object.fromEntries(Object.entries({...(st.fullIncome ? p.full_income.mapping : {}), ...st.mapping}).map(([n, m]) => [n, {section: m.section, group: m.group, line: m.line, ...(m.net ? {net: true} : {})}])), ...(st.mode === 'add' ? {dataset_id: S.ws.active_id, expected_updated_at: S.ws.updated_at} : {})}});
        const left = res.periods.filter(x => !x.balanced).map(x => x.period), unplaced = res.periods.reduce((a, x) => a + x.unmapped, 0);
        toast(`Built ${res.periods.length} month(s): ${res.periods.map(x => x.period).join(', ')}.` + (res.adjustments ? ` ${res.adjustments} adjusting entr${res.adjustments === 1 ? 'y' : 'ies'} applied.` : '') + (left.length ? ` Still out of balance: ${left.join(', ')}.` : '') + (unplaced ? ` ${unplaced} ledger placement(s) missing.` : ''));
        await loadWorkspace(); location.hash = '#/overview';
      } catch (e) {
        toast(e.message, true);
        if (e.status === 409) { await loadWorkspace(); return; }
        btn.disabled = false; btn.textContent = 'Build the MIS';
      }
    }
    const needN = st.rows.filter(needsReview).length;
    host.replaceChildren(
      ...(multi ? multiTop() : [
      el('div', {class: 'banner ' + (t.balanced ? 'ok' : 'warn')}, t.balanced ? el('b', {}, 'Balanced ✓ ') : el('b', {}, 'Does not balance. '),
        `${p.filename}: ${t.accounts} ledgers · debit ${num2(t.debit)} · credit ${num2(t.credit)}` + (t.balanced ? '.' : ` · out by ${num2(Math.abs(Number(t.difference)))}.`)),
      p.removed_rollups.length || !st.strip || !t.balanced ? el('label', {class: 'inline', style: 'margin:0 0 10px'}, el('input', {type: 'checkbox', checked: st.strip, onchange: e => { st.strip = e.target.checked; upload(st.file, true); }}),
        'Remove subtotal rows automatically (only when that is what makes the file balance). Re-reads the file; your ledger choices are reset.') : null,
      el('p', {class: 'hint', style: 'margin:-4px 0 10px'}, `Columns used (header on row ${lay.header_row}): ` + Object.entries(lay.headers).map(([k, v]) => `${k} → “${v}”`).join(' · ') + (p.skipped.length ? ` · skipped rows: ${p.skipped.join(', ')}` : '')),
      ...p.warnings.map(w => el('div', {class: 'banner warn'}, w)), ...lay.notes.map(n => el('div', {class: 'banner info'}, n)),
      el('div', {class: 'row', style: 'margin:6px 0 14px;align-items:flex-end'}, el('label', {class: 'f'}, 'Month this file is for', period),
        el('label', {class: 'f grow'}, canAdd && st.mode === 'new' || !canAdd ? 'Report name' : 'Report', title),
        canAdd ? el('div', {class: 'row'}, el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbmode', checked: st.mode === 'add', onchange: () => { st.mode = 'add'; st.title = S.ws.title; drawAll(); }}), `Add to “${S.ws.title}”`),
          el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbmode', checked: st.mode === 'new', onchange: () => { st.mode = 'new'; st.title = 'My company'; drawAll(); }}), 'Start a new report')) : null),
      p.cumulative_hint && p.cumulative_hint.likely ? el('div', {class: 'banner info'}, `This file looks like year to date: ${Math.round(p.cumulative_hint.share * 100)}% of the ${p.cumulative_hint.compared} lines that can be compared are at or above ${p.cumulative_hint.against}'s figure. Year to date is selected below; change it if this is a single month.`) : null,
      el('div', {class: 'row', style: 'margin:0 0 14px;align-items:center'}, el('b', {style: 'font-size:.9rem'}, 'Income and expense figures in this file are'),
        el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbbasis', checked: st.basis === 'month', onchange: () => { st.basis = 'month'; drawAll(); }}), 'for this month only'),
        el('label', {class: 'inline'}, el('input', {type: 'radio', name: 'tbbasis', checked: st.basis === 'ytd', onchange: () => { st.basis = 'ytd'; drawAll(); }}), 'year to date'),
        st.basis === 'ytd' ? el('label', {class: 'inline'}, 'Financial year starts in ', el('select', {'aria-label': 'Month the financial year starts in', onchange: e => { st.fy = Number(e.target.value); store.set('fy_start', String(st.fy)); }},
          MONTH_NAMES.map((n, i) => el('option', {value: i + 1, selected: st.fy === i + 1}, n)))) : null,
        st.basis === 'ytd' ? el('span', {class: 'hint'}, 'This month = this file less the earlier months of the same year already in the report.') : null),
      ]),
      el('h3', {style: 'font-size:1rem;margin-bottom:4px'}, 'Where does each ledger go?'),
      el('p', {class: 'muted', style: 'margin-bottom:8px;font-size:.88rem'}, needN ? `${needN} ledger(s) need a decision (shown first). The rest were placed with confidence: change any of them if you disagree. Your choices are remembered for next month.` : 'Every ledger was placed with confidence. Check them, then build.'),
      el('div', {class: 'row', style: 'margin-bottom:8px'}, search, only),
      el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, [['Ledger', ''], ['Debit', 'num'], ['Credit', 'num'], ['Goes in', ''], ['Group / MIS line', ''], ['Placed', ''], ...(multi && st.gross ? [['Net', '']] : [])].map(([h, c]) => el('th', {class: c}, h)))), tbody)),
      el('datalist', {id: 'tb-groups'}, groups.map(g => el('option', {value: g}))),
      el('h3', {style: 'font-size:1rem;margin:16px 0 6px'}, 'Preview'), preview,
      el('div', {class: 'row', style: 'margin-top:14px'},
        el('button', {class: 'btn', id: 'tb-build', onclick: async ev => {
          const btn = ev.currentTarget;
          if (multi) { await buildMulti(btn); return; }
          if (!st.period.trim()) { toast('Enter the month this file is for, like Aug-26.', true); period.focus(); return; }
          btn.disabled = true; btn.textContent = 'Building…';
          try {
            const res = await api('/api/insights/tb/build', {method: 'POST', body: {accounts: p.accounts.map(a => ({name: a.name, code: a.code, group: a.tb_group, debit: a.debit, credit: a.credit})), mapping: Object.fromEntries(Object.entries(st.mapping).map(([n, m]) => [n, {section: m.section, group: m.group, line: m.line}])), period: st.period, title: st.title, mode: st.mode,
              basis: st.basis, fy_start: st.fy, ...(st.mode === 'add' ? {dataset_id: S.ws.active_id, expected_updated_at: S.ws.updated_at} : {})}});
            const s = res.summary; toast(`Built ${res.period}: income ${num2(s.income)}, profit ${num2(s.period_profit)}` + (s.basis === 'ytd' ? ' for the month (converted from year to date)' : '') + (s.unmapped ? `. ${s.unmapped} ledger(s) are not placed.` : '.'));
            await loadWorkspace(); location.hash = '#/overview';
          } catch (e) {
            toast(e.message, true);
            if (e.status === 409) { await loadWorkspace(); return; }                       // somebody else changed the dataset: reload it, then upload again
            btn.disabled = false; btn.textContent = 'Build the MIS'; }
        }}, 'Build the MIS'),
        el('button', {class: 'btn sec', onclick: () => { st.parsed = null; start(); }}, 'Choose a different file'),
        el('span', {class: 'hint'}, 'Nothing is saved until you build.')));
    rows();
  }
  start();
  if (parseHash().param === 'tb-sample') useSample();                                   // a link to #/data/tb-sample runs the sample straight away
  return host;
}

/* ============================== AI assistant (OpenRouter) ============================== */
/* Off until the person switches it on in the sidebar. Then a small round icon sits bottom-right and opens a chat panel.
   The server rebuilds the figures from the saved report and sends only that summary: the browser never sends numbers to the model. */
const AI = {settings: null, open: false, msgs: [], busy: false};
const AI_ICON = ['M4 5.5h16v10.5H10l-4.5 3.5V16H4z', 'M9 10.8h.01M12 10.8h.01M15 10.8h.01'];
const AI_ASK = {overview: ['Summarize this report', 'What needs my attention?', 'Why is profit off budget?'], score: ['Explain this scorecard', 'Which measures are weak and why?'],
                pl: ['Which lines drive the variance?', 'Summarize the P&L for me'], analysis: ['Explain the biggest drivers', 'What does run-rate tell me?'],
                bs: ['Is the balance sheet healthy?', 'Explain the balance sheet'], cf: ['Explain the cash flow', 'Why did cash change?'], surplus: ['What is surplus?', 'Why is surplus different from profit?'], checks: ['What do the failing checks mean?', 'How do I fix them?'],
                reports: ['Draft a short commentary', 'What should I tell the board?'], review: ['Can I approve this report?', 'What blocks sign-off?'], data: ['How do I upload a trial balance?', 'How do I import a budget?'],
                fx: ['Explain volume vs exchange-rate effect']};

async function aiLoad() {
  try { AI.settings = await api('/api/insights/ai/settings', {quiet: true}); } catch (e) { AI.settings = null; }
  aiRender();
}
async function aiSetEnabled(on) {
  if (on && AI.settings && !AI.settings.configured) { aiOpenSettings(); return; }   // nothing to turn on yet: choose a model first
  try { AI.settings = await api('/api/insights/ai/settings', {method: 'PUT', body: {enabled: on}}); }
  catch (e) { toast(e.message, true); await aiLoad(); return; }
  AI.open = on; aiRender();
}

/* AI settings: the model and key are chosen here and saved on this computer (POST /api/ai/settings); the key is never shown again.
   A desktop user has no terminal, so this is the only way to set the assistant up. A server's own OPENROUTER_* key still wins. */
let aiDlg = null;
function aiBuildSettings() {
  const provider = el('select', {id: 'ai-provider'},
    el('option', {value: 'off'}, 'Off'), el('option', {value: 'ollama'}, 'Ollama (a model on this computer)'),
    el('option', {value: 'openai'}, 'OpenAI or OpenAI-compatible (OpenRouter, LM Studio, vLLM)'), el('option', {value: 'anthropic'}, 'Anthropic (Claude)'));
  const model = el('input', {type: 'text', id: 'ai-model', maxlength: 120, autocomplete: 'off', placeholder: 'Default for the provider'});
  const base = el('input', {type: 'text', id: 'ai-base', maxlength: 300, autocomplete: 'off', placeholder: 'https://api.openai.com/v1'});
  const key = el('input', {type: 'password', id: 'ai-key', maxlength: 300, autocomplete: 'off', placeholder: 'Paste API key'});
  const help = el('p', {class: 'hint'}), status = el('p', {class: 'hint', role: 'status'});
  const save = el('button', {type: 'submit', class: 'btn'}, 'Save');
  const field = (label, input) => el('label', {class: 'field'}, el('span', {}, label), input);
  const baseField = field('Base URL', base), keyField = field('API key', key);
  const form = el('form', {}, field('Provider', provider), help, field('Model', model), baseField, keyField, status,
    el('div', {class: 'row'}, el('button', {type: 'button', class: 'btn sec', onclick: () => dlg.close()}, 'Cancel'), save));
  const dlg = el('dialog', {id: 'ai-dialog', style: 'max-width:500px'}, el('h3', {}, 'AI settings'),
    el('p', {}, 'Choose the model the AI assistant uses. Settings and the key are saved only on this computer; the key is never shown again. With Ollama nothing leaves this computer.'), form);
  const hints = {off: 'The assistant stays off. Everything else in the app works without a model.',
    ollama: 'Uses a model installed in Ollama on this computer. No key needed; leave the model blank to use the first one installed.',
    openai: 'For OpenRouter set the base URL to https://openrouter.ai/api/v1 and a model such as anthropic/claude-haiku-4.5.',
    anthropic: 'Paste an Anthropic API key. Leave the model blank for the default.'};
  const sync = () => {
    const p = provider.value, off = p === 'off';
    help.textContent = hints[p] || hints.off;
    model.disabled = off; key.disabled = off || p === 'ollama';
    baseField.hidden = off || p === 'anthropic'; keyField.hidden = off || p === 'ollama';
    base.placeholder = p === 'ollama' ? 'http://localhost:11434/v1' : 'https://api.openai.com/v1';
  };
  provider.addEventListener('change', sync);
  form.addEventListener('submit', async ev => {
    ev.preventDefault(); save.disabled = true; status.textContent = 'Saving…';
    try {
      const ai = await api('/api/ai/settings', {method: 'POST', body: {provider: provider.value, model: model.value.trim(), base_url: base.value.trim(), api_key: key.value}});
      dlg.close(); await aiLoad();
      if (ai.configured && AI.settings && AI.settings.configured && !AI.settings.enabled) await aiSetEnabled(true);
      toast(ai.configured ? 'AI assistant set up: ' + (ai.model || ai.provider) : 'AI is off');
    } catch (e) { status.textContent = e.message; }
    finally { save.disabled = false; }
  });
  document.body.append(dlg);
  return {dlg, provider, model, base, key, status, sync};
}
async function aiOpenSettings() {
  let ai = {provider: 'off'};
  try { ai = await api('/api/ai/settings', {quiet: true}); } catch (e) {}
  if (!aiDlg) aiDlg = aiBuildSettings();
  const {dlg, provider, model, base, key, status, sync} = aiDlg;
  provider.value = ai.provider && ai.provider !== 'auto' ? ai.provider : 'off';
  model.value = ai.saved ? (ai.model || '') : ''; base.value = ai.base_url || ''; key.value = '';
  key.placeholder = ai.api_key_saved ? 'Key saved: leave blank to keep it' : 'Paste API key';
  status.textContent = AI.settings && AI.settings.source === 'server' ? 'This server has its own OpenRouter key, which is used instead of these settings.' : '';
  sync(); dlg.showModal();
}

/* the switch in the sidebar */
function aiToggle() {
  return el('div', {class: 'ai', id: 'ai-toggle'});
}
function aiRenderToggle() {
  const host = $('ai-toggle'); if (!host) return;
  const on = !!(AI.settings && AI.settings.enabled), known = !!AI.settings;
  host.replaceChildren(
    el('span', {class: 'aiico', 'aria-hidden': 'true'}, icon(AI_ICON)),
    el('div', {class: 'aitxt label'}, el('b', {}, 'AI assistant'), el('span', {}, (!known ? 'Unavailable' : on ? 'On' : AI.settings.configured ? 'Off' : 'Not set up') + (known ? ' · ' : '')),
      known ? el('button', {class: 'linkish', type: 'button', onclick: aiOpenSettings, title: 'Choose the model and key'}, 'AI settings') : null),
    el('button', {class: 'sw', role: 'switch', 'aria-checked': on ? 'true' : 'false', 'aria-label': 'AI assistant', disabled: !known,
      title: on ? 'Turn the AI assistant off' : 'Turn the AI assistant on', onclick: () => aiSetEnabled(!on)}, el('i', {})));
}

/* the round icon and the panel */
function aiRender() {
  aiRenderToggle();
  const on = !!(AI.settings && AI.settings.enabled);
  let fab = $('ai-fab'), panel = $('ai-panel');
  if (!on) { if (fab) fab.remove(); if (panel) panel.remove(); return; }
  if (!fab) { fab = el('button', {id: 'ai-fab', class: 'aifab no-print', title: 'Ask the AI assistant', 'aria-label': 'Open the AI assistant', onclick: () => { AI.open = !AI.open; aiRender(); }}, icon(AI_ICON)); document.body.append(fab); }
  fab.setAttribute('aria-expanded', AI.open ? 'true' : 'false'); fab.classList.toggle('open', AI.open);
  if (!AI.open) { if (panel) panel.remove(); return; }
  const keep = panel && panel.querySelector('textarea') ? panel.querySelector('textarea').value : '';
  if (panel) panel.remove();
  panel = el('section', {id: 'ai-panel', class: 'aipanel no-print', role: 'dialog', 'aria-label': 'AI assistant'});
  document.body.append(panel);
  panel.replaceChildren(aiHeader(), aiChatView(keep));
  const log = panel.querySelector('.ailog'); if (log) log.scrollTop = log.scrollHeight;
  const box = panel.querySelector('textarea, input'); if (box && !AI.busy) box.focus();
}
function aiHeader() {
  const btn = (t, label, fn, extra) => el('button', {class: 'aibtn' + (extra || ''), title: label, 'aria-label': label, onclick: fn}, t);
  return el('header', {}, el('div', {}, el('b', {}, 'AI assistant'), el('span', {}, AI.settings ? AI.settings.model : '')),
    el('span', {class: 'grow'}),
    AI.msgs.length ? btn('Clear', 'Start a new conversation', () => { AI.msgs = []; aiRender(); }) : null,
    btn('✕', 'Close', () => { AI.open = false; aiRender(); }));
}
function aiChatView(draft) {
  const s = AI.settings || {};
  const input = el('textarea', {rows: '2', placeholder: 'Ask about this report, a task in the app, or any finance question…', maxlength: 2000, 'aria-label': 'Your question'});
  input.value = draft || '';
  const send = text => aiSend(text);
  input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); } });
  const sug = AI_ASK[parseHash().name] || AI_ASK.overview;
  const log = el('div', {class: 'ailog', 'aria-live': 'polite'},
    !AI.msgs.length ? el('div', {class: 'aihello'}, el('b', {}, 'Hi, how can I help?'),
      el('p', {}, 'I can summarize this report, explain a variance or check, walk you through a task in the app, or answer a finance question. Figures come from the report’s own calculations; I do not do the maths.'),
      !s.configured ? el('div', {class: 'banner warn'}, 'The AI assistant has no model yet. ', el('button', {class: 'linkish', type: 'button', onclick: aiOpenSettings}, 'Open AI settings'), ' to choose one.') : null,
      s.configured ? el('p', {class: 'hint'}, 'While it is on, your question and a text summary of this report are sent to ' + (s.source === 'server' ? 'OpenRouter' : 'the model in AI settings (' + (s.model || 'chosen there') + ')') + '. Switch it off in the sidebar to stop that.') : null,
      el('div', {class: 'chips'}, sug.map(t => el('button', {class: 'chip', disabled: !s.configured, onclick: () => send(t)}, t)))) : null,
    AI.msgs.map(m => el('div', {class: 'aimsg ' + m.role + (m.error ? ' err' : '')}, m.role === 'assistant' && !m.error ? [aiFormat(m.content), aiNotes(m)] : m.content)),
    AI.busy ? el('div', {class: 'aimsg assistant'}, el('span', {class: 'dots'}, el('i'), el('i'), el('i'))) : null);
  return el('div', {class: 'aichat'}, log, el('div', {class: 'aiin'}, input,
    el('button', {class: 'btn', disabled: AI.busy || !s.configured, onclick: () => send(input.value), 'aria-label': 'Send'}, 'Send')));
}
/* under an answer: a warning for any figure that is not in the report, and which parts of the app's guide it was based on */
function aiNotes(m) {
  const bad = m.unverified || [], src = [...new Set((m.sources || []).map(s => s.title))];
  return [bad.length ? el('p', {class: 'ainote warn', role: 'note'}, 'Not found in this report: ' + bad.join(', ') + '. If these are not examples, check them before you rely on them.') : null,
          src.length ? el('p', {class: 'ainote'}, 'From the app guide: ' + src.join(' · ')) : null];
}
/* a tiny, safe formatter: paragraphs, bullet lists and **bold**; everything is added as text nodes */
function aiInline(text) {
  return text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).map(p => /^\*\*[^*]+\*\*$/.test(p) ? el('b', {}, p.slice(2, -2)) : p);
}
function aiFormat(text) {
  const out = []; let list = null;
  for (const raw of String(text).split('\n')) {
    const line = raw.trimEnd(), m = /^\s*(?:[-*•]|\d+[.)])\s+(.*)$/.exec(line);
    if (m) { if (!list) { list = el('ul', {}); out.push(list); } list.append(el('li', {}, aiInline(m[1]))); continue; }
    list = null;
    if (line.trim()) out.push(el('p', {}, aiInline(line.replace(/^#+\s*/, ''))));
  }
  return out;
}
async function aiSend(text) {
  text = (text || '').trim(); if (!text || AI.busy) return;
  AI.msgs.push({role: 'user', content: text}); AI.busy = true; aiRender();
  try {
    const r = await api('/api/insights/ai/chat', {method: 'POST', body: {messages: AI.msgs.filter(m => !m.error).map(m => ({role: m.role, content: m.content})), period: S.period, page: parseHash().name}});
    AI.msgs.push({role: 'assistant', content: r.reply, sources: r.sources || [], unverified: r.unverified || []});
  } catch (e) {
    AI.msgs.push({role: 'assistant', content: e.message, error: true});
    if (e.status === 403 || e.status === 400) await aiLoad();                  // switched off elsewhere, or no key: bring the sidebar up to date
  }
  AI.busy = false; aiRender();
}

/* ============================== start ============================== */
window.addEventListener('error', e => { const r = $('root'); if (r && r.querySelector('.boot')) r.replaceChildren(errorBox('The app failed to start: ' + e.message)); });
boot();
