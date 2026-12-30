
/* ============================================================
   DATA SOURCE
   The page shows one run output (contract v2, produced by src/cio_agent/export.py).
   BUNDLED is a real engine run on data/sample, embedded at build time by scripts/build_frontend.py.
   Every status on screen is either (a) computed by the engine and labelled as such, or
   (b) re-checked here by validate() and labelled as computed in the browser.
   ============================================================ */
let DB = JSON.parse(JSON.stringify(BUNDLED));
let SOURCE = { kind:'bundled', name:'data/sample', bytes:null, sha256:null, loadedAt:null };

/* ============================================================
   HELPERS
   ============================================================ */
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const SEV_TONE = {CRITICAL:'crit',HIGH:'warn',MEDIUM:'info',LOW:''};
const ST_TONE = {OPEN:'',INVESTIGATING:'warn',ACKNOWLEDGED:'warn',PROPOSED:'info',VALID:'ok',VERIFIED:'ok',STALE:'warn',PARTIAL:'warn',INVALID:'crit',
  DRAFT_CREATED:'ok',VALIDATED_ONLY:'info',DRAFT_UNAPPROVED:'info',BLOCKED_DATA_QUALITY:'crit',BUNDLED_SAMPLE:'warn',IMPORTED_UNVERIFIED:'info',
  BREACH:'crit',WATCH:'warn',OK:'ok',CONSTRAINT:'crit',EXEMPT:''};
const LABELS = {OPEN:()=>tr('ui.open'),INVESTIGATING:()=>tr('ui.investigating'),ACKNOWLEDGED:()=>tr('ui.acknowledged'),RESOLVED:()=>tr('ui.resolved'),CLOSED:()=>tr('ui.closed'),PROPOSED:()=>tr('ui.requested'),DETECTED:()=>tr('ui.detected'),
  DRAFT_UNAPPROVED:()=>tr('ui.draft'),BLOCKED_DATA_QUALITY:()=>tr('ui.checks_failed'),BUNDLED_SAMPLE:()=>tr('ui.sample_data'),IMPORTED_UNVERIFIED:()=>tr('ui.opened_from_a_file'),
  CONSTRAINT:()=>tr('ui.below_cash_floor'),OK:()=>tr('ui.above_cash_floor'),VALID:()=>tr('ui.passed'),VERIFIED:()=>tr('ui.passed'),STALE:()=>tr('ui.too_old'),PARTIAL:()=>tr('ui.incomplete'),INVALID:()=>tr('ui.not_usable'),
  DRAFT_CREATED:()=>tr('ui.draft_created'),VALIDATED_ONLY:()=>tr('ui.files_checked_only'),CRITICAL:()=>tr('ui.critical'),HIGH:()=>tr('ui.high'),MEDIUM:()=>tr('ui.medium'),LOW:()=>tr('ui.low')};
const label = s => LABELS[s] ? LABELS[s]() : String(s);
/* A-E1S (R-M10): contract 2.2 does not require the six source files to be listed; "All passed" on fewer is never a
   complete review, so both data-check screens say how many are listed when one is missing. */
const listedBadge = () => { const n = requiredListed(DB); return n < REQUIRED_INPUT_FILES.length ? ' '+badge(tr('ui.n_of_6_required_files_listed', {n:FMT.count(n)}), 'crit', false) : ''; };
const badge = (text, tone, dot=true) => `<span class="tag ${tone??''}">${dot?`<span class="dot ${tone||'hollow'}"></span>`:''}${esc(text)}</span>`;
const tag = (s, tone, dot=true) => badge(label(s), tone, dot);
const sevTag = s => s==null ? badge(tr('ui.not_rated'), '') : tag(s, SEV_TONE[s]);
const stTag  = s => tag(s, ST_TONE[s] ?? '');
const pp = v => FMT.points(v);
const pct = v => FMT.pct(v, true);
const money = n => FMT.money(n);
const moneyM = n => FMT.short(n);
const scenLabel = st => [st.outflowMultiplier!==1?tr('ui.outflows_x', {x:FMT.times(st.outflowMultiplier)}):null, st.inflowHaircutPct?tr('ui.inflows_x', {x:FMT.num(-st.inflowHaircutPct)+FX.NB+'%'}):null].filter(Boolean).join(' · ') || tr('ui.flows_unchanged');
/* Names of the three standard scenarios; any other name comes from the settings and is quoted as it is. */
const scenName = n => ({'Capital calls +50%':()=>tr('ui.capital_calls_50'),'Distributions withheld':()=>tr('ui.distributions_withheld'),'Combined':()=>tr('ui.combined')}[n]?.() ?? n);
const short = h => h && h.length > 20 ? h.slice(0,8) + '…' + h.slice(-4) : h;
const OPEN_STATES = ['OPEN','INVESTIGATING'];

function parseD(s){ const d = FX.ymd(s); return d ? Date.UTC(d[0], d[1]-1, d[2]) : null; }
const asOf = () => parseD(DB.reporting.asOf);
const daysAfterCutoff = s => { const d = parseD(s); return d==null ? null : Math.round((d-asOf())/864e5); };
const fmtDay = s => FMT.day(s);
const periodOf = p => { const [a,b] = String(p ?? '').split(/ to | – /); return FMT.period(a, b); };
const fmtPeriod = () => periodOf(DB.reporting.period);
const fmtH = h => FMT.age(h);

/* ============================================================
   FINDINGS IN WORDS
   Built from the rule and its figures. A text that comes from the user's files is quoted in a labelled field, never put
   inside a sentence (docs/EDITORIAL.md, section 2).
   ============================================================ */
const rowName = e => String(e.facts?.input_rows ?? '').replace(/^[a-z_]+ = /, '');
const listOf = a => a.join(', ');
const matName = m => ({HIGH:()=>tr('ui.high_2'),MEDIUM:()=>tr('ui.medium_2'),LOW:()=>tr('ui.low_2'),CRITICAL:()=>tr('ui.critical_2')}[m]?.() ?? '');
const liquidityDate = e => e.id === 'LIQ-OPENING'
  ? DB.liquidityOpening?.asOf : rowName(e);
const liquidityCash = e => e.id === 'LIQ-OPENING'
  ? e.facts.opening_cash : e.facts.projected_cash;
const liquidityGap = e => e.id === 'LIQ-OPENING'
  ? -e.facts.shortfall : liquidityCash(e) - e.facts.floor;

const FIND = {
  allocation_band: { title:e=>tr('ui.asset_allocation_outside_range', {asset:rowName(e)}), view:e=>tr('ui.asset_outside_range', {asset:rowName(e)}), ask:e=>tr('ui.policy_breach_asset', {asset:rowName(e)}),
    reason:e=>tr('ui.asset_current_against_a_range_of_range', {asset:rowName(e), current:FMT.pct(e.facts.weight_pct), range:FMT.span(e.facts.min_pct, e.facts.max_pct)}), next:()=>tr('ui.assess_the_options'), authority:()=>tr('ui.investment_policy_committee'),
    observed:e=>FMT.pct(e.facts.weight_pct, true), permitted:e=>FMT.span(e.facts.min_pct, e.facts.max_pct),
    dev:e=>{ const f=e.facts, up=f.weight_pct>f.max_pct; return [up?tr('ui.x_above_maximum', {x:FMT.points(f.weight_pct-f.max_pct).replace('+','')}):tr('ui.x_below_minimum', {x:FMT.points(f.min_pct-f.weight_pct).replace('+','')}), tr('ui.x_from_target_y', {x:FMT.points(f.drift_pp), y:FMT.one(f.target_pct)})]; } },
  concentration_cap: { title:e=>tr('ui.asset_above_the_concentration_cap', {asset:rowName(e)}), ask:e=>tr('ui.concentration_cap_asset', {asset:rowName(e)}),
    reason:e=>tr('ui.asset_current_against_a_concentration_cap', {asset:rowName(e), current:FMT.pct(e.facts.weight_pct), cap:FMT.one(e.facts.cap_pct)}), next:()=>tr('ui.review_the_exposure_and_the_limits_that_ap'), authority:()=>tr('ui.investment_policy_committee'),
    observed:e=>FMT.pct(e.facts.weight_pct, true), permitted:e=>'≤ '+FMT.one(e.facts.cap_pct), dev:e=>[tr('ui.x_above_the_cap', {x:FMT.points(e.facts.weight_pct-e.facts.cap_pct).replace('+','')})] },
  liquidity_floor: { title:e=>tr('ui.cash_below_floor_on_date', {date:FMT.dayYear(liquidityDate(e))}), view:e=>tr('ui.cash_below_floor_on_date', {date:FMT.day(liquidityDate(e))}), ask:()=>tr('ui.cash_shortfall_to_review'),
    reason:e=>tr('ui.projected_cash_of_cash_against_a_cash_floo', {cash:money(liquidityCash(e)), floor:money(e.facts.floor)}), next:()=>tr('ui.validate_the_forecast_and_prepare_funding'), authority:()=>tr('ui.local_policy'), owner:()=>tr('ui.treasury_cio'),
    observed:e=>money(liquidityCash(e)), permitted:e=>'≥ '+money(e.facts.floor), dev:e=>[tr('ui.x_against_the_cash_floor', {x:FMT.signed(liquidityGap(e))})] },
  compliance_register: { title:e=>tr('ui.compliance_item_materiality_materiality', {materiality:matName(e.materiality)}), reason:()=>null, next:()=>tr('ui.assign_an_owner_and_a_remediation_plan'), authority:()=>tr('ui.compliance'),
    observed:()=>null, permitted:()=>null, dev:()=>[], quotes:e=>[[tr('ui.description_from_file'), e.risk],[tr('ui.observed_from_file'), e.observed],[tr('ui.limit_from_file'), e.permitted]] },
  manager_watchlist: { title:()=>tr('ui.manager_on_watch_list'), reason:()=>null, next:e=>fileAction(e)?null:tr('ui.request_further_information'), authority:()=>tr('ui.manager_oversight'),
    observed:()=>null, permitted:()=>null, dev:()=>[], quotes:e=>[[tr('ui.manager'), rowName(e)],[tr('ui.status_from_file'), String(e.observed).replace(/^Watch list · /,'')],[tr('ui.note_from_file'), e.risk],[tr('ui.next_step_from_file'), fileAction(e)]] }
};
const fileAction = e => e.action && e.action !== 'Request further evidence' ? e.action : null;   /* the engine's own default is not a quote */
const FIND_RAW = { title:e=>e.title, reason:()=>null, next:()=>null, authority:()=>null, observed:e=>e.observed, permitted:e=>e.permitted, dev:e=>[e.deviation], quotes:e=>[[tr('ui.description_from_file'), e.risk],[tr('ui.next_step_from_file'), e.action]] };
const findOf = e => FIND[e.rule] && (FIND[e.rule].quotes || e.facts) ? FIND[e.rule] : FIND_RAW;
const excTitle = e => findOf(e).title(e);
const viewLabel = e => (findOf(e).view || findOf(e).title)(e);
const quotesOf = e => (findOf(e).quotes?.(e) || []).filter(([,v]) => v != null && String(v).trim() !== '');
const ownerName = (o, e) => e && findOf(e).owner ? findOf(e).owner(e) : o === 'Investment Committee' ? tr('ui.investment_committee') : o;
const findingOf = r => DB.exceptions.find(x => x.id === r.linked);
const itemLabel = r => { const e = findingOf(r); return e ? (findOf(e).ask || findOf(e).title)(e) : r.item; };
const authorityOf = r => { const e = findingOf(r); return (e && findOf(e).authority(e)) || r.authority; };
/* Quotation marks of the screen language around a text from the files. */
const quoted = s => LANG === 'fr' ? `«\u00a0${esc(s)}\u00a0»` : `“${esc(s)}”`;
const quoteHtml = q => q.map(([k,v]) => `<div><div class="k">${esc(k)}</div><div class="v" data-quote>${quoted(v)}</div></div>`).join('');
const quoteLine = e => { const q = quotesOf(e).find(([k]) => k === tr('ui.description_from_file')) || quotesOf(e)[0]; return q ? `<span class="q">${esc(q[0])} <span data-quote>${quoted(q[1])}</span></span>` : ''; };
const catName = c => ({Allocation:()=>tr('ui.allocation'),Concentration:()=>tr('ui.concentration'),Liquidity:()=>tr('ui.liquidity'),Compliance:()=>tr('ui.compliance'),'Manager Oversight':()=>tr('ui.manager_oversight')}[c]?.() ?? c);
const sourceName = s => ({'uploaded by the user to the local workspace':()=>tr('ui.added_by_the_user'),'generated by the local workspace':()=>tr('ui.added_by_the_workspace')}[s]?.() ?? s);

function toast(msg){
  const el = $('#toast'); el.textContent = msg; el.classList.add('show');
  clearTimeout(el._h); el._h = setTimeout(()=>el.classList.remove('show'), 2600);
}
function copyText(txt, what){
  const fail = () => toast(tr('ui.the_browser_blocked_copying_select_the_tex'));
  try{ navigator.clipboard.writeText(txt).then(()=>toast(tr('ui.copied_what', {what: what || txt.slice(0,32)}))).catch(fail); }catch(_e){ fail(); }
}

/* ============================================================
   VALIDATION — re-checked in the browser, same rules and IDs as contract/validate_contract.py
   ============================================================ */
let V = null;
function validate(){
  const checks = checkInputs(DB);                       /* contract_rules.js, same as validate_contract.check_inputs */
  const undated = CONTRACT3.undated2(DB);               /* O-2: declared VALID means that no date was ever established */
  const failing = checks.filter(c=>['STALE','PARTIAL','INVALID'].includes(c.computed) || undated.includes(c.file));
  const failingFiles = failing.map(c=>c.file);
  const state = failing.length ? 'BLOCKED_DATA_QUALITY' : SOURCE.kind==='bundled' ? 'BUNDLED_SAMPLE' : 'IMPORTED_UNVERIFIED';
  V = { checks, failing, failingFiles, state, mismatches: checks.filter(c=>c.mismatch), ageMismatches: checks.filter(c=>c.ageMismatch) };
  V.contract = runInvariants(DB, V);
  return V;
}
const sourcesOf = e => String(e.source).split('/').map(s=>s.trim()).filter(Boolean);
const provisionalBy = e => sourcesOf(e).filter(f=>V.failingFiles.includes(f));
const liqFiles = () => ['liquidity.csv','portfolio.csv'].filter(f=>DB.inputs.some(i=>i.file===f));
const liqProvisional = () => liqFiles().some(f=>V.failingFiles.includes(f));
const checkOf = f => V.checks.find(c=>c.file===f);
const AGE_ISSUE = { 'reporting cutoff timestamp is unreadable':()=>tr('ui.data_cutoff_unreadable'), 'as-of timestamp is unreadable':()=>tr('ui.date_unreadable'), 'as-of timestamp is later than the data cutoff':()=>tr('ui.dated_after_the_data_cutoff') };
const failText = c => c.ageIssue ? AGE_ISSUE[c.ageIssue]?.() ?? c.ageIssue
  : c.hashed==='FAIL' ? tr('ui.not_the_file_that_was_declared')
  : c.schema==='FAIL' ? tr('ui.not_in_the_expected_format')
  : c.computed==='STALE' ? tr('ui.age_old_at_the_cutoff_limit_limit', {age:fmtH(c.ageH), limit:fmtH(DB.validationPolicy.freshnessMaxH)})
  : c.computed==='PARTIAL' ? tr('ui.x_complete', {x:FMT.one(c.pct)})
  : c.declared==='VALID' ? tr('ui.date_not_declared') : tr('ui.check_failed');
const VSTATE_TEXT = {
  BLOCKED_DATA_QUALITY: () => trn('ui.1_file_failed_its_checks_n_files_failed_th', V.failing.length),
  BUNDLED_SAMPLE:       () => tr('ui.engine_run_on_the_synthetic_sample_embedde'),
  IMPORTED_UNVERIFIED:  () => SOURCE.kind==='local' ? tr('ui.engine_run_on_this_computer_on_the_files_a') : tr('ui.opened_from_a_file_its_format_was_checked')
};

async function sha256Hex(buf){
  if(!(window.crypto && crypto.subtle)) return null;
  const h = await crypto.subtle.digest('SHA-256', buf);
  return [...new Uint8Array(h)].map(b=>b.toString(16).padStart(2,'0')).join('');
}
/* One guard for the three ways a review reaches the screen: import, new run and reopen (lot 3, option A). A 3.0.0 review,
   or any version these 2.2 screens cannot display, is checked and never displayed: its screens come with lot 4
   (specification, section 12). Each caller runs it before anything of the displayed review, its source or its decisions
   changes. */
function notDisplayable(verdict){
  if(!(verdict.file_version===null || verdict.file_version===CONTRACT3.VERSION || verdict.codes.includes('EXPOSURE_SHAPE'))) return null;
  const rows = verdict.errors.map(e=>({p:e.path ? `${e.code} · ${e.path}` : e.code, m:e.message}));
  const line = verdict.file_version===CONTRACT3.VERSION || !rows.length
    ? `3.0.0: ${verdict.state}. Checked by the 3.0 rules; this version does not display 3.0 reviews yet.`
    : rows.map(r=>`${r.p}: ${r.m}`).join(' ');
  return {rows, line};
}
/* The same guard for a review the local server sends (new run, reopen), read through the same 3.0 rules. */
const runNotDisplayable = run => notDisplayable(CONTRACT3.evaluateBytes(new TextEncoder().encode(JSON.stringify(run))));
async function loadFile(file){
  if(DEMO){ demoRefuse(); return; }
  if(!file) return;
  if(file.size > 5*1024*1024){ showErrors(file.name, [{p:'$', m:tr('ui.larger_than_5_mb')}]); return; }
  const buf = await file.arrayBuffer();
  /* contract_v3.js reads every version. 2.x files then follow their own rules below, whose messages are kept. */
  const verdict = CONTRACT3.evaluateBytes(new Uint8Array(buf));
  if(verdict.state==='UNREADABLE'){ showErrors(file.name, [{p:'$', m:tr('ui.not_valid_json')}]); return; }
  const refused = notDisplayable(verdict);
  if(refused){ showErrors(file.name, refused.rows.length ? refused.rows : [{p:'contractVersion', m:refused.line}]); return; }
  const data = JSON.parse(new TextDecoder().decode(buf));
  const errs = checkSchema(data);
  if(errs.length){ showErrors(file.name, errs); return; }
  const prevDB = DB, prevSource = SOURCE; DB = data; SOURCE = {kind:'imported'};
  let hard = [];
  try{ const tmpV = validate(); hard = tmpV.contract.filter(c=>c.level==='error' && c.violations.length).flatMap(c=>c.violations.map(m=>({p:c.id, m:`${ruleDesc(c.id)}: ${m}`}))); }
  catch(err){ hard = [{p:'$', m:tr('ui.the_checks_could_not_be_carried_out')}]; }
  DB = prevDB; SOURCE = prevSource; validate();
  if(hard.length){ showErrors(file.name, hard); return; }
  DB = data;
  SOURCE = { kind:'imported', name:file.name, bytes:buf.byteLength, sha256: await sha256Hex(buf), loadedAt:new Date().toISOString().slice(0,19).replace('T',' ') + ' UTC' };
  MODE = 'app'; resetState();
  toast(tr('ui.opened_name', {name:file.name}));
  goto('data');
}
function revertBundled(){
  DB = JSON.parse(JSON.stringify(BUNDLED));
  SOURCE = { kind:'bundled', name:'data/sample', bytes:null, sha256:null, loadedAt:null };
  resetState(); toast(tr('ui.back_to_the_sample')); render();
}
function showErrors(name, errs){
  $('#err-sub').textContent = `${name} · ${trn('ui.1_problem_n_problems', errs.length)}`;
  $('#err-list').innerHTML = errs.slice(0,40).map(e=>`<div class="err-row"><span class="p">${esc(e.p)}</span><span>${esc(e.m)}</span></div>`).join('') + (errs.length>40?`<p class="note">${tr('ui.n_more_not_shown', {n:FMT.count(errs.length-40)})}</p>`:'');
  openOverlay('#err-sheet');
}
/* Rule descriptions by identifier; the messages of a failing rule are technical and stay as produced. */
const ruleDesc = id => tr('rule.' + id);
const contractTemplate = () => JSON.stringify(BUNDLED, null, 2);

/* ============================================================
   CHART PRIMITIVES — allocation states come from the engine (p.status)
   ============================================================ */
const drift = p => ({ d: p.drift, breach: p.status==='BREACH', near: p.status==='WATCH' });
const allocDomain = () => Math.max(50, Math.ceil(Math.max(...DB.policy.map(p=>Math.max(p.max,p.current)))/10)*10);
function rangebar(p){
  const {breach, near} = drift(p), D = allocDomain(), at = v => (v/D*100).toFixed(2)+'%';
  return `<div class="rb ${breach?'breach':near?'near':''}" role="img" aria-label="${esc(tr('ui.range_range_target_target_current_weight_c', {range:FMT.span(p.min,p.max), target:FMT.one(p.target), current:pct(p.current)}))}">
    <div class="band" style="left:${at(p.min)};width:${at(p.max-p.min)}"></div>
    <div class="tgt" style="left:${at(p.target)}"></div>
    <div class="cur" style="left:${at(p.current)}"></div>
  </div>`;
}
const bandWord = s => s==='BREACH' ? tr('ui.breach') : s==='WATCH' ? tr('ui.watch') : tr('ui.within_range');
const bandTag = p => badge(bandWord(p.status), p.status==='BREACH' ? 'crit' : p.status==='WATCH' ? 'warn' : 'ok');
const capTag = over => over ? badge(tr('ui.breach'),'crit') : badge(tr('ui.below_the_cap'),'ok');
const provTag = e => { const f = provisionalBy(e); return f.length ? `<span class="tag warn" title="${esc(tr('ui.depends_on_a_file_that_failed_its_checks_f', {files:f.join(', ')}))}"><span class="dot warn"></span>${tr('ui.provisional')}</span>` : ''; };

/* ============================================================
   SHELL
   ============================================================ */
const ICONS = {
  allocation:'<rect x="3" y="4" width="18" height="6" rx="1"/><rect x="3" y="14" width="10" height="6" rx="1"/><rect x="16" y="14" width="5" height="6" rx="1"/>',
  liquidity:'<path d="M3 3v18h18M6 7l5 8 4-4 5 3"/><path d="M3 12h18" stroke-dasharray="2 3"/>',
  managers:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
  compliance:'<path d="M12 3l8 4v6c0 4-3 7-8 9-5-2-8-5-8-9V7z"/><path d="m9 12 2 2 4-4"/>',
  overview:'<rect x="3" y="12" width="4" height="8" rx="1"/><rect x="10" y="7" width="4" height="13" rx="1"/><rect x="17" y="3" width="4" height="17" rx="1"/>',
  exceptions:'<path d="M12 3 2.5 19.5h19L12 3z" stroke-linejoin="round"/><path d="M12 10v4M12 17h.01"/>',
  policy:'<path d="M4 21V10M12 21V3M20 21v-7"/><path d="M2 21h20"/>',
  briefing:'<path d="M6 3h9l4 4v14H6z" stroke-linejoin="round"/><path d="M14 3v5h5M9 12h6M9 16h6"/>',
  data:'<ellipse cx="12" cy="5.5" rx="8" ry="2.8"/><path d="M4 5.5v6c0 1.6 3.6 2.8 8 2.8s8-1.2 8-2.8v-6M4 11.5v6c0 1.6 3.6 2.8 8 2.8s8-1.2 8-2.8v-6"/>',
  runs:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  system:'<path d="M12 3l8 4.5-8 4.5-8-4.5z"/><path d="M4 12l8 4.5 8-4.5"/><path d="M4 16.5l8 4.5 8-4.5"/>'
};
const icon = k => `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">${ICONS[k]}</svg>`;
const NAV = () => [
  [tr('ui.monitor'), [['overview',tr('ui.overview')],['exceptions',tr('ui.findings_register')],['policy',tr('ui.policy_and_limits')]]],
  [tr('ui.monitor_portfolio'), [['allocation',tr('ui.allocation')],['liquidity',tr('ui.liquidity_outlook')],['managers',tr('ui.manager_oversight')],['compliance',tr('ui.compliance_register')]]],
  [tr('ui.report'),  [['briefing',tr('ui.committee_briefing')]]],
  [tr('ui.files'),[['data',tr('ui.data_checks')]]]
];
const PAGE_NAME = () => Object.fromEntries([...NAV(), [tr('ui.details'), DETAIL_PAGES()]].flatMap(([g,items])=>items.map(([k,l])=>[k,[g,l]])));

function renderShell(){
  const openCount = DB.exceptions.filter(e=>OPEN_STATES.includes(e.status)).length;
  $('#nav').innerHTML = (typeof reviewsNav==='function' ? reviewsNav() : '') + NAV().map(([g,items])=>`
    <div class="nav-group"><div class="nav-label">${g}</div>
      ${items.map(([k,l])=>`<button class="nav-item ${k===currentRoute?'active':''}" data-nav="${k}" aria-current="${k===currentRoute?'page':'false'}">
        ${icon(k)}<span>${esc(l)}</span>${k==='exceptions'?`<span class="count">${openCount}</span>`:k==='data'&&V.failing.length?`<span class="count t-crit">${V.failing.length}</span>`:''}
      </button>`).join('')}
    </div>`).join('') + (SETUP.server ? '' : `<div class="nav-group"><button class="nav-item" data-su-new>${icon('system')}<span>${tr('ui.new_review')}</span></button></div>`);
  const [g,l] = PAGE_NAME()[currentRoute];
  $('#crumbs').innerHTML = `<span>${g}</span><span>/</span><b>${esc(l)}</b>`;
  $('#ws-run').textContent = `${DB.reporting.institution || tr('ui.review')} · ${fmtPeriod()}`;
  $('#ws-period').innerHTML = [SOURCE.kind==='bundled' ? `<span class="t-warn">${tr('ui.sample_data')}</span>` : SOURCE.kind==='imported' ? tr('ui.opened_from_a_file') : '',
    V.failing.length ? `<span class="t-crit">${tr('ui.checks_failed')}: ${esc(V.failingFiles.join(', '))}</span>` : ''].filter(Boolean).join('<br>');
  if($('#details').classList.contains('open')) renderDetails();
}
const srcState = () => (V.state==='BUNDLED_SAMPLE' ? '' : stTag(V.state)) + sourceLine();
const foot = () => `<div class="foot"><span>${tr('ui.decision_support_figures_come_from_your_fi')}</span></div>`;
const sourceLine = () => SOURCE.kind==='bundled' ? badge(tr('ui.sample_data'),'warn') : SOURCE.kind==='imported' ? badge(tr('ui.opened_from_a_file'),'info') : '';

/* ============================================================
   DERIVED FACTS (counts only; every figure comes from the run output)
   ============================================================ */
function facts(){
  const ex = DB.exceptions;
  const allocBreaches = DB.policy.filter(p=>p.status==='BREACH');
  const watch = DB.policy.filter(p=>p.status==='WATCH');
  const concBreaches = DB.policy.filter(p=>p.concentrationStatus==='BREACH');
  /* from contract 2.2 the cash at the data cutoff is tested against the floor too: it opens the forecast */
  const o = DB.liquidityOpening, opening = o ? [{period:o.asOf, projectedCash:o.cash, status:o.status, opening:true}] : [];
  const constraints = [...opening, ...DB.liquidity].filter(l=>l.status==='CONSTRAINT');
  const lowest = [...opening, ...DB.liquidity].sort((a,b)=>a.projectedCash-b.projectedCash)[0];
  const compliance = ex.filter(e=>e.category==='Compliance');
  const highCompliance = compliance.filter(e=>e.materiality==='HIGH');
  const managers = ex.filter(e=>e.category==='Manager Oversight');
  const unrated = ex.filter(e=>e.severity==null);
  const liqExc = ex.find(e=>e.category==='Liquidity');
  const stress = DB.liquidityStress || [];
  const worstStress = [...stress].sort((a,b)=>(a.lowestCash-b.lowestCash) || a.name.localeCompare(b.name))[0];
  return { stress, worstStress, ex, allocBreaches, watch, concBreaches, constraints, lowest, compliance, highCompliance, managers, unrated, liqExc };
}

/* ============================================================
   01 — OVERVIEW
   ============================================================ */
function headline(F){
  const vp = DB.validationPolicy, out = [], say = (key, n, fem) => out.push(trn(key, n, { w: FMT.words(n, fem) }));
  if(F.allocBreaches.length) say('head.allocation', F.allocBreaches.length, true);
  if(F.concBreaches.length) say('head.concentration', F.concBreaches.length, true);
  if(F.constraints.length) out.push(tr('head.cash', { floor:money(vp.liquidityFloor), date:FMT.day(F.constraints[0].period) }));
  if(F.highCompliance.length) say('head.compliance', F.highCompliance.length, false);
  return out;
}
const decSaid = () => decProgress() || tr('ui.none_recorded');
const decCount = () => DEC.data ? (decOk() ? tr('ui.a_of_b_recorded', { a: FMT.count(DEC.data.decided), b: FMT.count(DEC.data.total) }) : decProgress()) : decProgress() || tr('ui.a_of_b_recorded', { a: FMT.count(0), b: FMT.count(DB.reviewQueue.length) });
function renderOverview(){
  const F = facts(), vp = DB.validationPolicy;
  const parts = headline(F), alarm = parts.length > 0;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>${esc(DB.reporting.institution || '')}</span><span>${tr('ui.reporting_period_period', {period:fmtPeriod()})}</span></div>
      <h1 class="title">${tr('ui.overview')}</h1>
      <p class="lede">${tr('ui.position_against_policy_decisions_required')}</p>
    </div>
    <div class="actions">
      <button class="btn ghost" data-tour-open>${tr('ui.open_guide')}</button>
      <button class="btn primary" data-goto="briefing">${tr('ui.review_the_briefing')}</button>
    </div>
  </div>

  <section class="summary ${alarm?'alarm':'calm'}" ${alarm?'role="alert"':''}>
    <div>
      <div class="k"><span class="dot ${alarm?'':'ok'}"></span>${alarm?tr('head.required'):tr('head.within')}</div>
      <div class="s">${esc(alarm ? parts.join(' ') : tr('head.calm'))}</div>
      ${V.failing.length?`<p class="d">${stateLine('todo', `<button class="lk" data-goto="data">${esc(tr('ui.fix_x', {x:V.failingFiles.join(', ')}))}</button>`)} ${tr('ui.the_findings_that_depend_on_it_are_provisi')}</p>`:''}
    </div>
    ${dueList()}
  </section>

  ${decAlert()}
  ${indicators(F)}

  <div class="grid">
    ${allocationCard()}
    ${liquidityCard()}
    ${toDecideCard(F)}
  </div>
  ${quietLines(F)}
  ${foot()}`;
}

/* ---------- the alert: what is to be decided, by when, and the action ---------- */
const nextDecision = () => DB.reviewQueue.find(r => !decCurrent(r.id));
function dueList(){
  if(!DB.reviewQueue.length) return '';
  const dateOf = r => r.due;
  return `<div class="due-box"><div class="due-h"><span>${tr('ui.committee_of_date', {date:FMT.dayYear(DB.reporting.committeeDate)})}</span> · <span>${tr('ui.decisions_expected')}</span></div>
    <ol class="due-list">${DB.reviewQueue.map(r=>{ const cur = decCurrent(r.id), dd = daysAfterCutoff(dateOf(r));
      const act = cur ? `${decTag(r.id)}<button class="btn sm" data-dec-go="${esc(r.id)}">${tr('ui.see')}</button>`
        : decReview() ? `<button class="btn sm" data-dec-go="${esc(r.id)}">${tr('ui.record_decision')}</button>`
        : r.linked ? `<button class="btn sm" data-goto-exc="${esc(r.linked)}">${tr('ui.open_finding')}</button>` : `<button class="btn sm" data-goto="briefing" data-scroll-to="s7">${tr('ui.open_briefing')}</button>`;
      return `<li class="due ${r === nextDecision() && decReview() ? 'next' : ''}" data-due="${esc(r.id)}" ${r.linked?`data-finding="${esc(r.linked)}"`:''}><span class="due-t">${esc(itemLabel(r))}</span>
        <span class="due-d ${dd!==null&&dd<=4?'soon':''}">${tr('date.by', {date:FMT.day(dateOf(r))})}</span><span class="due-a">${act}</span></li>`; }).join('')}</ol></div>`;
}

/* ---------- three figures, each with what to do ---------- */
function indicators(F){
  const seen = prepSeen(), ex0 = F.ex[0], total = DB.reviewQueue.length, nx = nextDecision();
  const done = DB.reviewQueue.filter(r=>decCurrent(r.id)).length;
  const findLine = !F.ex.length ? stateLine('done', tr('ui.no_findings')) : seen.exceptions ? stateLine('done', tr('ui.findings_reviewed')) : stateLine('todo', tr('ui.review_the_first_finding'));
  const cashLine = !F.constraints.length ? stateLine('done', tr('ui.above_cash_floor')) : seen.liq ? stateLine('done', tr('ui.cash_floor_checked')) : stateLine('todo', tr('ui.check_the_cash_floor'));
  let decV, decLine, decAttr;
  if(decReview() && decOk()){
    decV = `${FMT.count(done)}<span class="mut3 of">/${FMT.count(total)}</span>`;
    decLine = !total ? stateLine('done', tr('ui.no_decision_requested_2')) : done === total ? stateLine('done', tr('ui.all_decisions_recorded'))
      : stateLine(done ? 'doing' : 'todo', esc(trn('ui.record_1_decision_n_decisions', total - done)));
    decAttr = nx ? `data-dec-go="${esc(nx.id)}"` : 'data-goto="briefing"';
  } else {
    decV = FMT.count(total);
    decLine = decReview() ? `<span class="sa">${esc(decCount())}</span>` : !total ? stateLine('done', tr('ui.no_decision_requested_2')) : stateLine('todo', tr('ui.present_them_in_the_briefing'));
    decAttr = 'data-goto="briefing" data-scroll-to="s7"';
  }
  const next = !seen.exceptions && F.ex.length ? 0 : F.constraints.length && !seen.liq ? 1 : 2;
  const stat = (k, attr, dot, l, v, line, id) => `<button class="stat ${k===next?'next':''}" ${attr}><span class="l"><span class="dot ${dot}"></span>${l}</span><span class="v">${v}</span><span class="x" ${id?`id="${id}"`:''}>${line}</span></button>`;
  return `<section class="stats decide" id="prep" aria-label="${esc(tr('ui.committee_preparation'))}">
    ${stat(0, ex0 ? `data-goto-exc="${esc(ex0.id)}"` : 'data-goto="exceptions"', F.ex.length?'warn':'ok', tr('ui.open_findings'), FMT.count(F.ex.length), findLine)}
    ${stat(1, 'data-prep-liq', F.constraints.length?'crit':'ok', tr('ui.lowest_projected_cash'), esc(moneyM(F.lowest.projectedCash)), cashLine + (liqProvisional()?` <span class="t-warn">${tr('ui.provisional_2')}</span>`:'') + (DB.liquidityOpening?'':` <span class="t-warn" data-opening-unchecked>${tr('ui.opening_not_checked')}</span>`))}
    ${stat(2, decAttr, 'info', tr('ui.decisions'), decV, decLine, 'dec-progress')}
  </section>`;
}

/* ---------- allocation: where each class sits in its range, its state and the action ---------- */
function allocationCard(){
  const vp = DB.validationPolicy, st = common(DB.policy, p=>p.status, CALM.band), over = DB.policy.filter(p=>p.concentrationStatus==='BREACH');
  const top = [...(DB.concentration||[])].sort((a,b)=>b.observed-a.observed)[0];
  const said = sharedLine([st.value !== undefined && { text: bandWord(st.value), all: st.all }]);
  const capSaid = over.length ? trn('ui.1_class_above_the_cap_n_classes_above_the_cap', over.length, {cap:FMT.one(vp.concentrationCapPct)})
    : tr('ui.every_class_is_below_the_cap_of_x', {x:FMT.one(vp.concentrationCapPct)}) + (top ? ' ' + tr('ui.highest_x_y', {x:top.holder, y:pct(top.observed)}) : '');
  return `<section class="card c6" id="alloc">
    <div class="card-h"><div><div class="card-t">${tr('ui.allocation_against_policy')}</div><div class="card-s">${said}${said?'. ':''}${esc(capSaid)}</div></div>
      <button class="btn ghost sm" data-panel="allocation">${tr('ui.details')}</button></div>
    <div class="scroll-x"><table class="tbl tight alloc">
      <thead><tr><th>${tr('ui.asset_class')}</th><th>${tr('ui.range')}</th>${st.all?'':`<th>${tr('ui.status')}</th>`}</tr></thead>
      <tbody>${DB.policy.map((p,k)=>`<tr data-asset="${esc(p.asset)}" style="--k:${k}" title="${esc(tr('ui.target_x_drift_y', {x:pct(p.target), y:pp(p.drift)}))}">
        <td class="nw">${esc(p.asset)}<div class="sub" data-k="current">${pct(p.current)}</div></td>
        <td class="rbc">${rangebar(p)}<div class="rb-scale"><span>${FMT.one(p.min)}</span><span>${FMT.one(p.max)}</span></div></td>
        ${st.all?'':`<td>${differs(st, p.status)?`<span class="sa"><span data-k="status">${bandTag(p)}</span><button class="btn ghost sm" data-panel="allocation" data-panel-at="${esc(p.asset)}">${tr('ui.see')}</button></span>`:''}</td>`}</tr>`).join('')}
      </tbody></table></div>
  </section>`;
}

/* ---------- liquidity: the chart alone; the rows and the stress table are in the panel ---------- */
function liquidityCard(){
  const vp = DB.validationPolicy;
  return `<section class="card c6" id="liq">
    <div class="card-h"><div><div class="card-t">${tr('ui.liquidity_outlook')}</div><div class="card-s">${tr('ui.cumulative_projected_cash_cash_floor_floor', {floor:esc(money(vp.liquidityFloor))})}</div></div>
      <div class="card-a">${liqProvisional()?`<span class="sa">${badge(tr('ui.provisional'),'warn')}<button class="btn ghost sm" data-goto="data">${tr('ui.open_data_checks')}</button></span>`:''}<button class="btn ghost sm" data-panel="liquidity">${tr('ui.details')}</button></div></div>
    <div class="card-b">${liqChart()}</div>
  </section>`;
}

/* ---------- one list of what is to be decided: findings and decision requests together ---------- */
function toDecideCard(F){
  const rows = F.ex.map(e=>({ e, r: DB.reviewQueue.find(r=>r.linked===e.id) })).concat(DB.reviewQueue.filter(r=>!findingOf(r)).map(r=>({ e:null, r })));
  const sev = common(F.ex, e=>e.severity ?? null, CALM.never), sts = common(F.ex, e=>e.status, CALM.finding);
  const said = sharedLine([sts.value !== undefined && { text: label(sts.value), all: sts.all }, sev.value !== undefined && { text: sev.value == null ? tr('ui.not_rated') : tr('ui.materiality_x', {x:matName(sev.value)}), all: sev.all }]);
  const cell = ({ e, r }) => {
    const badges = (e && differs(sts, e.status) ? stTag(e.status) : '') + (e && differs(sev, e.severity ?? null) ? sevTag(e.severity) : '') + (e ? provTag(e) : '');
    const act = r && decReview() ? (decTag(r.id) + decToggle(r.id)) : `<button class="btn ghost sm" ${e?`data-goto-exc="${esc(e.id)}"`:'data-goto="briefing" data-scroll-to="s7"'}>${tr('ui.open_verb')}</button>`;
    return `<div class="sa dec-cell">${badges}${act}</div>`;
  };
  const due = ({ e, r }) => r?.due || e?.timeline?.reviewDue;
  return `<section class="card c12" id="to-decide">
    <div class="card-h"><div><div class="card-t">${tr('ui.to_decide')}</div><div class="card-s">${said}</div></div>
      <button class="btn ghost sm" data-goto="exceptions">${tr('ui.view_all')}</button></div>
    <div class="scroll-x"><table class="tbl">
      <thead><tr><th>${tr('ui.finding')}</th><th class="num">${tr('ui.due')}</th><th>${tr('ui.status')}</th></tr></thead>
      <tbody>${rows.length?'':`<tr><td colspan="3" class="mut">${tr('ui.no_findings_in_this_review')}</td></tr>`}${rows.map(x=>{ const { e, r } = x, dd = daysAfterCutoff(due(x));
        return `<tr class="link" ${e?`data-goto-exc="${esc(e.id)}" data-finding="${esc(e.id)}"`:''}>
          <td>${esc(e ? excTitle(e) : itemLabel(r))}<div class="sub">${esc([e && catName(e.category), r && authorityOf(r)].filter((v,i,a)=>v && a.indexOf(v)===i).join(' · '))}</div></td>
          <td class="num nw ${dd!==null&&dd<=4?'t-warn':''}">${due(x)?FMT.dayTable(due(x)):'—'}</td>
          <td>${cell(x)}</td></tr>${r?decRow(r.id,3):''}`; }).join('')}
      </tbody></table></div>
  </section>`;
}

/* ---------- what needs no attention today folds into one line each ---------- */
function quietLines(F){
  const cleared = V.checks.length - V.failing.length;
  const checks = `<details class="line" id="checks-line"><summary>${V.failing.length ? stateLine('todo', esc(tr('ui.fix_x', {x:V.failingFiles.join(', ')}))) : stateLine('done', esc(tr('ui.a_of_b_data_checks_passed', {a:FMT.count(cleared), b:FMT.count(V.checks.length)})))}</summary>
    <div class="rows">${V.checks.map(c=>`<div class="rowi"><span class="dot ${ST_TONE[c.computed]||''}"></span><span class="mono" style="flex:1">${esc(c.file)}</span><span class="${c.mismatch?'t-warn':'mut3'}" style="font-size:12px">${esc(label(c.computed))}${c.mismatch?' *':''}</span></div>`).join('')}</div>
    ${V.mismatches.length?`<p class="note">${trn('ui.the_file_declares_another_status_for_1_fil', V.mismatches.length)}</p>`:''}
    <button class="btn ghost sm" data-goto="data">${tr('ui.confirm_data_checks')}</button></details>`;
  const mgr = `<details class="line" id="managers-line"><summary>${F.managers.length ? stateLine('todo', esc(trn('ui.1_manager_on_the_watch_list_n_managers', F.managers.length))) : stateLine('done', tr('ui.no_manager_on_the_watch_list'))}</summary>
    ${F.managers.map(e=>`<div class="mgr"><div class="kv">${quoteHtml(quotesOf(e).slice(0,3))}</div></div>`).join('')}</details>`;
  return `<section class="lines" aria-label="${esc(tr('ui.other_checks'))}">${checks}${mgr}${analystCard()}</section>`;
}
const obsHtml = e => { const o = findOf(e).observed(e); return o ? esc(o) : e.category==='Compliance' ? `<span data-quote>${quoted(e.observed)}</span>` : '—'; };

/* ============================================================
   02 — FINDINGS REGISTER
   ============================================================ */
const EXC_STATE = { q:'', sev:'ALL', cat:'ALL', status:'ALL', sort:'ENGINE', sel:null, filters:false };
const RATING_FILTERS = ['ALL','HIGH','MEDIUM','LOW','UNRATED'];

function filteredExceptions(){
  const q = EXC_STATE.q.toLowerCase();
  const list = DB.exceptions.map((e,i)=>({e,i})).filter(({e})=>
    (EXC_STATE.sev==='ALL' || (EXC_STATE.sev==='UNRATED' ? e.severity==null : e.severity===EXC_STATE.sev)) &&
    (EXC_STATE.cat==='ALL' || e.category===EXC_STATE.cat) &&
    (EXC_STATE.status==='ALL' || e.status===EXC_STATE.status) &&
    (!q || (e.id+excTitle(e)+e.title+catName(e.category)+e.rule+ownerName(e.owner,e)+quotesOf(e).map(x=>x[1]).join()).toLowerCase().includes(q)));
  const r = s => s==null ? 9 : sevRank[s];
  list.sort((a,b)=> EXC_STATE.sort==='RATING' ? (r(a.e.severity)-r(b.e.severity)) || (a.i-b.i)
    : EXC_STATE.sort==='DUE' ? String(a.e.timeline?.reviewDue||'9').localeCompare(String(b.e.timeline?.reviewDue||'9')) || (a.i-b.i)
    : a.i-b.i);
  return list.map(x=>x.e);
}
/* A badge the rows share is said once above the list; only the rows that differ show it. */
const REG_SHARED = { st:{}, sev:{} };
function regShared(list){
  REG_SHARED.st = common(list, e=>e.status, CALM.finding); REG_SHARED.sev = common(list, e=>e.severity ?? null, CALM.never);
  return sharedLine([REG_SHARED.st.value !== undefined && { text: label(REG_SHARED.st.value), all: REG_SHARED.st.all },
    REG_SHARED.sev.value !== undefined && { text: REG_SHARED.sev.value == null ? tr('ui.not_rated') : tr('ui.materiality_x', {x:matName(REG_SHARED.sev.value)}), all: REG_SHARED.sev.all }]);
}
const filtersOn = () => [EXC_STATE.sev!=='ALL', EXC_STATE.cat!=='ALL', EXC_STATE.status!=='ALL', EXC_STATE.sort!=='ENGINE'].filter(Boolean).length;
function regItems(list, sel){
  if(!DB.exceptions.length) return `<div class="empty">${tr('ui.no_findings_in_this_review')}</div>`;
  if(!list.length) return `<div class="empty">${tr('ui.no_finding_matches_these_filters')}<br><button class="btn sm" style="margin-top:12px" data-reset>${tr('ui.clear_filters')}</button></div>`;
  return list.map(e=>`
    <button class="ri ${sel&&e.id===sel.id?'on':''}" role="option" aria-selected="${!!(sel&&e.id===sel.id)}" data-exc="${esc(e.id)}">
      <span class="t"><span class="dot ${e.severity?SEV_TONE[e.severity]:(e.category==='Allocation'||e.category==='Liquidity'?'crit':'')}"></span><span>${esc(excTitle(e))}</span></span>
      <span class="m" style="display:block">${esc(catName(e.category))} ${quoteLine(e)}</span>
      <span class="r">${differs(REG_SHARED.st, e.status)?stTag(e.status):''}${differs(REG_SHARED.sev, e.severity ?? null)?sevTag(e.severity):''}${provTag(e)}</span>
    </button>`).join('');
}
function excDetail(sel){
  if(!sel) return `<section class="card"><div class="empty">${DB.exceptions.length?tr('ui.select_a_finding'):tr('ui.no_findings_in_this_review')}</div></section>`;
  const K = findOf(sel), [devMain, ...devRest] = K.dev(sel), obs = K.observed(sel), next = K.next(sel), reason = K.reason(sel), quotes = quotesOf(sel);
  const tone = ['allocation_band','concentration_cap','liquidity_floor'].includes(sel.rule) ? 't-crit' : '';
  const tl = sel.timeline || {};
  const due = daysAfterCutoff(tl.reviewDue);
  const prov = provisionalBy(sel);
  const review = DB.reviewQueue.find(r=>r.linked===sel.id);
  return `
  <section class="card">
    <div class="dhead">
      <button class="btn sm to-list" data-to-list>${tr('ui.back_to_list')}</button>
      <div class="id"><span>${esc(catName(sel.category))}</span><span>·</span><span>${tr('ui.owner')} ${esc(ownerName(sel.owner, sel))}</span></div>
      <h2>${esc(excTitle(sel))}</h2>
      <div class="tags">${stTag(sel.status)}${sel.severity?badge(tr('ui.materiality_x', {x:matName(sel.severity)}), SEV_TONE[sel.severity]):sevTag(null)}${provTag(sel)}</div>
    </div>
    ${prov.length?`<div class="sec" style="background:var(--warn-soft);padding-top:14px;padding-bottom:14px"><p style="font-size:13px;color:var(--warn)">${tr('ui.provisional')}. ${prov.map(f=>`<span class="mono">${esc(f)}</span>: ${esc(failText(checkOf(f)))}`).join('; ')}.</p></div>`:''}

    ${obs?`<div class="sec">
      <div class="figs">
        <div class="fig"><div class="k">${tr('ui.observed')}</div><div class="v">${esc(obs)}</div></div>
        <div class="fig"><div class="k">${tr('ui.permitted')}</div><div class="v">${esc(K.permitted(sel))}</div></div>
        <div class="fig"><div class="k">${tr('ui.deviation')}</div><div class="v ${tone}">${esc(devMain)}</div>${devRest.length?`<div class="k" style="margin-top:6px">${esc(devRest.join(' · '))}</div>`:''}</div>
      </div>
    </div>`:''}
    ${quotes.length?`<div class="sec"><div class="kv quotes">${quoteHtml(quotes)}</div></div>`:''}
    ${reason?`<div class="sec">
      <div class="sec-h"><span class="sec-t">${tr('ui.reason')}</span></div>
      <p class="prose">${esc(reason)}</p>
    </div>`:''}
    <div class="sec">
      <div class="sec-h"><span class="sec-t">${tr('ui.next_step')}</span></div>
      ${next?`<p class="prose">${esc(next)}</p>`:''}
      <div class="kv" style="margin-top:16px">
        <div><div class="k">${tr('ui.owner')}</div><div class="v">${esc(ownerName(sel.owner, sel))}</div></div>
        <div><div class="k">${tr('ui.authority')}</div><div class="v">${review?esc(authorityOf(review)):tr('ui.no_decision_requested')}</div></div>
        <div><div class="k">${tr('ui.due')}</div><div class="v ${due!==null&&due<=4?'t-warn':''}">${FMT.dayYear(tl.reviewDue)}</div></div>
      </div>
    </div>
    ${analystSection(sel.id)}
    ${decSections(sel.id)}
  </section>`;
}
function currentSel(list){
  const sel = list.find(e=>e.id===EXC_STATE.sel) || list[0];
  if(sel) EXC_STATE.sel = sel.id;
  return sel;
}
const regCount = list => tr('ui.a_of_b_findings', {a:FMT.count(list.length), b:FMT.count(DB.exceptions.length)});
function renderExceptions(){
  const list = filteredExceptions(), sel = currentSel(list);
  const cats = [...new Set(DB.exceptions.map(e=>e.category))];
  const sts = [...new Set(DB.exceptions.map(e=>e.status))];
  const provCount = DB.exceptions.filter(e=>provisionalBy(e).length).length;
  const opt = (v, text, cur) => `<option value="${esc(v)}" ${cur===v?'selected':''}>${esc(text)}</option>`;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>${tr('ui.reporting_period_period', {period:fmtPeriod()})}</span></div>
      <h1 class="title">${tr('ui.findings_register')}</h1>
      <p class="lede">${tr('ui.use_to_move_to_search')}</p>
    </div>
    <div class="actions"><button class="btn" data-goto="policy">${tr('ui.open_policy')}</button><button class="btn" data-goto="briefing" data-scroll-to="s6">${tr('ui.open_briefing')}</button></div>
  </div>
  <div class="split">
    <section class="card reg">
      <div class="filters">
        <label class="search" for="exc-search">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input id="exc-search" type="text" placeholder="${esc(tr('ui.search_a_finding_or_an_owner'))}" value="${esc(EXC_STATE.q)}" autocomplete="off">
          <span class="kbd">/</span>
        </label>
        <button class="btn sm fbtn" id="f-toggle" aria-expanded="${EXC_STATE.filters}" aria-controls="f-more">${filtersOn()?esc(tr('ui.filter_n', {n:FMT.count(filtersOn())})):tr('ui.filter')}</button>
        <div id="f-more" ${EXC_STATE.filters?'':'hidden'}>
        <div class="frow">
          <div class="seg" role="group" aria-label="${esc(tr('ui.materiality'))}">${RATING_FILTERS.map(s=>`<button class="${EXC_STATE.sev===s?'on':''}" data-fsev="${s}" aria-pressed="${EXC_STATE.sev===s}">${s==='ALL'?tr('ui.all'):s==='UNRATED'?tr('ui.not_rated'):label(s)}</button>`).join('')}</div>
        </div>
        <div class="frow">
          <select class="sel" id="f-cat" aria-label="${esc(tr('ui.category'))}">${opt('ALL', tr('ui.all_categories'), EXC_STATE.cat)}${cats.map(c=>opt(c, catName(c), EXC_STATE.cat)).join('')}</select>
          <select class="sel" id="f-st" aria-label="${esc(tr('ui.status'))}">${opt('ALL', tr('ui.any_status'), EXC_STATE.status)}${sts.map(s=>opt(s, label(s), EXC_STATE.status)).join('')}</select>
          <select class="sel" id="f-sort" aria-label="${esc(tr('ui.sort_order'))}">${opt('ENGINE', tr('ui.review_order'), EXC_STATE.sort)}${opt('RATING', tr('ui.by_materiality'), EXC_STATE.sort)}${opt('DUE', tr('ui.by_due_date'), EXC_STATE.sort)}</select>
        </div></div>
      </div>
      <div class="reg-meta"><span id="reg-count">${regCount(list)}</span><span>${[common(DB.exceptions, e=>e.status, CALM.finding).all ? '' : trn('ui.1_open_n_open', DB.exceptions.filter(e=>OPEN_STATES.includes(e.status)).length), provCount ? trn('ui.1_provisional_n_provisional', provCount) : ''].filter(Boolean).join(' · ')}</span></div>
      <div class="reg-meta reg-shared" id="reg-shared">${regShared(list)}</div>
      <div class="reg-list" id="reg-list" role="listbox" aria-label="${esc(tr('ui.findings'))}">${regItems(list, sel)}</div>
    </section>
    <div id="exc-detail">${excDetail(sel)}</div>
  </div>
  ${foot()}`;
}
function refreshExceptions(){
  const list = filteredExceptions(), sel = currentSel(list);
  $('#reg-shared').innerHTML = regShared(list);
  $('#reg-list').innerHTML = regItems(list, sel);
  const fb = $('#f-toggle'); if(fb) fb.textContent = filtersOn() ? tr('ui.filter_n', {n:FMT.count(filtersOn())}) : tr('ui.filter');
  $('#reg-count').textContent = regCount(list);
  $('#exc-detail').innerHTML = excDetail(sel);
  moFigures(); moEdges();
  document.querySelectorAll('[data-fsev]').forEach(b=>{ const on = b.dataset.fsev===EXC_STATE.sev; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
}

/* ============================================================
   03 — COMMITTEE BRIEFING (same section order as the engine's draft)
   ============================================================ */
const BRIEF_SECTIONS = () => [
  ['s1',tr('brief.s1')],['s2',tr('brief.s2')],['s3',tr('brief.s3')],['s4',tr('brief.s4')],
  ['s5',tr('brief.s5')],['s6',tr('brief.s6')],['s7',tr('brief.s7')],['s8',tr('brief.s8')]
];
function brief(){
  const F = facts(), vp = DB.validationPolicy, r = DB.reporting;
  const names = list => list.map(p=>p.asset).join(', ');
  return {
    summary: [
      r.totalMarketValue!=null ? tr('brief.value', {x:money(r.totalMarketValue)}) : null,
      tr('brief.allocation', {a:trn('brief.breaches', F.allocBreaches.length), b:trn('brief.watch', F.watch.length)}),
      F.allocBreaches.length ? tr('brief.to_review', {names:names(F.allocBreaches)}) : null,
      tr('brief.concentration', {a:trn('brief.breaches', F.concBreaches.length)}),
      F.constraints.length ? tr('brief.cash_below', {x:money(F.lowest.projectedCash), date:FMT.dayYear(F.lowest.period), floor:money(vp.liquidityFloor)}) : tr('brief.cash_above', {floor:money(vp.liquidityFloor)}),
      F.worstStress ? tr('brief.stress', {name:scenName(F.worstStress.name), x:money(F.worstStress.lowestCash), date:FMT.dayYear(F.worstStress.lowestPeriod)}) : null,
      tr('brief.compliance', {a:FMT.count(F.compliance.length), b:FMT.count(F.highCompliance.length)}),
      tr('brief.managers', {n:FMT.count(F.managers.length)}),
      tr('brief.decisions', {n:FMT.count(DB.reviewQueue.length)})
    ].filter(Boolean),
    limits: [
      tr('limits.performance'), F.stress.length ? tr('limits.stress_cash') : tr('limits.stress_none'), tr('limits.lookthrough'),
      tr('limits.exposures'), tr('limits.prior'), tr('limits.values'), tr('limits.legal'),
      ...(r.datasetType==='synthetic_demo' ? [tr('limits.sample')] : [])
    ],
    inputLines: V.failing.length ? V.failing.map(c=>`${c.file}: ${failText(c)}.`) : [],
    warnings: V.contract.filter(c=>c.level==='warning' && c.violations.length).map(c=>`${c.id} ${ruleDesc(c.id)}`)
  };
}
/* Export: full amounts and ISO dates (docs/EDITORIAL.md, section 3). */
function briefingMarkdown(){
  const B = brief(), r = DB.reporting, S = BRIEF_SECTIONS(), full = v => FMT.full(v);
  const list = a => a.map(x=>`- ${x}`).join('\n') || `- ${tr('ui.none')}`;
  return `# ${tr('brief.title')}
${tr('ui.status')}: ${label('DRAFT_UNAPPROVED')}
${r.institution||'—'} · ${r.period} · ${tr('ui.data_cutoff')} ${r.cutoffLocal||r.cutoff} · ${tr('ui.committee')} ${r.committeeDate}
${DB.artifacts?.briefing||'briefing.md'} SHA-256 ${DB.artifacts?.briefingSha256||'—'} · ${r.runId}

## 1. ${S[0][1]}
${list(B.summary)}

## 2. ${S[1][1]}
${DB.policy.map(p=>`- ${p.asset}: ${tr('ui.target')} ${pct(p.target)}, ${tr('ui.range')} ${FMT.span(p.min,p.max)}, ${tr('ui.current')} ${pct(p.current)}, ${tr('ui.drift')} ${pp(p.drift)}, ${p.status==='BREACH'?tr('ui.breach'):p.status==='WATCH'?tr('ui.watch'):tr('ui.within_range')}${p.concentrationStatus==='BREACH'?', '+tr('ui.above_the_cap'):''}`).join('\n')}

## 4. ${S[3][1]}
${DB.liquidity.map(l=>`- ${l.period}: ${tr('ui.inflows')} ${full(l.inflows)}, ${tr('ui.outflows')} ${full(l.outflows)}, ${tr('ui.projected_cash')} ${full(l.projectedCash)}, ${label(l.status)}`).join('\n')}
${(DB.liquidityStress||[]).map(st=>`- ${scenName(st.name)} (${scenLabel(st)}): ${tr('ui.lowest_cash')} ${full(st.lowestCash)} ${st.lowestPeriod}, ${tr('ui.gap_to_cash_floor')} ${full(st.fundingGap)}`).join('\n')}

## 6. ${S[5][1]}
${list(DB.exceptions.map(e=>`${e.id}: ${excTitle(e)}${quotesOf(e).map(([k,v])=>`; ${k}: ${LANG === 'fr' ? `« ${v} »` : `“${v}”`}`).join('')}${provisionalBy(e).length?` [${tr('ui.provisional')}]`:''}`))}

## 7. ${S[6][1]}
${list(DB.reviewQueue.map(q=>`${q.id}: ${itemLabel(q)}; ${tr('ui.owner')}: ${ownerName(q.owner, findingOf(q))}; ${tr('ui.authority')}: ${authorityOf(q)}; ${tr('ui.due')}: ${q.due}`))}

## 8. ${S[7][1]}
${list([...B.limits, ...B.inputLines, ...B.warnings])}
${decFooterText()?`\n---\n${decFooterText()}\n`:''}`;
}
function renderBriefing(){
  const B = brief(), F = facts(), vp = DB.validationPolicy, r = DB.reporting, S = BRIEF_SECTIONS();
  const h2 = (id, n) => `<h2 id="${id}"><span class="no">${String(n).padStart(2,'0')}</span>${S[n-1][1]}</h2>`;
  const blocked = V.state==='BLOCKED_DATA_QUALITY';
  const flows = FMT.column(DB.liquidity.flatMap(l=>[l.inflows,l.outflows,l.projectedCash])), stress = FMT.column(F.stress.flatMap(s=>[s.lowestCash,s.fundingGap]));
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${tag('DRAFT_UNAPPROVED','info')}${sourceLine()}${V.failing.length?stTag(V.state):''}</div>
      <h1 class="title">${tr('ui.committee_briefing')}</h1>
    </div>
    <div class="actions">
      <button class="btn primary" id="export-md">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 17v3h16v-3"/></svg>${tr('ui.export_briefing')}</button>
    </div>
  </div>

  <div class="brief">
    <nav class="toc" id="toc" aria-label="${esc(tr('ui.contents'))}">
      <div class="l">${tr('ui.contents')}</div>
      ${S.map(([id,l],i)=>`<a href="#" data-scroll="${id}" class="${i===0?'on':''}"><span>${i+1}</span>${l}</a>`).join('')}
    </nav>

    <article class="paper" id="doc">
      <div class="wm" aria-hidden="true">${blocked?tr('ui.checks_failed'):tr('ui.draft')}</div>
      <div class="lh">
        <div><b>${esc(r.institution||'')}</b><br>${tr('ui.committee_of_date', {date:FMT.dayYear(r.committeeDate)})}</div>
        <div style="display:flex;flex-direction:column;gap:6px;align-items:flex-end">
          <span class="stamp">${tr('ui.draft')}</span>
          ${blocked?`<span class="stamp">${tr('ui.checks_failed')}</span>`:''}
          ${r.datasetType==='synthetic_demo'?`<span class="stamp" style="color:#8b5c14;border-color:rgba(139,92,20,.4)">${tr('ui.sample_data')}</span>`:''}
        </div>
      </div>
      <h1>${tr('brief.title')}</h1>
      <div class="meta">${tr('ui.reporting_period_period', {period:fmtPeriod()})}<br>${tr('ui.data_cutoff_date', {date:esc(FMT.cutoff())})}</div>
      ${blocked?`<div class="callout"><b>${tr('ui.checks_failed')}.</b> ${esc(V.failing.map(c=>`${c.file}: ${failText(c)}`).join('; '))}. ${tr('ui.the_findings_that_depend_on_it_are_provisi')}</div>`:''}

      ${h2('s1',1)}
      <ul>${B.summary.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>

      ${h2('s2',2)}
      <div class="scroll-x"><table class="tbl"><thead><tr><th>${tr('ui.asset_class')}</th><th class="num">${tr('ui.target')}</th><th class="num">${tr('ui.range')}</th><th class="num">${tr('ui.current')}</th><th class="num">${tr('ui.drift')}</th><th>${tr('ui.status')}</th></tr></thead>
      <tbody>${DB.policy.map(p=>`<tr>
        <td>${esc(p.asset)}</td><td class="num">${pct(p.target)}</td><td class="num">${FMT.span(p.min,p.max)}</td><td class="num"><b>${pct(p.current)}</b></td>
        <td class="num ${p.status==='BREACH'?'p-crit':''}">${pp(p.drift)}</td><td>${bandTag(p)}${p.concentrationStatus==='BREACH'?' '+badge(tr('ui.above_the_cap'),'crit'):''}</td></tr>`).join('')}
      </tbody></table></div>

      ${h2('s3',3)}
      <p>${tr('brief.performance')}</p>

      ${h2('s4',4)}
      <p>${esc(tr('brief.liquidity', {floor:money(vp.liquidityFloor)}))}</p>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>${tr('ui.date')}</th>${['Inflows','Outflows','Projected cash'].map(k=>`<th class="num">${{Inflows:tr('ui.inflows'),Outflows:tr('ui.outflows'),'Projected cash':tr('ui.projected_cash')}[k]}<div class="sub">${esc(flows.header)}</div></th>`).join('')}<th>${tr('ui.status')}</th></tr></thead>
      <tbody>${DB.liquidity.map(l=>`<tr><td><span class="nw">${FMT.dayTable(l.period)}</span>${l.note?`<div class="sub" style="color:var(--paper-mute)">${tr('ui.note_from_file')} <span data-quote>${quoted(l.note)}</span></div>`:''}</td><td class="num">${esc(flows.cell(l.inflows))}</td><td class="num">${esc(flows.cell(l.outflows))}</td>
        <td class="num ${l.status==='CONSTRAINT'?'p-crit':''}"><b>${esc(flows.cell(l.projectedCash))}</b></td><td>${stTag(l.status)}</td></tr>`).join('')}</tbody></table></div>
      ${F.stress.length?`<p>${tr('brief.scenarios')}</p>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>${tr('ui.stress_scenario')}</th><th class="num">${tr('ui.lowest_cash')}<div class="sub">${esc(stress.header)}</div></th><th class="num">${tr('ui.date')}</th><th class="num">${tr('ui.first_breach')}</th><th class="num">${tr('ui.gap_to_cash_floor')}<div class="sub">${esc(stress.header)}</div></th></tr></thead>
      <tbody>${F.stress.map(st=>`<tr><td>${esc(scenName(st.name))}<div class="sub" style="color:var(--paper-mute)">${esc(scenLabel(st))}</div></td>
        <td class="num ${st.lowestCash<0?'p-crit':''}"><b>${esc(stress.cell(st.lowestCash))}</b></td><td class="num nw">${FMT.dayTable(st.lowestPeriod)}</td><td class="num nw">${st.firstBreach?FMT.dayTable(st.firstBreach):tr('ui.none')}</td><td class="num">${esc(stress.cell(st.fundingGap))}</td></tr>`).join('')}</tbody></table></div>`:''}

      ${h2('s5',5)}
      ${F.managers.length?F.managers.map(e=>`<div class="kv quotes">${quoteHtml(quotesOf(e))}<div><div class="k">${tr('ui.owner')}</div><div class="v">${esc(e.owner)}</div></div><div><div class="k">${tr('ui.due')}</div><div class="v">${FMT.dayYear(e.timeline?.reviewDue)}</div></div></div>`).join(''):`<p>${tr('ui.no_manager_on_the_watch_list')}</p>`}

      ${h2('s6',6)}
      <div class="scroll-x"><table class="tbl"><thead><tr><th>${tr('ui.finding')}</th><th>${tr('ui.materiality')}</th><th class="num">${tr('ui.observed')}</th><th class="num">${tr('ui.permitted')}</th></tr></thead>
      <tbody>${DB.exceptions.length?'':`<tr><td colspan="4">${tr('ui.none')}</td></tr>`}${DB.exceptions.map(e=>`<tr class="link" data-goto-exc="${esc(e.id)}">
        <td>${esc(excTitle(e))}<div class="sub" style="color:var(--paper-mute)">${esc(catName(e.category))}${provisionalBy(e).length?` · ${tr('ui.provisional_2')}`:''} ${quoteLine(e)}</div></td>
        <td>${sevTag(e.severity)}</td>
        <td class="num">${obsHtml(e)}</td><td class="num">${findOf(e).permitted(e)?esc(findOf(e).permitted(e)):e.category==='Compliance'?`<span data-quote>${quoted(e.permitted)}</span>`:'—'}</td></tr>`).join('')}
      </tbody></table></div>

      ${h2('s7',7)}
      <div class="scroll-x"><table class="tbl"><thead><tr><th>${tr('ui.decision_request')}</th><th>${tr('ui.owner')}</th><th>${tr('ui.authority')}</th><th class="num">${tr('ui.due')}</th></tr></thead>
      <tbody>${DB.reviewQueue.length?'':`<tr><td colspan="4">${tr('ui.none')}</td></tr>`}${DB.reviewQueue.map(q=>{ const e = findingOf(q), next = e && findOf(e).next(e); return `<tr>
        <td>${esc(itemLabel(q))}<div class="sub" style="color:var(--paper-mute)">${next?esc(next):''}${e?' '+quoteLine(e):''}</div></td>
        <td>${esc(ownerName(q.owner, e))}</td><td>${esc(authorityOf(q))}</td><td class="num nw">${FMT.dayTable(q.due)}</td></tr>`;}).join('')}
      </tbody></table></div>

      ${h2('s8',8)}
      <ul id="limits">${[...B.limits, ...B.inputLines].map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
      ${B.warnings.length?`<div class="callout">${trn('ui.1_consistency_notice_in_the_technical_chec', B.warnings.length)}</div>`:''}

      <div class="sig">
        <div><div class="line"></div>${tr('ui.chief_investment_officer')}</div>
        <div><div class="line"></div>${tr('ui.committee_chair')}</div>
        <div><div class="line"></div>${tr('ui.compliance')}</div>
      </div>
      ${decFooterText()?`<p class="reg-foot" data-reg-foot>${esc(decFooterText())}</p>`:''}
    </article>

    <aside class="rail">
      <section class="card">
        <div class="card-h"><div><div class="card-t">${tr('ui.about_this_review')}</div></div></div>
        <div class="card-b" style="padding-top:8px;padding-bottom:8px">
          <div class="kvl"><span>${tr('ui.status')}</span>${tag('DRAFT_UNAPPROVED','info')}</div>
          <div class="kvl"><span>${tr('ui.data_checks')}</span><span class="${V.failing.length?'t-crit':''}">${tr('ui.a_of_b_passed', {a:FMT.count(V.checks.length-V.failing.length), b:FMT.count(V.checks.length)})}</span></div>
          <div class="kvl"><span>${tr('ui.provisional_findings')}</span><span>${FMT.count(DB.exceptions.filter(e=>provisionalBy(e).length).length)}</span></div>
          <div class="kvl"><span>${tr('ui.source')}</span><span>${SOURCE.kind==='bundled'?tr('ui.sample_data'):SOURCE.kind==='local'?tr('ui.your_files'):tr('ui.opened_from_a_file')}</span></div>
        </div>
      </section>
    </aside>
  </div>
  ${foot()}`;
}
let tocObserver = null;
function wireToc(){
  if(tocObserver){ tocObserver.disconnect(); tocObserver = null; }
  if(currentRoute!=='briefing' || !('IntersectionObserver' in window)) return;
  tocObserver = new IntersectionObserver(entries=>{
    entries.forEach(en=>{ if(en.isIntersecting) document.querySelectorAll('#toc a').forEach(a=>a.classList.toggle('on', a.dataset.scroll===en.target.id)); });
  }, { root: $('#main'), rootMargin: '0px 0px -70% 0px' });
  BRIEF_SECTIONS().forEach(([id])=>{ const el = document.getElementById(id); if(el) tocObserver.observe(el); });
}

/* ============================================================
   04 — DATA CHECKS
   ============================================================ */
function renderData(){
  const warn = V.contract.filter(c=>c.level==='warning'&&c.violations.length).length;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}${V.failing.length?stTag(V.state):''}</div>
      <h1 class="title">${tr('ui.data_checks')}</h1>
      <p class="lede">${tr('ui.a_of_b_files_match_their_fingerprint', {a:FMT.count(DB.manifest.verified), b:FMT.count(DB.manifest.inputsHashed)})}</p>
    </div>
    <div class="actions"><button class="btn" data-goto="checks">${tr('ui.open_technical_checks')}</button></div>
  </div>
  <div class="grid">
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">${tr('ui.files')}</div><div class="card-s">${tr('ui.age_at_the_data_cutoff_date_limit_limit', {date:esc(FMT.cutoff()), limit:fmtH(DB.validationPolicy.freshnessMaxH)})}</div></div>
        ${V.failing.length?badge(trn('ui.1_file_failed_n_files_failed', V.failing.length),'crit',false):badge(tr('ui.all_passed'),'ok')}${listedBadge()}</div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>${tr('ui.file')}</th><th>${tr('ui.source')}</th><th>${tr('ui.dated')}</th><th class="num">${tr('ui.age')}</th><th>${tr('ui.recent')}</th><th>${tr('ui.well_formed')}</th><th>${tr('ui.fingerprint')}</th><th>${tr('ui.result')}</th></tr></thead>
        <tbody>${V.checks.map(c=>{ const i = DB.inputs.find(x=>x.file===c.file); return `<tr>
          <td class="mono">${esc(c.file)}</td><td class="mut"><span data-quote>${esc(sourceName(i.source))}</span><div class="sub" data-quote>${esc(i.owner)}</div></td><td class="mut nw">${FMT.dayTable(i.asOf)}</td>
          <td class="num ${c.fresh==='FAIL'?'t-crit':''}">${c.ageIssue?'—':fmtH(c.ageH)}</td>
          <td>${c.declared==='VALID' && c.fresh==='PASS' ? `<span class="res mut3">${tr('ui.date_not_declared')}</span>` : resTag(c.fresh)}</td><td>${resTag(c.schema)}</td><td>${resTag(c.hashed)}</td><td>${stTag(c.computed)}</td></tr>`;}).join('')}
        </tbody></table></div>
      ${warn?`<div class="card-b"><p class="note" style="margin:0">${trn('ui.1_consistency_notice_in_the_technical_chec', warn)}</p></div>`:''}
    </section>
    ${V.failing.map(c=>`
    <section class="card c6 edge-crit">
      <div class="card-h"><div><div class="card-t">${tr('ui.checks_failed')} · ${esc(c.file)}</div></div>${stTag(c.computed)}</div>
      <div class="card-b"><p class="prose" style="font-size:13.5px">${esc(c.file)}: ${esc(failText(c))}.</p>
        <ul class="bullets"><li>${tr('ui.findings_that_depend_on_it')}: ${DB.exceptions.filter(e=>sourcesOf(e).includes(c.file)).map(e=>`<a href="#" data-goto-exc="${esc(e.id)}">${esc(viewLabel(e))}</a>`).join(', ') || tr('ui.none')}.</li>
          <li>${tr('ui.correct_the_file_and_start_the_review_agai')}</li></ul></div>
    </section>`).join('')}
    ${receiptCard()}
    <section class="card c12" id="run-source">
      <div class="card-h"><div><div class="card-t">${tr('ui.open_a_saved_review')}</div><div class="card-s">${tr('ui.read_on_this_computer_5_mb_at_most')}</div></div>
        <div class="actions">${SOURCE.kind!=='bundled'&&!SETUP.server?`<button class="btn sm" data-revert>${tr('ui.open_sample')}</button>`:''}<button class="btn primary sm" data-load ${DEMO?'disabled':''}>${tr('ui.choose_file')}</button></div></div>
      <div class="card-b">${DEMO ? demoNote('ui.demo_files_off') : `<label class="drop" id="drop" for="file-in" tabindex="0">${tr('ui.drop_a_saved_review_file_here_or_press_ent')}</label>`}</div>
    </section>
  </div>
  ${foot()}`;
}
const resTag = r => r==='PASS' ? `<span class="res t-ok">✓ ${tr('ui.passed_2')}</span>` : r==='FAIL' ? `<span class="res t-crit">✕ ${tr('ui.failed')}</span>` : r==='NOT_MEASURED' ? `<span class="res mut3">${tr('ui.not_measured')}</span>` : `<span class="res mut3">${tr('ui.exempt')}</span>`;
function renderChecks(){
  const vp = DB.validationPolicy, errorsN = V.contract.filter(c=>c.level==='error'&&c.violations.length).length, warnN = V.contract.filter(c=>c.level==='warning'&&c.violations.length).length;
  const run = reportedRun(DB);
  const kv = (k, v, m='') => `<div><div class="k">${k}</div><div class="v ${m}">${v}</div></div>`;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${srcState()}</div>
      <h1 class="title">${tr('ui.technical_checks')}</h1>
      <p class="lede">${tr('ui.the_engine_checks_every_file_before_any_ru')}</p>
    </div>
  </div>

  <div class="grid">
    <section class="card c12" id="run-source-tech">
      <div class="card-h"><div><div class="card-t">${tr('ui.source_of_the_review')}</div></div>
        <div class="actions">
          <button class="btn sm" data-copy-contract>${tr('ui.copy_example')}</button>
          ${SOURCE.kind!=='bundled'?`<button class="btn sm" data-revert>${tr('ui.open_sample')}</button>`:''}
          <button class="btn primary sm" data-load ${DEMO?'disabled':''}>${tr('ui.choose_file')}</button>
        </div></div>
      <div class="card-b"><div class="kv">
        ${kv(tr('ui.source'), SOURCE.kind==='bundled'?`<span class="t-warn">${tr('ui.sample_data')}</span> <span class="mono">${esc(DB.reporting.runId)}</span>`:SOURCE.kind==='local'?`${tr('ui.your_files')} · ${esc(SOURCE.name)}${SOURCE.folder?`<div class="mono" style="font-size:11.5px;color:var(--ink-3);margin-top:4px;word-break:break-all">${esc(SOURCE.folder)}</div>`:''}`:esc(SOURCE.name))}
        ${kv(tr('ui.loaded'), SOURCE.loadedAt?esc(SOURCE.loadedAt):tr('ui.when_the_page_opened'), 'm')}
        ${kv(tr('ui.file_fingerprint_sha_256'), SOURCE.sha256?esc(SOURCE.sha256):'—', 'm')}
        ${kv(tr('ui.origin'), SOURCE.kind==='bundled'?tr('ui.reproducible_with_command', {command:'<span class="mono">make demo</span>'}):SOURCE.kind==='local'?tr('ui.engine_run_on_this_computer'):tr('ui.not_checked'))}
        ${kv(tr('ui.contract'), `v${esc(DB.contractVersion)} · ${errorsN?`<span class="t-crit">${tr('ui.checks_failed')}</span>`:tr('ui.all_passed')} · ${trn('ui.1_notice_n_notices', warnN)}`)}
        ${kv(tr('ui.size'), SOURCE.bytes?tr('ui.n_bytes', {n:FMT.count(SOURCE.bytes)}):'—', 'm')}
      </div></div>
    </section>

    <section class="card c12">
      <div class="card-h"><div><div class="card-t">${tr('ui.files')}</div><div class="card-s">${tr('ui.age_at_the_data_cutoff_date_limit_limit', {date:esc(DB.reporting.cutoff), limit:fmtH(vp.freshnessMaxH)})}</div></div>
        ${V.failing.length?badge(trn('ui.1_file_failed_n_files_failed', V.failing.length),'crit'):badge(tr('ui.all_passed'),'ok')}${listedBadge()}</div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>${tr('ui.file')}</th><th>${tr('ui.source')}</th><th>${tr('ui.dated')}</th><th class="num">${tr('ui.age')}</th><th>${tr('ui.recent')}</th><th>${tr('ui.well_formed')}</th><th>SHA-256</th><th>${tr('ui.result')}</th></tr></thead>
        <tbody>${V.checks.map(c=>{ const i = DB.inputs.find(x=>x.file===c.file); return `<tr>
          <td class="mono">${esc(c.file)}<div class="sub mono">${esc(i.classification)}</div></td>
          <td class="mut"><span data-quote>${esc(sourceName(i.source))}</span><div class="sub" data-quote>${esc(i.owner)}</div></td>
          <td class="mono mut" style="white-space:nowrap">${esc(i.asOf)}</td>
          <td class="num ${c.fresh==='FAIL'?'t-crit':''}">${c.ageIssue?'—':fmtH(c.ageH)}${c.ageMismatch?`<div class="decl">${tr('ui.declared')} <span class="mono">${esc(i.freshness)}</span></div>`:''}${c.ageIssue?`<div class="decl" style="color:var(--crit)">${esc(failText(c))}</div>`:''}</td>
          <td>${c.declared==='VALID' && c.fresh==='PASS' ? `<span class="res mut3">${tr('ui.date_not_declared')}</span>` : resTag(c.fresh)}</td><td>${resTag(c.schema)}</td>
          <td title="${esc(i.sha256)}">${resTag(c.hashed)}<div class="sub mono">${esc(short(i.sha256))}</div></td>
          <td>${stTag(c.computed)}${c.mismatch?`<div class="decl">${tr('ui.declared')}: ${esc(label(c.declared))}</div>`:''}</td></tr>`;}).join('')}
        </tbody></table></div>
    </section>

    ${V.failing.map(c=>`
    <section class="card c6 ${c.computed==='INVALID'?'edge-crit':'edge-warn'}">
      <div class="card-h"><div><div class="card-t">${tr('ui.checks_failed')} · ${esc(c.file)}</div></div>${stTag(c.computed)}</div>
      <div class="card-b">
        <p class="prose" style="font-size:13.5px">${esc(c.file)}: ${esc(failText(c))}.</p>
        <ul class="bullets">
          <li>${tr('ui.findings_that_depend_on_it')}: ${DB.exceptions.filter(e=>sourcesOf(e).includes(c.file)).map(e=>`<a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a>`).join(', ') || tr('ui.none')}.</li>
          <li>${tr('ui.correct_the_file_and_start_the_review_agai')}</li>
        </ul>
      </div>
    </section>`).join('')}

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">${tr('ui.checks_of_the_engine')}</div><div class="card-s">${tr('ui.before_any_rule_one_failure_and_no_briefin')}</div></div>${run&&run.status==='DRAFT_CREATED'?badge(tr('ui.all_passed'),'ok'):badge(tr('ui.checks_failed'),'crit')}</div>
      <div class="card-b">
        <ul class="bullets" style="margin-top:0">${(vp.engineChecks||[]).map((x,k)=>`<li>${CATALOG.en[`engine.check${k+1}`]===x?esc(tr(`engine.check${k+1}`)):`<span class="mono" lang="en">${esc(x)}</span>`}</li>`).join('') || `<li>${tr('ui.not_listed_in_this_file')}</li>`}</ul>
      </div>
    </section>

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">${tr('ui.manifest')}</div><div class="card-s mono">data_manifest.json</div></div>${badge(tr('ui.a_of_b_files_match_their_fingerprint', {a:FMT.count(DB.manifest.verified), b:FMT.count(DB.manifest.inputsHashed)}), DB.manifest.verified===DB.manifest.inputsHashed?'ok':'crit', false)}</div>
      <div class="card-b">
        <div class="kv">${kv(tr('ui.dataset'), esc(DB.manifest.datasetId||DB.reporting.datasetId||'—'), 'm')}${kv(tr('ui.written'), esc(DB.manifest.generated), 'm')}</div>
        <div class="k mut3" style="font-size:12px;margin:16px 0 6px">${tr('ui.fingerprint_sha_256')}</div>
        <div class="hash">${esc(DB.manifest.fullHash)}</div>
        <div style="display:flex;justify-content:flex-end;margin-top:10px">
          <button class="btn sm" data-copy="${esc(DB.manifest.fullHash)}" data-copy-what="${esc(tr('ui.fingerprint_sha_256'))}">${tr('ui.copy')}</button>
        </div>
      </div>
    </section>

    <section class="card c12">
      <div class="card-h"><div><div class="card-t">${tr('ui.contract_and_consistency')}</div><div class="card-s">${tr('ui.an_error_refuses_the_file_a_notice_is_show')}</div></div>
        ${errorsN?badge(trn('ui.1_error_n_errors', errorsN),'crit'):warnN?badge(trn('ui.1_notice_n_notices', warnN),'warn'):badge(tr('ui.all_passed'),'ok')}</div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th style="width:64px">${tr('ui.rule')}</th><th>${tr('ui.check')}</th><th style="width:110px">${tr('ui.result')}</th><th>${tr('ui.detail')}</th></tr></thead>
        <tbody>${V.contract.map(c=>`<tr data-rule="${c.id}" data-result="${!c.violations.length?'pass':c.level}">
          <td class="mono mut3">${c.id}</td><td>${esc(ruleDesc(c.id))}</td>
          <td>${!c.violations.length?`<span class="res t-ok">✓ ${tr('ui.passed_2')}</span>`:c.level==='error'?`<span class="res t-crit">✕ ${tr('ui.error')}</span>`:`<span class="res t-warn">! ${tr('ui.notice')}</span>`}</td>
          <td class="mut mono" lang="en" style="font-size:12.5px">${c.violations.map(esc).join('<br>')||'—'}</td></tr>`).join('')}
        </tbody></table></div>
    </section>
  </div>
  ${foot()}`;
}

/* ============================================================
   05 — RUNS & AUDIT (from the engine's audit folder)
   ============================================================ */
const RUN_STATE = { sel:null };
function renderRuns(){
  const sel = DB.runs.find(r=>r.id===RUN_STATE.sel) || DB.runs[0];
  RUN_STATE.sel = sel.id;
  const isLoaded = sel.id === DB.reporting.runId;
  const kv = (k, v, cls='') => `<div><div class="k">${k}</div><div class="v m ${cls}">${v}</div></div>`;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}</div>
      <h1 class="title">${tr('ui.runs_and_audit')}</h1>
      <p class="lede">${tr('ui.every_engine_run_in_the_audit_folder_block')}</p>
    </div>
  </div>
  <div class="split" style="grid-template-columns:360px minmax(0,1fr)">
    <section class="card reg">
      <div class="card-h"><div><div class="card-t">${tr('ui.runs')}</div><div class="card-s">${trn('ui.1_audit_record_n_audit_records', DB.runs.length)}</div></div></div>
      <div class="reg-list" style="max-height:calc(100vh - 260px)" role="listbox" aria-label="${esc(tr('ui.runs'))}">
        ${DB.runs.map(r=>`
        <button class="ri ${r.id===sel.id?'on':''}" data-run="${esc(r.id)}" role="option" aria-selected="${r.id===sel.id}">
          <span class="t"><span class="dot ${ST_TONE[r.status]||''}"></span><span class="mono" style="font-size:12.5px">${esc(r.id)}</span></span>
          <span class="m mono" style="display:block">${esc(r.started)}</span>
          <span class="r">${stTag(r.status)}<span class="e">${trn('ui.no_findings_1_finding_n_findings', r.findings)} · <span class="mono">${esc(r.engine)}</span></span></span>
        </button>`).join('')}
      </div>
    </section>
    <div style="display:flex;flex-direction:column;gap:16px;min-width:0">
      <section class="card">
        <div class="dhead">
          <div class="id"><button class="mono" data-copy="${esc(sel.id)}" title="${esc(tr('ui.copy'))}">${esc(sel.id)}</button>${isLoaded?`<span>·</span><span>${tr('ui.run_on_screen')}</span>`:''}</div>
          <h2>${sel.period?periodOf(sel.period):FMT.dayYear(sel.started)}</h2>
          <div class="tags">${stTag(sel.status)}${isLoaded?stTag(V.state):''}</div>
        </div>
        <div class="sec"><div class="kv">
          ${kv(tr('ui.rule_version'), esc(sel.engine))}${kv(tr('ui.dataset'), esc(sel.dataset||'—'))}${kv(tr('ui.started_utc'), esc(sel.started))}
          ${kv(tr('ui.findings'), FMT.count(sel.findings))}${kv(tr('ui.decision_requests'), sel.reviewItems==null?'—':FMT.count(sel.reviewItems))}${kv(tr('ui.errors'), FMT.count(sel.errors), sel.errors?'t-crit':'')}
          ${kv(tr('ui.audit_record'), esc(sel.artifact||'—'))}${kv(tr('ui.approval_state'), esc(sel.approval||'—'))}
        </div></div>
        ${sel.errorDetail?`<div class="sec"><div class="sec-h"><span class="sec-t t-crit">${tr('ui.checks_failed')}</span><span class="sec-s">${tr('ui.no_briefing_was_written')}</span></div>
          <div class="code" lang="en">${esc(sel.errorDetail)}</div></div>`:''}
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">${tr('ui.fingerprints_recorded_by_the_engine')}</div></div></div>
        <div class="scroll-x"><table class="tbl facts"><tbody>
          <tr><td>briefing_sha256</td><td>${esc(sel.briefingHash)}</td></tr>
          <tr><td>data_manifest.json</td><td>${esc(sel.manifest||'—')}</td></tr>
          ${isLoaded?DB.inputs.map(i=>`<tr><td>${esc(i.file)}</td><td>${esc(i.sha256)}</td></tr>`).join(''):''}
        </tbody></table></div>
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">${tr('ui.findings')}</div></div></div>
        ${isLoaded
            ? (DB.exceptions.length?`<div class="scroll-x"><table class="tbl"><tbody>${DB.exceptions.map(e=>`<tr class="link" data-goto-exc="${esc(e.id)}">
                <td>${esc(excTitle(e))}<div class="sub"><span class="mono">${esc(e.id)}</span></div></td>
                <td style="width:120px">${sevTag(e.severity)}</td><td style="width:120px">${stTag(e.status)}</td></tr>`).join('')}</tbody></table></div>`:`<div class="empty">${tr('ui.no_findings_in_this_review')}</div>`)
            : `<div class="empty">${trn('ui.no_findings_1_finding_n_findings', sel.findings)}. ${tr('ui.details_are_in_the_audit_record')}</div>`}
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">${tr('ui.storage')}</div></div></div>
        <div class="card-b"><p class="prose" style="font-size:13.5px">${tr('ui.each_audit_record_is_written_once_anyone_w')}</p></div>
      </section>
    </div>
  </div>
  ${foot()}`;
}

/* ============================================================
   06 — POLICY & LIMITS
   ============================================================ */
/* Concentration: the table only when a class is above the cap; otherwise one sentence says it. */
function concentrationCard(){
  const vp = DB.validationPolicy, conc = DB.concentration || [], over = conc.filter(c=>c.status==='breach');
  const top = [...conc].sort((a,b)=>b.observed-a.observed)[0];
  const head = `<div class="card-h"><div><div class="card-t">${tr('ui.concentration')}</div><div class="card-s">${tr('ui.cap_per_asset_class_x', {x:FMT.one(vp.concentrationCapPct)})}</div></div></div>`;
  if(!over.length) return `<section class="card c6" id="conc"><div class="card-h"><div><div class="card-t">${tr('ui.concentration')}</div></div></div><div class="card-b"><p class="prose" data-conc-said>${esc(tr('ui.every_class_is_below_the_cap_of_x', {x:FMT.one(vp.concentrationCapPct)}) + (top ? ' ' + tr('ui.highest_x_y', {x:top.holder, y:pct(top.observed)}) : ''))}</p></div></section>`;
  return `<section class="card c6" id="conc">${head}
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>${tr('ui.asset_class')}</th><th class="num">${tr('ui.observed')}</th><th>${tr('ui.status')}</th></tr></thead>
        <tbody>${conc.map(c=>`<tr>
          <td>${esc(c.holder)}</td>
          <td class="num ${c.status==='breach'?'t-crit':''}">${pct(c.observed)}</td>
          <td>${capTag(c.status==='breach')}</td></tr>`).join('')}
        </tbody></table></div>
    </section>`;
}
function renderPolicy(){
  const vp = DB.validationPolicy;
  const liqSame = common(DB.liquidity, l=>l.status, CALM.cash);
  const mv = DB.policy.map(p=>p.marketValue).filter(v=>v!=null), col = FMT.column(mv, null), cashCol = FMT.column(DB.liquidity.flatMap(l=>[l.projectedCash,l.floor]));
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>${tr('ui.reporting_period_period', {period:fmtPeriod()})}</span></div>
      <h1 class="title">${tr('ui.policy_and_limits')}</h1>
      <p class="lede">${tr('ui.limits_of_this_review_and_who_decides')}</p>
    </div>
  </div>
  <div class="grid">
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">${tr('ui.asset_class_ranges')}</div><div class="card-s">${tr('ui.watch_within_x_of_a_bound_bound_included', {x:FMT.points(vp.allocationWatchBufferPp).replace('+','')})}</div></div></div>
      <div class="scroll-x"><table class="tbl tight">
        <thead><tr><th>${tr('ui.asset_class')}</th><th class="num">${tr('ui.market_value')}<div class="sub">${esc(col.header)}</div></th><th class="num">${tr('ui.target')}</th><th class="num">${tr('ui.range')}</th><th class="num">${tr('ui.current')}</th><th class="num">${tr('ui.drift')}</th><th style="width:150px">${FMT.span(0, allocDomain())}</th><th>${tr('ui.status')}</th></tr></thead>
        <tbody>${DB.policy.map(p=>`<tr>
          <td class="nw">${esc(p.asset)}</td><td class="num mut3">${p.marketValue!=null?esc(col.cell(p.marketValue)):'—'}</td>
          <td class="num mut3">${pct(p.target)}</td><td class="num mut3">${FMT.span(p.min,p.max)}</td>
          <td class="num">${pct(p.current)}</td>
          <td class="num ${p.status==='BREACH'?'t-crit':p.status==='WATCH'?'t-warn':'mut3'}">${pp(p.drift)}</td>
          <td>${rangebar(p)}</td><td>${p.status==='OK' ? bandTag(p) : `<span class="sa">${bandTag(p)}${rowAct('ALLOC-'+slugOf(p.asset), 'allocation', p.asset)}</span>`}</td></tr>`).join('')}
        </tbody></table></div>
    </section>
    ${concentrationCard()}
    <section class="card c6">
      <div class="card-h"><div><div class="card-t">${tr('ui.liquidity')}</div><div class="card-s">${tr('ui.cash_floor_floor', {floor:esc(money(vp.liquidityFloor))})}${liqSame.value!==undefined?'. '+sharedLine([{ text: label(liqSame.value), all: liqSame.all }]):''}</div></div></div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>${tr('ui.date')}</th><th class="num">${tr('ui.projected_cash')}<div class="sub">${esc(cashCol.header)}</div></th>${liqSame.all&&!liqProvisional()?'':`<th>${tr('ui.status')}</th>`}</tr></thead>
        <tbody>${DB.liquidity.map(l=>`<tr><td class="nw">${FMT.dayTable(l.period)}</td>
            <td class="num ${l.status==='CONSTRAINT'?'t-crit':''}">${esc(cashCol.cell(l.projectedCash))}</td>
            ${liqSame.all&&!liqProvisional()?'':`<td>${!differs(liqSame, l.status)?'':l.status==='CONSTRAINT'?`<span class="sa">${stTag(l.status)}${rowAct('LIQ-'+l.period, 'liquidity')}</span>`:stTag(l.status)}${liqProvisional()?' '+badge(tr('ui.provisional'),'warn',false):''}</td>`}</tr>`).join('')}
        </tbody></table></div>
    </section>
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">${tr('ui.who_decides')}</div></div></div>
      <div class="auth" style="border-top:none">
        ${[...new Set(DB.reviewQueue.map(r=>ownerName(r.owner, findingOf(r))))].map(o=>`<div><div class="w">${esc(o)}</div><div class="d">${DB.reviewQueue.filter(r=>ownerName(r.owner, findingOf(r))===o).map(r=>esc(itemLabel(r))).join('; ')}</div></div>`).join('')}
      </div>
    </section>
  </div>
  ${foot()}`;
}

/* Portfolio workspaces (docs/CLARITY.md). Each answers one question from the governed export; nothing is recomputed.
   A compliant state shared by most rows is said once above the list; an alert stays on its row with its button; the
   detail opens in the side panel. */
function monitorHead(title, lede, sources) {
  const failed = V.failingFiles.filter(f => sources.includes(f));
  return `<div class="head"><div>
    <div class="eyebrow">${sourceLine()}<span>${tr('ui.reporting_period_period', {period:fmtPeriod()})}</span></div>
    <h1 class="title">${tr(title)}</h1><p class="lede">${tr(lede)}</p>
    </div></div>
    ${failed.length ? `<div class="card monitor-block" role="alert"><div class="card-b"><span class="sa">
      ${badge(tr('ui.provisional'),'warn')}<span>${esc(tr('ui.fix_x',{x:failed.join(', ')}))}</span>
      <button class="btn sm" data-goto="data">${tr('ui.open_data_checks')}</button></span>
    </div></div>` : ''}`;
}
const emptyRow = (cols, key) => `<tr><td colspan="${cols}" class="mut3" data-monitor-empty>${tr(key)}</td></tr>`;

/* Allocation: which classes are outside or near their range? */
function renderAllocationMonitor() {
  const vp = DB.validationPolicy, st = common(DB.policy, p=>p.status, CALM.band), r = DB.reporting;
  const over = (DB.concentration||[]).filter(c=>c.status==='breach'), top = [...(DB.concentration||[])].sort((a,b)=>b.observed-a.observed)[0];
  const said = sharedLine([st.value !== undefined && { text: bandWord(st.value), all: st.all }]);
  const capSaid = over.length ? trn('ui.1_class_above_the_cap_n_classes_above_the_cap', over.length, {cap:FMT.one(vp.concentrationCapPct)})
    : tr('ui.every_class_is_below_the_cap_of_x', {x:FMT.one(vp.concentrationCapPct)}) + (top ? ' ' + tr('ui.highest_x_y', {x:top.holder, y:pct(top.observed)}) : '');
  const mv = r.totalMarketValue == null ? '' : tr('ui.monitor_market_value_x', {x:FMT.money(r.totalMarketValue,null)}) + ' ';
  return `${monitorHead('ui.allocation','ui.monitor_allocation_scope',['portfolio.csv','policy.csv'])}
  <div class="grid"><section class="card c12 monitor-alloc" id="alloc">
    <div class="card-h"><div><div class="card-t">${tr('ui.allocation_against_policy')}</div><div class="card-s">${esc(mv)}${said}${said?'. ':''}${esc(capSaid)}</div></div>
      <button class="btn ghost sm" data-panel="allocation">${tr('ui.details')}</button></div>
    <div class="scroll-x"><table class="tbl tight alloc">
      <thead><tr><th>${tr('ui.asset_class')}</th><th>${tr('ui.range')}</th>${st.all?'':`<th>${tr('ui.status')}</th>`}</tr></thead>
      <tbody>${DB.policy.map(p=>`<tr data-asset="${esc(p.asset)}" data-monitor-asset="${esc(p.asset)}">
        <td class="nw">${esc(p.asset)}<div class="sub">${pct(p.current)} · <span class="${p.status==='BREACH'?'t-crit':p.status==='WATCH'?'t-warn':''}">${pp(p.drift)}</span>${p.marketValue==null?'':` · ${esc(FMT.money(p.marketValue,null))}`}</div></td>
        <td class="rbc">${rangebar(p)}<div class="rb-scale"><span>${FMT.one(p.min)}</span><span>${FMT.one(p.max)}</span></div></td>
        ${st.all?'':`<td>${!differs(st, p.status)?'':p.status==='OK'?bandTag(p):`<span class="sa">${bandTag(p)}${rowAct('ALLOC-'+slugOf(p.asset),'allocation',p.asset)}</span>`}</td>`}</tr>`).join('') || emptyRow(3,'ui.monitor_no_rows')}
      </tbody></table></div>
  </section></div>${foot()}`;
}

/* Liquidity: does cash stay above the floor, and on which dates or scenarios does it not? */
function renderLiquidityMonitor() {
  const F = facts();
  const rows = DB.liquidity.map(l=>({ key:'period', at:l.period, name:tr('date.projected',{date:FMT.dayYear(l.period)}), alert:l.status==='CONSTRAINT',
      act: () => rowAct('LIQ-'+l.period,'liquidity') }))
    .concat(F.stress.map(s=>({ key:'scenario', at:s.name, name:scenName(s.name), sub:scenLabel(s), alert:!!s.firstBreach,
      act: () => `<button class="btn ghost sm" data-panel="liquidity">${tr('ui.see')}</button>` })));
  const st = common(rows, x=>x.alert ? 'CONSTRAINT' : 'OK', CALM.cash);
  const said = sharedLine([st.value !== undefined && { text: label('OK'), all: st.all }]);
  return `${monitorHead('ui.liquidity_outlook','ui.monitor_liquidity_scope',['portfolio.csv','liquidity.csv'])}
  <div class="grid">${liquidityCard().replace('class="card c6" id="liq"','class="card c12 monitor-chart" id="liq"').replace(`<div class="card-t">${tr('ui.liquidity_outlook')}</div>`,`<div class="card-t">${tr('ui.projected_cash')}</div>`)}
    <section class="card c12" id="liquidity-monitor">
      <div class="card-h"><div><div class="card-t">${tr('ui.monitor_dates_and_scenarios')}</div>${said?`<div class="card-s">${said}</div>`:''}</div></div>
      <div class="scroll-x"><table class="tbl tight">
        <thead><tr><th>${tr('ui.monitor_date_or_scenario')}</th>${st.all?'':`<th>${tr('ui.status')}</th>`}</tr></thead>
        <tbody>${rows.map(x=>`<tr data-monitor-${x.key}="${esc(x.at)}"><td>${esc(x.name)}${x.sub?`<div class="sub">${esc(x.sub)}</div>`:''}</td>
          ${st.all?'':`<td>${!differs(st, x.alert?'CONSTRAINT':'OK')?'':x.alert?`<span class="sa">${stTag('CONSTRAINT')}${x.act()}</span>`:stTag('OK')}</td>`}</tr>`).join('') || emptyRow(2,'ui.monitor_no_rows')}
        </tbody></table></div>
    </section></div>${foot()}`;
}

/* Managers and compliance: which findings of this domain are open, who owns them, by when? */
function renderFindingMonitor(category, title, lede, source) {
  const list = DB.exceptions.filter(e=>e.category===category), isManager = category==='Manager Oversight';
  const st = common(list, e=>e.status, CALM.finding), nOpen = list.filter(e=>OPEN_STATES.includes(e.status)).length;
  const said = sharedLine([st.value !== undefined && { text: label(st.value), all: st.all }]);
  return `${monitorHead(title,lede,[source])}
  <div class="grid"><section class="card c12" id="finding-monitor">
    <div class="card-h"><div><div class="card-t">${trn('ui.no_open_finding_1_open_finding_n_open_find',nOpen)}</div>${said?`<div class="card-s">${said}</div>`:''}</div></div>
    <div class="scroll-x"><table class="tbl tight">
      <thead><tr><th>${tr('ui.finding')}</th><th>${tr('ui.status')}</th></tr></thead>
      <tbody>${list.map(e=>{ const open = OPEN_STATES.includes(e.status);
        return `<tr data-monitor-finding="${esc(e.id)}"><td>${esc(isManager?rowName(e):excTitle(e))}<div class="sub">${esc(ownerName(e.owner,e))} · ${tr('ui.monitor_due_x',{x:FMT.dayTable(e.timeline?.reviewDue)})}</div></td>
        <td><span class="sa">${open||differs(st,e.status)?stTag(e.status):''}${open?sevTag(e.severity):''}${provTag(e)}<button class="btn ghost sm" data-panel="finding" data-panel-at="${esc(e.id)}">${tr('ui.see')}</button></span></td></tr>`; }).join('') || emptyRow(2,'ui.no_findings_in_this_review')}
      </tbody></table></div>
  </section></div>${foot()}`;
}
function renderManagerMonitor() {
  return renderFindingMonitor('Manager Oversight','ui.manager_oversight','ui.monitor_managers_scope','managers.csv');
}
function renderComplianceMonitor() {
  return renderFindingMonitor('Compliance','ui.compliance_register','ui.monitor_compliance_scope','compliance.csv');
}

/* ============================================================
   COMMAND PALETTE
   ============================================================ */
const PAL = { items:[], idx:0 };
function palIndex(){
  const name = { pages:tr('ui.pages'), actions:tr('ui.actions'), findings:tr('ui.findings'), decisions:tr('ui.decision_requests'), sections:tr('ui.committee_briefing') };
  return [
    ...[...NAV(), [tr('ui.details'), DETAIL_PAGES()]].flatMap(([g,items])=>items.map(([k,l])=>({g:name.pages, t:l, s:g, act:()=>goto(k)}))),
    {g:name.actions, t:tr('ui.open_guide'), s:'', act:()=>{ overlaysClose(); tourOpen(0); }},
    {g:name.actions, t:tr('ui.new_review'), s:'', act:()=>startOver()},
    {g:name.actions, t:tr('ui.open_a_saved_review'), s:'', act:()=>{ overlaysClose(); DEMO ? demoRefuse() : $('#file-in').click(); }},
    ...DB.exceptions.map(e=>({g:name.findings, t:excTitle(e), s:catName(e.category), k:e.id+' '+e.rule+' '+ownerName(e.owner,e)+' '+quotesOf(e).map(x=>x[1]).join(' '), act:()=>goto('exceptions', e.id)})),
    ...DB.reviewQueue.map(r=>({g:name.decisions, t:itemLabel(r), s:ownerName(r.owner, findingOf(r)), k:r.id, act:()=>goto('exceptions', r.linked)})),
    ...DB.runs.map(r=>({g:tr('ui.audit_record'), t:`${label(r.status)}, ${FMT.moment(r.started)}`, s:tr('ui.details'), k:r.id+' '+r.status, act:()=>{ RUN_STATE.sel=r.id; goto('runs'); }})),
    ...BRIEF_SECTIONS().map(([id,l],i)=>({g:name.sections, t:`${i+1}. ${l}`, s:'', act:()=>gotoSection(id), deep:true}))
  ];
}
function palRender(){
  const q = $('#pal-input').value.trim().toLowerCase();
  const all = palIndex();
  PAL.items = (q ? all.filter(i=>(i.t+' '+i.s+' '+(i.k||'')).toLowerCase().includes(q)) : all.filter(i=>!i.deep)).slice(0,26);
  PAL.idx = Math.min(PAL.idx, Math.max(PAL.items.length-1,0));
  let last = '', html = '';
  PAL.items.forEach((it,i)=>{
    if(it.g!==last){ html += `<div class="pg">${it.g}</div>`; last = it.g; }
    html += `<button class="po ${i===PAL.idx?'on':''}" data-pi="${i}" role="option" aria-selected="${i===PAL.idx}"><span>${esc(it.t)}</span><span class="s">${esc(it.s)}</span></button>`;
  });
  $('#pal-results').innerHTML = html || `<div class="empty">${tr('ui.no_result')}</div>`;
  $('#pal-results .po.on')?.scrollIntoView({block:'nearest'});
}

/* ============================================================
   OVERLAYS & MOBILE NAV
   ============================================================ */
let lastFocus = null;
function openOverlay(sel){ document.body.classList.add('locked'); lastFocus = document.activeElement; $('#scrim').classList.add('open'); $(sel).classList.add('open'); }
function palOpen(){ openOverlay('#palette'); $('#pal-input').value=''; PAL.idx=0; palRender(); $('#pal-input').focus(); }
function navOpen(){ document.body.classList.add('locked'); lastFocus = document.activeElement; $('#side').classList.add('open'); $('#scrim').classList.add('open'); $('#menu-btn').setAttribute('aria-expanded','true'); $('#side .nav-item.active')?.focus(); }
function overlaysClose(){
  const wasOpen = document.querySelector('.palette.open,.sheet.open,.side.open');
  ['#scrim','#palette','#sheet','#err-sheet','#details','#panel','#side'].forEach(s=>$(s).classList.remove('open')); document.body.classList.remove('locked');
  $('#menu-btn').setAttribute('aria-expanded','false'); $('#details-btn').setAttribute('aria-expanded','false');
  if(wasOpen && lastFocus && document.contains(lastFocus)) lastFocus.focus();
}
const anyOverlay = () => !!document.querySelector('.palette.open,.sheet.open,.side.open,#tour.open');
const palIsOpen = () => $('#palette').classList.contains('open');

/* ============================================================
   ROUTER
   ============================================================ */
const ROUTES = { overview:renderOverview, exceptions:renderExceptions, briefing:renderBriefing, data:renderData, checks:renderChecks, runs:renderRuns, policy:renderPolicy, system:renderSystem, allocation:renderAllocationMonitor, liquidity:renderLiquidityMonitor, managers:renderManagerMonitor, compliance:renderComplianceMonitor };
let currentRoute = ROUTES[location.hash.slice(1)] ? location.hash.slice(1) : 'overview';

function resetState(){
  Object.assign(EXC_STATE, { q:'', sev:'ALL', cat:'ALL', status:'ALL', sel:null });
  RUN_STATE.sel = null;
}
function render(){
  document.body.classList.toggle('is-setup', MODE==='setup');
  if(setupWaiting()){ setupShell(); $('#page').innerHTML = loadingHtml(); moScroll(); return; }
  if(MODE==='setup'){ setupShell(); $('#page').innerHTML = renderSetup(); wireSetup(); moAfterRender(); integrityBar(); return; }
  validate();
  decisionsEnsure();
  analystEnsure();
  $('#page').innerHTML = ROUTES[currentRoute]();
  moNavBefore();
  renderShell();
  moNavAfter();
  wireToc();
  wireDrop();
  smAfterRender();
  guideAfterRender(currentRoute);
  moAfterRender();
  integrityBar();
}
/* The language changes words and formats only: no figure, no route, no draft text is lost. */
function setLang(lang){
  if(lang === LANG) return;
  LANG = lang; store.set('cio.lang', lang);
  EXC_STATE.q = ''; AN.results = {}; LC.hidden.clear(); SETUP.error = null; SETUP.notShown = null;
  applyStatic(); setupLang(); render();
  if(TOUR.open) tourRender();
  if($('#details').classList.contains('open')) renderDetails();
  if($('#panel').classList.contains('open')) panelRender();
  if(palIsOpen()) palRender();
}
function applyStatic(){
  document.documentElement.lang = LANG;
  document.querySelectorAll('[data-i18n]').forEach(e => { e.textContent = tr(e.dataset.i18n); });
  document.querySelectorAll('[data-i18n-label]').forEach(e => e.setAttribute('aria-label', tr(e.dataset.i18nLabel)));
  document.querySelectorAll('[data-i18n-ph]').forEach(e => { e.placeholder = tr(e.dataset.i18nPh); });
  document.querySelectorAll('[data-lang]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.lang === LANG)));
}
function goto(route, excId){
  overlaysClose();
  if(excId){ Object.assign(EXC_STATE, { sel:excId, q:'', sev:'ALL', cat:'ALL', status:'ALL' }); }
  const changed = route !== currentRoute, first = !MO.arrived;
  const way = moWay(currentRoute, route);
  if(changed && !MO.popping) moRemember();
  currentRoute = route;
  render();
  moMain().scrollTo({ top:0, behavior:'instant' });
  moCards();
  moEnter(first ? 'first' : changed ? way : null); MO.arrived = true;
  if(changed && !MO.popping) moPush(route);
  if(!MO.popping) moRemember();
  moScroll();
  if(excId) document.querySelector(`[data-exc="${CSS.escape(excId)}"]`)?.scrollIntoView({block:'nearest'});
  $('#main').focus({preventScroll:true});
}
function gotoSection(id){
  if(currentRoute!=='briefing') goto('briefing'); else overlaysClose();
  moEnter(null);
  requestAnimationFrame(()=>document.getElementById(id)?.scrollIntoView({behavior:moBehavior(), block:'start'}));
}
window.addEventListener('hashchange', ()=>{ const r = location.hash.slice(1); if(ROUTES[r] && r!==currentRoute) goto(r); });

function wireDrop(){
  const d = $('#drop'); if(!d) return;
  ['dragenter','dragover'].forEach(ev=>d.addEventListener(ev, e=>{ e.preventDefault(); d.classList.add('over'); }));
  ['dragleave','drop'].forEach(ev=>d.addEventListener(ev, e=>{ e.preventDefault(); d.classList.remove('over'); }));
  d.addEventListener('drop', e=>loadFile(e.dataTransfer.files[0]));
  d.addEventListener('keydown', e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); $('#file-in').click(); } });
}
$('#file-in').addEventListener('change', e=>{ loadFile(e.target.files[0]); e.target.value=''; });

/* ============================================================
   INTERACTIONS
   ============================================================ */
document.addEventListener('click', e=>{
  const t = e.target;
  const lg = t.closest('[data-lang]');        if(lg){ setLang(lg.dataset.lang); return; }
  const pi = t.closest('[data-pi]');          if(pi){ PAL.items[+pi.dataset.pi]?.act(); return; }
  if(t.closest('#scrim') || t.closest('#sheet-close') || t.closest('[data-close]') || t.closest('#details-close')){ overlaysClose(); return; }
  if(t.closest('#menu-btn')){ navOpen(); return; }
  if(t.closest('#open-palette')){ palOpen(); return; }
  if(t.closest('[data-load]')){ DEMO ? demoRefuse() : $('#file-in').click(); return; }
  if(t.closest('[data-revert]')){ revertBundled(); return; }
  if(t.closest('[data-copy-contract]')){ copyText(contractTemplate(), tr('ui.copy_example')); return; }
  const nav = t.closest('[data-nav]');        if(nav){ goto(nav.dataset.nav); return; }
  const gs = t.closest('[data-scroll-to]');   if(gs){ e.preventDefault(); gotoSection(gs.dataset.scrollTo); return; }
  const gid = t.closest('[data-scroll-to-id]'); if(gid){ e.preventDefault(); goto(gid.dataset.goto); requestAnimationFrame(()=>document.getElementById(gid.dataset.scrollToId)?.scrollIntoView({block:'start'})); return; }
  const g = t.closest('[data-goto]');         if(g){ e.preventDefault(); goto(g.dataset.goto); return; }
  const ge = t.closest('[data-goto-exc]');    if(ge){ e.preventDefault(); goto('exceptions', ge.dataset.gotoExc); return; }
  const gr = t.closest('[data-goto-run]');    if(gr){ e.preventDefault(); RUN_STATE.sel = gr.dataset.gotoRun; goto('runs'); return; }
  const exc = t.closest('[data-exc]');        if(exc){ EXC_STATE.sel = exc.dataset.exc; refreshExceptions(); moDetail(); moSaveSoon(); return; }
  const run = t.closest('[data-run]');        if(run){ RUN_STATE.sel = run.dataset.run; render(); return; }
  const cp = t.closest('[data-copy]');        if(cp){ copyText(cp.dataset.copy, cp.dataset.copyWhat); return; }
  const cj = t.closest('[data-copy-json]');
  if(cj){
    const s = DB.exceptions.find(x=>x.id===cj.dataset.copyJson);
    copyText(JSON.stringify({exception_id:s.id, category:s.category, severity:s.severity, status:s.status, rule:s.rule, provisional_by:provisionalBy(s), facts:s.facts}, null, 2), 'JSON');
    return;
  }
  if(t.closest('#f-toggle')){ EXC_STATE.filters = !EXC_STATE.filters; $('#f-more').hidden = !EXC_STATE.filters; $('#f-toggle').setAttribute('aria-expanded', String(EXC_STATE.filters)); if(EXC_STATE.filters) $('#f-more button, #f-more select')?.focus(); return; }
  const fs = t.closest('[data-fsev]');        if(fs){ EXC_STATE.sev = fs.dataset.fsev; refreshExceptions(); return; }
  if(t.closest('[data-reset]')){ Object.assign(EXC_STATE,{q:'',sev:'ALL',cat:'ALL',status:'ALL'}); render(); return; }
  const sc = t.closest('[data-scroll]');
  if(sc){ e.preventDefault(); moEnter(null); document.getElementById(sc.dataset.scroll)?.scrollIntoView({behavior:moBehavior(), block:'start'}); return; }
  if(t.closest('#export-md')){
    $('#sheet-text').value = briefingMarkdown();
    openOverlay('#sheet'); $('#sheet-text').focus(); $('#sheet-text').setSelectionRange(0,0);
    return;
  }
  if(t.closest('#sheet-copy')){ copyText($('#sheet-text').value, tr('ui.committee_briefing')); return; }
});
document.addEventListener('change', e=>{
  if(e.target.id==='f-cat'){ EXC_STATE.cat = e.target.value; refreshExceptions(); }
  if(e.target.id==='f-st'){ EXC_STATE.status = e.target.value; refreshExceptions(); }
  if(e.target.id==='f-sort'){ EXC_STATE.sort = e.target.value; refreshExceptions(); }
});
document.addEventListener('input', e=>{
  if(e.target.id==='exc-search'){ EXC_STATE.q = e.target.value; refreshExceptions(); }
  if(e.target.id==='pal-input'){ PAL.idx = 0; palRender(); }
});
document.addEventListener('keydown', e=>{
  const typing = ['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName);
  if((e.metaKey||e.ctrlKey) && e.key.toLowerCase()==='k'){ e.preventDefault(); palIsOpen() ? overlaysClose() : palOpen(); return; }
  if(e.key==='Escape'){ if(anyOverlay()) overlaysClose(); return; }
  if(palIsOpen()){
    if(e.key==='ArrowDown'){ e.preventDefault(); PAL.idx = Math.min(PAL.idx+1, PAL.items.length-1); palRender(); }
    if(e.key==='ArrowUp'){ e.preventDefault(); PAL.idx = Math.max(PAL.idx-1, 0); palRender(); }
    if(e.key==='Enter'){ e.preventDefault(); PAL.items[PAL.idx]?.act(); }
    return;
  }
  if(anyOverlay() || currentRoute!=='exceptions' || e.defaultPrevented) return;
  if(e.key==='/' && !typing){ e.preventDefault(); $('#exc-search')?.focus(); return; }
  if((e.key==='ArrowDown'||e.key==='ArrowUp') && !typing){
    e.preventDefault();
    const list = filteredExceptions(); if(!list.length) return;
    let i = list.findIndex(x=>x.id===EXC_STATE.sel);
    i = e.key==='ArrowDown' ? Math.min(i+1, list.length-1) : Math.max(i-1, 0);
    EXC_STATE.sel = list[i].id; refreshExceptions();
    document.querySelector(`[data-exc="${CSS.escape(EXC_STATE.sel)}"]`)?.scrollIntoView({block:'nearest'});
  }
});
document.addEventListener('dragover', e=>e.preventDefault());
document.addEventListener('drop', e=>{ if(!e.target.closest('#drop')){ e.preventDefault(); if(e.dataTransfer.files[0]) loadFile(e.dataTransfer.files[0]); } });

applyStatic();
render();
if(MODE==='app'){ moEnter('first'); MO.arrived = true; moRemember(); }
moBoot();
setupProbe();
