
/* ============================================================
   EMPTY WORKSPACE & SETUP
   A new user starts here: no data on screen. They describe the review, add their five files,
   and the local engine (cio-control serve) runs on this computer. The bundled sample is optional.
   ============================================================ */
const SETUP_FILES = [
  { f: 'portfolio.csv', t: 'Portfolio', d: 'Market value and period return per asset class, at its valuation date.',
    cols: ['asset_class', 'market_value', 'period_return_pct', 'benchmark_return_pct', 'valuation_asof'],
    ex: ['Public Equity,48000000,0.80,0.70,{asof}', 'Fixed Income,24000000,0.10,0.15,{asof}', 'Private Equity,30000000,0.00,0.00,{asof}', 'Real Assets,12000000,0.20,0.25,{asof}', 'Cash,6000000,0.08,0.08,{asof}'] },
  { f: 'policy.csv', t: 'Investment policy', d: 'Target, minimum and maximum weight per asset class. Targets add up to 100.',
    cols: ['asset_class', 'target_pct', 'min_pct', 'max_pct'],
    ex: ['Public Equity,40,35,45', 'Fixed Income,25,20,30', 'Private Equity,20,10,22', 'Real Assets,10,5,15', 'Cash,5,3,10'] },
  { f: 'liquidity.csv', t: 'Liquidity forecast', d: 'Expected inflows and outflows by future date (from the cutoff on).',
    cols: ['period', 'expected_inflows', 'expected_outflows', 'notes'],
    ex: ['{p1},200000,4000000,Expected capital call', '{p2},1000000,500000,Projected distribution and fees'] },
  { f: 'managers.csv', t: 'Managers', d: 'Manager watch list, update and next action.',
    cols: ['manager', 'asset_class', 'status', 'watchlist', 'update', 'action', 'owner', 'due_date'],
    ex: ['Manager A,Fixed Income,Active,yes,Reporting delay under review,Request remediation evidence,Investment Operations,{p1}'] },
  { f: 'compliance.csv', t: 'Compliance items', d: 'Open items with materiality High, Medium or Low.',
    cols: ['exception_id', 'category', 'description', 'policy_limit', 'observed_value', 'materiality', 'status', 'owner', 'due_date', 'source_ref'],
    ex: ['CMP-001,Fees,Unreconciled fee invoice,Invoice approved before payment,Review pending,High,Open,Finance,{p1},invoice-001'] }
];
const pad2 = n => String(n).padStart(2, '0');
const isoDay = d => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
const tzOffset = () => { const m = -new Date().getTimezoneOffset(), s = m >= 0 ? '+' : '-', a = Math.abs(m); return `${s}${pad2(Math.floor(a / 60))}:${pad2(a % 60)}`; };
function setupDefaults() {
  const now = new Date(), fri = new Date(now); fri.setDate(now.getDate() - ((now.getDay() + 2) % 7));
  const mon = new Date(fri); mon.setDate(fri.getDate() - 4);
  const com = new Date(now); com.setDate(now.getDate() + 3);
  return { institution: '', currency: 'USD', reporting_period_start: isoDay(mon), reporting_period_end: isoDay(fri),
    data_cutoff: `${isoDay(now)}T${pad2(now.getHours())}:00`, committee_date: isoDay(com), liquidity_floor: '',
    max_asset_class_concentration_pct: 45, allocation_watch_buffer_pp: 1, max_valuation_age_days: 7,
    cash_asset_class: 'Cash', allocation_decision_owner: 'Investment Committee', standard_stress: true };
}
let MODE = /[?&]sample\b/.test(location.search) ? 'app' : 'setup';
const SETUP = { s: setupDefaults(), files: {}, server: null, running: false, error: null, checked: false, reviews: [], fresh: false };

async function setupProbe() {
  if (!/^https?:$/.test(location.protocol)) { SETUP.checked = true; return; }
  try { const r = await fetch('/api/health', { cache: 'no-store' }); const j = await r.json(); SETUP.server = j.ok ? j : null; }
  catch (_) { SETUP.server = null; }
  if (SETUP.server) {
    await reviewsRefresh();
    const last = SETUP.reviews[0];
    if (last) {
      const keep = ['institution', 'currency', 'liquidity_floor', 'max_asset_class_concentration_pct', 'allocation_watch_buffer_pp',
        'max_valuation_age_days', 'cash_asset_class', 'allocation_decision_owner', 'standard_stress'];
      keep.forEach(k => { if (last.settings && last.settings[k] != null) SETUP.s[k] = last.settings[k]; });
      if (MODE === 'setup' && !SETUP.fresh) { await openReview(last.id); SETUP.checked = true; if (MODE === 'setup') render(); return; }
    }
  }
  SETUP.checked = true;
  render();
  if (MODE === 'setup') moEnter('first');
}
/* Until the list of reviews has answered, neither the setup nor a review is shown. */
const setupWaiting = () => MODE === 'setup' && !SETUP.checked && /^https?:$/.test(location.protocol);
const loadingHtml = () => '<div class="loading" role="status"><span></span><span></span><span></span><p>Opening your workspace…</p></div>';
async function reviewsRefresh() {
  try { const r = await fetch('/api/reviews', { cache: 'no-store' }); const j = await r.json(); SETUP.reviews = j.ok ? j.reviews : []; }
  catch (_) { SETUP.reviews = []; }
}
async function openReview(id) {
  try {
    const r = await fetch('/api/reviews/' + encodeURIComponent(id), { cache: 'no-store' }); const j = await r.json();
    if (!j.ok) { toast('That review could not be opened'); return; }
    DB = j.run;
    SOURCE = { kind: 'local', name: DB.reporting.institution, folder: j.folder, bytes: null, sha256: null, loadedAt: null };
    MODE = 'app'; resetState(); goto('overview'); guideBoot();
  } catch (err) { toast('That review could not be opened: ' + err.message); }
}
const fmtReview = r => `${esc(r.institution || 'Review')} · ${esc(fmtPeriodText(r.period))}`;
function fmtPeriodText(p) { const m = String(p || '').match(/(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})/); return m ? `${fmtDay(m[1])} – ${fmtDay(m[2])}` : (p || ''); }
function reviewsNav() {
  if (!SETUP.server) return '';
  const cur = MODE === 'app' && SOURCE.kind === 'local' ? DB.reporting.runId : null;
  return `<div class="nav-group"><div class="nav-label">Your reviews</div>
    <button class="nav-item ${MODE === 'setup' ? 'active' : ''}" data-su-new>${icon('system')}<span>New review</span></button>
    ${SETUP.reviews.slice(0, 8).map(r => `<button class="nav-item rv ${r.id === cur ? 'active' : ''}" data-open-review="${esc(r.id)}">
      <span class="rv-d"></span><span class="rv-t"><b>${esc(r.institution || 'Review')}</b><small>${esc(fmtPeriodText(r.period))} · ${r.findings} finding${r.findings === 1 ? '' : 's'}</small></span></button>`).join('')}
  </div>`;
}

/* ---------- the drawing: an empty floor with one slot per file; filled slots follow what you added ---------- */
function setupArt() {
  const P = isoK(200, 150, 1), h = 110;
  let s = gSlab(P, h, 0, 14);
  const slots = [[-62, 62], [0, 62], [62, 62], [-62, 0], [62, 0]];
  let nextEmpty = -1;
  SETUP_FILES.forEach((x, i) => {
    const [sx, sy] = slots[i], ok = SETUP.files[x.f] && !SETUP.files[x.f].err, a = 34, q = a / 2;
    if (ok) { const k = (SETUP.fell || []).indexOf(x.f); s += `<g class="${k >= 0 && !REDUCED() ? 'fall' : ''}" style="--d:${Math.max(0, k) * .13}s">${gBox(P, sx, sy, 0, a, 10, 'sm-file')}${gBox(P, sx, sy, 10, a, 6, 'sm-file')}</g>`; }
    else {
      if (nextEmpty < 0) nextEmpty = i;
      s += `<polygon class="su-slot" points="${smPts([P(sx - q, sy - q, 0), P(sx + q, sy - q, 0), P(sx + q, sy + q, 0), P(sx - q, sy + q, 0)])}"/>`;
    }
    s += smText(P(sx - q, sy + q + 4, 0), x.f.replace('.csv', ''), 't', 'sm-lbl su-lbl');
  });
  s += gBox(P, 0, -62, 0, 40, 26, 'sm-node');
  s += smPill(P(0, -62, 64), Object.keys(SETUP.files).length === 5 ? 'Ready to run' : 'Engine', Object.keys(SETUP.files).length === 5 ? 'ok' : '');
  if (nextEmpty >= 0 && !REDUCED()) {
    const [sx, sy] = slots[nextEmpty], a = P(sx, sy, 120), b = P(sx, sy, 2);
    s += `<g class="su-drop" style="--dy:${(b[1] - a[1]).toFixed(1)}px">${gPanel(P, sx, sy, 120, 30, 22).replace('sm-panel', 'su-sheet')}</g>`;
  }
  return `<svg class="sm sm-mini su-art" viewBox="0 0 400 300" role="img" aria-label="${Object.keys(SETUP.files).length} of 5 files added">${s}</svg>`;
}

function setupFileRow(x) {
  const st = SETUP.files[x.f];
  const state = !st ? '<span class="tag"><span class="dot hollow"></span>Missing</span>'
    : st.err ? `<span class="tag crit"><span class="dot crit"></span>Check columns</span>`
    : `<span class="tag ok"><span class="dot ok"></span>${plural(st.rows, 'row')}</span>`;
  return `<div class="su-file ${st ? (st.err ? 'bad' : 'ok') : ''}">
    <div class="su-fh"><div><div class="su-ft">${esc(x.t)} <span class="mono mut3">${x.f}</span></div><div class="su-fd">${esc(x.d)}</div></div>${state}</div>
    <div class="su-cols mono">${x.cols.map(c => `<span class="${st && st.missing && st.missing.includes(c) ? 'miss' : ''}">${c}</span>`).join('')}</div>
    ${st && st.err ? `<div class="su-err">${esc(st.err)}</div>` : ''}
    ${st && !st.err ? `<div class="su-meta mono">${esc(st.name)}</div>` : ''}
    <div class="su-fa"><button class="btn sm" data-su-pick="${x.f}">${st ? 'Replace' : 'Choose file'}</button>
      <button class="btn ghost sm" data-su-tpl="${x.f}">Download template</button>
      ${st ? `<button class="btn ghost sm" data-su-rm="${x.f}">Remove</button>` : ''}</div>
  </div>`;
}

function renderSetup() {
  const s = SETUP.s, n = Object.values(SETUP.files).filter(x => !x.err).length;
  const formOk = s.institution.trim() && String(s.liquidity_floor).trim() !== '' && +s.liquidity_floor >= 0;
  const ready = n === 5 && formOk && SETUP.server && !SETUP.running;
  const field = (k, l, type = 'text', extra = '') => `<label class="su-field"><span>${l}</span><input name="${k}" type="${type}" value="${esc(s[k])}" ${extra}></label>`;
  return `
  <div class="su">
    <div class="su-main">
      <div class="eyebrow"><span class="tag"><span class="dot hollow"></span>New workspace</span><span>Nothing loaded yet</span></div>
      <h1 class="title">Set up your first portfolio review</h1>
      <p class="lede">Describe the review, add five files, and the engine checks them against your policy and drafts the committee briefing. Your files are processed on this computer and saved there with the review.</p>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">1</span><div><div class="card-t">The review</div><div class="card-s">Who it is for, the period it covers and the limits to apply</div></div></div>
        <form class="su-form" id="su-form" autocomplete="off">
          ${field('institution', 'Institution', 'text', 'placeholder="e.g. Endowment of …" required')}
          <label class="su-field"><span>Currency</span><select name="currency">${['USD', 'EUR', 'GBP', 'CHF', 'JPY', 'XAF', 'XOF', 'ZAR', 'KES', 'NGN', 'CAD', 'AUD'].map(c => `<option ${c === s.currency ? 'selected' : ''}>${c}</option>`).join('')}</select></label>
          ${field('reporting_period_start', 'Period start', 'date')}
          ${field('reporting_period_end', 'Period end', 'date')}
          ${field('data_cutoff', `Data cutoff (${tzOffset()})`, 'datetime-local')}
          ${field('committee_date', 'Committee date', 'date')}
          ${field('liquidity_floor', `Cash floor (${esc(s.currency)})`, 'number', 'min="0" step="any" placeholder="e.g. 5000000" required')}
          ${field('max_asset_class_concentration_pct', 'Max single asset class (%)', 'number', 'min="0" max="100" step="any"')}
          <details class="su-more"><summary>More settings</summary><div class="su-form inner">
            ${field('allocation_watch_buffer_pp', 'Watch buffer (pp)', 'number', 'min="0" step="any"')}
            ${field('max_valuation_age_days', 'Max data age (days)', 'number', 'min="1" step="1"')}
            ${field('cash_asset_class', 'Cash asset class name')}
            ${field('allocation_decision_owner', 'Allocation decisions owned by')}
            <label class="su-check"><input type="checkbox" name="standard_stress" ${s.standard_stress ? 'checked' : ''}> Run the three standard liquidity stress scenarios</label>
          </div></details>
        </form>
      </section>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">2</span><div><div class="card-t">Your files · ${n} of 5</div><div class="card-s">Drop all five at once, or add them one by one. Columns are checked as soon as a file is added.</div></div></div>
        <div class="su-drop-zone" id="su-drop" tabindex="0" role="button" aria-label="Add CSV files">Drop CSV files here <span class="mut3">or</span> <u>choose files</u></div>
        ${SETUP_FILES.map(setupFileRow).join('')}
      </section>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">3</span><div><div class="card-t">Run</div><div class="card-s">Validation first; if one check fails, nothing is drafted and you are told what to fix</div></div></div>
        ${SETUP.error ? `<div class="callout su-block"><b>The engine stopped before drafting.</b> ${esc(SETUP.error)}<div class="su-hint">${esc(setupHint(SETUP.error))}</div></div>` : ''}
        ${SETUP.running ? runBox() : ''}${!SETUP.checked ? '<p class="note">Looking for the local engine…</p>' : SETUP.server
          ? `<div class="su-run"><button class="btn primary" id="su-run" ${ready ? '' : 'disabled'}>${SETUP.running ? 'Running checks…' : 'Run checks and draft the briefing'}</button>
             <span class="note">${!formOk ? 'Add the institution and the cash floor. ' : ''}${n < 5 ? `${5 - n} file${5 - n === 1 ? '' : 's'} to add.` : ''}${ready ? 'Runs on this computer.' : ''}</span></div>`
          : `<div class="callout su-off"><b>Processing needs the local engine.</b> Opened as a file, this page cannot run it. In a terminal, from the project folder:
             <pre class="mono">pip install -e .\ncio-control serve</pre>It opens this workspace at <span class="mono">http://127.0.0.1:8765</span>; your files never leave the computer.</div>`}
      </section>
    </div>

    <aside class="su-side">
      <div class="su-artbox">${setupArt()}</div>
      <div class="su-what">
        <div class="card-t">What happens when you run</div>
        <ol><li>Each file is checked: its columns, types and dates.</li>
          <li>Your policy is applied: allocation bands, concentration cap, cash floor${SETUP.s.standard_stress ? ', liquidity stress' : ''}.</li>
          <li>Findings, review items and a draft briefing are produced. Nothing is approved or executed.</li></ol>
      </div>
      <div class="su-alt">
        <div class="card-t">Where your reviews are kept</div>
        ${SETUP.server ? `<p class="su-p">Each review you run is saved on this computer, with the files you added, in<br><span class="mono su-path">${esc(SETUP.server.workspace)}/reviews</span></p>
          ${SETUP.reviews.length ? `<div class="su-rv">${SETUP.reviews.slice(0, 5).map(r => `<button class="su-rvi" data-open-review="${esc(r.id)}"><span>${fmtReview(r)}</span><small>${r.findings} finding${r.findings === 1 ? '' : 's'}</small></button>`).join('')}</div>` : '<p class="su-p mut3">None yet: your first review will appear here and in the left bar.</p>'}`
          : '<p class="su-p">Nothing is kept when this page is opened as a file. Start the local engine to keep your reviews.</p>'}
        <button class="btn ghost" data-load>Open a saved review file</button>
      </div>
    </aside>
  </div>`;
}
function setupHint(msg) {
  const m = String(msg);
  if (/target weights must add up/i.test(m)) return 'Fix: in policy.csv, target_pct must total exactly 100.';
  if (/asset classes must match/i.test(m)) return 'Fix: portfolio.csv and policy.csv must list the same asset classes, spelled identically.';
  if (/cash asset class is missing/i.test(m)) return `Fix: add a row named "${SETUP.s.cash_asset_class}" to both files, or change the cash class name under More settings.`;
  if (/stale|older than|valuation/i.test(m)) return 'Fix: valuation dates must fall within the max data age before the cutoff, and not after it.';
  if (/before cutoff|liquidity/i.test(m)) return 'Fix: liquidity periods must be dates on or after the data cutoff.';
  if (/materiality|status|watchlist/i.test(m)) return 'Fix: use the allowed values shown in the template (High/Medium/Low, Open/Closed, yes/no).';
  if (/columns?|missing|empty/i.test(m)) return 'Fix: compare the file with its template; headers must match exactly.';
  return 'Compare the file named in the message with its template, then run again.';
}

function setupShell() {
  if (setupWaiting()) { $('#nav').innerHTML = ''; $('#crumbs').innerHTML = ''; $('#ws-run').textContent = 'Opening…'; $('#ws-period').textContent = ''; return; }
  $('#nav').innerHTML = SETUP.server ? reviewsNav() : `<div class="nav-group"><div class="nav-label">Workspace</div>
    <button class="nav-item active" aria-current="page">${icon('system')}<span>New review</span></button></div>`;
  $('#crumbs').innerHTML = '<span>Workspace</span><span>/</span><b>Set up</b>';
  $('#ws-run').textContent = 'No review yet';
  $('#ws-period').textContent = 'Add your data to begin';
}

async function setupAddFiles(list, forced) {
  const fell = [];
  for (const file of list) {
    if (!file) continue;
    let target = forced;
    const text = file.size <= 5 * 1024 * 1024 ? await file.text() : null;
    const header = text ? text.replace(/^﻿/, '').split(/\r?\n/)[0].split(',').map(h => h.trim().replace(/^"|"$/g, '')) : [];
    if (!target) target = SETUP_FILES.find(x => file.name.toLowerCase().includes(x.f.replace('.csv', '')))?.f
      || SETUP_FILES.find(x => x.cols.every(c => header.includes(c)))?.f;
    if (!target) { toast(`${file.name}: not recognised. Name it like a template (e.g. policy.csv) or use its columns.`); continue; }
    const spec = SETUP_FILES.find(x => x.f === target);
    if (!text) { SETUP.files[target] = { name: file.name, err: 'Larger than 5 MB.' }; continue; }
    const missing = spec.cols.filter(c => !header.includes(c));
    const rows = text.split(/\r?\n/).slice(1).filter(l => l.trim()).length;
    const buf = new TextEncoder().encode(text);
    SETUP.files[target] = { name: file.name, text, rows, sha: await sha256Hex(buf), missing,
      err: missing.length ? `Missing column${missing.length > 1 ? 's' : ''}: ${missing.join(', ')}` : rows ? null : 'The file has a header but no rows.' };
    if (!SETUP.files[target].err) fell.push(target);
  }
  SETUP.error = null; SETUP.fell = fell; render(); SETUP.fell = null;
}
function setupTemplate(f) {
  const spec = SETUP_FILES.find(x => x.f === f), s = SETUP.s;
  const cut = (s.data_cutoff || '').slice(0, 10) || isoDay(new Date());
  const d = new Date(cut + 'T12:00:00'), p1 = new Date(d); p1.setDate(d.getDate() + 4); const p2 = new Date(d); p2.setDate(d.getDate() + 18);
  const body = [spec.cols.join(','), ...spec.ex.map(r => r.replace(/\{asof\}/g, cut).replace(/\{p1\}/g, isoDay(p1)).replace(/\{p2\}/g, isoDay(p2)))].join('\n') + '\n';
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([body], { type: 'text/csv' })); a.download = f; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
async function setupRun() {
  const s = SETUP.s;
  const settings = { ...s, data_cutoff: `${s.data_cutoff}:00${tzOffset()}`, liquidity_floor: +s.liquidity_floor };
  const files = Object.fromEntries(Object.entries(SETUP.files).map(([k, v]) => [k, v.text]));
  SETUP.running = true; SETUP.error = null; render();
  document.querySelector('.run-box')?.scrollIntoView({ block: 'center', behavior: 'instant' });
  const shown = REDUCED() ? null : new Promise(r => setTimeout(r, 1400));   // long enough for a file to cross; the result is not altered
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings, files }) });
    const j = await r.json();
    await shown;
    SETUP.running = false;
    if (!j.ok) { SETUP.error = j.error || 'The engine refused the inputs.'; render(); document.querySelector('.su-block')?.scrollIntoView({ block: 'center' }); return; }
    DB = j.run;
    SOURCE = { kind: 'local', name: DB.reporting.institution, folder: j.savedTo, bytes: null, sha256: null, loadedAt: new Date().toISOString().slice(0, 19).replace('T', ' ') + ' UTC' };
    SETUP.files = {}; SETUP.fresh = false; await reviewsRefresh();
    MODE = 'app'; resetState(); goto('overview'); toast(j.savedTo ? 'Review ready and saved on this computer' : 'Run complete: checks passed and a draft briefing is ready');
    guideBoot();
  } catch (err) {
    SETUP.running = false; SETUP.error = 'Could not reach the local engine: ' + err.message; render();
  }
}
function startSample() { DB = JSON.parse(JSON.stringify(BUNDLED)); SOURCE = { kind: 'bundled', name: 'Bundled sample run (data/sample)', bytes: null, sha256: null, loadedAt: null }; MODE = 'app'; resetState(); goto('overview'); guideBoot(); }
function startOver() { MODE = 'setup'; SETUP.fresh = true; SETUP.error = null; overlaysClose(); try { history.replaceState(null, '', location.pathname); } catch (_) {} render(); $('#main').scrollTop = 0; }

function wireSetup() {
  const form = $('#su-form');
  form?.addEventListener('input', e => {
    const el = e.target; if (!el.name) return;
    SETUP.s[el.name] = el.type === 'checkbox' ? el.checked : el.value;
    if (['institution', 'liquidity_floor', 'currency', 'standard_stress'].includes(el.name)) {
      const pos = el.selectionStart; render(); const again = $(`#su-form [name="${el.name}"]`);
      if (again) { again.focus(); try { if (pos != null) again.setSelectionRange(pos, pos); } catch (_) {} }
    }
  });
  const d = $('#su-drop'); if (!d) return;
  ['dragenter', 'dragover'].forEach(ev => d.addEventListener(ev, e => { e.preventDefault(); d.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(ev => d.addEventListener(ev, e => { e.preventDefault(); d.classList.remove('over'); }));
  d.addEventListener('drop', e => setupAddFiles([...e.dataTransfer.files]));
  d.addEventListener('click', () => setupPick(null));
  d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setupPick(null); } });
  $('#su-run')?.addEventListener('click', setupRun);
}
function setupPick(target) {
  const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.csv,text/csv'; inp.multiple = !target;
  inp.onchange = () => setupAddFiles([...inp.files], target); inp.click();
}
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('[data-su-sample]')) { e.preventDefault(); startSample(); return; }
  if (t.closest('[data-su-new]')) { e.preventDefault(); startOver(); return; }
  const p = t.closest('[data-su-pick]'); if (p) { setupPick(p.dataset.suPick); return; }
  const tp = t.closest('[data-su-tpl]'); if (tp) { setupTemplate(tp.dataset.suTpl); return; }
  const rm = t.closest('[data-su-rm]'); if (rm) { delete SETUP.files[rm.dataset.suRm]; render(); return; }
  const ov = t.closest('[data-open-review]'); if (ov) { e.preventDefault(); openReview(ov.dataset.openReview); }
}, true);
