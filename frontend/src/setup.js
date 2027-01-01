
/* ============================================================
   EMPTY WORKSPACE & SETUP
   A new user starts here: no data on screen. They describe the review, add their five files,
   and the local engine (cio-control serve) runs on this computer. The bundled sample is optional.
   ============================================================ */
const SETUP_FILES = [
  { f: 'portfolio.csv', get t() { return tr('ui.portfolio'); }, get d() { return tr('ui.market_value_and_return_per_asset_class_at'); },
    cols: ['asset_class', 'market_value', 'period_return_pct', 'benchmark_return_pct', 'valuation_asof'],
    ex: ['Public Equity,48000000,0.80,0.70,{asof}', 'Fixed Income,24000000,0.10,0.15,{asof}', 'Private Equity,30000000,0.00,0.00,{asof}', 'Real Assets,12000000,0.20,0.25,{asof}', 'Cash,6000000,0.08,0.08,{asof}'] },
  { f: 'policy.csv', get t() { return tr('ui.investment_policy'); }, get d() { return tr('ui.target_minimum_and_maximum_weight_per_asse'); },
    cols: ['asset_class', 'target_pct', 'min_pct', 'max_pct'],
    ex: ['Public Equity,40,35,45', 'Fixed Income,25,20,30', 'Private Equity,20,10,22', 'Real Assets,10,5,15', 'Cash,5,3,10'] },
  { f: 'liquidity.csv', get t() { return tr('ui.liquidity_forecast'); }, get d() { return tr('ui.expected_inflows_and_outflows_by_date_from'); },
    cols: ['period', 'expected_inflows', 'expected_outflows', 'notes'],
    ex: ['{p1},200000,4000000,Expected capital call', '{p2},1000000,500000,Projected distribution and fees'] },
  { f: 'managers.csv', get t() { return tr('ui.managers'); }, get d() { return tr('ui.watch_list_update_and_next_action_per_mana'); },
    cols: ['manager', 'asset_class', 'status', 'watchlist', 'update', 'action', 'owner', 'due_date'],
    ex: ['Manager A,Fixed Income,Active,yes,Reporting delay under review,Request remediation evidence,Investment Operations,{p1}'] },
  { f: 'compliance.csv', get t() { return tr('ui.compliance_register'); }, get d() { return tr('ui.open_entries_with_their_materiality_high_m'); },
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
    data_cutoff: `${isoDay(now)}T${pad2(now.getHours())}:00`, committee_date: isoDay(com), liquidity_floor: '', floor_unit: 1,
    max_asset_class_concentration_pct: 45, allocation_watch_buffer_pp: 1, max_valuation_age_days: 7,
    cash_asset_class: 'Cash', allocation_decision_owner: tr('ui.investment_committee'), place: '', standard_stress: true };
}
/* DEMO: the public demo (scripts/build_demo.py) opens on its fictitious review and never asks a server; null in the local build. */
let MODE = DEMO || /[?&]sample\b/.test(location.search) ? 'app' : 'setup';
/* The owner proposed by default follows the language; a name the user typed does not. */
function setupLang() { const own = ['en', 'fr'].map(l => CATALOG[l][OWNER_KEY]); if (own.includes(SETUP.s.allocation_decision_owner)) SETUP.s.allocation_decision_owner = tr(OWNER_KEY); }
const OWNER_KEY = 'ui.investment_committee';
/* Messages of the local server and engine, in the words of the catalogue. The raw message stays available as a technical text. */
const SRV = [
  [/date not declared/i, () => tr('setup.date_not_declared_refused')],
  [/currency/i, () => tr('setup.currency_differs')], [/source_dates|Manifest .* (is stale|after data cutoff)/i, () => tr('setup.source_date_refused')],
  [/add up to exactly 100|target weights/i, () => tr('ui.policy_csv_targets_must_total_100')], [/asset classes must match|Asset-class names|Manager asset classes/i, () => tr('ui.the_asset_classes_of_the_files_must_be_the')],
  [/cash asset class is missing/i, () => tr('ui.the_cash_asset_class_is_missing_from_the_f')], [/Valuation|stale/i, () => tr('ui.a_valuation_is_older_than_the_limit_or_dat')],
  [/precede data cutoff|Liquidity periods/i, () => tr('ui.liquidity_csv_each_date_appears_once_on_or')], [/Committee date/i, () => tr('ui.the_committee_date_is_before_the_data_cuto')],
  [/period start is after|Reporting period/i, () => tr('ui.the_reporting_period_must_end_on_or_before')], [/min <= target|min_pct/i, () => tr('ui.policy_csv_minimum_target_maximum')],
  [/materiality|compliance\.status|watchlist|must be unique|failed schema/i, () => tr('ui.a_value_is_not_one_of_the_values_of_the_te')],
  [/missing columns|is empty|invalid number|infinite number|values must be|finite number/i, () => tr('ui.a_column_or_a_value_is_missing_or_not_vali')],
  [/Missing setting|Setting|data_cutoff|monitoring thresholds/i, () => tr('ui.a_setting_is_missing_or_not_valid')], [/already saved/i, () => tr('ui.this_review_is_already_saved')], [/5 MB|too large/i, () => tr('ui.larger_than_5_mb')],
  [/comment/i, () => tr('ui.a_comment_is_required_for_this_decision')], [/author|name/i, () => tr('ui.your_name_is_required')], [/register fails|register cannot/i, () => tr('ui.the_decision_register_has_been_altered')], [/has changed/i, () => tr('ui.what_is_sent_has_changed_read_it_again')]
];
const srvMsg = m => m ? (SRV.find(([r]) => r.test(m)) || [])[1]?.() ?? null : null;
const SETUP = { s: setupDefaults(), files: {}, server: null, running: false, error: null, notShown: null, checked: false, reviews: [], fresh: false };

async function setupProbe() {
  if (DEMO || !/^https?:$/.test(location.protocol)) { SETUP.checked = true; return; }
  try { const r = await fetch('/api/health', { cache: 'no-store' }); const j = await r.json(); SETUP.server = j.ok ? j : null; }
  catch (_) { SETUP.server = null; }
  if (SETUP.server) {
    await Promise.all([reviewsRefresh(), integrityLoad()]);
    const last = SETUP.reviews[0];
    if (last) {
      const keep = ['institution', 'currency', 'liquidity_floor', 'max_asset_class_concentration_pct', 'allocation_watch_buffer_pp',
        'max_valuation_age_days', 'cash_asset_class', 'allocation_decision_owner', 'standard_stress'];
      keep.forEach(k => { if (last.settings && last.settings[k] != null) SETUP.s[k] = last.settings[k]; });
      if (last.settings?.committee_date >= isoDay(new Date())) SETUP.s.committee_date = last.settings.committee_date;   // the committee already set stays the one shown
      const unit = FLOOR_UNITS.includes(+last.settings?.floor_unit) ? +last.settings.floor_unit : 1;   // saved before units existed: the full amount
      if (SETUP.s.liquidity_floor !== '') { SETUP.s.floor_unit = unit; SETUP.s.liquidity_floor = decScale(SETUP.s.liquidity_floor, -unitPower(unit)) ?? +SETUP.s.liquidity_floor / unit; }
      if (MODE === 'setup' && !SETUP.fresh) { await openReview(last.id); SETUP.checked = true; if (MODE === 'setup') render(); return; }
    }
  }
  SETUP.checked = true;
  render();
  if (MODE === 'setup') moEnter('first');
}
/* Until the list of reviews has answered, neither the setup nor a review is shown. */
const setupWaiting = () => !DEMO && MODE === 'setup' && !SETUP.checked && /^https?:$/.test(location.protocol);
const loadingHtml = () => `<div class="loading" role="status"><span></span><span></span><span></span><p>${tr('ui.opening_the_workspace')}</p></div>`;
async function reviewsRefresh() {
  try { const r = await fetch('/api/reviews', { cache: 'no-store' }); const j = await r.json(); SETUP.reviews = j.ok ? j.reviews : []; }
  catch (_) { SETUP.reviews = []; }
}
let OPENING = 0;
async function openReview(id) {
  try {
    const r = await fetch('/api/reviews/' + encodeURIComponent(id), { cache: 'no-store' }); const j = await r.json();
    if (!j.ok) { toast(tr('ui.the_review_could_not_be_opened')); return; }
    const refused = runNotDisplayable(j.run);   /* before the register, the Analyst state or the screen change */
    if (refused) { toast(refused.line); return; }
    /* The decision register and the Analyst state are read before the first drawing: the review is drawn once,
       complete, instead of being drawn again as each answer arrives (which also replaced every row under the pointer). */
    const run = j.run.reporting.runId, turn = ++OPENING;
    decReset(run); anReset(run);
    await Promise.all([decisionsLoad(run, true), anLoad(true)]);
    if (turn !== OPENING) return;   // another review was opened meanwhile
    DB = j.run;
    SOURCE = { kind: 'local', name: DB.reporting.institution, folder: j.folder, bytes: null, sha256: null, loadedAt: null };
    MODE = 'app'; resetState(); goto('overview');
  } catch (err) { toast(tr('ui.the_review_could_not_be_opened')); }
}
const fmtReview = r => `${esc(r.institution || tr('ui.review'))} · ${esc(periodOf(r.period))}`;
function reviewsNav() {
  if (!SETUP.server) return '';
  const cur = MODE === 'app' && SOURCE.kind === 'local' ? DB.reporting.runId : null;
  return `<div class="nav-group"><div class="nav-label">${tr('ui.reviews')}</div>
    <button class="nav-item ${MODE === 'setup' ? 'active' : ''}" data-su-new>${icon('system')}<span>${tr('ui.new_review')}</span></button>
    ${SETUP.reviews.slice(0, 8).map(r => `<button class="nav-item rv ${r.id === cur ? 'active' : ''}" data-open-review="${esc(r.id)}">
      <span class="rv-d"></span><span class="rv-t"><b>${esc(r.institution || tr('ui.review'))}</b><small>${esc(periodOf(r.period))} · ${trn('ui.no_findings_1_finding_n_findings', r.findings)}</small></span></button>`).join('')}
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
  });
  /* one name only, on the slot that waits for the next file: names along five edges ran into one another */
  if (nextEmpty >= 0) { const [sx, sy] = slots[nextEmpty], at = P(sx, sy, 0); s += `<g class="su-next">${smPill([at[0], at[1] + 30], SETUP_FILES[nextEmpty].t)}</g>`; }
  s += gBox(P, 0, -62, 0, 40, 26, 'sm-node');
  s += smPill(P(0, -62, 64), Object.keys(SETUP.files).length === 5 ? tr('ui.ready') : tr('ui.engine'), Object.keys(SETUP.files).length === 5 ? 'ok' : '');
  if (nextEmpty >= 0 && !REDUCED()) {
    const [sx, sy] = slots[nextEmpty], a = P(sx, sy, 120), b = P(sx, sy, 2);
    s += `<g class="su-drop" style="--dy:${(b[1] - a[1]).toFixed(1)}px">${gPanel(P, sx, sy, 120, 30, 22).replace('sm-panel', 'su-sheet')}</g>`;
  }
  return `<svg class="sm sm-mini su-art" viewBox="0 0 400 300" role="img" aria-label="${esc(tr('ui.a_of_b_files_added', { a: Object.keys(SETUP.files).length, b: 5 }))}">${s}</svg>`;
}

function setupFileRow(x) {
  const st = SETUP.files[x.f];
  const state = !st ? badge(tr('ui.missing'), '')
    : st.err ? badge(tr('ui.check_columns'), 'crit')
    : badge(trn('ui.1_row_n_rows', st.rows), 'ok');
  return `<div class="su-file ${st ? (st.err ? 'bad' : 'ok') : ''}">
    <div class="su-fh"><div><div class="su-ft">${esc(x.t)} <span class="mono mut3">${x.f}</span></div><div class="su-fd">${esc(x.d)}</div></div>${state}</div>
    <div class="su-cols mono">${x.cols.map(c => `<span class="${st && st.missing && st.missing.includes(c) ? 'miss' : ''}">${c}</span>`).join('')}</div>
    ${st && st.err ? `<div class="su-err">${esc(st.err())}</div>` : ''}
    ${st && !st.err ? `<div class="su-meta mono">${esc(st.name)}</div>` : ''}
    ${st && !st.err ? (x.f === 'portfolio.csv' ? `<div class="su-meta">${esc(tr('setup.dated_by_valuation'))}</div>`
      : `<label class="su-field su-asof"><span>${esc(tr('setup.accurate_as_of'))}</span><input type="date" data-su-date="${x.f}" value="${esc(st.asOf || '')}" max="${esc((SETUP.s.data_cutoff || '').slice(0, 10))}"></label>
         ${st.asOf ? '' : `<div class="su-meta mut3">${esc(tr('setup.date_not_declared_hint'))}</div>`}`) : ''}
    <div class="su-fa"><button class="btn sm" data-su-pick="${x.f}">${st ? tr('ui.replace_file') : tr('ui.choose_file')}</button>
      <button class="btn ghost sm" data-su-tpl="${x.f}">${tr('ui.download_template')}</button>
      ${st ? `<button class="btn ghost sm" data-su-rm="${x.f}">${tr('ui.remove_file')}</button>` : ''}</div>
  </div>`;
}

function renderSetup() {
  const s = SETUP.s, n = Object.values(SETUP.files).filter(x => !x.err).length;
  const odd = floorOdd(), formOk = s.institution.trim() && String(s.liquidity_floor).trim() !== '' && floorText() !== null && floorAmount() > 0 && (!odd || s.floor_ok);
  const ready = n === 5 && formOk && SETUP.server && !SETUP.running;
  const field = (k, l, type = 'text', extra = '') => `<label class="su-field"><span>${l}</span><input name="${k}" type="${type}" value="${esc(s[k])}" ${extra}></label>`;
  return `
  <div class="su">
    <div class="su-main">
            <h1 class="title">${tr('ui.new_portfolio_review')}</h1>
      <p class="lede">${tr('ui.describe_the_review_and_add_five_files_the')}</p>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">1</span><div><div class="card-t">${tr('ui.review')}</div><div class="card-s">${tr('ui.institution_period_and_limits')}</div></div></div>
        <form class="su-form" id="su-form" autocomplete="off">
          ${field('institution', tr('ui.institution'), 'text', 'required')}
          <label class="su-field"><span>${tr('ui.currency')}</span><select name="currency">${['USD', 'EUR', 'GBP', 'CHF', 'JPY', 'XAF', 'XOF', 'ZAR', 'KES', 'NGN', 'CAD', 'AUD'].map(c => `<option ${c === s.currency ? 'selected' : ''}>${c}</option>`).join('')}</select></label>
          ${field('reporting_period_start', tr('ui.period_start'), 'date')}
          ${field('reporting_period_end', tr('ui.period_end'), 'date')}
          ${field('data_cutoff', tr('ui.data_cutoff_local_time'), 'datetime-local')}
          ${field('committee_date', tr('ui.committee_date'), 'date')}
          <label class="su-field"><span>${tr('setup.unit')} · ${esc(s.currency)}</span><select name="floor_unit">${FLOOR_UNITS.map((u, i) => `<option value="${u}" ${+s.floor_unit === u ? 'selected' : ''}>${esc(tr('setup.units').split('|')[i])}</option>`).join('')}</select></label>
          ${field('liquidity_floor', tr('setup.floor'), 'number', 'min="0" step="any" required')}
          <p class="su-floor" id="su-floor" aria-live="polite"><span class="mut3">${esc(tr('setup.floor_unit_hint', { currency: s.currency }))}</span> ${floorLine()}</p>
          ${field('max_asset_class_concentration_pct', tr('ui.concentration_cap'), 'number', 'min="0" max="100" step="any"')}
          <details class="su-more"><summary>${tr('ui.more_settings')}</summary><div class="su-form inner">
            ${field('allocation_watch_buffer_pp', tr('ui.watch_margin_points'), 'number', 'min="0" step="any"')}
            ${field('max_valuation_age_days', tr('ui.maximum_age_of_data_days'), 'number', 'min="1" step="1"')}
            ${field('cash_asset_class', tr('ui.cash_asset_class'))}
            ${field('allocation_decision_owner', tr('ui.allocation_decision_owner'))}
            ${field('place', tr('ui.place_of_the_local_time_optional'))}
            <label class="su-check"><input type="checkbox" name="standard_stress" ${s.standard_stress ? 'checked' : ''}> ${tr('ui.apply_the_three_standard_stress_scenarios')}</label>
          </div></details>
        </form>
      </section>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">2</span><div><div class="card-t">${tr('ui.files_a_of_b', { a: n, b: 5 })}</div><div class="card-s">${tr('ui.columns_are_checked_as_each_file_is_added')}</div></div></div>
        <div class="su-drop-zone" id="su-drop" tabindex="0" role="button" aria-label="${esc(tr('ui.add_csv_files'))}">${tr('ui.drop_csv_files_here_or_choose_them')}</div>
        ${SETUP_FILES.map(setupFileRow).join('')}
      </section>

      <section class="su-step">
        <div class="su-sh"><span class="su-n">3</span><div><div class="card-t">${tr('ui.checks_and_briefing')}</div><div class="card-s">${tr('ui.if_one_check_fails_no_briefing_is_written')}</div></div></div>
        ${SETUP.notShown ? `<div class="callout su-block su-notshown" role="status"><span lang="en">${esc(SETUP.notShown.line)}</span>${SETUP.notShown.saved ? ` ${tr('ui.review_saved_on_this_computer')}` : ''}</div>` : ''}
        ${SETUP.error ? `<div class="callout su-block"><b>${tr('ui.checks_failed')}.</b> ${esc(srvMsg(SETUP.error) || tr('ui.compare_the_file_with_its_template'))}<div class="su-hint mono" lang="en">${esc(SETUP.error)}</div></div>` : ''}
        ${SETUP.running ? runBox() : ''}${!SETUP.checked ? `<p class="note">${tr('ui.loading')}</p>` : SETUP.server
          ? `<div class="su-run"><button class="btn primary" id="su-run" ${ready ? '' : 'disabled'}>${SETUP.running ? tr('ui.checking') : tr('ui.start_review')}</button>
             <span class="note">${!formOk ? (odd && !s.floor_ok ? tr('setup.confirm_floor') : tr('ui.add_the_institution_and_the_cash_floor')) + ' ' : ''}${n < 5 ? trn('ui.1_file_to_add_n_files_to_add', 5 - n) : ''}</span></div>`
          : `<div class="callout su-off"><b>${tr('ui.the_local_engine_is_needed')}</b> ${tr('ui.in_a_terminal_from_the_project_folder')}
             <pre class="mono">pip install -e .\ncio-control serve</pre><span class="mono">http://127.0.0.1:8765</span></div>`}
      </section>
    </div>

    <aside class="su-side">
      <div class="su-artbox">${setupArt()}</div>
      <div class="su-what">
        <div class="card-t">${tr('ui.what_happens_next')}</div>
        <ol><li>${tr('ui.each_file_is_checked_columns_types_dates')}</li>
          <li>${tr('ui.the_policy_is_applied_ranges_concentration')}</li>
          <li>${tr('ui.findings_decision_requests_and_the_briefin')}</li></ol>
      </div>
      <div class="su-alt">
        <div class="card-t">${tr('ui.saved_reviews')}</div>
        ${SETUP.server ? `<p class="su-p">${tr('ui.reviews_and_their_files_are_saved_in')}<br><span class="mono su-path">${esc(SETUP.server.workspace)}/reviews</span></p>
          ${SETUP.reviews.length ? `<div class="su-rv">${SETUP.reviews.slice(0, 5).map(r => `<button class="su-rvi" data-open-review="${esc(r.id)}"><span>${fmtReview(r)}</span><small>${trn('ui.no_findings_1_finding_n_findings', r.findings)}</small></button>`).join('')}</div>` : `<p class="su-p mut3">${tr('ui.no_saved_review')}</p>`}`
          : `<p class="su-p">${tr('ui.start_the_local_engine_to_save_reviews')}</p>`}
        <button class="btn ghost" data-load>${tr('ui.open_a_saved_review')}</button>
      </div>
    </aside>
  </div>`;
}
function setupShell() {
  if (setupWaiting()) { $('#nav').innerHTML = ''; $('#crumbs').innerHTML = ''; $('#ws-run').textContent = tr('ui.opening_the_workspace'); $('#ws-period').textContent = ''; return; }
  $('#nav').innerHTML = SETUP.server ? reviewsNav() : `<div class="nav-group"><div class="nav-label">${tr('ui.workspace')}</div>
    <button class="nav-item active" aria-current="page">${icon('system')}<span>${tr('ui.new_review')}</span></button></div>`;
  $('#crumbs').innerHTML = `<span>${tr('ui.workspace')}</span><span>/</span><b>${tr('ui.new_review')}</b>`;
  $('#ws-run').textContent = tr('ui.no_review');
  $('#ws-period').textContent = '';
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
    if (!target) { toast(tr('ui.name_not_recognised_use_the_name_or_the_co', { name: file.name })); continue; }
    const spec = SETUP_FILES.find(x => x.f === target);
    if (!text) { SETUP.files[target] = { name: file.name, err: () => tr('ui.larger_than_5_mb') }; continue; }
    const missing = spec.cols.filter(c => !header.includes(c));
    const rows = text.split(/\r?\n/).slice(1).filter(l => l.trim()).length;
    const buf = new TextEncoder().encode(text);
    SETUP.files[target] = { name: file.name, text, rows, sha: await sha256Hex(buf), missing,
      err: missing.length ? () => trn('ui.missing_column_list_missing_columns_list', missing.length, { list: missing.join(', ') }) : rows ? null : () => tr('ui.the_file_has_no_rows') };
    if (!SETUP.files[target].err) fell.push(target);
  }
  SETUP.error = null; SETUP.notShown = null; SETUP.fell = fell; render(); SETUP.fell = null;
}
function setupTemplate(f) {
  const spec = SETUP_FILES.find(x => x.f === f), s = SETUP.s;
  const cut = (s.data_cutoff || '').slice(0, 10) || isoDay(new Date());
  const d = new Date(cut + 'T12:00:00'), p1 = new Date(d); p1.setDate(d.getDate() + 4); const p2 = new Date(d); p2.setDate(d.getDate() + 18);
  const body = [spec.cols.join(','), ...spec.ex.map(r => r.replace(/\{asof\}/g, cut).replace(/\{p1\}/g, isoDay(p1)).replace(/\{p2\}/g, isoDay(p2)))].join('\n') + '\n';
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([body], { type: 'text/csv' })); a.download = f; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
/* The cash floor is typed with its unit and shown in full words before the run; an amount far from the portfolio
   (below 0.1 % of the portfolio, or above the whole portfolio) must be confirmed. The engine receives the full amount. */
const FLOOR_UNITS = [1, 1e6, 1e9];   // the unit is chosen before the amount, in the field just before it
/* LIQ-002: the unit is applied to the written digits, not by a binary multiplication (2.007 × 1e6 is
   2007000.0000000002 in floating point; the floor must be exactly 2007000). Returns the scaled plain decimal text,
   or null when the text is not a plain non-negative decimal. A negative power scales down (reopening a saved review). */
function decScale(text, exp) {
  const m = /^\s*\+?(\d*)(?:\.(\d*))?\s*$/.exec(String(text ?? ''));
  if (!m || !(m[1] + (m[2] || ''))) return null;
  let digits = m[1] + (m[2] || ''), point = m[1].length + exp;
  if (point < 0) { digits = '0'.repeat(-point) + digits; point = 0; }
  if (point > digits.length) digits += '0'.repeat(point - digits.length);
  const int = digits.slice(0, point).replace(/^0+(?=\d)/, '') || '0', frac = digits.slice(point).replace(/0+$/, '');
  return frac ? `${int}.${frac}` : int;
}
const unitPower = u => FLOOR_UNITS.includes(+u) ? Math.round(Math.log10(+u)) : 0;
const floorText = () => decScale(SETUP.s.liquidity_floor, unitPower(SETUP.s.floor_unit));   // what the engine receives
const floorAmount = () => { const t = floorText(); return t === null ? NaN : Number(t); };
function portfolioTotal() {
  const f = SETUP.files['portfolio.csv']; if (!f || f.err) return null;
  const lines = f.text.replace(/^\uFEFF/, '').split(/\r?\n/).filter(l => l.trim()), head = lines[0].split(',').map(h => h.trim()), k = head.indexOf('market_value');
  const sum = lines.slice(1).reduce((a, l) => a + (+l.split(',')[k] || 0), 0);
  return sum > 0 ? sum : null;
}
/* 'small' below 0.1 % of the portfolio, 'big' above the whole portfolio, otherwise null. */
function floorCase() {
  const v = floorAmount(), total = portfolioTotal();
  if (String(SETUP.s.liquidity_floor).trim() === '' || !(v > 0) || !total) return null;   // a floor of 0 is no floor: not confirmable (lot 3)
  return v < total / 1000 ? 'small' : v > total ? 'big' : null;
}
const floorOdd = () => floorCase() !== null;
const setupMoney = v => FMT.short(v, null) + FX.NB + SETUP.s.currency;
function floorLine() {
  if (String(SETUP.s.liquidity_floor).trim() === '' || !(floorAmount() > 0)) return '';
  const said = `<b data-floor-said>${esc(tr('setup.floor_is', { amount: setupMoney(floorAmount()) }))}</b>`;
  return floorOdd() ? `${said} <span class="t-warn" data-floor-warn="${floorCase()}">${esc(tr(floorCase() === 'big' ? 'setup.floor_big' : 'setup.floor_odd', { amount: setupMoney(floorAmount()), total: setupMoney(portfolioTotal()) }))}</span>
    <label class="su-check"><input type="checkbox" name="floor_ok" ${SETUP.s.floor_ok ? 'checked' : ''}> ${esc(tr('setup.floor_confirm'))}</label>` : said;
}
async function setupRun() {
  const s = SETUP.s;
  /* EVI-000 F1: the date at which each file was accurate. Undeclared files are run, and shown as "date not declared". */
  const source_dates = Object.fromEntries(Object.entries(SETUP.files).filter(([k, v]) => k !== 'portfolio.csv' && v.asOf).map(([k, v]) => [k, v.asOf]));
  const settings = { ...s, language: LANG, data_cutoff: `${s.data_cutoff}:00${tzOffset()}`, liquidity_floor: floorText(), source_dates };
  const files = Object.fromEntries(Object.entries(SETUP.files).map(([k, v]) => [k, v.text]));
  SETUP.running = true; SETUP.error = null; SETUP.notShown = null; render();
  document.querySelector('.run-box')?.scrollIntoView({ block: 'center', behavior: 'instant' });
  const shown = REDUCED() ? null : new Promise(r => setTimeout(r, 1400));   // long enough for a file to cross; the result is not altered
  try {
    const r = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings, files }) });
    const j = await r.json();
    await shown;
    SETUP.running = false;
    if (!j.ok) { SETUP.error = j.error || '—'; render(); document.querySelector('.su-block')?.scrollIntoView({ block: 'center' }); return; }
    const refused = runNotDisplayable(j.run);   /* the review shown before stays as it was, its source and decisions too */
    if (refused) {
      /* not a failed check: the run passed and was saved; only its display waits for lot 4 (its own state, no new text) */
      SETUP.notShown = { line: refused.line, saved: Boolean(j.savedTo) }; if (j.savedTo) await reviewsRefresh(); render();
      document.querySelector('.su-block')?.scrollIntoView({ block: 'center' });
      if (j.savedTo) toast(tr('ui.review_saved_on_this_computer'));
      return;
    }
    DB = j.run;
    SOURCE = { kind: 'local', name: DB.reporting.institution, folder: j.savedTo, bytes: null, sha256: null, loadedAt: new Date().toISOString().slice(0, 19).replace('T', ' ') + ' UTC' };
    SETUP.files = {}; SETUP.fresh = false; await reviewsRefresh();
    MODE = 'app'; resetState(); goto('overview'); toast(tr('ui.review_saved_on_this_computer'));
    guideBoot();
  } catch (err) {
    SETUP.running = false; SETUP.error = String(err.message); render();
  }
}
function startSample() { DB = JSON.parse(JSON.stringify(BUNDLED)); SOURCE = { kind: 'bundled', name: 'data/sample', bytes: null, sha256: null, loadedAt: null }; MODE = 'app'; resetState(); goto('overview'); }
function startOver() { if (DEMO) { demoRefuse(); return; } MODE = 'setup'; SETUP.fresh = true; SETUP.error = null; SETUP.notShown = null; overlaysClose(); try { history.replaceState(null, '', location.pathname); } catch (_) {} render(); $('#main').scrollTop = 0; }

function wireSetup() {
  const form = $('#su-form');
  form?.addEventListener('input', e => {
    const el = e.target; if (!el.name) return;
    SETUP.s[el.name] = el.type === 'checkbox' ? el.checked : el.value;
    if (el.name === 'liquidity_floor' || el.name === 'floor_unit') SETUP.s.floor_ok = false;   // a new amount is confirmed again
    if (['institution', 'liquidity_floor', 'floor_unit', 'floor_ok', 'currency', 'standard_stress'].includes(el.name)) {
      const pos = el.selectionStart; render(); const again = $(`#su-form [name="${el.name}"]`);
      if (again) { again.focus(); try { if (pos != null) again.setSelectionRange(pos, pos); } catch (_) {} }
    }
  });
  document.querySelectorAll('[data-su-date]').forEach(el => el.addEventListener('change', () => {
    const f = SETUP.files[el.dataset.suDate]; if (f) { f.asOf = el.value; SETUP.error = null; SETUP.notShown = null; render(); }
  }));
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
