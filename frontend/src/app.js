
/* ============================================================
   DATA SOURCE
   The page shows one run output (contract v2, produced by src/cio_agent/export.py).
   BUNDLED is a real engine run on data/sample, embedded at build time by scripts/build_frontend.py.
   Every status on screen is either (a) computed by the engine and labelled as such, or
   (b) re-checked here by validate() and labelled as computed in the browser.
   ============================================================ */
let DB = JSON.parse(JSON.stringify(BUNDLED));
let SOURCE = { kind:'bundled', name:'Bundled sample run (data/sample)', bytes:null, sha256:null, loadedAt:null };

/* ============================================================
   HELPERS
   ============================================================ */
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const SEV_TONE = {CRITICAL:'crit',HIGH:'warn',MEDIUM:'info',LOW:''};
const ST_TONE = {OPEN:'',INVESTIGATING:'warn',ACKNOWLEDGED:'warn',PROPOSED:'info',VALID:'ok',VERIFIED:'ok',STALE:'warn',PARTIAL:'warn',INVALID:'crit',
  DRAFT_CREATED:'ok',VALIDATED_ONLY:'info',DRAFT_UNAPPROVED:'crit',BLOCKED_DATA_QUALITY:'crit',BUNDLED_SAMPLE:'warn',IMPORTED_UNVERIFIED:'info',
  BREACH:'crit',WATCH:'warn',OK:'ok',CONSTRAINT:'crit',EXEMPT:''};
const LABELS = {DRAFT_UNAPPROVED:'Draft · unapproved',BLOCKED_DATA_QUALITY:'Blocked · data quality',BUNDLED_SAMPLE:'Bundled sample run',
  IMPORTED_UNVERIFIED:'Imported · provenance unverified',DRAFT_CREATED:'Draft created',VALIDATED_ONLY:'Validated only'};
const label = s => LABELS[s] || (String(s).charAt(0) + String(s).slice(1).toLowerCase()).replace(/_/g,' ');
const tag = (s, tone, dot=true) => `<span class="tag ${tone??''}">${dot?`<span class="dot ${tone||'hollow'}"></span>`:''}${esc(label(s))}</span>`;
const sevTag = s => s==null ? '<span class="tag" title="The engine does not assign severity; the committee does"><span class="dot hollow"></span>Severity pending</span>' : tag(s, SEV_TONE[s]);
const stTag  = s => tag(s, ST_TONE[s] ?? '');
const pp = v => (v>0?'+':v<0?'−':'') + Math.abs(v).toFixed(2) + ' pp';
const pct = v => `${(+v).toFixed(2)}%`;
const money = n => `${Math.round(n).toLocaleString('en-US')} ${DB.reporting.currency}`;
const moneyM = n => `${(n/1e6).toFixed(2)}M`;
const amount = n => Math.round(n).toLocaleString('en-US');
const scenLabel = st => [st.outflowMultiplier!==1?`outflows ×${st.outflowMultiplier}`:null, st.inflowHaircutPct?`inflows −${st.inflowHaircutPct}%`:null].filter(Boolean).join(' · ') || 'flows unchanged';
const short = h => h && h.length > 20 ? h.slice(0,8) + '…' + h.slice(-4) : h;
const plural = (n, one, many) => `${n} ${n===1?one:(many||one+'s')}`;
const OPEN_STATES = ['OPEN','INVESTIGATING'];

const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function parseD(s){
  let m = String(s).match(/(\d{1,2}) (\w{3}) (\d{4})/); if(m) return Date.UTC(+m[3], MONTHS.indexOf(m[2]), +m[1]);
  m = String(s).match(/(\d{4})-(\d{2})-(\d{2})/);       if(m) return Date.UTC(+m[1], +m[2]-1, +m[3]);
  return null;
}
const asOf = () => parseD(DB.reporting.asOf);
const daysAfterCutoff = s => { const d = parseD(s); return d==null ? null : Math.round((d-asOf())/864e5); };
const fmtDay = s => { const d = parseD(s); if(d==null) return s ?? '—'; const x = new Date(d); return `${x.getUTCDate()} ${MONTHS[x.getUTCMonth()]}`; };
const fmtPeriod = () => { const [a,b] = DB.reporting.period.split(/ to | – /); const A=parseD(a), B=parseD(b); if(A==null||B==null) return DB.reporting.period; const x=new Date(A), y=new Date(B); return `${x.getUTCDate()}–${y.getUTCDate()} ${MONTHS[y.getUTCMonth()]} ${y.getUTCFullYear()}`; };
const fmtH = h => h==null ? '—' : h < 72 ? `${(Math.round(h*10)/10)}h` : `${Math.round(h)}h (${(h/24).toFixed(1)}d)`;

function toast(msg){
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(t._h); t._h = setTimeout(()=>t.classList.remove('show'), 2600);
}
function copyText(txt, what){
  const fail = () => toast('The browser blocked copying. Select the text and copy it manually.');
  try{ navigator.clipboard.writeText(txt).then(()=>toast(`Copied ${what || txt.slice(0,32)}`)).catch(fail); }catch(_){ fail(); }
}

/* ============================================================
   VALIDATION — re-checked in the browser, same rules and IDs as contract/validate_contract.py
   ============================================================ */
let V = null;
function validate(){
  const checks = checkInputs(DB);                       /* contract_rules.js, same as validate_contract.check_inputs */
  const failing = checks.filter(c=>['STALE','PARTIAL','INVALID'].includes(c.computed));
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
const failText = c => c.ageIssue ? c.ageIssue
  : c.hashed==='FAIL' ? 'not matched to its declared SHA-256 by the engine'
  : c.schema==='FAIL' ? 'flagged with an invalid schema'
  : c.computed==='STALE' ? `${fmtH(c.ageH)} old at cutoff against a ${DB.validationPolicy.freshnessMaxH}h limit`
  : c.computed==='PARTIAL' ? `${c.pct}% complete` : 'failing validation';
const VSTATE_TEXT = {
  BLOCKED_DATA_QUALITY: () => `${plural(V.failing.length,'input')} fail validation. Findings stay visible for investigation; nothing may be presented as verified.`,
  BUNDLED_SAMPLE:       () => 'A real engine run on the synthetic sample, embedded when the page was built. Re-run the engine to reproduce it.',
  IMPORTED_UNVERIFIED:  () => 'Imported result: structurally validated, provenance not independently verified.'
};

async function sha256Hex(buf){
  if(!(window.crypto && crypto.subtle)) return null;
  const h = await crypto.subtle.digest('SHA-256', buf);
  return [...new Uint8Array(h)].map(b=>b.toString(16).padStart(2,'0')).join('');
}
async function loadFile(file){
  if(!file) return;
  if(file.size > 5*1024*1024){ showErrors(file.name, [{p:'$', m:`File is ${(file.size/1048576).toFixed(1)} MB; the limit is 5 MB`}]); return; }
  const buf = await file.arrayBuffer();
  let data;
  try{ data = JSON.parse(new TextDecoder().decode(buf)); }
  catch(err){ showErrors(file.name, [{p:'$', m:'Not valid JSON: ' + err.message}]); return; }
  const errs = checkSchema(data);
  if(errs.length){ showErrors(file.name, errs); return; }
  const prevDB = DB, prevSource = SOURCE; DB = data; SOURCE = {kind:'imported'};
  let hard = [];
  try{ const tmpV = validate(); hard = tmpV.contract.filter(c=>c.level==='error' && c.violations.length).flatMap(c=>c.violations.map(m=>({p:c.id, m:`${c.desc}: ${m}`}))); }
  catch(err){ hard = [{p:'$', m:'Invariant checks could not run: ' + err.message}]; }
  DB = prevDB; SOURCE = prevSource; validate();
  if(hard.length){ showErrors(file.name, hard); return; }
  DB = data;
  SOURCE = { kind:'imported', name:file.name, bytes:buf.byteLength, sha256: await sha256Hex(buf), loadedAt:new Date().toISOString().slice(0,19).replace('T',' ') + ' UTC' };
  MODE = 'app'; resetState();
  toast(`Imported ${file.name}: structurally valid, provenance unverified`);
  goto('data');
}
function revertBundled(){
  DB = JSON.parse(JSON.stringify(BUNDLED));
  SOURCE = { kind:'bundled', name:'Bundled sample run (data/sample)', bytes:null, sha256:null, loadedAt:null };
  resetState(); toast('Back on the bundled sample run'); render();
}
function showErrors(name, errs){
  $('#err-sub').textContent = `${name} · ${plural(errs.length,'problem')}`;
  $('#err-list').innerHTML = errs.slice(0,40).map(e=>`<div class="err-row"><span class="p">${esc(e.p)}</span><span>${esc(e.m)}</span></div>`).join('') + (errs.length>40?`<p class="note">${errs.length-40} more not shown.</p>`:'');
  openOverlay('#err-sheet');
}
const contractTemplate = () => JSON.stringify(BUNDLED, null, 2);

/* ============================================================
   CHART PRIMITIVES — allocation states come from the engine (p.status)
   ============================================================ */
const drift = p => ({ d: p.drift, breach: p.status==='BREACH', near: p.status==='WATCH' });
const allocDomain = () => Math.max(50, Math.ceil(Math.max(...DB.policy.map(p=>Math.max(p.max,p.current)))/10)*10);
function rangebar(p){
  const {breach, near} = drift(p), D = allocDomain(), at = v => (v/D*100).toFixed(2)+'%';
  return `<div class="rb ${breach?'breach':near?'near':''}" role="img" aria-label="Permitted band ${p.min}% to ${p.max}%, target ${p.target}%, current ${pct(p.current)}">
    <div class="band" style="left:${at(p.min)};width:${at(p.max-p.min)}"></div>
    <div class="tgt" style="left:${at(p.target)}"></div>
    <div class="cur" style="left:${at(p.current)}"></div>
  </div>`;
}
const bandTag = p => p.status==='BREACH' ? tag('Breach','crit') : p.status==='WATCH' ? tag('Watch','warn') : tag('Within','ok');
const provTag = e => { const f = provisionalBy(e); return f.length ? `<span class="tag warn" title="Depends on ${esc(f.join(', '))}, which fails validation"><span class="dot warn"></span>Provisional</span>` : ''; };

function clockTick(){ $('#clock').textContent = new Date().toTimeString().slice(0,5) + ' local'; }
setInterval(clockTick, 15000); clockTick();

/* ============================================================
   SHELL
   ============================================================ */
const ICONS = {
  overview:'<rect x="3" y="12" width="4" height="8" rx="1"/><rect x="10" y="7" width="4" height="13" rx="1"/><rect x="17" y="3" width="4" height="17" rx="1"/>',
  exceptions:'<path d="M12 3 2.5 19.5h19L12 3z" stroke-linejoin="round"/><path d="M12 10v4M12 17h.01"/>',
  policy:'<path d="M4 21V10M12 21V3M20 21v-7"/><path d="M2 21h20"/>',
  briefing:'<path d="M6 3h9l4 4v14H6z" stroke-linejoin="round"/><path d="M14 3v5h5M9 12h6M9 16h6"/>',
  data:'<ellipse cx="12" cy="5.5" rx="8" ry="2.8"/><path d="M4 5.5v6c0 1.6 3.6 2.8 8 2.8s8-1.2 8-2.8v-6M4 11.5v6c0 1.6 3.6 2.8 8 2.8s8-1.2 8-2.8v-6"/>',
  runs:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  system:'<path d="M12 3l8 4.5-8 4.5-8-4.5z"/><path d="M4 12l8 4.5 8-4.5"/><path d="M4 16.5l8 4.5 8-4.5"/>'
};
const icon = k => `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">${ICONS[k]}</svg>`;
const NAV = [
  ['Monitor', [['overview','Overview'],['exceptions','Exceptions'],['policy','Policy & limits']]],
  ['Report',  [['briefing','IC briefing']]],
  ['Evidence',[['data','Data quality'],['runs','Runs & audit'],['system','How it works']]]
];
const PAGE_NAME = Object.fromEntries(NAV.flatMap(([g,items])=>items.map(([k,l])=>[k,[g,l]])));

function renderShell(){
  const openCount = DB.exceptions.filter(e=>OPEN_STATES.includes(e.status)).length;
  $('#nav').innerHTML = (typeof reviewsNav==='function' ? reviewsNav() : '') + NAV.map(([g,items])=>`
    <div class="nav-group"><div class="nav-label">${g}</div>
      ${items.map(([k,l])=>`<button class="nav-item ${k===currentRoute?'active':''}" data-nav="${k}" aria-current="${k===currentRoute?'page':'false'}">
        ${icon(k)}<span>${esc(l)}</span>${k==='exceptions'?`<span class="count">${openCount}</span>`:k==='data'&&V.failing.length?`<span class="count t-crit">${V.failing.length}</span>`:''}
      </button>`).join('')}
    </div>`).join('');
  const [g,l] = PAGE_NAME[currentRoute];
  $('#crumbs').innerHTML = `<span>${g}</span><span>/</span><b>${esc(l)}</b>`;
  $('#ws-run').textContent = DB.reporting.runId;
  $('#ws-period').textContent = `${fmtPeriod()} · cutoff ${DB.reporting.cutoff.slice(11)}`;
  $('#sys').innerHTML = `
    <div class="vstate ${V.state==='BLOCKED_DATA_QUALITY'?'blocked':''}">
      <span class="a ${V.state==='BLOCKED_DATA_QUALITY'?'t-crit':V.state==='BUNDLED_SAMPLE'?'t-warn':'t-info'}">${V.state}</span>
      <span class="b">${V.state==='BLOCKED_DATA_QUALITY'?`Verification blocked by ${esc(V.failingFiles.join(', '))}`:V.state==='BUNDLED_SAMPLE'?'Engine run on synthetic sample data':SOURCE.kind==='local'?'Engine run on your files · source values unverified':'Structurally validated · provenance not verified'}</span>
    </div>
    <div class="sys"><span class="dot ${SOURCE.kind==='bundled'?'warn':'info'}"></span>${SOURCE.kind==='bundled'?'Synthetic sample data':SOURCE.kind==='local'?'Your files · processed on this computer':'Imported file · unattested'}</div>
    <div class="sys"><span class="dot"></span>${esc(DB.reporting.engineVersion.replace(/^.* v/,'Engine v'))}</div>
    ${SOURCE.kind==='local'&&SOURCE.folder?`<div class="sys" title="${esc(SOURCE.folder)}"><span class="dot ok"></span>Saved on this computer</div>`:''}
    ${SETUP.server?'':'<button class="sys-new" data-su-new>Start a new review</button>'}`;
  const chip = $('#src-chip');
  chip.className = 'src ' + (SOURCE.kind==='bundled'?'fixture':'');
  chip.innerHTML = `<span class="dot ${SOURCE.kind==='bundled'?'warn':'info'}"></span><span class="lbl">${SOURCE.kind==='bundled'?'Sample run':SOURCE.kind==='local'?'Your data':esc(SOURCE.name)}</span>`;
  chip.title = SOURCE.kind==='bundled' ? 'Showing the engine run on data/sample bundled with this page. Import another run output on the Data quality page.' : SOURCE.kind==='local' ? `Engine run on the files you added for ${SOURCE.name}; source values not independently verified` : `Imported ${SOURCE.name}: structurally validated, provenance not independently verified`;
}
const srcState = () => (V.state==='BUNDLED_SAMPLE' ? '' : stTag(V.state)) + sourceLine();
const foot = () => `<div class="foot">
  <span>Decision support only · no trade execution · no approval authority</span>
  <span class="pipe">${['Ingest','Validate','Rules','Exceptions','Review','Briefing','Audit'].map(s=>`<span>${s}</span>`).join('<i>→</i>')}</span>
</div>`;
const sourceLine = () => SOURCE.kind==='local'
  ? `<span class="tag info" title="Engine run on this computer on the files you added; source values not independently verified"><span class="dot info"></span>Your data · ${esc(SOURCE.name)}</span>`
  : SOURCE.kind==='bundled'
  ? `<span class="tag warn" title="Real engine run on synthetic data, bundled with the page"><span class="dot warn"></span>Sample run · synthetic data</span>`
  : `<span class="tag info" title="Structurally validated; provenance not independently verified"><span class="dot info"></span>Imported · ${esc(SOURCE.name)}</span>`;

/* ============================================================
   DERIVED FACTS (counts only; every figure comes from the run output)
   ============================================================ */
function facts(){
  const ex = DB.exceptions;
  const allocBreaches = DB.policy.filter(p=>p.status==='BREACH');
  const watch = DB.policy.filter(p=>p.status==='WATCH');
  const concBreaches = DB.policy.filter(p=>p.concentrationStatus==='BREACH');
  const constraints = DB.liquidity.filter(l=>l.status==='CONSTRAINT');
  const lowest = [...DB.liquidity].sort((a,b)=>a.projectedCash-b.projectedCash)[0];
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
function renderOverview(){
  const F = facts(), vp = DB.validationPolicy;
  const cleared = V.checks.length - V.failing.length;
  const parts = [];
  if(F.allocBreaches.length) parts.push(`${F.allocBreaches.map(p=>p.asset).join(', ')} outside ${F.allocBreaches.length===1?'its':'their'} permitted range`);
  if(F.concBreaches.length) parts.push(`${F.concBreaches.map(p=>p.asset).join(', ')} above the concentration cap`);
  if(F.constraints.length) parts.push(`projected cash below the ${moneyM(vp.liquidityFloor)} floor from ${fmtDay(F.constraints[0].period)}`);
  if(F.highCompliance.length) parts.push(plural(F.highCompliance.length, 'high-materiality compliance item'));
  const alarm = parts.length > 0;
  const sentence = alarm ? parts.join('; ') + '.' : 'No allocation breach, liquidity constraint or high-materiality compliance item in this run.';

  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>Reporting period ${fmtPeriod()}</span><span>·</span><span class="mono">${esc(DB.reporting.runId)}</span></div>
      <h1 class="title">Portfolio overview</h1>
      <p class="lede">${esc(DB.reporting.institution || '')}${DB.reporting.institution?' · ':''}where the portfolio stands against policy, what needs a decision, and how far the underlying data can be trusted.</p>
    </div>
    <div class="actions">
      <button class="btn ghost" data-tour-open>Take the guide</button>
      <button class="btn" data-goto="exceptions">Open exception register</button>
      <button class="btn primary" data-goto="briefing">Review IC briefing</button>
    </div>
  </div>

  <section class="summary" ${alarm?'role="alert"':''} style="${alarm?'':'border-left-color:var(--ok);background:none'}">
    <div>
      <div class="k" style="${alarm?'':'color:var(--ok)'}"><span class="dot ${alarm?'crit':'ok'}"></span>${alarm?'Requires Investment Committee review':'Within policy'}</div>
      <div class="s">${esc(sentence.charAt(0).toUpperCase()+sentence.slice(1))}</div>
      <p class="d">
        ${F.allocBreaches.map(p=>`${esc(p.asset)} is at <b>${pct(p.current)}</b> against a ${pct(p.min)} – ${pct(p.max)} range.`).join(' ')}
        ${F.constraints.length?`Projected cash falls to <b>${money(F.lowest.projectedCash)}</b> against a ${money(vp.liquidityFloor)} floor${F.liqExc?` (<a href="#" data-goto-exc="${esc(F.liqExc.id)}" class="mono">${esc(F.liqExc.id)}</a>)`:''}.`:''}
        ${F.worstStress?`Under the <b>${esc(F.worstStress.name)}</b> stress scenario, projected cash reaches <b>${money(F.worstStress.lowestCash)}</b>${F.worstStress.lowestCash<0?', below zero':''}.`:''}
        ${plural(DB.reviewQueue.length,'item')} proposed for human review; ${decProgress()?esc(decProgress()):'none approved'}.
        ${V.failing.length?`<b class="t-warn">Verification is blocked:</b> ${V.failing.map(c=>`<span class="mono">${esc(c.file)}</span> is ${esc(failText(c))}`).join('; ')}. Dependent findings are provisional.`:''}
      </p>
    </div>
    <div class="actions" style="flex-direction:column;align-items:stretch">
      ${F.ex.slice(0,2).map(e=>`<button class="btn sm" data-goto-exc="${esc(e.id)}">Inspect ${esc(e.id)}</button>`).join('')}
    </div>
  </section>

  ${decAlert()}
  ${renderPrep()}
  ${analystCard()}

  <div class="stats">
    <button class="stat" data-goto="exceptions"><span class="l"><span class="dot ${F.ex.length?'warn':'ok'}"></span>Open findings</span><span class="v">${F.ex.length}</span><span class="x">${F.highCompliance.length} high · ${F.unrated.length} severity pending</span></button>
    <button class="stat" data-goto="policy"><span class="l"><span class="dot ${F.allocBreaches.length?'crit':'ok'}"></span>Allocation breaches</span><span class="v">${F.allocBreaches.length}</span><span class="x">${F.watch.length} on watch · ${F.concBreaches.length} above cap</span></button>
    <button class="stat" ${F.liqExc?`data-goto-exc="${esc(F.liqExc.id)}"`:'data-goto="policy"'}><span class="l"><span class="dot ${F.constraints.length?'crit':'ok'}"></span>Lowest projected cash</span><span class="v">${moneyM(F.lowest.projectedCash)}</span><span class="x">Floor ${moneyM(vp.liquidityFloor)} ${esc(DB.reporting.currency)} · ${fmtDay(F.lowest.period)}${liqProvisional()?' · provisional':''}</span></button>
    <button class="stat" data-goto="data"><span class="l"><span class="dot ${V.failing.length?'crit':'ok'}"></span>Inputs passing validation</span><span class="v">${cleared}<span class="mut3" style="font-size:22px">/${V.checks.length}</span></span><span class="x">${V.failing.length?`${V.failing.length} fail · verification blocked`:'Re-checked in browser'}</span></button>
    <button class="stat" data-goto="briefing"><span class="l"><span class="dot info"></span>Decisions proposed</span><span class="v">${DB.reviewQueue.length}</span><span class="x" id="dec-progress">${decProgress()?esc(decProgress()):'0 approved'} · draft unapproved</span></button>
  </div>

  <div class="grid">
    <section class="card c7">
      <div class="card-h"><div><div class="card-t">Allocation against policy</div><div class="card-s">Bar shows the permitted band, tick the target, dot the current weight · status computed by the engine</div></div>
        <button class="btn ghost sm" data-goto="policy">Full policy</button></div>
      <div class="scroll-x"><table class="tbl tight">
        <thead><tr><th>Asset class</th><th class="num">Target</th><th class="num">Current</th><th class="num">Drift</th><th style="width:170px">Band · 0–${allocDomain()}%</th><th>Status</th></tr></thead>
        <tbody>${DB.policy.map(p=>`<tr data-asset="${esc(p.asset)}">
          <td class="nw">${esc(p.asset)}</td>
          <td class="num mut3">${pct(p.target)}</td>
          <td class="num" data-k="current">${pct(p.current)}</td>
          <td class="num ${p.status==='BREACH'?'t-crit':p.status==='WATCH'?'t-warn':'mut3'}">${pp(p.drift)}</td>
          <td>${rangebar(p)}<div class="rb-scale"><span>${p.min}%</span><span>${p.max}%</span></div></td>
          <td data-k="status">${bandTag(p)}</td></tr>`).join('')}
        </tbody></table></div>
    </section>

    <section class="card c5">
      <div class="card-h"><div><div class="card-t">Liquidity outlook</div><div class="card-s">Cumulative projected cash · line marks the ${money(vp.liquidityFloor)} floor</div></div>
        ${liqProvisional()?'<span class="tag warn"><span class="dot warn"></span>Provisional</span>':''}</div>
      <div class="card-b">${liqChart()}<div class="liq">
        ${DB.liquidity.map(l=>{ const bad = l.status==='CONSTRAINT', S = Math.max(vp.liquidityFloor*1.6, ...DB.liquidity.map(x=>x.projectedCash))*1.05; return `<div class="liq-row" data-period="${esc(l.period)}">
          <div class="top"><span class="h">${fmtDay(l.period)} · net ${l.netFlow>=0?'+':'−'}${moneyM(Math.abs(l.netFlow))}</span><span class="v ${bad?'t-crit':''}" data-k="projectedCash">${moneyM(l.projectedCash)}</span></div>
          <div class="liq-track" role="img" aria-label="${esc(l.period)} projected cash ${money(l.projectedCash)} against floor ${money(l.floor)}">
            <div class="liq-fill ${bad?'bad':''}" style="width:${Math.max(0,Math.min(l.projectedCash/S*100,100))}%"></div>
            <div class="liq-min" style="left:${l.floor/S*100}%"></div>
          </div>
          <div class="n">${esc(l.note||'')}${l.note?' · ':''}${bad?'below floor':'above floor'}</div></div>`;}).join('')}
      </div>
      ${F.stress.length?`<div class="card-s" style="margin:20px 0 4px">Stress scenarios · forecast flows scaled, same starting cash and floor</div>
      <table class="tbl tight" style="margin:0 -14px;width:calc(100% + 28px)"><thead><tr><th>Scenario</th><th class="num">Lowest cash</th><th class="num">Gap to floor</th></tr></thead><tbody>
      ${F.stress.map(st=>`<tr data-scenario="${esc(st.name)}"><td>${esc(st.name)}<div class="sub">${esc(scenLabel(st))}</div></td>
        <td class="num ${st.lowestCash<0?'t-crit':st.firstBreach?'t-warn':''}" data-k="lowestCash">${moneyM(st.lowestCash)}</td>
        <td class="num" data-k="fundingGap">${moneyM(st.fundingGap)}</td></tr>`).join('')}
      </tbody></table>`:''}
      <p class="note">Projected cash starts from the ${esc(DB.policy.find(p=>/cash/i.test(p.asset))?.asset||'cash')} market value; flows are forecasts, not settled cash.</p></div>
    </section>

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">Findings in engine order</div><div class="card-s">First ${Math.min(4,F.ex.length)} of ${F.ex.length} in the register</div></div>
        <button class="btn ghost sm" data-goto="exceptions">View all</button></div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>Finding</th><th class="num">Observed</th><th>Rating</th></tr></thead>
        <tbody>${F.ex.length?'':'<tr><td colspan="3" class="mut">No findings in this run.</td></tr>'}${F.ex.slice(0,4).map(e=>`
          <tr class="link" data-goto-exc="${esc(e.id)}">
            <td>${esc(e.title)}<div class="sub"><span class="mono">${esc(e.id)}</span> · ${esc(e.category)}${provisionalBy(e).length?' · <span class="t-warn">provisional</span>':''}</div></td>
            <td class="num">${esc(e.observed)}</td>
            <td>${sevTag(e.severity)}</td></tr>`).join('')}
        </tbody></table></div>
    </section>

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">Decision queue</div><div class="card-s">${decProgress()?`${esc(decProgress())} · decisions are recorded, never executed`:'Proposed only · nothing here is approved or executed'}</div></div>
        <button class="btn ghost sm" data-goto="briefing" data-scroll-to="s7">In briefing</button></div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>Item</th><th>Authority</th><th class="num">Due</th></tr></thead>
        <tbody>${DB.reviewQueue.length?'':'<tr><td colspan="3" class="mut">No decisions required.</td></tr>'}${DB.reviewQueue.map(r=>{ const dd = daysAfterCutoff(r.due); return `
          <tr class="link" data-goto-exc="${esc(r.linked)}">
            <td>${esc(r.item)}<div class="sub"><span class="mono">${esc(r.id)}</span> · ${esc(r.owner)}</div></td>
            <td class="mut">${esc(r.authority)}<div class="dec-cell">${decTag(r.id)}${decToggle(r.id)}</div></td>
            <td class="num ${dd!==null&&dd<=4?'t-warn':''}">${fmtDay(r.due)}${dd!==null?`<div class="sub">cutoff +${dd}d</div>`:''}</td></tr>${decRow(r.id,3)}`;}).join('')}
        </tbody></table></div>
    </section>

    <section class="card c4">
      <div class="card-h"><div><div class="card-t">Manager oversight</div><div class="card-s">Watch-list entries from managers.csv</div></div></div>
      <div class="card-b">
        ${F.managers.length ? F.managers.map(e=>`<div class="mgr"><div class="n"><span>${esc(e.title)}</span>${tag('Watch list','warn',false)}</div>
          <div class="w">${esc(e.risk)} <a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a></div></div>`).join('')
          : '<p class="mut" style="font-size:13px">No manager on the watch list in this run.</p>'}
        <p class="note">Organisational signals only. The engine copies supplied returns into the briefing but does not compute portfolio performance.</p>
      </div>
    </section>

    <section class="card c4">
      <div class="card-h"><div><div class="card-t">Input validation</div><div class="card-s">Engine checks, re-checked in the browser</div></div>
        <button class="btn ghost sm" data-goto="data">Details</button></div>
      <div class="card-b"><div class="rows">
        ${V.checks.map(c=>`<div class="rowi"><span class="dot ${ST_TONE[c.computed]||''}"></span><span class="mono" style="flex:1">${esc(c.file)}</span><span class="${c.mismatch?'t-warn':'mut3'}" style="font-size:12px">${esc(label(c.computed))}${c.mismatch?' *':''}</span></div>`).join('')}
      </div>
      ${V.mismatches.length?`<p class="note">* The file declares a different status for ${plural(V.mismatches.length,'input')}. The re-checked result is shown.</p>`:''}</div>
    </section>

    <section class="card c4">
      <div class="card-h"><div><div class="card-t">Briefing readiness</div><div class="card-s">Two separate gates: verification and approval</div></div>
        <button class="btn primary sm" data-goto="briefing">Open</button></div>
      <div class="card-b">
        <div class="kvl"><span>Verification</span>${stTag(V.state)}</div>
        <div class="kvl"><span>Approval</span>${tag('DRAFT_UNAPPROVED','crit')}</div>
        <div class="check" style="margin-top:6px"><span class="i t-ok">✓</span>Draft written by the engine · <span class="mono">${esc(short(DB.artifacts?.briefingSha256||''))}</span></div>
        <div class="check"><span class="i t-ok">✓</span>${plural(DB.exceptions.length,'finding')} bound to run ${esc(DB.reporting.runId.slice(-12))}</div>
        ${V.failing.length?`<div class="check"><span class="i t-crit">✕</span>Cannot be presented as verified until ${esc(V.failingFiles.join(', '))} pass</div>`:''}
        <div class="check"><span class="i t-warn">!</span>${plural(DB.reviewQueue.length,'decision')} proposed, ${decProgress()?esc(decProgress()):'none approved'}</div>
      </div>
    </section>
  </div>
  ${foot()}`;
}

/* ============================================================
   02 — EXCEPTIONS
   ============================================================ */
const EXC_STATE = { q:'', sev:'ALL', cat:'ALL', status:'ALL', sort:'ENGINE', sel:null };
const RATING_FILTERS = ['ALL','HIGH','MEDIUM','LOW','UNRATED'];

function filteredExceptions(){
  const q = EXC_STATE.q.toLowerCase();
  const list = DB.exceptions.map((e,i)=>({e,i})).filter(({e})=>
    (EXC_STATE.sev==='ALL' || (EXC_STATE.sev==='UNRATED' ? e.severity==null : e.severity===EXC_STATE.sev)) &&
    (EXC_STATE.cat==='ALL' || e.category===EXC_STATE.cat) &&
    (EXC_STATE.status==='ALL' || e.status===EXC_STATE.status) &&
    (!q || (e.id+e.title+e.category+e.rule+e.owner).toLowerCase().includes(q)));
  const r = s => s==null ? 9 : sevRank[s];
  list.sort((a,b)=> EXC_STATE.sort==='RATING' ? (r(a.e.severity)-r(b.e.severity)) || (a.i-b.i)
    : EXC_STATE.sort==='DUE' ? String(a.e.timeline?.reviewDue||'9').localeCompare(String(b.e.timeline?.reviewDue||'9')) || (a.i-b.i)
    : a.i-b.i);
  return list.map(x=>x.e);
}
function regItems(list, sel){
  if(!DB.exceptions.length) return '<div class="empty">This run recorded no findings. Every rule evaluated within policy.</div>';
  if(!list.length) return '<div class="empty">No records match these filters.<br><button class="btn sm" style="margin-top:12px" data-reset>Clear filters</button></div>';
  return list.map(e=>`
    <button class="ri ${sel&&e.id===sel.id?'on':''}" role="option" aria-selected="${!!(sel&&e.id===sel.id)}" data-exc="${esc(e.id)}">
      <span class="t"><span class="dot ${e.severity?SEV_TONE[e.severity]:(e.category==='Allocation'||e.category==='Liquidity'?'crit':'')}"></span><span>${esc(e.title)}</span></span>
      <span class="m" style="display:block">${esc(e.id)} · ${esc(e.category)}</span>
      <span class="r">${stTag(e.status)}${sevTag(e.severity)}${provTag(e)}</span>
    </button>`).join('');
}
function excDetail(sel){
  if(!sel) return `<section class="card"><div class="empty">${DB.exceptions.length?'Select a record from the register.':'Nothing to inspect: the register is empty for this run.'}</div></section>`;
  const [devMain, ...devRest] = sel.deviation.split(' · ');
  const tone = /above max|below min/.test(devMain) || devMain.startsWith('+') ? 't-crit' : devMain.startsWith('-') ? 't-warn' : '';
  const tl = sel.timeline || {};
  const due = daysAfterCutoff(tl.reviewDue);
  const prov = provisionalBy(sel);
  const review = DB.reviewQueue.find(r=>r.linked===sel.id);
  return `
  <section class="card">
    <div class="dhead">
      <div class="id"><button class="mono" data-copy="${esc(sel.id)}" title="Copy ID">${esc(sel.id)}</button><span>·</span><span>${esc(sel.category)}</span><span>·</span><span>Owner ${esc(sel.owner)}</span></div>
      <h2>${esc(sel.title)}</h2>
      <div class="tags">${sevTag(sel.severity)}${stTag(sel.status)}${sel.materiality?tag('Materiality ' + sel.materiality.toLowerCase() + ' (as supplied)', sel.materiality==='HIGH'?'warn':'', false):''}${provTag(sel)}</div>
    </div>
    ${prov.length?`<div class="sec" style="background:var(--warn-soft);padding-top:14px;padding-bottom:14px"><p style="font-size:13px;color:var(--warn)">Provisional. This finding depends on ${prov.map(f=>`<span class="mono">${esc(f)}</span> (${esc(failText(checkOf(f)))})`).join(', ')}. It stays visible for investigation but cannot be cited as verified.</p></div>`:''}

    <div class="sec">
      <div class="figs">
        <div class="fig"><div class="k">Observed</div><div class="v">${esc(sel.observed)}</div></div>
        <div class="fig"><div class="k">Permitted</div><div class="v">${esc(sel.permitted)}</div></div>
        <div class="fig"><div class="k">Deviation</div><div class="v ${tone}">${esc(devMain)}</div>${devRest.length?`<div class="k" style="margin-top:6px">${esc(devRest.join(' · '))}</div>`:''}</div>
      </div>
      <p class="note">Rule <span class="mono">${esc(sel.rule)}</span> · ${esc(sel.ruleRef)}</p>
    </div>
    <div class="sec">
      <div class="sec-h"><span class="sec-t">Rationale</span><span class="sec-s">Text produced by the engine or copied from the source file</span></div>
      <p class="prose">${esc(sel.risk)}</p>
    </div>
    <div class="sec">
      <div class="sec-h"><span class="sec-t">Proposed next step</span><span class="sec-s">Decision authority rests with people, not the system</span></div>
      <p class="prose">${sel.action?esc(sel.action):'<span class="mut3">The engine generated no review item for this finding.</span>'}</p>
      <div class="kv" style="margin-top:16px">
        <div><div class="k">Owner</div><div class="v">${esc(sel.owner)}</div></div>
        <div><div class="k">Review item</div><div class="v">${review?`<span class="mono">${esc(review.id)}</span> · ${esc(review.authority)}`:'None'}</div></div>
      </div>
    </div>
    ${analystSection(sel.id)}
    ${decSections(sel.id)}
    <div class="sec">
      <div class="sec-h"><span class="sec-t">Timeline</span>${due!==null?`<span class="sec-s ${due<=4?'t-warn':''}">Review due ${due} days after the period end</span>`:''}</div>
      <div class="steps">
        <div class="step done"><div class="k">Detected</div><div class="v">${esc(tl.detected||sel.detected)}</div></div>
        <div class="step"><div class="k">Investigated</div><div class="v">${esc(tl.investigated||'—')}</div></div>
        <div class="step ${due!==null&&due<=4?'due':''}"><div class="k">Review due</div><div class="v ${due!==null&&due<=4?'t-warn':''}">${esc(tl.reviewDue||'—')}</div></div>
        <div class="step"><div class="k">Disposition</div><div class="v">${esc(tl.disposition||'—')}</div></div>
      </div>
    </div>
    <div class="sec">
      <div class="sec-h"><span class="sec-t">Source evidence</span><span class="sec-s">${SOURCE.kind==='bundled'?'Engine run on data/sample':'As declared by the imported file'}</span></div>
      <div class="kv">
        <div><div class="k">Input files</div><div class="v m">${sourcesOf(sel).map(f=>`${esc(f)} <span class="${V.failingFiles.includes(f)?'t-warn':'t-ok'}">${V.failingFiles.includes(f)?'fails':'passes'}</span>`).join('<br>')}</div></div>
        <div><div class="k">Evaluated by</div><div class="v m">${esc(sel.facts.evaluated_by||'—')}</div></div>
        <div><div class="k">Run</div><div class="v m"><a href="#" data-goto-run="${esc(sel.facts.run)}">${esc(sel.facts.run)}</a></div></div>
        <div><div class="k">Input rows</div><div class="v m">${esc(sel.facts.input_rows||'—')}</div></div>
      </div>
    </div>
    <div class="sec">
      <div class="sec-h"><span class="sec-t">Decision trail</span><span class="sec-s">Recorded events only</span></div>
      <div class="trail">${(sel.trail||[]).map(t=>`<div class="tev"><span class="p"></span><div>
        <div class="h"><b>${esc(label(t.state))}</b><span class="mono mut3">${esc(t.ts)}</span></div>
        <div class="w">${esc(t.note)}</div></div></div>`).join('') || '<p class="mut">No events recorded.</p>'}</div>
      <p class="note">Events of the engine run. Committee decisions are kept separately and do not change this record; formal approval must come from the authorised workflow.</p>
    </div>
    <div class="sec" style="padding-bottom:6px">
      <div class="sec-h"><span class="sec-t">System facts</span><button class="btn sm" data-copy-json="${esc(sel.id)}">Copy JSON</button></div>
    </div>
    <div class="scroll-x" style="border-top:1px solid var(--line)"><table class="tbl facts"><tbody>
      ${Object.entries(sel.facts).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}
    </tbody></table></div>
  </section>`;
}
function currentSel(list){
  const sel = list.find(e=>e.id===EXC_STATE.sel) || list[0];
  if(sel) EXC_STATE.sel = sel.id;
  return sel;
}
function renderExceptions(){
  const list = filteredExceptions(), sel = currentSel(list);
  const cats = [...new Set(DB.exceptions.map(e=>e.category))];
  const sts = [...new Set(DB.exceptions.map(e=>e.status))];
  const provCount = DB.exceptions.filter(e=>provisionalBy(e).length).length;
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>Findings exported from the engine's audit exception list</span></div>
      <h1 class="title">Exception register</h1>
      <p class="lede">Select a record to inspect it without losing your place. Use <span class="kbd" style="margin:0">↑</span> <span class="kbd" style="margin:0">↓</span> to move and <span class="kbd" style="margin:0">/</span> to search. Ratings appear only where the source supplies one.</p>
    </div>
    <div class="actions"><button class="btn" data-goto="policy">Policy limits</button><button class="btn" data-goto="briefing" data-scroll-to="s6">Briefing §6</button></div>
  </div>
  <div class="split">
    <section class="card reg">
      <div class="filters">
        <label class="search" for="exc-search">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          <input id="exc-search" type="text" placeholder="Search ID, title, rule or owner" value="${esc(EXC_STATE.q)}" autocomplete="off">
          <span class="kbd">/</span>
        </label>
        <div class="frow">
          <div class="seg" role="group" aria-label="Rating">${RATING_FILTERS.map(s=>`<button class="${EXC_STATE.sev===s?'on':''}" data-fsev="${s}" aria-pressed="${EXC_STATE.sev===s}">${s==='ALL'?'All':s==='UNRATED'?'Severity pending':label(s)}</button>`).join('')}</div>
        </div>
        <div class="frow">
          <select class="sel" id="f-cat" aria-label="Category"><option value="ALL">All categories</option>${cats.map(c=>`<option value="${esc(c)}" ${EXC_STATE.cat===c?'selected':''}>${esc(c)}</option>`).join('')}</select>
          <select class="sel" id="f-st" aria-label="Status"><option value="ALL">Any status</option>${sts.map(s=>`<option value="${esc(s)}" ${EXC_STATE.status===s?'selected':''}>${esc(label(s))}</option>`).join('')}</select>
          <select class="sel" id="f-sort" aria-label="Sort order"><option value="ENGINE" ${EXC_STATE.sort==='ENGINE'?'selected':''}>Engine order</option><option value="RATING" ${EXC_STATE.sort==='RATING'?'selected':''}>By rating</option><option value="DUE" ${EXC_STATE.sort==='DUE'?'selected':''}>By due date</option></select>
        </div>
      </div>
      <div class="reg-meta"><span id="reg-count">${list.length} of ${DB.exceptions.length} records</span><span>${DB.exceptions.filter(e=>OPEN_STATES.includes(e.status)).length} open${provCount?` · ${provCount} provisional`:''}</span></div>
      <div class="reg-list" id="reg-list" role="listbox" aria-label="Exceptions">${regItems(list, sel)}</div>
    </section>
    <div id="exc-detail">${excDetail(sel)}</div>
  </div>
  ${foot()}`;
}
function refreshExceptions(){
  const list = filteredExceptions(), sel = currentSel(list);
  $('#reg-list').innerHTML = regItems(list, sel);
  $('#reg-count').textContent = `${list.length} of ${DB.exceptions.length} records`;
  $('#exc-detail').innerHTML = excDetail(sel);
  document.querySelectorAll('[data-fsev]').forEach(b=>{ const on = b.dataset.fsev===EXC_STATE.sev; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
}

/* ============================================================
   03 — IC BRIEFING (browser rendition of the engine's draft; same section order)
   ============================================================ */
const BRIEF_SECTIONS = [
  ['s1','Executive summary'],['s2','Asset allocation'],['s3','Performance and risk'],['s4','Liquidity outlook'],
  ['s5','Manager and operational updates'],['s6','Compliance and risk exceptions'],['s7','Decisions and human review required'],
  ['s8','Open items from prior week'],['s9','Data lineage and limitations']
];
function brief(){
  const F = facts(), vp = DB.validationPolicy, r = DB.reporting;
  const sourceText = SOURCE.kind==='bundled'
    ? `Engine run ${r.runId} on the synthetic sample data, bundled with this page.`
    : `Imported file ${SOURCE.name}${SOURCE.sha256?` (file SHA-256 ${short(SOURCE.sha256)}, computed on import)`:''}: structurally validated, provenance not independently verified.`;
  return {
    summary: [
      r.totalMarketValue!=null ? `Portfolio market value (input values): ${money(r.totalMarketValue)}` : null,
      'Net portfolio performance vs. benchmark: not calculated by the engine.',
      `Asset allocation: ${F.allocBreaches.length} breach(es), ${F.watch.length} watch condition(s)`,
      `Asset-class concentration: ${F.concBreaches.length} cap breach(es)`,
      `Liquidity: ${F.constraints.length?'Constraint':'No floor breach in supplied forecast'}; ${money(vp.liquidityFloor)} floor`,
      `Open compliance exceptions: ${F.compliance.length} (including ${F.highCompliance.length} High)`,
      `Manager watch-list items: ${F.managers.length}`,
      `Items requiring human decisions / review: ${DB.reviewQueue.length}`,
      F.worstStress ? `Liquidity stress (${F.stress.length} deterministic scenarios): worst is ${F.worstStress.name}, lowest projected cash ${money(F.worstStress.lowestCash)} on ${F.worstStress.lowestPeriod}${F.worstStress.lowestCash<0?', below zero':''}` : null
    ].filter(Boolean),
    lineage: [
      `Inputs: ${DB.inputs.map(i=>i.file).join(', ')}. Each SHA-256 was matched to the manifest by the engine (${DB.manifest.verified}/${DB.manifest.inputsHashed}).`,
      `Policy version (source metadata): ${r.policyVersion ?? 'not provided'}. Source verification claim: ${r.sourceVerifiedClaim?'claimed, not independently verified':'not claimed'}.`,
      `Allocation percentages use current provided values; no look-through, FX conversion, derivatives, commitments or leverage treatment.`,
      sourceText,
      `Authoritative draft: ${DB.artifacts?.briefing||'briefing.md'}, SHA-256 ${DB.artifacts?.briefingSha256||'—'}; audit evidence ${DB.artifacts?.audit||'—'}. Local JSON audit records are not immutable.`
    ],
    inputLines: V.failing.length ? V.failing.map(c=>`${c.file} is ${failText(c)}.`) : [],
    warnings: V.contract.filter(c=>c.level==='warning' && c.violations.length).map(c=>`${c.id} ${c.desc}: ${c.violations.join('; ')}.`)
  };
}
function briefingMarkdown(){
  const B = brief(), r = DB.reporting;
  return `# Weekly Portfolio Monitoring Briefing — browser summary
STATUS: DRAFT_UNAPPROVED · VERIFICATION: ${V.state}
This summary is rendered in the browser from run_output.json. The authoritative draft is ${DB.artifacts?.briefing||'briefing.md'} (SHA-256 ${DB.artifacts?.briefingSha256||'—'}), written by the engine in run ${r.runId}.

Institution: ${r.institution||'—'} · Period ${r.period} · Cutoff ${r.cutoff} · Committee ${r.committeeDate}

## 1. Executive summary
${B.summary.map(x=>`- ${x}`).join('\n')}

## 2. Asset allocation
${DB.policy.map(p=>`- ${p.asset}: target ${pct(p.target)}, range ${pct(p.min)}–${pct(p.max)}, current ${pct(p.current)}, drift ${pp(p.drift)} — ${p.status}${p.concentrationStatus==='BREACH'?' / CONCENTRATION BREACH':''}`).join('\n')}

## 4. Liquidity outlook
${DB.liquidity.map(l=>`- ${l.period}: in ${money(l.inflows)}, out ${money(l.outflows)}, projected cash ${money(l.projectedCash)} — ${l.status}`).join('\n')}

${(DB.liquidityStress||[]).length?'### Liquidity stress\n'+DB.liquidityStress.map(st=>`- ${st.name} (outflows ×${st.outflowMultiplier}, inflows −${st.inflowHaircutPct}%): lowest ${money(st.lowestCash)} on ${st.lowestPeriod}; first breach ${st.firstBreach||'none'}; funding gap ${money(st.fundingGap)}`).join('\n')+'\n\n':''}## 6. Findings
${DB.exceptions.map(e=>`- ${e.id} [${e.severity??'NOT RATED'}] ${e.title} — observed ${e.observed}, permitted ${e.permitted}${provisionalBy(e).length?' [provisional]':''}`).join('\n') || '- None'}

## 7. Decisions and human review required
${DB.reviewQueue.map(q=>`- ${q.id} ${q.item} — owner ${q.owner}; authority: ${q.authority}; due ${q.due}`).join('\n') || '- None'}

## 9. Data lineage and limitations
${[...B.lineage, ...B.inputLines, ...B.warnings].map(x=>`- ${x}`).join('\n')}
`;
}
function renderBriefing(){
  const B = brief(), F = facts(), vp = DB.validationPolicy, r = DB.reporting;
  const h2 = (id, n) => `<h2 id="${id}"><span class="no">${String(n).padStart(2,'0')}</span>${BRIEF_SECTIONS[n-1][1]}</h2>`;
  const blocked = V.state==='BLOCKED_DATA_QUALITY';
  const run = DB.runs.find(x=>x.id===r.runId) || DB.runs[0];
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${tag('DRAFT_UNAPPROVED','crit')}${srcState()}</div>
      <h1 class="title">Investment Committee briefing</h1>
      <p class="lede">Rendered here from the run output. The authoritative draft is the engine's <span class="mono">${esc(DB.artifacts?.briefing||'briefing.md')}</span>; its SHA-256 is recorded in the audit evidence.${blocked?' This draft cannot be presented as verified until the failing inputs are refreshed and the engine re-runs.':''}</p>
    </div>
    <div class="actions">
      <button class="btn" data-goto-run="${esc(r.runId)}">Inspect run</button>
      <button class="btn primary" id="export-md">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 17v3h16v-3"/></svg>Export summary</button>
    </div>
  </div>

  <div class="brief">
    <nav class="toc" id="toc" aria-label="Contents">
      <div class="l">Contents</div>
      ${BRIEF_SECTIONS.map(([id,l],i)=>`<a href="#" data-scroll="${id}" class="${i===0?'on':''}"><span>${i+1}</span>${l}</a>`).join('')}
    </nav>

    <article class="paper" id="doc">
      <div class="wm" aria-hidden="true">${blocked?'Not verified':'Draft · unapproved'}</div>
      <div class="lh">
        <div><b>${esc(r.institution||'Investment Office')}</b><br>Investment Committee ${esc(r.committeeDate)} · run ${esc(r.runId)}</div>
        <div style="display:flex;flex-direction:column;gap:6px;align-items:flex-end">
          <span class="stamp">DRAFT_UNAPPROVED</span>
          ${blocked?'<span class="stamp">BLOCKED_DATA_QUALITY</span>':''}
          ${r.datasetType==='synthetic_demo'?'<span class="stamp" style="color:#8b5c14;border-color:rgba(139,92,20,.4)">SYNTHETIC DEMONSTRATION</span>':''}
        </div>
      </div>
      <h1>Weekly portfolio monitoring briefing</h1>
      <div class="meta">Reporting period ${esc(r.period)} · Data cutoff ${esc(r.cutoffLocal||r.cutoff)}<br>Engine ${esc(r.engineVersion)} · Policy version ${esc(r.policyVersion??'not provided')}</div>
      ${blocked?`<div class="callout"><b>Not verified.</b> ${esc(V.failing.map(c=>`${c.file} is ${failText(c)}`).join('; '))}. Findings that depend on these inputs are marked provisional.</div>`:''}

      ${h2('s1',1)}
      <ul>${B.summary.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>

      ${h2('s2',2)}
      <div class="scroll-x"><table class="tbl"><thead><tr><th>Asset class</th><th class="num">Target</th><th class="num">Range</th><th class="num">Current</th><th class="num">Drift</th><th>Status</th></tr></thead>
      <tbody>${DB.policy.map(p=>`<tr>
        <td>${esc(p.asset)}</td><td class="num">${pct(p.target)}</td><td class="num">${p.min}–${p.max}%</td><td class="num"><b>${pct(p.current)}</b></td>
        <td class="num ${p.status==='BREACH'?'p-crit':''}">${pp(p.drift)}</td><td>${bandTag(p)}${p.concentrationStatus==='BREACH'?' '+tag('Above cap','crit'):''}</td></tr>`).join('')}
      </tbody></table></div>

      ${h2('s3',3)}
      <p>The run output carries no performance figures. The engine's draft lists the supplied asset-class returns and their arithmetic excess, explicitly <b>not</b> a verified portfolio return or risk assessment. ${F.stress.length?'Market or multi-asset portfolio stress tests are not computed; only the deterministic cash-flow stress in section 4 is. Factor':'Stress tests, factor'} exposures, leverage, counterparty and currency exposures are not provided.</p>

      ${h2('s4',4)}
      <p>Projected cash begins at the cash asset-class market value. Flows are forecasts, not confirmed settlements. Floor: ${esc(money(vp.liquidityFloor))}.</p>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>Period</th><th class="num">Inflows</th><th class="num">Outflows</th><th class="num">Projected cash</th><th>Status</th></tr><tr><th colspan="5" style="padding-top:0">${esc(DB.reporting.currency)}</th></tr></thead>
      <tbody>${DB.liquidity.map(l=>`<tr><td><span class="nw">${esc(l.period)}</span><div class="sub" style="color:var(--paper-mute)">${esc(l.note||'')}</div></td><td class="num">${amount(l.inflows)}</td><td class="num">${amount(l.outflows)}</td>
        <td class="num ${l.status==='CONSTRAINT'?'p-crit':''}"><b>${amount(l.projectedCash)}</b></td><td>${stTag(l.status)}</td></tr>`).join('')}</tbody></table></div>
      ${F.stress.length?`<p><b>Liquidity stress.</b> Each scenario scales every supplied flow (outflows multiplied, inflows cut by a haircut) from the same starting cash. These are deterministic scenarios, not probabilities, and they do not model the market liquidity of other assets.</p>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>Scenario</th><th class="num">Lowest cash</th><th class="num">On</th><th class="num">First breach</th><th class="num">Gap to floor</th></tr><tr><th colspan="5" style="padding-top:0">${esc(DB.reporting.currency)}</th></tr></thead>
      <tbody>${F.stress.map(st=>`<tr><td>${esc(st.name)}<div class="sub" style="color:var(--paper-mute)">${esc(scenLabel(st))}</div></td>
        <td class="num ${st.lowestCash<0?'p-crit':''}"><b>${amount(st.lowestCash)}</b></td><td class="num">${esc(st.lowestPeriod)}</td><td class="num">${esc(st.firstBreach||'None')}</td><td class="num">${amount(st.fundingGap)}</td></tr>`).join('')}</tbody></table></div>`:''}

      ${h2('s5',5)}
      ${F.managers.length?`<ul>${F.managers.map(e=>`<li><b>${esc(e.title)}.</b> ${esc(e.risk)} Next step: ${esc(e.action||'—')} (${esc(e.owner)}, due ${esc(e.timeline?.reviewDue||'—')}).</li>`).join('')}</ul>`:'<p>No manager on the watch list.</p>'}

      ${h2('s6',6)}
      <p>Priority follows the materiality labels supplied in compliance.csv; the engine does not infer root causes.</p>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>Finding</th><th>Rating</th><th class="num">Observed · permitted</th></tr></thead>
      <tbody>${DB.exceptions.length?'':'<tr><td colspan="3">None reported</td></tr>'}${DB.exceptions.map(e=>`<tr class="link" data-goto-exc="${esc(e.id)}">
        <td>${esc(e.title)}<div class="sub" style="color:var(--paper-mute)"><span class="mono">${esc(e.id)}</span> · ${esc(e.category)}${provisionalBy(e).length?' · provisional':''}</div></td>
        <td>${sevTag(e.severity)}</td>
        <td class="num">${esc(e.observed)}<div class="sub" style="color:var(--paper-mute)">${esc(e.permitted)}</div></td></tr>`).join('')}
      </tbody></table></div>

      ${h2('s7',7)}
      <div class="scroll-x"><table class="tbl"><thead><tr><th>Decision</th><th>Owner · authority</th><th class="num">Deadline</th><th>State</th></tr></thead>
      <tbody>${DB.reviewQueue.length?'':'<tr><td colspan="4">None reported</td></tr>'}${DB.reviewQueue.map(q=>`<tr>
        <td>${esc(q.item)}<div class="sub" style="color:var(--paper-mute)">${esc(q.nextStep||'')}</div></td>
        <td>${esc(q.owner)}<div class="sub" style="color:var(--paper-mute)">${esc(q.authority)}</div></td><td class="num">${esc(q.due)}</td>
        <td>${tag(q.state,'info')}</td></tr>`).join('')}
      </tbody></table></div>
      <p><b>Execution boundary.</b> The engine never executes trades, transfers cash, terminates managers, approves exceptions or grants delegated authority.</p>

      ${h2('s8',8)}
      <p>Not provided in the supplied data. <b>Do not interpret this as zero outstanding items.</b></p>

      ${h2('s9',9)}
      <ul>${[...B.lineage, ...B.inputLines].map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
      ${B.warnings.length?`<div class="callout"><b>Consistency warnings.</b> ${esc(B.warnings.join(' '))}</div>`:''}

      <div class="sig">
        <div><div class="line"></div>Chief Investment Officer · not signed</div>
        <div><div class="line"></div>IC Chair · not signed</div>
        <div><div class="line"></div>Compliance · not signed</div>
      </div>
    </article>

    <aside class="rail">
      <section class="card">
        <div class="card-h"><div><div class="card-t">Readiness</div><div class="card-s">Verification and approval are separate gates</div></div></div>
        <div class="card-b" style="padding-top:8px;padding-bottom:8px">
          <div class="kvl"><span>Verification</span>${stTag(V.state)}</div>
          <div class="kvl"><span>Approval</span>${tag('DRAFT_UNAPPROVED','crit')}</div>
          <div class="kvl"><span>Failing inputs</span><span class="mono ${V.failing.length?'t-crit':''}">${V.failing.length}</span></div>
          <div class="kvl"><span>Provisional findings</span><span class="mono">${DB.exceptions.filter(e=>provisionalBy(e).length).length}</span></div>
          <div class="kvl"><span>Data source</span><span>${SOURCE.kind==='bundled'?'Sample run':SOURCE.kind==='local'?'Your files · local run':'Imported · unattested'}</span></div>
        </div>
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">Authoritative draft</div><div class="card-s">Written by the engine in this run</div></div></div>
        <div class="card-b">
          <div class="hash">${esc(DB.artifacts?.briefing||'briefing.md')}<br>sha256 ${esc(DB.artifacts?.briefingSha256||'—')}</div>
          <button class="btn sm" style="margin-top:12px" data-copy="${esc(DB.artifacts?.briefingSha256||'')}" data-copy-what="briefing SHA-256">Copy hash</button>
        </div>
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">Associated run</div><div class="card-s">${esc(label(run.status))} · ${esc(run.started)}</div></div></div>
        <div class="card-b">
          <div class="hash">${esc(run.id)}<br>${run.findings} findings · ${run.reviewItems ?? '—'} review items</div>
          <button class="btn sm" style="margin-top:12px" data-goto-run="${esc(run.id)}">Open run record</button>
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
  BRIEF_SECTIONS.forEach(([id])=>{ const el = document.getElementById(id); if(el) tocObserver.observe(el); });
}

/* ============================================================
   04 — DATA QUALITY & SOURCE
   ============================================================ */
const resTag = r => r==='PASS' ? '<span class="res t-ok">✓ pass</span>' : r==='FAIL' ? '<span class="res t-crit">✕ fail</span>' : r==='NOT_MEASURED' ? '<span class="res mut3">— not measured</span>' : '<span class="res mut3">— exempt</span>';
function renderData(){
  const vp = DB.validationPolicy, errorsN = V.contract.filter(c=>c.level==='error'&&c.violations.length).length, warnN = V.contract.filter(c=>c.level==='warning'&&c.violations.length).length;
  const run = reportedRun(DB);
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${srcState()}</div>
      <h1 class="title">Data quality and sources</h1>
      <p class="lede">The engine validates every input before any rule runs and refuses to produce a briefing if one fails. This page re-checks the result, so an imported file is held to the same rules.</p>
    </div>
  </div>

  <div class="grid">
    <section class="card c12" id="run-source">
      <div class="card-h"><div><div class="card-t">Run source</div><div class="card-s">What this page is showing, and what has actually been checked</div></div>
        <div class="actions">
          <button class="btn sm" data-copy-contract>Copy contract example</button>
          ${SOURCE.kind!=='bundled'?'<button class="btn sm" data-revert>Back to sample run</button>':''}
          <button class="btn primary sm" data-load>Import run output</button>
        </div></div>
      <div class="card-b">
        <div class="grid" style="gap:20px">
          <div class="c7"><div class="kv">
            <div><div class="k">Source</div><div class="v">${SOURCE.kind==='bundled'?`<span class="t-warn">Sample engine run, bundled</span> · <span class="mono">${esc(DB.reporting.runId)}</span>`:SOURCE.kind==='local'?`Your files · ${esc(SOURCE.name)}${SOURCE.folder?`<div class="mono" style="font-size:11.5px;color:var(--ink-3);margin-top:4px;word-break:break-all">Saved in ${esc(SOURCE.folder)}</div>`:''}`:esc(SOURCE.name)}</div></div>
            <div><div class="k">Loaded</div><div class="v m">${SOURCE.loadedAt?esc(SOURCE.loadedAt):'At page load'}</div></div>
            <div><div class="k">File fingerprint (SHA-256) · computed here</div><div class="v m">${SOURCE.sha256?esc(SOURCE.sha256):SOURCE.kind==='bundled'?'Not applicable: no file was imported':'Unavailable in this browser'}</div></div>
            <div><div class="k">Provenance</div><div class="v">${SOURCE.kind==='bundled'?'Reproducible: <span class="mono">make demo</span> regenerates it':SOURCE.kind==='local'?'Engine run on this computer, on the files you added; their content is not independently verified':'<span class="t-info">Not independently verified</span>'}</div></div>
            <div><div class="k">Contract</div><div class="v">v${esc(DB.contractVersion)} · ${errorsN?'<span class="t-crit">Hard checks failing</span>':'all hard checks pass'} · ${warnN} warnings</div></div>
            <div><div class="k">Size</div><div class="v m">${SOURCE.bytes?SOURCE.bytes.toLocaleString()+' bytes':'—'}</div></div>
          </div>
          <p class="note">Checked here: the JSON structure, ${INVARIANTS.length} consistency rules, input age recomputed from timestamps against the run's own freshness limit. The fingerprint identifies the imported file; it does not prove the engine produced it. To prove provenance, re-run the engine on the same inputs and compare the briefing SHA-256.</p></div>
          <div class="c5"><label class="drop" id="drop" for="file-in" tabindex="0">Drop run_output.json here<br><span class="mut3" style="font-size:12px">or press Enter to choose a file · max 5 MB · read locally, never uploaded</span></label></div>
        </div>
      </div>
    </section>

    <section class="card c12">
      <div class="card-h"><div><div class="card-t">Input validation</div><div class="card-s">Age = data cutoff (${esc(DB.reporting.cutoff)}) − input as-of · limit ${vp.freshnessMaxH}h from ${esc(vp.freshnessSource||'the run')} · SHA-256 matched by the engine</div></div>
        ${V.failing.length?tag(`${V.failing.length} failing`,'crit'):tag('All passing','ok')}</div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>Input</th><th>Source · owner</th><th>As of</th><th class="num">Age at cutoff</th><th>Freshness</th><th>Schema</th><th>SHA-256</th><th>Result</th></tr></thead>
        <tbody>${V.checks.map(c=>{ const i = DB.inputs.find(x=>x.file===c.file); return `<tr>
          <td class="mono">${esc(c.file)}<div class="sub" style="font-family:var(--sans)">${esc(i.classification)}</div></td>
          <td class="mut">${esc(i.source)}<div class="sub">${esc(i.owner)}</div></td>
          <td class="mono mut" style="white-space:nowrap">${esc(i.asOf)}</td>
          <td class="num ${c.fresh==='FAIL'?'t-crit':''}">${c.ageIssue?'—':fmtH(c.ageH)}${c.ageMismatch?`<div class="decl">declared ${esc(i.freshness)}</div>`:''}${c.ageIssue?`<div class="decl" style="color:var(--crit)">${esc(c.ageIssue)}</div>`:''}</td>
          <td>${resTag(c.fresh)}</td><td>${resTag(c.schema)}</td>
          <td title="${esc(i.sha256)}">${resTag(c.hashed)}<div class="sub mono">${esc(short(i.sha256))}</div></td>
          <td>${stTag(c.computed)}${c.mismatch?`<div class="decl">File declares ${esc(label(c.declared))}</div>`:''}</td></tr>`;}).join('')}
        </tbody></table></div>
    </section>

    ${V.failing.map(c=>`
    <section class="card c6 ${c.computed==='INVALID'?'edge-crit':'edge-warn'}">
      <div class="card-h"><div><div class="card-t">${c.computed==='STALE'?'Freshness':c.computed==='PARTIAL'?'Completeness':'Integrity'} failure · ${esc(c.file)}</div><div class="card-s">Blocks verification · display continues</div></div>${stTag(c.computed)}</div>
      <div class="card-b">
        <p class="prose" style="font-size:13.5px">${esc(c.file)} is ${esc(failText(c))}. The engine would have refused this input; the file was produced or altered outside a normal run.</p>
        <ul class="bullets">
          <li>Dependent findings: ${DB.exceptions.filter(e=>sourcesOf(e).includes(c.file)).map(e=>`<a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a>`).join(', ') || 'none in the register'}.</li>
          <li>Refresh the file, update the manifest, re-run the engine and import the new output.</li>
        </ul>
      </div>
    </section>`).join('')}

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">Engine validation</div><div class="card-s">Checks the engine's loader enforces before any rule runs</div></div>${run&&run.status==='DRAFT_CREATED'?tag('Passed','ok'):tag('Not passed','crit')}</div>
      <div class="card-b">
        <ul class="bullets" style="margin-top:0">${(vp.engineChecks||[]).map(x=>`<li>${esc(x)}</li>`).join('') || '<li>Not listed in this file.</li>'}</ul>
        <p class="note">The engine fails closed: a run that reached the export passed every check, otherwise it records BLOCKED_DATA_QUALITY and writes no briefing.</p>
      </div>
    </section>

    <section class="card c6">
      <div class="card-h"><div><div class="card-t">Manifest</div><div class="card-s">data_manifest.json · declared provenance of every input</div></div>${tag(`${DB.manifest.verified}/${DB.manifest.inputsHashed} matched by engine`, DB.manifest.verified===DB.manifest.inputsHashed?'ok':'crit', false)}</div>
      <div class="card-b">
        <div class="kv"><div><div class="k">Dataset</div><div class="v m">${esc(DB.manifest.datasetId||DB.reporting.datasetId||'—')}</div></div><div><div class="k">Run time</div><div class="v m">${esc(DB.manifest.generated)}</div></div></div>
        <div class="k mut3" style="font-size:12px;margin:16px 0 6px">SHA-256 of data_manifest.json, as observed by the engine</div>
        <div class="hash">${esc(DB.manifest.fullHash)}</div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:10px">
          <p class="note" style="margin:0">Hashes detect change since the manifest was written. They do not prove the source values are true.</p>
          <button class="btn sm" data-copy="${esc(DB.manifest.fullHash)}" data-copy-what="manifest hash">Copy hash</button>
        </div>
      </div>
    </section>

    <section class="card c12">
      <div class="card-h"><div><div class="card-t">Contract and consistency checks</div><div class="card-s">Same rules and IDs as contract/validate_contract.py · errors reject an imported file, warnings are shown</div></div>
        ${errorsN?tag(`${errorsN} failing`,'crit'):warnN?tag(`${warnN} warnings`,'warn'):tag('All passing','ok')}</div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th style="width:64px">Rule</th><th>Check</th><th style="width:110px">Result</th><th>Detail</th></tr></thead>
        <tbody>${V.contract.map(c=>`<tr data-rule="${c.id}">
          <td class="mono mut3">${c.id}</td><td>${esc(c.desc)}</td>
          <td>${!c.violations.length?'<span class="res t-ok">✓ pass</span>':c.level==='error'?'<span class="res t-crit">✕ error</span>':'<span class="res t-warn">! warning</span>'}</td>
          <td class="mut" style="font-size:12.5px">${c.violations.map(esc).join('<br>')||'—'}</td></tr>`).join('')}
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
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>Read from the engine's local audit records · not tamper-evident</span></div>
      <h1 class="title">Runs and audit</h1>
      <p class="lede">Every engine execution recorded in the audit folder, including blocked runs. Only the reported run's findings are in this file.</p>
    </div>
  </div>
  <div class="split" style="grid-template-columns:360px minmax(0,1fr)">
    <section class="card reg">
      <div class="card-h"><div><div class="card-t">Execution history</div><div class="card-s">${plural(DB.runs.length,'audit record')}</div></div></div>
      <div class="reg-list" style="max-height:calc(100vh - 260px)" role="listbox" aria-label="Runs">
        ${DB.runs.map(r=>`
        <button class="ri ${r.id===sel.id?'on':''}" data-run="${esc(r.id)}" role="option" aria-selected="${r.id===sel.id}">
          <span class="t"><span class="dot ${ST_TONE[r.status]||''}"></span><span class="mono" style="font-size:12.5px">${esc(r.id)}</span></span>
          <span class="m" style="display:block">${esc(r.started)}</span>
          <span class="r">${stTag(r.status)}<span class="e">${r.findings} findings · ${esc(r.engine)}</span></span>
        </button>`).join('')}
      </div>
    </section>
    <div style="display:flex;flex-direction:column;gap:16px;min-width:0">
      <section class="card">
        <div class="dhead">
          <div class="id"><button class="mono" data-copy="${esc(sel.id)}" title="Copy run ID">${esc(sel.id)}</button><span>·</span><span>Engine execution record</span>${isLoaded?'<span>·</span><span>reported run</span>':''}</div>
          <h2>${sel.period?`Run for ${esc(sel.period)}`:`Run started ${esc(sel.started)}`}</h2>
          <div class="tags">${stTag(sel.status)}${sel.approval&&sel.approval!=='—'?tag(sel.approval, sel.approval==='DRAFT_UNAPPROVED'?'crit':'', true):''}${isLoaded?stTag(V.state):''}</div>
        </div>
        <div class="sec"><div class="kv">
          <div><div class="k">Engine rule version</div><div class="v m">${esc(sel.engine)}</div></div>
          <div><div class="k">Dataset</div><div class="v m">${esc(sel.dataset||'Not recorded in audit')}</div></div>
          <div><div class="k">Started (UTC)</div><div class="v m">${esc(sel.started)}</div></div>
          <div><div class="k">Findings / review items</div><div class="v m">${sel.findings} / ${sel.reviewItems ?? '—'}</div></div>
          <div><div class="k">Errors</div><div class="v m ${sel.errors?'t-crit':''}">${sel.errors}</div></div>
          <div><div class="k">Audit record</div><div class="v m">${esc(sel.artifact||'—')}</div></div>
        </div></div>
        ${sel.errorDetail?`<div class="sec"><div class="sec-h"><span class="sec-t t-crit">Blocking error</span><span class="sec-s">Run produced no briefing</span></div>
          <div class="code">${esc(sel.errorDetail)}</div>
          <p class="note">The engine fails closed. Correct the input, update the manifest if the change is intended, and re-run.</p></div>`:''}
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">Hashes recorded by the engine</div><div class="card-s">From the audit record · not recomputed here</div></div></div>
        <div class="scroll-x"><table class="tbl facts"><tbody>
          <tr><td>briefing_sha256</td><td>${esc(sel.briefingHash)}</td></tr>
          <tr><td>data_manifest.json</td><td>${esc(sel.manifest||'—')}</td></tr>
          ${isLoaded?DB.inputs.map(i=>`<tr><td>${esc(i.file)}</td><td>${esc(i.sha256)}</td></tr>`).join(''):''}
        </tbody></table></div>
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">Findings from this run</div><div class="card-s">Each links to its record in the register</div></div></div>
        ${sel.findings===0 && !isLoaded
          ? `<div class="empty">${sel.status==='BLOCKED_DATA_QUALITY'?'No findings: the run was blocked before any rule ran.':'No findings recorded.'}</div>`
          : isLoaded
            ? (DB.exceptions.length?`<div class="scroll-x"><table class="tbl"><tbody>${DB.exceptions.map(e=>`<tr class="link" data-goto-exc="${esc(e.id)}">
                <td>${esc(e.title)}<div class="sub"><span class="mono">${esc(e.id)}</span></div></td>
                <td style="width:120px">${sevTag(e.severity)}</td><td style="width:120px">${stTag(e.status)}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">No findings in this run.</div>')
            : `<div class="empty">This run recorded ${plural(sel.findings,'finding')}; their details are in its audit record, not in this file.</div>`}
      </section>
      <section class="card">
        <div class="card-h"><div><div class="card-t">Storage integrity statement</div></div></div>
        <div class="card-b"><p class="prose" style="font-size:13.5px">The engine writes each audit record once, with exclusive file creation. <b style="color:var(--ink);font-weight:500">That is not an immutable audit trail:</b> anyone with access to the folder can alter or delete it. Production use needs append-only storage with retention controls.</p></div>
      </section>
    </div>
  </div>
  ${foot()}`;
}

/* ============================================================
   06 — POLICY & LIMITS
   ============================================================ */
function renderPolicy(){
  const vp = DB.validationPolicy;
  const cash = DB.policy.find(p=>/cash/i.test(p.asset));
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${tag('Monitoring only','info')}<span>Read-only · thresholds come from the run's configuration</span></div>
      <h1 class="title">Policy and limits</h1>
      <p class="lede">The constraints the engine evaluated in this run, and who holds authority over each.</p>
    </div>
  </div>
  <div class="grid">
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">Asset-class allocation bands</div><div class="card-s">Watch band: within ${vp.allocationWatchBufferPp} pp of either bound, bound included</div></div></div>
      <div class="scroll-x"><table class="tbl tight">
        <thead><tr><th>Asset class</th><th class="num">Target</th><th class="num">Range</th><th class="num">Current</th><th class="num">Drift</th><th style="width:150px">Band · 0–${allocDomain()}%</th><th>Status</th></tr></thead>
        <tbody>${DB.policy.map(p=>`<tr>
          <td class="nw">${esc(p.asset)}${p.marketValue!=null?`<div class="sub mono">${esc(moneyM(p.marketValue))} ${esc(DB.reporting.currency)}</div>`:''}</td>
          <td class="num mut3">${pct(p.target)}</td><td class="num mut3">${p.min}–${p.max}%</td>
          <td class="num">${pct(p.current)}</td>
          <td class="num ${p.status==='BREACH'?'t-crit':p.status==='WATCH'?'t-warn':'mut3'}">${pp(p.drift)}</td>
          <td>${rangebar(p)}</td><td>${bandTag(p)}</td></tr>`).join('')}
        </tbody></table></div>
    </section>
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">Concentration and liquidity</div><div class="card-s">Single asset-class cap ${vp.concentrationCapPct}% · cash floor ${esc(money(vp.liquidityFloor))}</div></div></div>
      <div class="scroll-x"><table class="tbl">
        <thead><tr><th>Constraint</th><th class="num">Observed</th><th class="num">Limit</th><th>Status</th></tr></thead>
        <tbody>${DB.concentration.map(c=>`<tr>
          <td>${esc(c.holder)}</td>
          <td class="num ${c.status==='breach'?'t-crit':''}">${pct(c.observed)}</td>
          <td class="num mut3">${pct(c.limitPct)}</td>
          <td>${c.status==='breach'?tag('Breach','crit'):tag('Within','ok')}</td></tr>`).join('')}
          ${DB.liquidity.map(l=>`<tr><td>Projected cash · ${esc(l.period)}<div class="sub"><span class="mono">liquidity_floor</span></div></td>
            <td class="num ${l.status==='CONSTRAINT'?'t-crit':''}">${esc(moneyM(l.projectedCash))}</td><td class="num mut3">≥ ${esc(moneyM(l.floor))}</td>
            <td>${stTag(l.status)}${liqProvisional()?' <span class="tag warn">Provisional</span>':''}</td></tr>`).join('')}
          ${cash?`<tr><td>${esc(cash.asset)} band</td><td class="num">${pct(cash.current)}</td><td class="num mut3">${cash.min}–${cash.max}%</td><td>${bandTag(cash)}</td></tr>`:''}
        </tbody></table></div>
      <div class="card-b" style="border-top:1px solid var(--line)">
        <div class="card-s" style="margin:0 0 6px">Rule to finding to review item</div>
        ${DB.exceptions.length?DB.exceptions.map(e=>{ const r = DB.reviewQueue.find(x=>x.linked===e.id); return `<div class="link-row"><span class="mono" style="min-width:150px">${esc(e.rule)}</span><span class="mut3">→</span><a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a>${r?`<span class="mut3">→ ${esc(r.id)}</span>`:''}</div>`;}).join(''):'<p class="mut" style="font-size:13px">No findings in this run.</p>'}
      </div>
    </section>
    <section class="card c12">
      <div class="card-h"><div><div class="card-t">Authority boundaries</div><div class="card-s">What the system may do, and who may decide</div></div></div>
      <div class="auth" style="border-top:none">
        <div><div class="w">The system does</div><div class="d">Validate inputs, compute allocations, liquidity and exceptions, draft a briefing and write audit evidence.</div></div>
        <div><div class="w">The system never does</div><div class="d">Execute trades, move cash, terminate managers, approve exceptions or present a draft as approved.</div></div>
        ${[...new Set(DB.reviewQueue.map(r=>r.owner))].map(o=>`<div><div class="w">${esc(o)}</div><div class="d">${DB.reviewQueue.filter(r=>r.owner===o).map(r=>`${esc(r.item)} (${esc(r.id)})`).join('; ')}</div></div>`).join('')}
      </div>
    </section>
  </div>
  ${foot()}`;
}

/* ============================================================
   COMMAND PALETTE
   ============================================================ */
const PAL = { items:[], idx:0 };
function palIndex(){
  return [
    ...NAV.flatMap(([g,items])=>items.map(([k,l])=>({g:'Pages', t:l, s:g, act:()=>goto(k)}))),
    {g:'Actions', t:'Open the guide', s:'4 steps', act:()=>{ overlaysClose(); tourOpen(0); }},
    {g:'Actions', t:'Start a new review', s:'your files', act:()=>startOver()},
    {g:'Actions', t:'Import run output', s:'.json', act:()=>{ overlaysClose(); $('#file-in').click(); }},
    {g:'Actions', t:'Copy contract example', s:'JSON', act:()=>{ overlaysClose(); copyText(contractTemplate(),'contract example'); }},
    ...DB.exceptions.map(e=>({g:'Findings', t:e.title, s:e.id, k:e.id+' '+e.rule+' '+e.category+' '+e.owner, act:()=>goto('exceptions', e.id)})),
    ...DB.reviewQueue.map(r=>({g:'Review items', t:r.item, s:r.id, k:r.id+' '+r.owner, act:()=>goto('exceptions', r.linked)})),
    ...DB.runs.map(r=>({g:'Runs', t:`${label(r.status)} · ${r.started}`, s:r.id.slice(-12), k:r.id+' '+r.status, act:()=>{ RUN_STATE.sel=r.id; goto('runs'); }})),
    ...BRIEF_SECTIONS.map(([id,l],i)=>({g:'Briefing sections', t:`${i+1}. ${l}`, s:'Briefing', act:()=>gotoSection(id)}))
  ];
}
function palRender(){
  const q = $('#pal-input').value.trim().toLowerCase();
  const all = palIndex();
  PAL.items = (q ? all.filter(i=>(i.t+' '+i.s+' '+(i.k||'')).toLowerCase().includes(q)) : all.filter(i=>i.g!=='Briefing sections')).slice(0,26);
  PAL.idx = Math.min(PAL.idx, Math.max(PAL.items.length-1,0));
  let last = '', html = '';
  PAL.items.forEach((it,i)=>{
    if(it.g!==last){ html += `<div class="pg">${it.g}</div>`; last = it.g; }
    html += `<button class="po ${i===PAL.idx?'on':''}" data-pi="${i}" role="option" aria-selected="${i===PAL.idx}"><span>${esc(it.t)}</span><span class="s">${esc(it.s)}</span></button>`;
  });
  $('#pal-results').innerHTML = html || '<div class="empty">Nothing matches that search.</div>';
  $('#pal-results .po.on')?.scrollIntoView({block:'nearest'});
}

/* ============================================================
   OVERLAYS & MOBILE NAV
   ============================================================ */
let lastFocus = null;
function openOverlay(sel){ lastFocus = document.activeElement; $('#scrim').classList.add('open'); $(sel).classList.add('open'); }
function palOpen(){ openOverlay('#palette'); $('#pal-input').value=''; PAL.idx=0; palRender(); $('#pal-input').focus(); }
function navOpen(){ lastFocus = document.activeElement; $('#side').classList.add('open'); $('#scrim').classList.add('open'); $('#menu-btn').setAttribute('aria-expanded','true'); $('#side .nav-item.active')?.focus(); }
function overlaysClose(){
  const wasOpen = document.querySelector('.palette.open,.sheet.open,.side.open');
  ['#scrim','#palette','#sheet','#err-sheet','#side'].forEach(s=>$(s).classList.remove('open'));
  $('#menu-btn').setAttribute('aria-expanded','false');
  if(wasOpen && lastFocus && document.contains(lastFocus)) lastFocus.focus();
}
const anyOverlay = () => !!document.querySelector('.palette.open,.sheet.open,.side.open,#tour.open');
const palIsOpen = () => $('#palette').classList.contains('open');

/* ============================================================
   ROUTER
   ============================================================ */
const ROUTES = { overview:renderOverview, exceptions:renderExceptions, briefing:renderBriefing, data:renderData, runs:renderRuns, policy:renderPolicy, system:renderSystem };
let currentRoute = ROUTES[location.hash.slice(1)] ? location.hash.slice(1) : 'overview';

function resetState(){
  Object.assign(EXC_STATE, { q:'', sev:'ALL', cat:'ALL', status:'ALL', sel:null });
  RUN_STATE.sel = null;
}
function render(){
  document.body.classList.toggle('is-setup', MODE==='setup');
  if(MODE==='setup'){ setupShell(); $('#page').innerHTML = renderSetup(); wireSetup(); return; }
  validate();
  decisionsEnsure();
  analystEnsure();
  $('#page').innerHTML = ROUTES[currentRoute]();
  $('#page').style.animation = 'none'; void $('#page').offsetWidth; $('#page').style.animation = '';
  renderShell();
  wireToc();
  wireDrop();
  smAfterRender();
  guideAfterRender(currentRoute);
}
function goto(route, excId){
  overlaysClose();
  if(excId){ Object.assign(EXC_STATE, { sel:excId, q:'', sev:'ALL', cat:'ALL', status:'ALL' }); }
  const changed = route !== currentRoute;
  currentRoute = route;
  render();
  $('#main').scrollTop = 0;
  if(changed){ try{ history.replaceState(null,'','#'+route); }catch(_){} }
  if(excId) document.querySelector(`[data-exc="${CSS.escape(excId)}"]`)?.scrollIntoView({block:'nearest'});
  $('#main').focus({preventScroll:true});
}
function gotoSection(id){
  if(currentRoute!=='briefing') goto('briefing'); else overlaysClose();
  requestAnimationFrame(()=>document.getElementById(id)?.scrollIntoView({behavior:'smooth', block:'start'}));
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
  const pi = t.closest('[data-pi]');          if(pi){ PAL.items[+pi.dataset.pi]?.act(); return; }
  if(t.closest('#scrim') || t.closest('#sheet-close') || t.closest('[data-close]')){ overlaysClose(); return; }
  if(t.closest('#menu-btn')){ navOpen(); return; }
  if(t.closest('#open-palette')){ palOpen(); return; }
  if(t.closest('[data-load]')){ $('#file-in').click(); return; }
  if(t.closest('[data-revert]')){ revertBundled(); return; }
  if(t.closest('[data-copy-contract]')){ copyText(contractTemplate(), 'contract example (sample run)'); return; }
  const nav = t.closest('[data-nav]');        if(nav){ goto(nav.dataset.nav); return; }
  const gs = t.closest('[data-scroll-to]');   if(gs){ e.preventDefault(); gotoSection(gs.dataset.scrollTo); return; }
  const gid = t.closest('[data-scroll-to-id]'); if(gid){ e.preventDefault(); goto(gid.dataset.goto); requestAnimationFrame(()=>document.getElementById(gid.dataset.scrollToId)?.scrollIntoView({block:'start'})); return; }
  const g = t.closest('[data-goto]');         if(g){ e.preventDefault(); goto(g.dataset.goto); return; }
  const ge = t.closest('[data-goto-exc]');    if(ge){ e.preventDefault(); goto('exceptions', ge.dataset.gotoExc); return; }
  const gr = t.closest('[data-goto-run]');    if(gr){ e.preventDefault(); RUN_STATE.sel = gr.dataset.gotoRun; goto('runs'); return; }
  const exc = t.closest('[data-exc]');        if(exc){ EXC_STATE.sel = exc.dataset.exc; refreshExceptions(); return; }
  const run = t.closest('[data-run]');        if(run){ RUN_STATE.sel = run.dataset.run; render(); return; }
  const cp = t.closest('[data-copy]');        if(cp){ copyText(cp.dataset.copy, cp.dataset.copyWhat); return; }
  const cj = t.closest('[data-copy-json]');
  if(cj){
    const s = DB.exceptions.find(x=>x.id===cj.dataset.copyJson);
    copyText(JSON.stringify({exception_id:s.id, category:s.category, severity:s.severity, status:s.status, rule:s.rule, provisional_by:provisionalBy(s), facts:s.facts}, null, 2), 'JSON payload');
    return;
  }
  const fs = t.closest('[data-fsev]');        if(fs){ EXC_STATE.sev = fs.dataset.fsev; refreshExceptions(); return; }
  if(t.closest('[data-reset]')){ Object.assign(EXC_STATE,{q:'',sev:'ALL',cat:'ALL',status:'ALL'}); render(); return; }
  const sc = t.closest('[data-scroll]');
  if(sc){ e.preventDefault(); document.getElementById(sc.dataset.scroll)?.scrollIntoView({behavior:'smooth', block:'start'}); return; }
  if(t.closest('#export-md')){
    $('#sheet-text').value = briefingMarkdown();
    openOverlay('#sheet'); $('#sheet-text').focus(); $('#sheet-text').setSelectionRange(0,0);
    return;
  }
  if(t.closest('#sheet-copy')){ copyText($('#sheet-text').value, `browser summary (${V.state})`); return; }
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
  if(anyOverlay() || currentRoute!=='exceptions') return;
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

render();
guideBoot();
setupProbe();
