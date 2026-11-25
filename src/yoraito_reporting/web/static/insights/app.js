'use strict';
/* yoraito-reporting: budget analysis app. No build step; all text is added as text nodes, never as raw HTML. */

/* ============================== helpers ============================== */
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
           pl: {q: '', section: 'all', status: 'all', sort: 'impact', dir: -1}, analysisTab: 'drivers', dataTab: 'csv', error: null};

async function api(path, {method = 'GET', body, form, quiet} = {}) {
  let res;
  try {
    res = await fetch(path, form ? {method, body: form} : {method, headers: body ? {'Content-Type': 'application/json'} : {}, body: body ? JSON.stringify(body) : undefined});
  } catch (e) { throw new Error('Cannot reach the app. Is the server still running?'); }
  let j = null; try { j = await res.json(); } catch (e) {}
  if (res.status === 401 && S.user && !quiet) { S.user = null; renderLogin('Your session ended. Please sign in again.'); throw new Error('Signed out'); }
  if (!res.ok) { const d = j && j.detail; throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => x.msg).join('; ') : 'HTTP ' + res.status); }
  return j;
}
const can = p => !!(S.user && S.user.permissions.includes(p));
const sym = () => (S.data && S.data.symbol) || '';
function fmt(v) {
  if (v == null || v === '') return '—';
  const [div, suffix] = UNITS[S.unit] || UNITS.units, n = Number(v) / div;
  return (n < 0 ? '-' : '') + sym() + Math.abs(n).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + suffix;
}
const short = v => { const n = Number(v), a = Math.abs(n); return a >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : a >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : n.toFixed(0); };
const pct = v => v == null ? '—' : (Number(v) > 0 ? '+' : '') + Number(v).toFixed(1) + '%';
const label = s => String(s || '').replace(/_/g, ' ');
const pill = (s, text) => el('span', {class: 'pill ' + s}, text || label(s));
const when = iso => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleString(undefined, {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'}); };
const reportId = () => ((S.ws.active_id || 'report') + ':' + (S.period.join('+') || 'all')).replace(/[^\w.:\-]+/g, '-').slice(0, 120);
const analysisInput = () => ({...S.data, period_months: S.period, months_elapsed: Math.max(1, S.period.length || (S.data.months || []).length || 1)});

/* ============================== boot, login, session ============================== */
async function boot() {
  try { S.me = await api('/api/auth/me', {quiet: true}); } catch (e) { $('root').replaceChildren(errorBox(e.message, boot)); return; }
  if (!S.me.authenticated) { renderLogin(); return; }
  S.user = S.me.user;
  await loadWorkspace();
}

function renderLogin(notice) {
  const configured = S.me ? S.me.configured : true;
  const u = el('input', {type: 'text', autocomplete: 'username', required: true, autofocus: true, disabled: !configured});
  const p = el('input', {type: 'password', autocomplete: 'current-password', required: true, disabled: !configured});
  const err = el('div', {class: 'banner err', hidden: true});
  const go = el('button', {class: 'btn', type: 'submit', disabled: !configured, style: 'justify-content:center;padding:11px'}, 'Sign in');
  const form = el('form', {onsubmit: async ev => {
    ev.preventDefault(); err.hidden = true; go.disabled = true; go.textContent = 'Signing in…';
    try { S.me = await api('/api/auth/login', {method: 'POST', body: {username: u.value, password: p.value}, quiet: true}); S.user = S.me.user; await loadWorkspace(); }
    catch (e) { err.textContent = e.message; err.hidden = false; go.disabled = false; go.textContent = 'Sign in'; p.value = ''; p.focus(); }
  }}, el('h1', {}, 'Sign in'),
    notice ? el('div', {class: 'banner info'}, notice) : null,
    configured ? null : el('div', {class: 'banner warn'}, el('b', {}, 'No account is set up yet. '), 'Start the server with the YORAITO_ADMIN_PASSWORD environment variable set, or run: python -m yoraito_reporting.auth create-user NAME --role admin'),
    el('label', {class: 'f'}, 'Username', u), el('label', {class: 'f'}, 'Password', p), err, go);
  $('root').replaceChildren(el('div', {class: 'login'}, el('div', {class: 'box'}, el('div', {class: 'brand'}, 'yoraito', el('span', {}, '·reporting')),
    el('div', {class: 'tag'}, 'Budget analysis, reliability checks and sign-off'), form, el('div', {class: 'foot'}, 'Your data stays on this computer.'))));
}

async function logout() {
  try { await api('/api/auth/logout', {method: 'POST', quiet: true}); } catch (e) {}
  S.user = null; S.ws = S.data = S.res = S.review = null; S.me = {configured: true, authenticated: false};
  renderLogin('You have been signed out.');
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

async function analyze() {
  S.error = null;
  const view = $('view'); if (view) view.replaceChildren(loadingBox('Analysing…'));
  try {
    S.res = await api('/api/insights/analyze', {method: 'POST', body: analysisInput()});
    S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/status`, {method: 'POST', body: {data: analysisInput()}});
  } catch (e) { if (!S.user) return; S.error = e.message; S.res = null; }
  renderTopbar(); renderNav(); route();
}

/* ============================== shell ============================== */
const NAV = [
  ['overview', 'Overview', ['M4 12 12 4l8 8', 'M6 10v9h12v-9'], 'view'],
  ['pl', 'P&L: budget vs actual', ['M5 19V10', 'M12 19V5', 'M19 19v-6'], 'view'],
  ['analysis', 'Analysis', ['M10.5 4.5a6 6 0 1 0 0 12 6 6 0 0 0 0-12z', 'M15.5 15.5 20 20'], 'view'],
  ['fx', 'Revenue FX', ['M4 17 10 11l4 4 6-7', 'M15 8h5v5'], 'view'],
  ['checks', 'Checks', ['M5 5h14v14H5z', 'M8.5 12.3l2.2 2.2 4.3-4.8'], 'view'],
  ['reports', 'Reports', ['M7 3.5h7l4 4V20H6V3.5z', 'M9 13h6M9 16.5h6'], 'view'],
  ['review', 'Review & sign-off', ['M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z', 'M8.5 12.2l2.3 2.3 4.7-5'], 'view'],
  ['data', 'Data', ['M12 4v11', 'M8 11.5 12 15.5l4-4', 'M5 18v1h14v-1'], 'view'],
  ['users', 'Users', ['M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', 'M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5', 'M17 8v5M14.5 10.5h5'], 'users'],
];
const TITLES = {overview: 'Overview', pl: 'P&L: budget vs actual', analysis: 'Analysis', fx: 'Revenue: volume vs exchange rate', checks: 'Reliability checks',
                reports: 'Reports', review: 'Review & sign-off', data: 'Data', users: 'Users', account: 'My account'};

function renderShell() {
  document.title = 'yoraito-reporting';
  $('root').replaceChildren(el('div', {class: 'app' + (S.collapsed ? ' collapsed' : ''), id: 'app'},
    el('aside', {class: 'side', 'aria-label': 'Main'}, el('div', {class: 'top'}, el('div', {class: 'brand'}, 'yoraito', el('span', {}, '·reporting')),
      el('button', {class: 'toggle', title: 'Collapse or expand the menu', 'aria-label': 'Collapse or expand the menu', onclick: () => { S.collapsed = !S.collapsed; store.set('collapsed', S.collapsed ? '1' : '0'); $('app').classList.toggle('collapsed', S.collapsed); }}, '‹')),
      el('div', {class: 'dataset', id: 'ds'}), el('nav', {class: 'nav', id: 'nav'}),
      el('div', {class: 'user'}, el('a', {href: '#/account', title: 'My account', 'aria-label': 'My account', style: 'display:flex;align-items:center;gap:10px;text-decoration:none;min-width:0'},
        el('div', {class: 'avatar'}, S.user.username[0].toUpperCase()), el('div', {class: 'who'}, el('b', {}, S.user.username), el('span', {}, S.user.role))),
        el('button', {class: 'out', title: 'Sign out', 'aria-label': 'Sign out', onclick: logout}, '⎋'))),
    el('div', {class: 'main'}, el('header', {class: 'topbar', id: 'topbar'}), el('main', {id: 'view', tabindex: '-1'}),
      el('div', {class: 'footer'}, el('span', {}, 'yoraito-reporting · all figures computed by code, never by AI'), el('span', {}, 'Signed in as ' + S.user.username + ' (' + S.user.role + ')')))));
  window.removeEventListener('hashchange', route); window.addEventListener('hashchange', route);
}

function renderNav() {
  const nav = $('nav'); if (!nav) return;
  const checks = S.res ? S.res.checks : null, issues = checks ? checks.warn + checks.fail : 0;
  const cur = parseHash().name;
  nav.replaceChildren(...NAV.filter(n => can(n[3])).flatMap(([id, text, paths]) => [
    id === 'users' ? el('div', {class: 'sep'}) : null,
    el('a', {href: '#/' + id, 'aria-current': cur === id ? 'page' : null, title: text}, icon(paths), el('span', {class: 'label'}, text),
      id === 'checks' && issues ? el('span', {class: 'badge label', style: checks.critical ? '' : 'background:#d99a00'}, issues) : null)]).filter(Boolean));
  const ds = $('ds'); if (ds) ds.replaceChildren(el('b', {}, S.ws.title), el('span', {}, S.ws.demo ? 'Sample data' : (S.data.months || []).join(', ') || 'Saved dataset'));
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
  const name = parseHash().name, general = ['data', 'users', 'account'].includes(name);       // period and units do not apply to these pages
  bar.replaceChildren(...[el('div', {}, el('h1', {}, TITLES[name] || 'Overview'), el('div', {class: 'sub'}, S.ws.title + (S.res && !general ? ' · ' + (S.res.period_months.join(', ') || 'all periods') : ''))),
    el('span', {class: 'grow'}), general ? null : menu, general ? null : unit].filter(Boolean));
}

function parseHash() {
  const [name, ...rest] = (location.hash.replace(/^#\/?/, '') || 'overview').split('/');
  return {name: name || 'overview', param: rest.length ? decodeURIComponent(rest.join('/')) : null};
}

const VIEWS = () => ({overview: viewOverview, pl: viewPL, analysis: viewAnalysis, fx: viewFX, checks: viewChecks, reports: viewReports, review: viewReview, data: viewData, users: viewUsers, account: viewAccount});
function route() {
  if (!S.user || !$('view')) return;
  let {name, param} = parseHash();
  if (!VIEWS()[name] || (name === 'users' && !can('users'))) { location.hash = '#/overview'; return; }
  closeDrawer();
  renderNav(); renderTopbar();
  const needsData = !['data', 'users', 'account'].includes(name);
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
  root.append(svg('line', {x1: L, x2: W - R, y1: zero, y2: zero, stroke: '#9aa0bd'}));
  const slot = w / items.length, bw = Math.min(34, slot / 2.6);
  items.forEach((it, i) => {
    const cx = L + slot * i + slot / 2;
    for (const [off, v, fill, nm] of [[-bw / 2 - 1, Number(it.a), '#4361ee', a], [bw / 2 + 1, Number(it.b), '#c3c8e0', b]])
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
  const worst = b.drivers.find(d => Number(d.profit_impact) < 0);
  if (worst) attn.push(['var(--bad)', `Biggest drag on profit: ${worst.line}, ${fmt(Math.abs(Number(worst.variance)))} ${worst.section === 'expense' ? 'over' : 'below'} budget.`, '#/pl/' + encodeURIComponent(worst.line), 'Drill down']);
  if (rev.status !== 'approved') attn.push(['var(--brand)', rev.stale ? rev.reset_reason + ' It needs review again.' : `This report is ${rev.status}: nobody has signed it off yet.`, '#/review', 'Review']);
  const counts = b.counts, total = counts.favourable + counts.adverse + counts.on_track + counts.unbudgeted || 1;
  const seg = (n, c, t) => n ? el('i', {style: `width:${n / total * 100}%;background:${c}`, title: `${n} ${t}`}) : null;
  return el('div', {},
    S.ws.demo ? el('div', {class: 'banner info'}, el('b', {}, 'You are looking at sample data. '), 'Go to ', el('a', {href: '#/data'}, 'Data'), ' to upload your own figures or import a budget from Excel.') : null,
    el('div', {class: 'kpis'},
      kpi('Income', fmt(b.income.actual), `budget ${fmt(b.income.budget)} · ${pct(b.income.variance_pct)}`, b.income.status, '#/pl'),
      kpi('Expenses', fmt(b.expenses.actual), `budget ${fmt(b.expenses.budget)} · ${pct(b.expenses.variance_pct)}`, b.expenses.status, '#/pl'),
      kpi('Net profit', fmt(b.net.actual), `budget ${fmt(b.net.budget)} · ${pct(b.net.variance_pct)}`, b.net.status, '#/pl'),
      kpi('Net margin', margin == null ? '—' : margin.toFixed(1) + '%', 'net profit as a share of income', margin == null ? '' : margin >= 10 ? 'ok' : margin >= 0 ? 'warn' : 'bad', '#/analysis'),
      kpi('Checks', `${c.pass}/${c.total}`, c.critical ? `${c.critical} critical: sign-off blocked` : `${c.warn} warning(s) · gate open`, c.critical ? 'bad' : c.warn ? 'warn' : 'ok', '#/checks'),
      kpi('Review', rev.status[0].toUpperCase() + rev.status.slice(1), rev.stale ? 'data changed since review' : rev.approved_by ? 'by ' + rev.approved_by : rev.prepared_by ? 'prepared by ' + rev.prepared_by : 'nobody has reviewed it', rev.status === 'approved' ? 'ok' : rev.status === 'rejected' ? 'bad' : '', '#/review')),
    el('div', {class: 'grid2'},
      el('div', {class: 'card'}, el('h2', {}, 'Net profit by month'), el('p', {class: 'sub'}, 'Actual against budget, from the monthly figures.'),
        r.trend.length ? [barChart(r.trend.map(t => ({label: t.month, a: t.net_actual, b: t.net_budget}))), legend(['#4361ee', 'Actual'], ['#c3c8e0', 'Budget'])]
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
    el('td', {style: 'width:130px'}, el('div', {class: 'bar', title: 'Effect on profit: ' + fmt(r.profit_impact)}, el('i', {class: Number(r.profit_impact) >= 0 ? 'pos' : 'neg', style: `width:${Math.abs(Number(r.profit_impact)) / (max || 1) * 100}%`}))), el('td', {}, pill(r.status)));
  const tot = (t, s) => el('tr', {class: 'total'}, el('td', {}, t), el('td', {class: 'num'}, fmt(s.budget)), el('td', {class: 'num'}, fmt(s.actual)), el('td', {class: 'num'}, fmt(s.variance)), el('td', {class: 'num'}, pct(s.variance_pct)), el('td', {}), el('td', {}, pill(s.status)));
  const max = Math.max(1, ...b.rows.map(r => Math.abs(Number(r.profit_impact))));
  function draw() {
    const q = st.q.trim().toLowerCase(), pick = sec => b.rows.filter(r => r.section === sec && (st.section === 'all' || st.section === sec) && (st.status === 'all' || r.status === st.status) && (!q || (r.line + ' ' + r.group).toLowerCase().includes(q)))
      .sort((x, y) => { const f = sorts[st.sort], a = f(x), c = f(y); return (a < c ? -1 : a > c ? 1 : 0) * st.dir; });
    const inc = pick('income'), exp = pick('expense'), kids = [];
    if (inc.length) kids.push(...inc.map(row), tot('Total income', b.income));
    if (exp.length) kids.push(...exp.map(row), tot('Total expenses', b.expenses));
    if (inc.length || exp.length) kids.push(tot('Net profit', b.net));
    body.replaceChildren(...(kids.length ? kids : [el('tr', {}, el('td', {colspan: 7}, stateBox('No lines match', 'Clear the search or the filters.'))) ]));
  }
  draw();
  return el('div', {}, el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:10px'}, search,
      mkSel('section', [['all', 'Income and expenses'], ['income', 'Income only'], ['expense', 'Expenses only']]), mkSel('status', [['all', 'Any status'], ['adverse', 'Adverse'], ['favourable', 'Favourable'], ['unbudgeted', 'Unbudgeted'], ['on_track', 'On track']]),
      el('span', {class: 'grow'}), el('span', {class: 'hint'}, `Judged for profit; within ${b.tolerance_pct}% is on track. Totals ignore the filters.`)),
    el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, head('name', 'Line'), head('budget', 'Budget', 1), head('actual', 'Actual', 1), head('variance', 'Variance', 1), el('th', {class: 'num'}, 'Var %'), head('impact', 'Effect on profit'), el('th', {}, 'Status'))), body))));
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
    try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/comment`, {method: 'POST', body: {text: input.value, line: name, data: analysisInput()}}); input.value = ''; drawThread(); }
    catch (e) { toast(e.message, true); } };
  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  drawThread();
  const close = () => { location.hash = '#/pl'; };
  document.body.append(el('div', {class: 'scrim', onclick: close}), el('aside', {class: 'drawer', role: 'dialog', 'aria-label': name},
    el('button', {class: 'x', 'aria-label': 'Close', onclick: close}, '×'), el('h2', {}, name), el('div', {class: 'row', style: 'margin:4px 0 14px'}, pill(r.status), el('span', {class: 'muted'}, `${label(r.section)}${r.group ? ' · ' + r.group : ''}`)),
    el('div', {class: 'kpis', style: 'grid-template-columns:repeat(2,1fr)'}, kpi('Budget', fmt(r.budget)), kpi('Actual', fmt(r.actual)), kpi('Variance', fmt(r.variance), pct(r.variance_pct), r.status), kpi('Effect on profit', fmt(r.profit_impact), Number(r.profit_impact) >= 0 ? 'helps profit' : 'hurts profit', Number(r.profit_impact) >= 0 ? 'favourable' : 'adverse')),
    months.length ? el('div', {}, el('h3', {style: 'font-size:.95rem;margin-bottom:6px'}, 'Month by month'), barChart(months.map(m => ({label: m.month, a: m.actual, b: m.budget}))), legend(['#4361ee', 'Actual'], ['#c3c8e0', 'Budget']),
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

/* ============================== Reports ============================== */
async function downloadMis(btn) {
  btn.disabled = true;
  try {
    const r = await fetch('/api/insights/report/mis', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(analysisInput())});
    if (r.status === 401) { S.user = null; renderLogin('Your session ended. Please sign in again.'); return; }
    if (!r.ok) throw new Error((await r.json()).detail || 'HTTP ' + r.status);
    const a = el('a', {href: URL.createObjectURL(await r.blob()), download: (S.ws.active_id || 'mis') + '-mis-report.xlsx'}); document.body.append(a); a.click(); a.remove();
  } catch (e) { toast(e.message, true); } finally { btn.disabled = false; }
}
function viewReports() {
  const r = S.res;
  return el('div', {}, el('div', {class: 'card'}, el('h2', {}, 'Management workbook'), el('p', {class: 'sub'}, 'Excel file with a summary, the P&L (variances and totals are live formulas), drivers, % of revenue, revenue FX and the checks.'),
      el('div', {class: 'row no-print'}, el('button', {class: 'btn', onclick: ev => downloadMis(ev.currentTarget)}, '⬇ Download workbook (.xlsx)'), el('button', {class: 'btn sec', onclick: () => window.print()}, 'Print or save as PDF'))),
    el('div', {class: 'card'}, el('h2', {}, 'Commentary'), el('p', {class: 'sub'}, `${S.ws.title} · ${r.period_months.join(', ') || 'all periods'}`), el('pre', {class: 'narr'}, cleanNarrative(r.narrative)),
      el('div', {class: 'row no-print', style: 'margin-top:10px'}, el('button', {class: 'btn sec small', onclick: () => navigator.clipboard.writeText(cleanNarrative(r.narrative)).then(() => toast('Copied.'), () => toast('Copy failed: select the text instead.', true))}, 'Copy text'))),
    el('div', {class: 'card'}, el('h2', {}, 'Sign-off'), S.review.status === 'approved'
      ? el('p', {}, pill('approved'), ` Approved by ${S.review.approved_by}${S.review.prepared_by ? ', prepared by ' + S.review.prepared_by : ''}.`)
      : el('p', {}, pill(S.review.status), ' This report has not been approved. ', el('a', {href: '#/review'}, 'Go to Review →'))));
}

/* ============================== Review ============================== */
function viewReview() {
  const s = S.review, c = S.res.checks, comment = el('input', {type: 'text', placeholder: 'Comment (required to reject, reopen, or approve with warnings)', maxlength: 300, class: 'grow'});
  const act = (a, text, cls, perm) => el('button', {class: 'btn ' + cls, disabled: !s.can[a] || !can(perm) || (a === 'approve' && !c.gate_open),
    title: !can(perm) ? `Your role (${S.user.role}) cannot do this.` : a === 'approve' && !c.gate_open ? 'A critical check is failing: see Checks' : !s.can[a] ? 'Not available in the current state' : '',
    onclick: async () => { try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/${a}`, {method: 'POST', body: {comment: comment.value, data: analysisInput()}}); toast(text + ': recorded.'); route(); }
      catch (e) { toast(e.message, true); } }}, text);
  const add = el('input', {type: 'text', placeholder: 'Add a comment to the discussion…', maxlength: 300, class: 'grow'});
  const send = async () => { try { S.review = await api(`/api/insights/review/${encodeURIComponent(reportId())}/comment`, {method: 'POST', body: {text: add.value, data: analysisInput()}}); route(); } catch (e) { toast(e.message, true); } };
  add.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  return el('div', {},
    s.stale ? el('div', {class: 'banner warn'}, '⚠ ' + s.reset_reason + ' It needs to be reviewed again.') : null,
    !c.gate_open ? el('div', {class: 'banner err'}, el('b', {}, 'Approval is blocked: '), c.blockers.join(' · ')) : null,
    el('div', {class: 'card'}, el('div', {class: 'row', style: 'margin-bottom:12px'}, el('span', {class: 'hint'}, 'Status'), pill(s.status), el('span', {class: 'muted'}, `prepared by ${s.prepared_by || '—'} · approved by ${s.approved_by || '—'}`),
        s.four_eyes === false ? pill('warn', 'same person prepared and approved') : null, s.four_eyes === true ? pill('pass', 'two people') : null),
      can('submit') || can('decide') ? el('div', {class: 'row', style: 'margin-bottom:8px'}, comment) : null,
      el('div', {class: 'row'}, act('submit', 'Submit for review', 'sec', 'submit'), act('approve', 'Approve', '', 'decide'), act('reject', 'Reject', 'danger', 'decide'), act('reopen', 'Reopen', 'sec', 'decide')),
      el('p', {class: 'hint', style: 'margin-top:10px'}, `You are signed in as ${S.user.username} (${S.user.role}); decisions are recorded under your account in a tamper-evident log. An approval is dropped automatically if the data changes afterwards.`)),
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
  const tabs = [['csv', 'Upload CSV'], ['budget', 'Import budget (Excel)'], ['json', 'Paste JSON'], ['sample', 'Load sample']];
  const tabBar = el('div', {class: 'tabs', role: 'tablist'}, tabs.map(([k, t]) => el('button', {class: 'tab', role: 'tab', 'data-k': k, 'aria-selected': S.dataTab === k, onclick: () => { S.dataTab = k; tabBar.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.k === k)); pane.replaceChildren(dataPane(k)); }}, t)));
  function dataPane(k) {
    if (!editable) return el('p', {class: 'muted'}, `Your role (${S.user.role}) can view data but not change it.`);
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
      const sel = new Map();
      out.replaceChildren(el('div', {class: 'banner info'}, `Found ${r.rows.length} budget row(s) across ${r.months.length} month(s). Check the proposed matches, then apply. Nothing is saved until you do.`),
        el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['Budget row', 'Match to your line', 'Confidence'].map(h => el('th', {}, h)))), el('tbody', {}, r.proposals.map(p => {
          const s = el('select', {}, el('option', {value: ''}, '— skip —'), ...S.data.lines.map(l => el('option', {value: l.line, selected: l.line === p.match}, l.line))); sel.set(p.budget_line, s);
          return el('tr', {}, el('td', {}, p.budget_line, p.shared_with.length ? el('div', {class: 'hint'}, 'shares a target with: ' + p.shared_with.join(', ')) : null), el('td', {}, s), el('td', {}, p.method === 'none' ? 'no match' : `${p.method} (${Math.round(p.confidence * 100)}%)`)); })))),
        el('div', {style: 'margin-top:10px'}, el('button', {class: 'btn', onclick: async () => {
          const confirmed = {}; for (const [k, s] of sel) if (s.value) confirmed[k] = s.value;
          try { const a = await api('/api/insights/budget/apply', {method: 'POST', body: {rows: r.rows, lines: S.data.lines, confirmed}});
            const data = {...S.data, lines: a.lines.map(l => { const {months, ...rest} = l; return rest; }), months: [], period_months: []};
            await saveDataset((S.ws.title + ' + budget').slice(0, 100), data); } catch (e) { toast(e.message, true); } }}, 'Apply budget and save as new dataset')));
    }});
    return el('div', {}, el('p', {class: 'muted', style: 'margin-bottom:10px'}, 'Upload your finance team’s budget workbook. We find the month columns and line names, propose which of your lines each row belongs to, and you confirm. The result is saved as a new dataset (monthly detail is replaced by the imported totals).'),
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

/* ============================== Users & account ============================== */
function viewUsers() {
  const host = el('div', {}, loadingBox());
  const load = async () => {
    let r; try { r = await api('/api/auth/users'); } catch (e) { host.replaceChildren(errorBox(e.message, load)); return; }
    const u = el('input', {type: 'text', placeholder: 'username', maxlength: 40, autocomplete: 'off'}), p = el('input', {type: 'password', placeholder: 'password (8+ characters)', autocomplete: 'new-password'});
    const role = el('select', {}, r.roles.map(x => el('option', {value: x, selected: x === 'viewer'}, x)));
    const patch = async (name, body, okMsg) => { try { await api('/api/auth/users/' + encodeURIComponent(name), {method: 'PATCH', body}); toast(okMsg); await load(); } catch (e) { toast(e.message, true); await load(); } };
    host.replaceChildren(
      el('div', {class: 'card'}, el('h2', {}, 'Accounts'), el('p', {class: 'sub'}, 'Admins manage users. Approvers sign reports off, preparers edit data and submit, viewers only read.'),
        el('div', {class: 'tablewrap'}, el('table', {}, el('thead', {}, el('tr', {}, ['User', 'Role', 'Status', 'Created', ''].map(h => el('th', {}, h)))),
          el('tbody', {}, r.users.map(x => { const me = x.username.toLowerCase() === S.user.username.toLowerCase();
            return el('tr', {}, el('td', {}, x.username, me ? el('span', {class: 'hint'}, '  (you)') : null),
              el('td', {}, el('select', {'aria-label': 'Role of ' + x.username, disabled: me, onchange: e => patch(x.username, {role: e.target.value}, 'Role updated; they were signed out.')}, r.roles.map(o => el('option', {value: o, selected: o === x.role}, o)))),
              el('td', {}, pill(x.disabled ? 'disabled' : 'active')), el('td', {}, when(x.created_at)),
              el('td', {}, el('div', {class: 'row'}, !me ? el('button', {class: 'btn small sec', onclick: () => patch(x.username, {disabled: !x.disabled}, x.disabled ? 'Account enabled.' : 'Account disabled.')}, x.disabled ? 'Enable' : 'Disable') : null,
                el('button', {class: 'btn small sec', onclick: async () => { const pw = await dialog('Reset password', `New password for ${x.username} (8+ characters). They will be signed out.`, {input: true, password: true, okLabel: 'Reset'}); if (pw) patch(x.username, {password: pw}, 'Password reset.'); }}, 'Reset password'),
                !me ? el('button', {class: 'btn small danger', onclick: async () => { if (await dialog('Delete this account?', `${x.username} will no longer be able to sign in.`, {okLabel: 'Delete', danger: true})) { try { await api('/api/auth/users/' + encodeURIComponent(x.username), {method: 'DELETE'}); toast('Account deleted.'); await load(); } catch (e) { toast(e.message, true); } } }}, 'Delete') : null))); }))))),
      el('div', {class: 'card'}, el('h2', {}, 'Add an account'), el('form', {class: 'row', style: 'margin-top:8px', onsubmit: async ev => { ev.preventDefault();
          try { await api('/api/auth/users', {method: 'POST', body: {username: u.value, password: p.value, role: role.value}}); toast('Account created.'); await load(); } catch (e) { toast(e.message, true); } }},
        u, p, role, el('button', {class: 'btn', type: 'submit'}, 'Create'))));
  };
  load(); return host;
}

function viewAccount() {
  const cur = el('input', {type: 'password', autocomplete: 'current-password', required: true}), n1 = el('input', {type: 'password', autocomplete: 'new-password', required: true, minlength: 8}), n2 = el('input', {type: 'password', autocomplete: 'new-password', required: true});
  const form = el('form', {style: 'display:flex;flex-direction:column;gap:12px', onsubmit: async ev => { ev.preventDefault();
    if (n1.value !== n2.value) { toast('The new passwords do not match.', true); return; }
    try { await api('/api/auth/password', {method: 'POST', body: {current: cur.value, new: n1.value}}); toast('Password changed. Other devices were signed out.'); cur.value = n1.value = n2.value = ''; } catch (e) { toast(e.message, true); } }},
    el('label', {class: 'f'}, 'Current password', cur), el('label', {class: 'f'}, 'New password (8+ characters)', n1), el('label', {class: 'f'}, 'Repeat the new password', n2),
    el('div', {}, el('button', {class: 'btn', type: 'submit'}, 'Change password')));
  return el('div', {class: 'card', style: 'max-width:480px'}, el('h2', {}, S.user.username), el('p', {class: 'sub'}, `Role: ${S.user.role}. You can: ${S.user.permissions.join(', ')}.`), form);
}

/* ============================== start ============================== */
window.addEventListener('error', e => { const r = $('root'); if (r && r.querySelector('.boot')) r.replaceChildren(errorBox('The app failed to start: ' + e.message)); });
boot();
