/* ============================================================
   CONTRACT RULES — pure functions, no DOM. Loaded by the page and by node (tests/test_rules_js_parity.py).
   Mirrors contract/validate_contract.py: same rule IDs, wording, tolerances and verdicts.
   A change here must be made there, and the reverse.
   ============================================================ */
const CONTRACT_VERSION = '2.2.0';
const sevRank = {CRITICAL:0,HIGH:1,MEDIUM:2,LOW:3};
/* Strict: "YYYY-MM-DD HH:MM[:SS] UTC" or ...Z, same pattern as the Python validator */
const parseTs = s => { const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?\s*(?:UTC|Z)$/); if(!m) return null; const t = Date.UTC(+m[1],+m[2]-1,+m[3],+m[4],+m[5],+(m[6]||0)); const d = new Date(t); return (d.getUTCMonth()===+m[2]-1 && d.getUTCDate()===+m[3] && +m[4]<24 && +m[5]<60) ? t : null; };
const hoursOf = f => { const m = String(f).match(/^([\d.]+)\s*([hd])$/); return m ? +m[1] * (m[2]==='d'?24:1) : null; };

/* A-E1S (R-m2 of the L-3R review). The completeness text is read as Python's float() would read it (pyFloat) and as
   parseFloat() reads it; the lower, blocking, value wins, exactly as completeness_pct() in contract/validate_contract.py.
   Python's float(): white space of str.isspace() other than U+001C-U+001F stripped, any Unicode decimal digit, underscores between digits,
   inf, infinity and nan in any case; the trailing % signs are removed first, as Python's rstrip("%") does. */
const PY_SPACE = '\\t-\\r \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const PY_TRIM = new RegExp(`^[${PY_SPACE}]+|[${PY_SPACE}]+$`, 'g');
const PY_NUMBER = /^[+-]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][+-]?[0-9](?:_?[0-9])*)?$/;
const asciiDigits = t => t.replace(/\p{Nd}/gu, ch => { let cp = ch.codePointAt(0), start = cp;
  while(/\p{Nd}/u.test(String.fromCodePoint(start - 1))) start--;   /* Unicode decimal digits come in whole runs of 0 to 9 */
  return String((cp - start) % 10); });
function pyFloat(text){
  const t = asciiDigits(String(text).replace(PY_TRIM, ''));
  if(/^[+-]?(?:inf|infinity)$/i.test(t)) return t[0]==='-' ? -Infinity : Infinity;
  if(/^[+-]?nan$/i.test(t)) return NaN;
  return PY_NUMBER.test(t) ? Number(t.replace(/_/g, '')) : NaN;
}
const completenessPct = raw => { const s = String(raw);
  return Math.min(...[pyFloat(s.replace(/%+$/, '')), parseFloat(s)].map(v => Number.isNaN(v) ? -1 : v)); };

/* A-E1S (R-M10). Contract 2.2 does not require the six source files to be listed in inputs[]: a file listing fewer can
   be cleared, which is never proof of a complete review. Verdicts are unchanged; screens say "n of 6 required files
   listed" when n < 6. Same list and count as required_listed() in contract/validate_contract.py. */
const REQUIRED_INPUT_FILES = ['portfolio.csv','policy.csv','liquidity.csv','managers.csv','compliance.csv','meta.json'];
const requiredListed = d => REQUIRED_INPUT_FILES.filter(f => (Array.isArray(d && d.inputs) ? d.inputs : []).some(i => i && i.file === f)).length;

/* Input re-checks: age recomputed from timestamps against the run's own freshness limit (check_inputs in Python) */
function checkInputs(d){
  const vp = d.validationPolicy, appliesTo = vp.freshnessAppliesTo ?? 'all';
  return d.inputs.map(i=>{
    const ref = parseTs(d.reporting.cutoff), t = parseTs(i.asOf);
    let h = null, ageIssue = null;
    if(ref==null) ageIssue = 'reporting cutoff timestamp is unreadable';
    else if(t==null) ageIssue = 'as-of timestamp is unreadable';
    else if(t > ref) ageIssue = 'as-of timestamp is later than the data cutoff';
    else h = (ref - t) / 36e5;
    const declaredH = hoursOf(i.freshness);
    const ageMismatch = h!=null && (declaredH==null || Math.abs(declaredH - h) > 1);
    const applies = appliesTo==='all';   /* any other value is refused by checkSchema */
    const fresh = ageIssue ? 'FAIL' : !applies ? 'EXEMPT' : h <= vp.freshnessMaxH ? 'PASS' : 'FAIL';
    let complete = 'NOT_MEASURED', pctv = null;
    if(i.completeness != null){ pctv = completenessPct(i.completeness); complete = pctv >= 100 ? 'PASS' : 'FAIL'; }
    const schema = i.schema === 'VALID' ? 'PASS' : 'FAIL';
    const hashed = (i.sha256Verified === true && /^[0-9a-f]{64}$/.test(i.sha256)) ? 'PASS' : 'FAIL';
    const computed = (schema==='FAIL' || ageIssue || hashed==='FAIL') ? 'INVALID' : fresh==='FAIL' ? 'STALE' : complete==='FAIL' ? 'PARTIAL' : (i.status==='VERIFIED' ? 'VERIFIED' : 'VALID');
    return { file:i.file, kind:i.kind, fresh, ageH:h, ageIssue, declaredH, ageMismatch, complete, pct:pctv, schema, hashed, computed, declared:i.status, mismatch: computed!==i.status };
  });
}

/* D2 (2.2 security patch). freshnessAppliesTo is valid only when absent (meaning "all") or the text "all": every input is
   age-checked. The array of kinds accepted in 1245955 still exempted the unlisted ones, so it is withdrawn (L3-5). Anything
   else is a structure error, with the same code and words as contract/validate_contract.py. */
const FRESHNESS_SELECTOR_INVALID = 'FRESHNESS_SELECTOR_INVALID';
const FRESHNESS_SELECTOR_MESSAGE = `${FRESHNESS_SELECTOR_INVALID}: must be absent or "all"`;
const freshnessSelectorValid = vp => !Object.prototype.hasOwnProperty.call(vp, 'freshnessAppliesTo') || vp.freshnessAppliesTo === 'all';

/* ---------- contract shape (mirrors SHAPE in contract/validate_contract.py) ---------- */
const OPT = 'opt', NUL = 'nul';
/* liquidityStress: added in 2.1, absent in 2.0 files and when no scenario is configured.
   liquidityOpening: added in 2.2 (cash at the data cutoff tested against the floor), absent in earlier files. */
const OPTIONAL_BLOCKS = ['liquidityStress', 'liquidityOpening'];
const SHAPE = {
  reporting:{_:'object', f:{period:'string', asOf:'string', cutoff:'string', engineVersion:'string', runId:'string', currency:'string', committeeDate:'string',
    institution:['string',OPT], datasetId:['string',OPT], policyVersion:['string',NUL], sourceVerifiedClaim:['boolean',OPT], totalMarketValue:['number',OPT]}},
  validationPolicy:{_:'object', f:{freshnessMaxH:'number', allocationWatchBufferPp:'number', liquidityFloor:'number', concentrationCapPct:'number', engineChecks:['array',OPT]}},
  policy:{_:'array', f:{asset:'string', target:'number', current:'number', min:'number', max:'number', drift:'number', status:'string', concentrationStatus:'string', marketValue:['number',OPT]}},
  concentration:{_:'array', f:{limit:'string', rule:'string', observed:'number', limitPct:'number', status:'string', holder:'string'}},
  liquidity:{_:'array', f:{period:'string', inflows:'number', outflows:'number', netFlow:'number', projectedCash:'number', floor:'number', status:'string', note:['string',OPT]}},
  exceptions:{_:'array', f:{id:'string', title:'string', category:'string', severity:['string',NUL], materiality:['string',NUL], status:'string', owner:'string', rule:'string', ruleRef:'string',
    observed:'string', permitted:'string', deviation:'string', detected:'string', source:'string', risk:'string', action:['string',NUL], timeline:'object', trail:'array', facts:'object'}},
  reviewQueue:{_:'array', f:{id:'string', item:'string', owner:'string', authority:'string', due:'string', linked:'string', state:'string', nextStep:['string',OPT], rationale:['string',OPT]}},
  inputs:{_:'array', f:{file:'string', source:'string', owner:'string', asOf:'string', freshness:'string', schema:'string', classification:'string', status:'string', sha256:'string', sha256Verified:'boolean', kind:['string',OPT], completeness:['string',OPT]}},
  manifest:{_:'object', f:{fullHash:'string', inputsHashed:'number', verified:'number', generated:'string'}},
  runs:{_:'array', f:{id:'string', status:'string', engine:'string', findings:'number', approval:'string', briefingHash:'string', started:'string', errors:'number',
    period:['string',OPT], dataset:['string',OPT], reviewItems:['number',OPT], manifest:['string',OPT], artifact:['string',OPT], errorDetail:['string',OPT]}},
  liquidityStress:{_:'array', f:{name:'string', outflowMultiplier:'number', inflowHaircutPct:'number', startingCash:'number', path:'array',
    lowestCash:'number', lowestPeriod:'string', firstBreach:['string',NUL], fundingGap:'number', description:['string',OPT]}},
  liquidityOpening:{_:'object', f:{asOf:'string', cash:'number', floor:'number', status:'string', shortfall:'number', assetClass:'string'}}
};
const typeOf = v => Array.isArray(v) ? 'array' : v===null ? 'null' : typeof v;
const contractMinor = d => { const p = String(d.contractVersion||'').split('.'); return p.length===3 && /^\d+$/.test(p[1]) ? +p[1] : null; };
/* liquidityOpening is optional only in files older than 2.2; a 2.2+ file without it is incomplete, not a pass */
const openingRequired = d => { const m = contractMinor(d); return m!==null && m>=2; };
function checkSchema(d){
  const errs = [];
  if(typeOf(d)!=='object') return [{p:'$', m:'Top level must be a JSON object'}];
  const major = CONTRACT_VERSION.split('.')[0];
  if(String(d.contractVersion||'').split('.')[0] !== major) errs.push({p:'contractVersion', m:`Expected major version ${major}, got ${JSON.stringify(d.contractVersion)}`});
  for(const [k,spec] of Object.entries(SHAPE)){
    const v = d[k];
    if(OPTIONAL_BLOCKS.includes(k) && v==null){ if(k==='liquidityOpening' && openingRequired(d)) errs.push({p:k, m:'Missing (required from contract 2.2)'}); continue; }
    if(typeOf(v)!==spec._){ errs.push({p:k, m:`Expected ${spec._}`}); continue; }
    const rows = spec._==='array' ? v : [v];
    rows.forEach((row,i)=>{
      const at = spec._==='array' ? `${k}[${i}]` : k;
      if(typeOf(row)!=='object'){ errs.push({p:at, m:'Expected object'}); return; }
      for(const [f,s] of Object.entries(spec.f)){
        const [t, mode] = Array.isArray(s) ? s : [s, null];
        if(!(f in row)){ if(mode!==OPT) errs.push({p:`${at}.${f}`, m:'Missing'}); continue; }
        if(row[f]===null && mode===NUL) continue;
        if(typeOf(row[f])!==t) errs.push({p:`${at}.${f}`, m:`Wrong type (${typeOf(row[f])})`});
      }
    });
  }
  if(typeOf(d.validationPolicy)==='object' && !freshnessSelectorValid(d.validationPolicy))
    errs.push({p:'validationPolicy.freshnessAppliesTo', m:FRESHNESS_SELECTOR_MESSAGE, c:FRESHNESS_SELECTOR_INVALID});
  (d.exceptions||[]).forEach((e,i)=>{ if(e && typeOf(e.facts)==='object' && typeOf(e.facts.run)!=='string') errs.push({p:`exceptions[${i}].facts.run`, m:'Expected string'}); });
  ['runs','policy','liquidity','inputs'].forEach(k=>{ if(Array.isArray(d[k]) && !d[k].length) errs.push({p:k, m:'At least one entry is required'}); });
  return errs;
}

/* ---------- invariants: same IDs, wording and tolerances as the Python validator ---------- */
const EXC_STATUS = ['OPEN','INVESTIGATING','ACKNOWLEDGED','RESOLVED','CLOSED'];
const RUN_STATUS = ['DRAFT_CREATED','VALIDATED_ONLY','BLOCKED_DATA_QUALITY'];
const ALLOC_STATUS = ['OK','WATCH','BREACH'];
const HEX64 = /^[0-9a-f]{64}$/;
const dupes = arr => [...new Set(arr.filter((x,i)=>arr.indexOf(x)!==i))];
const allocTol = d => 0.05*d.policy.length + 1e-9;   /* 0.05 pp rounding per sleeve; see alloc_tolerance() */
function engineAllocStatus(p, buffer){              /* same comparison as cio_agent.rules.allocations */
  const w = p.current, lo = p.min, hi = p.max;
  if(w < lo - 1e-9 || w > hi + 1e-9) return 'BREACH';
  if(w <= lo + buffer + 1e-9 || w >= hi - buffer - 1e-9) return 'WATCH';
  return 'OK';
}
/* strict comparison of the exported doubles (files older than 2.2) */
const below = (cash, floor) => cash < floor;
/* ---------- exact replay of the liquidity trajectory (contract 2.2+, LIQ-001-SPEC P7) ----------
   Mirrors contract/validate_contract.py. A number's shortest round-trip text (String(x), the same digits as Python's
   repr) is the exact decimal the engine computed from; BigInt keeps every sum and product exact, and Number(text) is the
   one correctly rounded conversion back to a double. No tolerance: a contradiction of any size is reported. */
const X = v => { let t = String(v), e = 0; const neg = t[0]==='-'; if(neg) t = t.slice(1);
  const k = t.search(/e/i); if(k>=0){ e = +t.slice(k+1); t = t.slice(0,k); }
  const dot = t.indexOf('.'); if(dot>=0){ e -= t.length-dot-1; t = t.slice(0,dot)+t.slice(dot+1); }
  const m = BigInt(t); return {m: neg ? -m : m, e}; };
const xAlign = (a,b) => { const e = Math.min(a.e,b.e); return [a.m*10n**BigInt(a.e-e), b.m*10n**BigInt(b.e-e), e]; };
const xAdd = (a,b) => { const [p,q,e] = xAlign(a,b); return {m:p+q, e}; };
const xSub = (a,b) => { const [p,q,e] = xAlign(a,b); return {m:p-q, e}; };
const xMul = (a,b) => ({m:a.m*b.m, e:a.e+b.e});
const xLess = (a,b) => { const [p,q] = xAlign(a,b); return p<q; };
const xCmp = (a,b) => { const [p,q] = xAlign(a,b); return p<q ? -1 : p>q ? 1 : 0; };
const xNum = a => Number(`${a.m}e${a.e}`);
const xStatus = (cash, floor) => xLess(cash, floor) ? 'CONSTRAINT' : 'OK';
const contractExact = d => openingRequired(d) && d.liquidityOpening!=null;
function liquidityExact(d){
  const out = [], rows = d.liquidity, floor = d.validationPolicy.liquidityFloor;
  if(rows.map(r=>r.period).join() !== [...rows.map(r=>r.period)].sort().join()) out.push('periods are not in ascending order');
  let cash = X(d.liquidityOpening.cash);
  rows.forEach(r=>{
    if(r.floor !== floor) out.push(`${r.period}: floor ${r.floor} != validationPolicy.liquidityFloor ${floor}`);
    if(!(r.floor > 0)) out.push(`${r.period}: floor must be > 0`);
    const net = xSub(X(r.inflows), X(r.outflows));
    if(xNum(net) !== r.netFlow) out.push(`${r.period}: netFlow ${r.netFlow} != inflows - outflows (${xNum(net)})`);
    cash = xAdd(cash, net);
    if(xNum(cash) !== r.projectedCash) out.push(`${r.period}: projectedCash ${r.projectedCash} is not the cumulative cash ${xNum(cash)}`);
    if(!['OK','CONSTRAINT'].includes(r.status)) out.push(`${r.period}: unknown status ${r.status}`);
    else if(r.status !== xStatus(cash, X(r.floor))) out.push(`${r.period}: status ${r.status} contradicts the exact cash vs floor ${r.floor}`);
  });
  return out;
}
function liquidityProblems(d){
  if(contractExact(d)) return liquidityExact(d);
  const out = [], rows = d.liquidity;
  if(rows.map(r=>r.period).join() !== [...rows.map(r=>r.period)].sort().join()) out.push('periods are not in ascending order');
  rows.forEach((r,i)=>{
    if(Math.abs((r.inflows - r.outflows) - r.netFlow) > 0.01) out.push(`${r.period}: netFlow ${r.netFlow} != inflows - outflows`);
    if(i>0 && Math.abs(rows[i-1].projectedCash + r.netFlow - r.projectedCash) > 0.01) out.push(`${r.period}: projectedCash is not cumulative from ${rows[i-1].period}`);
    if(!['OK','CONSTRAINT'].includes(r.status)) out.push(`${r.period}: unknown status ${r.status}`);
    else if(below(r.projectedCash, r.floor) !== (r.status==='CONSTRAINT')) out.push(`${r.period}: status ${r.status} contradicts ${r.projectedCash} vs floor ${r.floor}`);
    if(!(r.floor > 0)) out.push(`${r.period}: floor must be > 0`);
  });
  return out;
}
function openingProblems(d){
  /* the cash at the data cutoff is the start of the forecast and is tested against the floor */
  const o = d.liquidityOpening; if(!o) return [];
  const out = [], base = d.liquidity, floor = d.validationPolicy.liquidityFloor;
  if(!/^\d{4}-\d{2}-\d{2}$/.test(o.asOf)) out.push(`asOf "${o.asOf}" is not a date`);
  else if(typeof d.reporting.cutoffLocal==='string' && o.asOf!==d.reporting.cutoffLocal.slice(0,10)) out.push(`asOf ${o.asOf} is not the data cutoff date ${d.reporting.cutoffLocal.slice(0,10)}`);
  if(o.shortfall < 0) out.push(`shortfall ${o.shortfall} is negative`);
  if(o.floor !== floor) out.push(`floor ${o.floor} != validationPolicy.liquidityFloor ${floor}`);
  const sleeve = d.policy.find(p=>p.asset===o.assetClass);
  if(!sleeve) out.push(`assetClass ${o.assetClass} is not an asset class of the policy table`);
  else if(sleeve.marketValue==null || sleeve.marketValue !== o.cash) out.push(`cash ${o.cash} != market value ${sleeve.marketValue} of the ${o.assetClass} sleeve`);
  if(base.length && xNum(xAdd(X(o.cash), xSub(X(base[0].inflows), X(base[0].outflows)))) !== base[0].projectedCash) out.push(`cash ${o.cash} is not the start of the liquidity forecast`);
  if(!['OK','CONSTRAINT'].includes(o.status)) out.push(`unknown status ${o.status}`);
  else if(below(o.cash, o.floor) !== (o.status==='CONSTRAINT')) out.push(`status ${o.status} contradicts ${o.cash} vs floor ${o.floor}`);
  if(o.shortfall !== (o.status==='CONSTRAINT' ? xNum(xSub(X(o.floor), X(o.cash))) : 0)) out.push(`shortfall ${o.shortfall} should be the floor minus the cash when below it, else 0`);
  return out;
}
function stressExact(d){
  /* 2.2+: each scenario replayed exactly from the opening cash with its own factors */
  const out = [], base = d.liquidity, o = d.liquidityOpening, floor = X(d.validationPolicy.liquidityFloor), scenarios = d.liquidityStress || [];
  dupes(scenarios.map(s=>s.name)).forEach(x=>out.push(`duplicate scenario ${x}`));
  for(const s of scenarios){
    const n = s.name;
    if(!(0<=s.outflowMultiplier && s.outflowMultiplier<=10 && 0<=s.inflowHaircutPct && s.inflowHaircutPct<=100)) out.push(`${n}: factors out of range`);
    if(s.startingCash !== o.cash) out.push(`${n}: startingCash ${s.startingCash} != opening cash ${o.cash}`);
    const path = s.path;
    if(path.map(p=>p.period).join() !== base.map(b=>b.period).join()){ out.push(`${n}: periods differ from the base liquidity forecast`); continue; }
    const h = X(s.inflowHaircutPct), keep = xSub({m:1n, e:0}, {m:h.m, e:h.e-2}), mult = X(s.outflowMultiplier);
    let cash = X(o.cash);
    const points = [{v:cash, period:o.asOf}];
    path.forEach((p,i)=>{
      const inflows = xMul(X(base[i].inflows), keep), outflows = xMul(X(base[i].outflows), mult);
      if(xNum(inflows) !== p.inflows || xNum(outflows) !== p.outflows) out.push(`${n} ${p.period}: flows are not the base flows scaled by the scenario`);
      const net = xSub(inflows, outflows);
      if(xNum(net) !== p.netFlow) out.push(`${n} ${p.period}: netFlow != inflows - outflows`);
      cash = xAdd(cash, net);
      if(xNum(cash) !== p.projectedCash) out.push(`${n} ${p.period}: projectedCash ${p.projectedCash} is not the cumulative cash ${xNum(cash)}`);
      if(p.status !== xStatus(cash, floor)) out.push(`${n} ${p.period}: status ${p.status} contradicts the exact cash vs floor`);
      points.push({v:cash, period:p.period});
    });
    const low = points.reduce((a,b)=>{ const c = xCmp(b.v, a.v); return c<0 || (c===0 && b.period<a.period) ? b : a; });
    const breach = (points.find(p=>xLess(p.v, floor))||{}).period ?? null;
    if(s.lowestCash !== xNum(low.v) || s.lowestPeriod !== low.period) out.push(`${n}: lowest point is ${xNum(low.v)} on ${low.period}`);
    if(s.firstBreach !== breach) out.push(`${n}: firstBreach should be ${breach}`);
    const gap = xLess(low.v, floor) ? xNum(xSub(floor, low.v)) : 0;
    if(s.fundingGap !== gap) out.push(`${n}: fundingGap should be ${gap}`);
  }
  return out;
}
function stressProblems(d){
  /* each scenario must be the base forecast scaled by its own factors, carried forward from the base start */
  if(contractExact(d)) return stressExact(d);
  const out = [], base = d.liquidity, floor = d.validationPolicy.liquidityFloor;
  const start = base[0].projectedCash - base[0].netFlow, scenarios = d.liquidityStress || [];
  dupes(scenarios.map(s=>s.name)).forEach(x=>out.push(`duplicate scenario ${x}`));
  for(const s of scenarios){
    const n = s.name, keep = 1 - s.inflowHaircutPct/100, mult = s.outflowMultiplier;
    if(!(0<=mult && mult<=10 && 0<=s.inflowHaircutPct && s.inflowHaircutPct<=100)) out.push(`${n}: factors out of range`);
    if(Math.abs(s.startingCash - start) > 0.01) out.push(`${n}: startingCash ${s.startingCash} != base start ${start}`);
    const path = s.path;
    if(path.map(p=>p.period).join() !== base.map(b=>b.period).join()){ out.push(`${n}: periods differ from the base liquidity forecast`); continue; }
    let cash = s.startingCash;
    path.forEach((p,i)=>{
      const b = base[i];
      if(Math.abs(p.inflows - b.inflows*keep) > 0.01 || Math.abs(p.outflows - b.outflows*mult) > 0.01) out.push(`${n} ${p.period}: flows are not the base flows scaled by the scenario`);
      if(Math.abs(p.netFlow - (p.inflows - p.outflows)) > 0.01) out.push(`${n} ${p.period}: netFlow != inflows - outflows`);
      cash += p.netFlow;
      if(Math.abs(p.projectedCash - cash) > 0.01) out.push(`${n} ${p.period}: projectedCash is not cumulative`);
      if(below(p.projectedCash, floor) !== (p.status==='CONSTRAINT')) out.push(`${n} ${p.period}: status ${p.status} contradicts floor ${floor}`);
    });
    const o = d.liquidityOpening;   /* from 2.2 the opening balance is part of the path */
    const points = [...(o ? [{period:o.asOf, projectedCash:s.startingCash, status: below(s.startingCash, floor) ? 'CONSTRAINT' : 'OK'}] : []), ...path];
    const low = [...points].sort((a,b)=>(a.projectedCash-b.projectedCash) || (a.period<b.period?-1:a.period>b.period?1:0))[0];
    const breach = (points.find(p=>p.status==='CONSTRAINT')||{}).period ?? null;
    const gap = below(low.projectedCash, floor) ? floor - low.projectedCash : 0;
    if(Math.abs(s.lowestCash - low.projectedCash) > 0.01 || s.lowestPeriod !== low.period) out.push(`${n}: lowest point is ${low.projectedCash} on ${low.period}`);
    if(s.firstBreach !== breach) out.push(`${n}: firstBreach should be ${breach}`);
    if(Math.abs(s.fundingGap - gap) > 0.01) out.push(`${n}: fundingGap should be ${gap}`);
  }
  return out;
}
const reportedRun = d => d.runs.find(r=>r.id===d.reporting.runId);
const INVARIANTS = [
  {id:'C01', level:'error', desc:'Identifiers are unique (exceptions, review items, runs, inputs, asset classes)',
   test:d=>[...dupes(d.exceptions.map(e=>e.id)).map(x=>`duplicate exception ${x}`), ...dupes(d.reviewQueue.map(r=>r.id)).map(x=>`duplicate review item ${x}`),
     ...dupes(d.runs.map(r=>r.id)).map(x=>`duplicate run ${x}`), ...dupes(d.inputs.map(i=>i.file)).map(x=>`duplicate input ${x}`), ...dupes(d.policy.map(p=>p.asset)).map(x=>`duplicate asset class ${x}`)]},
  {id:'C02', level:'error', desc:'Every review item links to an exception in this run',
   test:d=>d.reviewQueue.filter(r=>!d.exceptions.some(e=>e.id===r.linked)).map(r=>`${r.id} links to unknown ${r.linked}`)},
  {id:'C03', level:'error', desc:'Every exception was produced by the reported run',
   test:d=>d.exceptions.filter(e=>e.facts.run!==d.reporting.runId).map(e=>`${e.id} cites run ${e.facts.run}`)},
  {id:'C04', level:'error', desc:'The reported run exists, created a draft, and is not approved',
   test:d=>{ const r = reportedRun(d); return !r ? [`${d.reporting.runId} missing from runs`] : [...(r.status!=='DRAFT_CREATED'?[`${r.id} has status ${r.status}`]:[]), ...(r.approval!=='DRAFT_UNAPPROVED'?[`${r.id} approval is ${r.approval}`]:[])]; }},
  {id:'C05', level:'error', desc:'Policy bands are ordered: 0 <= min <= target <= max <= 100, current within 0-100',
   test:d=>d.policy.filter(p=>!(0<=p.min && p.min<=p.target && p.target<=p.max && p.max<=100 && p.current>=0 && p.current<=100)).map(p=>`${p.asset}: min ${p.min}, target ${p.target}, max ${p.max}, current ${p.current}`)},
  {id:'C06', level:'error', desc:'Current allocations sum to 100% (rounding tolerance 0.05 pp per sleeve)',
   test:d=>{ const t = d.policy.reduce((s,p)=>s+p.current,0), tol = allocTol(d); return Math.abs(t-100)>tol ? [`sum is ${t.toFixed(4)}%, tolerance +/- ${tol.toFixed(2)} pp`] : []; }},
  {id:'C07', level:'error', desc:'Liquidity is cumulative and consistent: netFlow = in - out, cash carried forward, status vs floor',
   test:d=>liquidityProblems(d)},
  {id:'C08', level:'error', desc:'Timestamps are readable UTC values (cutoff, input as-of, manifest, run start)',
   test:d=>[...(parseTs(d.reporting.cutoff)==null?[`reporting.cutoff "${d.reporting.cutoff}"`]:[]), ...d.inputs.filter(i=>parseTs(i.asOf)==null).map(i=>`${i.file} as-of "${i.asOf}"`),
     ...(parseTs(d.manifest.generated)==null?[`manifest.generated "${d.manifest.generated}"`]:[]), ...d.runs.filter(r=>parseTs(r.started)==null).map(r=>`run ${r.id} started "${r.started}"`)]},
  {id:'C09', level:'error', desc:'Enumerated fields use known values (severity, statuses, allocation and run states)',
   test:d=>[...d.exceptions.filter(e=>e.severity!=null && !(e.severity in sevRank)).map(e=>`${e.id} severity ${e.severity}`), ...d.exceptions.filter(e=>!EXC_STATUS.includes(e.status)).map(e=>`${e.id} status ${e.status}`),
     ...d.runs.filter(r=>!RUN_STATUS.includes(r.status)).map(r=>`${r.id} status ${r.status}`), ...d.policy.filter(p=>!ALLOC_STATUS.includes(p.status)).map(p=>`${p.asset} status ${p.status}`)]},
  {id:'C10', level:'error', desc:'Concentration status agrees with observed vs limit',
   test:d=>d.concentration.filter(c=>!['within','breach'].includes(c.status) || (c.observed > c.limitPct + 1e-9)!==(c.status==='breach')).map(c=>`${c.holder}: ${c.observed}% vs ${c.limitPct}% marked ${c.status}`)},
  {id:'C11', level:'error', desc:'Target allocations sum to 100% (rounding tolerance 0.05 pp per sleeve)',
   test:d=>{ const t = d.policy.reduce((s,p)=>s+p.target,0), tol = allocTol(d); return Math.abs(t-100)>tol ? [`targets sum to ${t.toFixed(4)}%, tolerance +/- ${tol.toFixed(2)} pp`] : []; }},
  {id:'C12', level:'error', desc:'Allocation status and drift agree with the band and the watch buffer (engine rule)',
   test:d=>[...d.policy.filter(p=>p.status!==engineAllocStatus(p, d.validationPolicy.allocationWatchBufferPp)).map(p=>`${p.asset}: marked ${p.status}, band gives ${engineAllocStatus(p, d.validationPolicy.allocationWatchBufferPp)}`),
     ...d.policy.filter(p=>Math.abs(p.current - p.target - p.drift) > 1e-6).map(p=>`${p.asset}: drift ${p.drift} != current - target`)]},
  {id:'C13', level:'error', desc:'Manifest is consistent: 64-hex hashes, hashed count equals inputs, verified <= hashed',
   test:d=>[...(HEX64.test(d.manifest.fullHash)?[]:['manifest.fullHash is not a SHA-256']), ...d.inputs.filter(i=>!HEX64.test(i.sha256)).map(i=>`${i.file} sha256 is not a SHA-256`),
     ...(d.manifest.inputsHashed!==d.inputs.length?[`inputsHashed ${d.manifest.inputsHashed} != ${d.inputs.length} inputs`]:[]), ...(d.manifest.verified>d.manifest.inputsHashed?[`verified ${d.manifest.verified} > hashed ${d.manifest.inputsHashed}`]:[])]},
  {id:'C14', level:'error', desc:'Liquidity stress scenarios are the base forecast scaled by their factors, cumulative and consistent',
   test:d=>stressProblems(d)},
  {id:'C15', level:'error', desc:'The opening cash is the start of the forecast and its status agrees with the floor',
   test:d=>openingProblems(d)},
  {id:'W01', level:'warning', desc:'Every allocation breach has an Allocation exception',
   test:d=>d.policy.filter(p=>p.status==='BREACH' && !d.exceptions.some(e=>e.category==='Allocation' && e.title.includes(p.asset))).map(p=>`${p.asset} breaches its band with no exception`)},
  {id:'W02', level:'warning', desc:'Every liquidity constraint has a Liquidity exception',
   test:d=>[...d.liquidity.filter(r=>r.status==='CONSTRAINT' && !d.exceptions.some(e=>e.category==='Liquidity' && e.title.includes(r.period))).map(r=>`${r.period} constraint with no exception`),
     ...[d.liquidityOpening].filter(o=>o && o.status==='CONSTRAINT' && !d.exceptions.some(e=>e.category==='Liquidity' && e.title.includes(o.asOf))).map(o=>`opening ${o.asOf} constraint with no exception`)]},
  {id:'W03', level:'warning', desc:'Declared input age matches the age computed from timestamps (+/- 1h)',
   test:(d,v)=>v.ageMismatches.map(c=>`${c.file}: declared ${c.declaredH}, computed ${c.ageH.toFixed(1)}h`)},
  {id:'W04', level:'warning', desc:'Declared input status matches the status computed here',
   test:(d,v)=>v.mismatches.map(c=>`${c.file}: declared ${c.declared}, computed ${c.computed}`)},
  {id:'W05', level:'warning', desc:'Every concentration breach has a Concentration exception',
   test:d=>d.concentration.filter(c=>c.status==='breach' && !d.exceptions.some(e=>e.category==='Concentration' && e.title.includes(c.holder))).map(c=>`${c.holder} above cap with no exception`)},
  {id:'W06', level:'warning', desc:'Run findings count equals the exceptions in the register',
   test:d=>{ const r = reportedRun(d); return r && r.findings!==d.exceptions.length ? [`run declares ${r.findings}, register holds ${d.exceptions.length}`] : []; }},
  {id:'W07', level:'warning', desc:'The opening cash was tested against the floor (recorded from contract 2.2)',
   test:d=>d.liquidityOpening!=null ? [] : [`no liquidityOpening in this ${d.contractVersion} file: the opening cash was not tested against the floor`]},
];
function runInvariants(d, v){
  return INVARIANTS.map(inv=>{ let out; try{ out = inv.test(d, v); }catch(err){ out = ['check could not run: ' + err.message]; } return { ...inv, violations:out }; });
}

/* Full verdict, as returned by validate_contract.validate() */
function evaluate(d){
  const structure = checkSchema(d);
  if(structure.length) return { state:'REJECTED', contract_accepted:false, data_quality_cleared:false, structure_errors:structure.map(e=>e.p), errors:[], warnings:[], failing_inputs:[] };
  const checks = checkInputs(d);
  const v = { checks, mismatches: checks.filter(c=>c.mismatch), ageMismatches: checks.filter(c=>c.ageMismatch) };
  const inv = runInvariants(d, v);
  const errors = inv.filter(c=>c.level==='error' && c.violations.length).map(c=>c.id);
  const warnings = inv.filter(c=>c.level==='warning' && c.violations.length).map(c=>c.id);
  const failing = checks.filter(c=>['STALE','PARTIAL','INVALID'].includes(c.computed)).map(c=>c.file);
  const state = errors.length ? 'REJECTED' : failing.length ? 'BLOCKED_DATA_QUALITY' : 'DATA_QUALITY_CLEARED';
  return { state, contract_accepted: !errors.length, data_quality_cleared: !errors.length && !failing.length, structure_errors:[], errors, warnings, failing_inputs: failing };
}
if(typeof module !== 'undefined' && module.exports) module.exports = { CONTRACT_VERSION, INVARIANTS, FRESHNESS_SELECTOR_INVALID, REQUIRED_INPUT_FILES, requiredListed, pyFloat, completenessPct, checkSchema, checkInputs, runInvariants, evaluate, X, xNum };
