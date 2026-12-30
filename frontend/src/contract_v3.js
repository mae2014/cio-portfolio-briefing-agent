/* ============================================================
   CONTRACT 3.0.0 — the browser's validator (docs/CONTRACT-3.0-SPEC.md, lot 1). Pure functions, no DOM.
   Twin of src/cio_agent/contract_v3.py: same stages, same codes, same verdicts. A change here must be made there, in
   contract/run_output.v3.schema.json and in contract/cases/v3, in the same commit (spec, group 16).
   3.0.0 files: the check table of section 8; all codes of the first failing stage, sorted, no later stage.
   2.0.0, 2.1.0, 2.2.0 files: their own rules, unchanged (contract_rules.js), with the listed differences of section 9.
   C10 and C12 judge the exact weight of each class (O-4, lot 3), as the engine does. Sources are never re-read in a browser.
   ============================================================ */
const CONTRACT3 = (() => {
const old = typeof module !== 'undefined' && module.exports ? require('./contract_rules.js')
  : { checkSchema, checkInputs, runInvariants, requiredListed };
const VERSION = '3.0.0', VERSIONS_2X = ['2.0.0', '2.1.0', '2.2.0'];
const UNREADABLE = 'UNREADABLE', REJECTED = 'REJECTED', BLOCKED = 'BLOCKED_DATA_QUALITY', CLEARED = 'DATA_QUALITY_CLEARED';
const MAX_DEPTH = 500, MAX_LABEL = 200, MAX_CLASSES = 10000, MAX_OPERAND = 256, MAX_FIGURE = 1024;

/* ISO 4217 List One published by SIX on 2026-09-17 (latest amendment then shown: 180), without XXX and XTS.
   Source and check: contract/iso4217.json. */
const CURRENCIES = new Set((
  'AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD CDF CHE CHF CHW ' +
  'CLF CLP CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL ' +
  'HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA ' +
  'MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD ' +
  'RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD ' +
  'USN UYI UYU UYW UZS VED VES VND VUV WST XAD XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XUA YER ZAR ' +
  'ZMW ZWG').split(' '));

/* ---------- shape of a 3.0.0 file (section 2.7) ----------
   's' text, 'n' number, 'm' number of 0 or more, 'i' whole number, 'b' true or false; '0' after the type: null allowed;
   '?' after the key: may be absent; [x]: array of x. Same notation and same table in contract_v3.py. */
const SHAPE3 = {
  contractVersion: 's',
  reporting: {'institution?':'s', period:'s', asOf:'s', cutoff:'s', 'cutoffLocal?':'s', committeeDate:'s', currency:'s', engineVersion:'s',
    runId:'s', 'datasetId?':'s', 'datasetType?':'s0', policyVersion:'s0', 'sourceVerifiedClaim?':'b', totalMarketValue:'n', 'language?':'s',
    'place?':'s', currencyBasis:'s', currencyList:{published:'s', amendment:'s'}},
  validationPolicy: {freshnessMaxH:'n', 'freshnessSource?':'s', allocationWatchBufferPp:'n', liquidityFloor:'n', concentrationCapPct:'n', 'engineChecks?':['s']},
  policy: [{asset:'s', target:'n', current:'n', min:'n', max:'n', drift:'n', status:'s', concentrationStatus:'s', marketValue:'m'}],
  concentration: [{limit:'s', rule:'s', observed:'n', limitPct:'n', status:'s', holder:'s'}],
  liquidity: [{period:'s', inflows:'n', outflows:'n', netFlow:'n', projectedCash:'n', floor:'n', status:'s', 'note?':'s'}],
  liquidityOpening: {asOf:'s', cash:'n', floor:'n', status:'s', shortfall:'n', assetClass:'s'},
  'liquidityStress?': [{name:'s', 'description?':'s', outflowMultiplier:'n', inflowHaircutPct:'n', startingCash:'n', lowestCash:'n', lowestPeriod:'s',
    firstBreach:'s0', fundingGap:'n', path:[{period:'s', inflows:'n', outflows:'n', netFlow:'n', projectedCash:'n', status:'s'}]}],
  exceptions: [{id:'s', title:'s', category:'s', severity:'s0', materiality:'s0', status:'s', owner:'s', rule:'s', ruleRef:'s', observed:'s',
    permitted:'s', deviation:'s', detected:'s', source:'s', risk:'s', action:'s0', timeline:{detected:'s', reviewDue:'s0'},
    trail:[{state:'s', ts:'s', note:'s'}], facts:'facts'}],
  reviewQueue: [{id:'s', item:'s', 'nextStep?':'s', owner:'s', authority:'s', due:'s', 'rationale?':'s', linked:'s', state:'s'}],
  inputs: [{file:'s', kind:'s', source:'s', owner:'s', asOf:'s0', asOfBasis:'s', freshness:'s0', classification:'s', schema:'s', status:'s',
    sha256:'s', sha256Verified:'b', 'completeness?':'s'}],
  inputsCleared: 'b',
  inputsClearanceCodes: ['s'],
  manifest: {fullHash:'s', inputsHashed:'i', verified:'i', generated:'s', 'datasetId?':'s', 'configSha256?':'s'},
  runs: [{id:'s', status:'s', engine:'s', findings:'i', approval:'s', briefingHash:'s', 'manifest?':'s', 'artifact?':'s', started:'s', errors:'i',
    'errorDetail?':'s', 'period?':'s', 'dataset?':'s', 'reviewItems?':'i'}],
  'artifacts?': {briefing:'s', briefingSha256:'s', audit:'s'},
  economicExposure: 'block'
};
const FACTS_COMMON = {run:'s', evaluated_by:'s', input_rows:'s'};
const FACTS = {
  allocation_band: {weight_pct:'n', min_pct:'n', max_pct:'n', target_pct:'n', drift_pp:'n'},
  concentration_cap: {weight_pct:'n', cap_pct:'n'},
  liquidity_floor: {projected_cash:'n', floor:'n', net_flow:'n'},
  compliance_register: {category:'s', source_ref:'s', materiality_provided:'s'},
  manager_watchlist: {asset_class:'s'}
};
const FACTS_OPENING = {opening_cash:'n', floor:'n', shortfall:'n'};   /* liquidity_floor, on the exception LIQ-OPENING */
const KEYS_2X = ['contractVersion','reporting','validationPolicy','policy','concentration','liquidity','exceptions','reviewQueue','inputs',
  'manifest','runs','artifacts','liquidityStress','liquidityOpening','economicExposure'];
const INPUT_KINDS = {'portfolio.csv':'portfolio','policy.csv':'policy','liquidity.csv':'liquidity','managers.csv':'managers','compliance.csv':'compliance','meta.json':'meta'};
const BASES = ['FILE','DECLARED','GENERATED','NOT_DECLARED'], CURRENCY_BASES = ['SOURCE_COLUMN','DECLARED'];
/* directive F, point 4: values the schema refuses and no rule C01-C15 covers are STRUCTURE in a 3.0.0 file */
const CATEGORIES = ['Allocation','Concentration','Liquidity','Compliance','Manager Oversight'], MATERIALITIES = ['HIGH','MEDIUM','LOW'],
  REVIEW_STATES = ['PROPOSED'], INPUT_SCHEMAS = ['VALID','INVALID'];   /* INVALID stays a clearance matter (stage 4) */
const SEVERITIES = ['CRITICAL','HIGH','MEDIUM','LOW'], EXCEPTION_STATUS = ['OPEN','INVESTIGATING','ACKNOWLEDGED','RESOLVED','CLOSED'];
const RUN_STATES = ['DRAFT_CREATED','VALIDATED_ONLY','BLOCKED_DATA_QUALITY'], BAND_STATUS = ['OK','WATCH','BREACH'], CASH_STATUS = ['OK','CONSTRAINT'];

/* ---------- text rules (section 2.2): code points, whole string, ASCII digits, explicit character sets ----------
   Unicode categories Cc and Cf, written out: the two languages, and two versions of one language, carry different tables. */
const CONTROL = '\\x00-\\x1f\\x7f-\\x9f';
const FORMAT = '\\u00ad\\u0600-\\u0605\\u061c\\u06dd\\u070f\\u0890\\u0891\\u08e2\\u180e\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u2064' +
  '\\u2066-\\u206f\\ufeff\\ufff9-\\ufffb\\u{110bd}\\u{110cd}\\u{13430}-\\u{1343f}\\u{1bca0}-\\u{1bca3}' +
  '\\u{1d173}-\\u{1d17a}\\u{e0001}\\u{e0020}-\\u{e007f}';
const SPACE = ' \\u00a0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const LABEL_FAULT = new RegExp(`[${CONTROL}${FORMAT}]|^[${SPACE}]|[${SPACE}]$`, 'u');
const CANONICAL = /^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?$/;
const WRITTEN = /^([+-]?)([0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?)([0-9]+))?$/;
const COMPLETENESS = /^(?:100(?:\.0+)?|[1-9]?[0-9](?:\.[0-9]+)?)%?$/;
const DAY = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/, SHA256 = /^[0-9a-f]{64}$/;
const TIMESTAMP = /^([0-9]{4})-([0-9]{2})-([0-9]{2})[ T]([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?[ \t\n\r\f\v]*(?:UTC|Z)$/;
const HOURS = /^([0-9]+(?:\.[0-9]*)?|\.[0-9]+)[ \t\n\r\f\v]*([hd])$/;
const points = s => { let n = 0; for(const _ of s) n++; return n; };
const byPoint = (a, b) => { const x = [...a], y = [...b], n = Math.min(x.length, y.length);
  for(let i=0; i<n; i++){ const d = x[i].codePointAt(0) - y[i].codePointAt(0); if(d) return d; } return x.length - y.length; };
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const isObject = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const isText = v => typeof v === 'string';
const own = (o, k) => isObject(o) && has(o, k) ? o[k] : undefined;
const fault = (code, path, message) => ({ code, path, message });
const sortedCodes = rows => [...new Set(rows.map(e => e.code))].sort();
const sameList = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);

/* ---------- reading (section 2.5) ---------- */
function readText(text){
  const data = JSON.parse(text), stack = [[data, 1]];
  while(stack.length){
    const [v, depth] = stack.pop();
    if(v !== null && typeof v === 'object'){
      if(depth > MAX_DEPTH) throw new Error('nested too deeply');
      for(const x of (Array.isArray(v) ? v : Object.values(v))) stack.push([x, depth + 1]);
    } else if(typeof v === 'number' && !Number.isFinite(v)) throw new Error('a number is not finite or overflows a double');
  }
  return data;
}

/* ---------- exact decimals: {m, e} is m x 10^e ---------- */
const dec = text => { const [, sign, digits, expSign, exp] = WRITTEN.exec(text), dot = digits.indexOf('.');
  const part = dot < 0 ? '' : digits.slice(dot + 1), m = BigInt((dot < 0 ? digits : digits.slice(0, dot) + part) || '0');
  return { m: sign === '-' ? -m : m, e: (exp ? Number(exp) * (expSign === '-' ? -1 : 1) : 0) - part.length }; };
const exact = n => dec(String(n));                         /* the shortest round-trip text, as Python's repr (section 6.1) */
const align = (a, b) => { const e = Math.min(a.e, b.e); return [a.m * 10n ** BigInt(a.e - e), b.m * 10n ** BigInt(b.e - e), e]; };
const add = (a, b) => { const [p, q, e] = align(a, b); return { m: p + q, e }; };
const sub = (a, b) => { const [p, q, e] = align(a, b); return { m: p - q, e }; };
const mul = (a, b) => ({ m: a.m * b.m, e: a.e + b.e });
const cmp = (a, b) => { const [p, q] = align(a, b); return p < q ? -1 : p > q ? 1 : 0; };
const toDouble = a => Number(`${a.m}e${a.e}`);
const canonical = a => { let { m, e } = a; if(m === 0n) return '0';
  while(e < 0 && m % 10n === 0n){ m /= 10n; e++; }
  if(e >= 0) return String(m * 10n ** BigInt(e));
  const digits = String(m).padStart(1 - e, '0'); return `${digits.slice(0, e)}.${digits.slice(e)}`; };
const percentOf = (total, pct) => { const r = mul(total, pct); return { m: r.m, e: r.e - 2 }; };
const over = (a, b) => { const gap = sub(a, b); return gap.m > 0n ? gap : { m: 0n, e: 0 }; };

/* ---------- stage 3: structure ---------- */
function hasType(v, kind){
  if(kind.endsWith('0')){ if(v === null) return true; kind = kind.slice(0, -1); }
  if(kind === 's') return isText(v);
  if(kind === 'b') return typeof v === 'boolean';
  return typeof v === 'number' && (kind === 'm' ? v >= 0 : kind === 'i' ? Number.isInteger(v) : true);
}
function walk(spec, value, path, errs){
  if(Array.isArray(spec)){
    if(!Array.isArray(value)){ errs.push(fault('STRUCTURE', path, 'expected an array')); return; }
    value.forEach((row, i) => walk(spec[0], row, `${path}[${i}]`, errs));
  } else if(isObject(spec)){
    if(!isObject(value)){ errs.push(fault('STRUCTURE', path || '$', 'expected an object')); return; }
    const known = new Set();
    for(const [raw, kind] of Object.entries(spec)){
      const optional = raw.endsWith('?'), key = optional ? raw.slice(0, -1) : raw, at = path ? `${path}.${key}` : key;
      known.add(key);
      if(kind === 'facts' || kind === 'block') continue;   /* checked by facts() and shapeBlock() */
      if(!has(value, key)){ if(!optional) errs.push(fault('STRUCTURE', at, 'missing')); }
      else walk(kind, value[key], at, errs);
    }
    for(const key of Object.keys(value)) if(!known.has(key)){
      const at = path ? `${path}.${key}` : key;
      errs.push(at === 'validationPolicy.freshnessAppliesTo' ? fault('FRESHNESS_SELECTOR_INVALID', at, 'the selector does not exist in contract 3.0')
        : fault(path ? 'UNKNOWN_KEY' : 'UNKNOWN_BLOCK', at, 'not defined by contract 3.0'));
    }
  } else if(!hasType(value, spec)) errs.push(fault('STRUCTURE', path, 'wrong type or range'));
}
function facts(e, at, errs){
  if(!isObject(e)) return;
  if(!has(e, 'facts')){ errs.push(fault('STRUCTURE', `${at}.facts`, 'missing')); return; }
  const rule = own(e, 'rule'), opening = rule === 'liquidity_floor' && own(e, 'id') === 'LIQ-OPENING';
  const spec = opening ? FACTS_OPENING : isText(rule) ? own(FACTS, rule) : undefined;
  if(spec === undefined){
    if(isText(rule)) errs.push(fault('UNKNOWN_KEY', `${at}.rule`, 'unknown finding rule'));
    if(!isObject(e.facts)) errs.push(fault('STRUCTURE', `${at}.facts`, 'expected an object'));
    return;
  }
  walk({ ...FACTS_COMMON, ...spec }, e.facts, `${at}.facts`, errs);
}
const label = (v, path, errs) => { if(isText(v) && (!v || LABEL_FAULT.test(v))) errs.push(fault('TEXT_RULE', path, 'empty, or a control, format or outer white-space character')); };
const objectRows = (d, key) => { const rows = own(d, key); return Array.isArray(rows) ? rows.map((r, i) => [i, r]).filter(([, r]) => isObject(r)) : []; };

const BLOCK_COMMON = {status:'s', method:'s', measure:'s', additive:'b', currency:'s'};
const BLOCK_KEYS = {
  CALCULATED: {...BLOCK_COMMON, portfolioTotal:'x', concentrationPct:'x', assets:'x'},
  NOT_CALCULATED: {...BLOCK_COMMON, code:'s'},
  WITHHELD: {...BLOCK_COMMON, codes:'x'}
};
const ASSET_KEYS = {asset:'s', marketValue:'x', minimumPct:'x', maximumPct:'x', upper:'x', lower:'x', concentration:'x', overlap:'x', dateBasis:'s'};
const LEXEME_ERRORS = ['NEGATIVE','TOO_LONG','PERCENT_RANGE','LIMIT_ORDER'];
function closed(value, keys, at, errs){
  /* exactly these keys, texts and booleans typed; every fault inside the block is EXPOSURE_SHAPE */
  if(!isObject(value)){ errs.push(fault('EXPOSURE_SHAPE', at, 'expected an object')); return false; }
  const names = Object.keys(keys), bad = [...names.filter(k => !has(value, k)), ...Object.keys(value).filter(k => !has(keys, k)),
    ...names.filter(k => has(value, k) && keys[k] !== 'x' && !hasType(value[k], keys[k]))];
  bad.forEach(k => errs.push(fault('EXPOSURE_SHAPE', `${at}.${k}`, 'missing, unexpected or wrong type')));
  return !bad.length;
}
const amountText = (v, limit, at, errs) => { if(points(v) > limit || !CANONICAL.test(v)) errs.push(fault('TEXT_RULE', at, `not canonical decimal text of at most ${limit} characters`)); };
function shapeFigure(value, at, errs, total=false){
  const state = own(value, 'state');
  if(state === 'UNAVAILABLE' && !total){
    if(closed(value, {state:'s', reason:'s'}, at, errs) && !['NOT_EXACT','INVALID'].includes(value.reason)) errs.push(fault('EXPOSURE_SHAPE', `${at}.reason`, 'unknown reason'));
    return;
  }
  const names = total ? ['amount'] : ['amount','limitAmount'];
  if(!closed(value, {state:'s', ...Object.fromEntries(names.map(n => [n, 's']))}, at, errs)) return;
  if(state !== 'AVAILABLE'){ errs.push(fault('EXPOSURE_SHAPE', `${at}.state`, 'unknown state')); return; }
  names.forEach(n => amountText(value[n], MAX_FIGURE, `${at}.${n}`, errs));
}
function shapeOperand(value, at, errs, limit=true){
  if(!isObject(value)){ errs.push(fault('EXPOSURE_SHAPE', at, 'expected an object')); return; }
  const reason = limit && !has(value, 'text') ? own(value, 'reason') : undefined;
  const keys = reason === 'NOT_EXACT' ? {reason:'s', pointer:'x'}
    : reason === 'INVALID' ? {reason:'s', error:'s', pointer:'x', [has(value, 'lexeme') ? 'lexeme' : 'lexemeOmitted']:'s'} : {text:'s', pointer:'x'};
  const ok = closed(value, keys, at, errs);
  if(ok && has(value, 'text')) amountText(value.text, MAX_OPERAND, `${at}.text`, errs);
  if(ok && reason === 'INVALID'){
    if(!LEXEME_ERRORS.includes(value.error)) errs.push(fault('EXPOSURE_SHAPE', `${at}.error`, 'unknown error'));
    if(has(value, 'lexemeOmitted') && value.lexemeOmitted !== 'TOO_LONG') errs.push(fault('EXPOSURE_SHAPE', `${at}.lexemeOmitted`, 'must be TOO_LONG'));
    if(has(value, 'lexeme') && points(value.lexeme) > MAX_OPERAND) errs.push(fault('TEXT_RULE', `${at}.lexeme`, `over ${MAX_OPERAND} characters`));
  }
  if(has(value, 'pointer')) closed(value.pointer, isObject(value.pointer) && has(value.pointer, 'setting') ? {setting:'s'} : {inputFile:'s', record:'i', column:'s'}, `${at}.pointer`, errs);
}
function shapeBlock(d, errs){
  const at = 'economicExposure';
  if(!has(d, at)){ errs.push(fault('EXPOSURE_MISSING', at, 'required in contract 3.0')); return; }
  const block = d[at], status = own(block, 'status');
  if(!isText(status) || !has(BLOCK_KEYS, status)){ errs.push(fault('EXPOSURE_SHAPE', at, 'not an object with a known status')); return; }
  closed(block, BLOCK_KEYS[status], at, errs);
  for(const [key, value] of [['method','evi-exposure/1'],['measure','CAPITAL_EXPOSURE'],['additive',false]])
    if(has(block, key) && block[key] !== value) errs.push(fault('EXPOSURE_SHAPE', `${at}.${key}`, 'wrong constant'));
  if(status === 'WITHHELD' && has(block, 'codes') && !(Array.isArray(block.codes) && block.codes.every(isText))) errs.push(fault('EXPOSURE_SHAPE', `${at}.codes`, 'expected an array of texts'));
  if(status !== 'CALCULATED') return;
  if(has(block, 'portfolioTotal')) shapeFigure(block.portfolioTotal, `${at}.portfolioTotal`, errs, true);
  if(has(block, 'concentrationPct')) shapeOperand(block.concentrationPct, `${at}.concentrationPct`, errs);
  if(!has(block, 'assets')) return;
  if(!Array.isArray(block.assets)){ errs.push(fault('EXPOSURE_SHAPE', `${at}.assets`, 'expected an array')); return; }
  block.assets.forEach((row, i) => {
    const here = `${at}.assets[${i}]`;
    closed(row, ASSET_KEYS, here, errs);
    if(!isObject(row)) return;
    label(own(row, 'asset'), `${here}.asset`, errs);
    for(const key of ['marketValue','minimumPct','maximumPct']) if(has(row, key)) shapeOperand(row[key], `${here}.${key}`, errs, key !== 'marketValue');
    for(const key of ['upper','lower','concentration']) if(has(row, key)) shapeFigure(row[key], `${here}.${key}`, errs);
    if(has(row, 'overlap') && row.overlap !== null && typeof row.overlap !== 'boolean') errs.push(fault('EXPOSURE_SHAPE', `${here}.overlap`, 'expected true, false or null'));
  });
}
function configPointer(d){
  /* true when an operand of the block points to a configuration file (sections 2.7 and 6.2) */
  const block = own(d, 'economicExposure'); if(!isObject(block)) return false;
  const operands = [own(block, 'concentrationPct'), ...objectRows(block, 'assets').flatMap(([, r]) => ['marketValue','minimumPct','maximumPct'].map(k => own(r, k)))];
  return operands.some(o => { const s = own(own(o, 'pointer'), 'setting'); return isText(s) && s.startsWith('config:'); });
}
function stageStructure(d){
  const errs = [];
  walk(SHAPE3, d, '', errs);
  objectRows(d, 'exceptions').forEach(([i, e]) => facts(e, `exceptions[${i}]`, errs));
  for(const key of ['runs','policy','liquidity']) if(Array.isArray(own(d, key)) && !d[key].length) errs.push(fault('STRUCTURE', key, 'at least one entry is required'));   /* an empty inputs[] is INPUT_SET */
  const reporting = own(d, 'reporting'), manifest = own(d, 'manifest'), basis = own(reporting, 'currencyBasis'), published = own(own(reporting, 'currencyList'), 'published');
  if(isText(basis) && !CURRENCY_BASES.includes(basis)) errs.push(fault('STRUCTURE', 'reporting.currencyBasis', 'unknown value'));
  if(isText(published) && !DAY.test(published)) errs.push(fault('TEXT_RULE', 'reporting.currencyList.published', 'expected YYYY-MM-DD'));
  if(isObject(manifest) && has(manifest, 'configSha256') !== configPointer(d))
    errs.push(fault(has(manifest, 'configSha256') ? 'UNKNOWN_KEY' : 'STRUCTURE', 'manifest.configSha256', 'present if and only if a pointer uses config:'));
  objectRows(d, 'exceptions').forEach(([i, e]) => {
    for(const [key, allowed] of [['category', CATEGORIES], ['materiality', MATERIALITIES]])
      if(isText(own(e, key)) && !allowed.includes(e[key])) errs.push(fault('STRUCTURE', `exceptions[${i}].${key}`, 'unknown value'));
    if(isText(own(e, 'detected')) && !TIMESTAMP.test(e.detected)) errs.push(fault('STRUCTURE', `exceptions[${i}].detected`, "not a UTC timestamp of the schema's form"));
  });
  objectRows(d, 'reviewQueue').forEach(([i, r]) => {
    if(isText(own(r, 'state')) && !REVIEW_STATES.includes(r.state)) errs.push(fault('STRUCTURE', `reviewQueue[${i}].state`, 'a review item is only PROPOSED in a run file'));
  });
  const brief = own(own(d, 'artifacts'), 'briefingSha256');
  if(isText(brief) && !SHA256.test(brief)) errs.push(fault('STRUCTURE', 'artifacts.briefingSha256', 'not a lower-case SHA-256'));
  objectRows(d, 'policy').forEach(([i, r]) => label(own(r, 'asset'), `policy[${i}].asset`, errs));
  objectRows(d, 'concentration').forEach(([i, r]) => label(own(r, 'holder'), `concentration[${i}].holder`, errs));
  objectRows(d, 'inputs').forEach(([i, r]) => {
    const b = own(r, 'asOfBasis'), c = own(r, 'completeness');
    if(isText(b) && !BASES.includes(b)) errs.push(fault('STRUCTURE', `inputs[${i}].asOfBasis`, 'unknown value'));
    if(isText(own(r, 'schema')) && !INPUT_SCHEMAS.includes(r.schema)) errs.push(fault('STRUCTURE', `inputs[${i}].schema`, 'unknown value'));
    if(isText(c) && !COMPLETENESS.test(c)) errs.push(fault('TEXT_RULE', `inputs[${i}].completeness`, 'expected a percentage from 0 to 100'));
  });
  shapeBlock(d, errs);
  return errs;
}

/* ---------- stage 4: inputs ---------- */
function timestamp(text){
  /* seconds since 1970-01-01 UTC, else null; own calendar, since Date.UTC reads the years 0 to 99 as 1900 to 1999 */
  const m = isText(text) ? TIMESTAMP.exec(text) : null; if(!m) return null;
  const [year, month, day, hour, minute, second] = m.slice(1).map(g => +(g || 0)), leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const lengths = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], q = Math.floor, y = year - 1;
  if(year < 1 || month < 1 || month > 12 || hour > 23 || minute > 59 || second > 59 || day < 1 || day > lengths[month-1]) return null;
  const days = y*365 + q(y/4) - q(y/100) + q(y/400) + lengths.slice(0, month-1).reduce((a, b) => a + b, 0) + day - 1;
  return (days - 719162)*86400 + hour*3600 + minute*60 + second;
}
function inputs3(d){
  /* each input's date, clearance codes and status, recomputed (section 3.4) */
  const limit = d.validationPolicy.freshnessMaxH, cutoff = timestamp(d.reporting.cutoff);
  return d.inputs.map(r => {
    const at = timestamp(r.asOf), codes = []; let age = null, fresh, computed;
    if(r.asOf === null){ fresh = 'UNKNOWN'; codes.push('INPUT_DATE_UNKNOWN'); }
    else if(r.asOfBasis === 'GENERATED') fresh = 'EXEMPT';
    else if(at > cutoff){ fresh = 'FAIL'; codes.push('INPUT_DATE_AFTER_CUTOFF'); }
    else { age = (cutoff - at)/3600; fresh = age <= limit ? 'PASS' : 'FAIL'; if(fresh === 'FAIL') codes.push('INPUT_STALE'); }
    if(r.schema !== 'VALID') codes.push('INPUT_SCHEMA_INVALID');
    if(r.sha256Verified !== true) codes.push('INPUT_HASH_MISMATCH');
    const measured = has(r, 'completeness') ? r.completeness : null, partial = measured !== null && !measured.startsWith('100');
    if(partial) codes.push('INPUT_PARTIAL');
    if(fresh === 'UNKNOWN') computed = 'UNDATED';
    else if(r.schema !== 'VALID' || r.sha256Verified !== true || codes.includes('INPUT_DATE_AFTER_CUTOFF')) computed = 'INVALID';
    else if(fresh === 'FAIL') computed = 'STALE';
    else if(partial) computed = 'PARTIAL';
    else computed = r.status === 'VERIFIED' ? 'VERIFIED' : 'VALID';
    const declared = r.freshness !== null ? HOURS.exec(r.freshness) : null;
    return { file: r.file, as_of_basis: r.asOfBasis, freshness_status: fresh, age_h: age, declared_h: declared ? +declared[1]*(declared[2]==='d' ? 24 : 1) : null,
      computed_status: computed, declared_status: r.status, completeness: measured ?? 'NOT_MEASURED', codes: codes.sort() };
  });
}
const clearance = checks => [...new Set(checks.flatMap(c => c.codes))].sort();
function stageInputs(d){
  const errs = [], generated = d.manifest.generated, files = d.inputs.map(r => r.file);
  if(files.length !== 6 || new Set(files).size !== 6 || !d.inputs.every(r => own(INPUT_KINDS, r.file) === r.kind))
    errs.push(fault('INPUT_SET', 'inputs', 'exactly one entry for each of the six files, with its kind'));
  d.inputs.forEach((r, i) => {
    const at = `inputs[${i}]`, basis = r.asOfBasis, dated = r.asOf !== null;
    if((basis === 'FILE' && r.file !== 'portfolio.csv') || (basis === 'GENERATED' && !(r.file === 'meta.json' && r.kind === 'meta')))
      errs.push(fault('BASIS_NOT_ALLOWED', `${at}.asOfBasis`, `${basis} is not allowed on this file`));
    if(dated === (basis === 'NOT_DECLARED')) errs.push(fault('BASIS_NOT_ALLOWED', `${at}.asOf`, 'null if and only if NOT_DECLARED'));
    if((r.freshness === null) !== ['NOT_DECLARED','GENERATED'].includes(basis)) errs.push(fault('BASIS_NOT_ALLOWED', `${at}.freshness`, 'null if and only if NOT_DECLARED or GENERATED'));
    if(basis === 'GENERATED' && dated && r.asOf !== generated) errs.push(fault('BASIS_NOT_ALLOWED', `${at}.asOf`, 'GENERATED carries manifest.generated'));
    if(dated && timestamp(r.asOf) === null) errs.push(fault('C08', `${at}.asOf`, 'not a readable UTC timestamp'));
  });
  for(const [at, v] of [['reporting.cutoff', d.reporting.cutoff], ['manifest.generated', generated], ...d.runs.map((r, i) => [`runs[${i}].started`, r.started])])
    if(timestamp(v) === null) errs.push(fault('C08', at, 'not a readable UTC timestamp'));
  if(errs.length) return errs;
  const codes = clearance(inputs3(d));
  if(!sameList(d.inputsClearanceCodes, codes)) errs.push(fault('CLEARANCE_MISMATCH', 'inputsClearanceCodes', `recomputed: ${codes}`));
  if(d.inputsCleared !== !codes.length) errs.push(fault('CLEARANCE_MISMATCH', 'inputsCleared', `recomputed: ${!codes.length}`));
  return errs;
}

/* ---------- stage 5: the 2.2 rules, C01 to C15 except C08 ---------- */
const twiceIn = values => { const seen = new Set(), out = new Set(); values.forEach(v => seen.has(v) ? out.add(v) : seen.add(v)); return out; };
const totalOf = d => d.policy.reduce((t, p) => add(t, exact(p.marketValue)), { m: 0n, e: 0 });
const MARGIN = { m: 1n, e: -9 };                             /* the engine's margin, 1e-9 percentage point (section 2.8, O-4) */
/* The sign of (exact weight of the class - threshold), exactly: 100 x value against threshold x total (O-4). */
const above = (p, total, threshold) => cmp(mul({ m: 100n, e: 0 }, exact(p.marketValue)), mul(threshold, total));
function band(p, buffer, total){                            /* the allocation status on the exact weight (O-4) */
  const lo = exact(p.min), hi = exact(p.max), buf = exact(buffer);
  if(above(p, total, sub(lo, MARGIN)) < 0 || above(p, total, add(hi, MARGIN)) > 0) return 'BREACH';
  return above(p, total, add(add(lo, buf), MARGIN)) <= 0 || above(p, total, sub(sub(hi, buf), MARGIN)) >= 0 ? 'WATCH' : 'OK';
}
function liquidityRules(d, err){
  const rows = d.liquidity, floor = d.validationPolicy.liquidityFloor;
  if(rows.some((r, i) => i && byPoint(rows[i-1].period, r.period) > 0)) err('C07', 'liquidity', 'periods are not in ascending order');
  let cash = exact(d.liquidityOpening.cash);
  rows.forEach((r, i) => {
    const at = `liquidity[${i}]`, net = sub(exact(r.inflows), exact(r.outflows)); cash = add(cash, net);
    if(r.floor !== floor || !(r.floor > 0)) err('C07', `${at}.floor`, 'must be the policy floor, above 0');
    if(toDouble(net) !== r.netFlow) err('C07', `${at}.netFlow`, 'not inflows minus outflows');
    if(toDouble(cash) !== r.projectedCash) err('C07', `${at}.projectedCash`, 'not the cumulative cash');
    if(!CASH_STATUS.includes(r.status) || (r.status === 'CONSTRAINT') !== (cmp(cash, exact(r.floor)) < 0)) err('C07', `${at}.status`, 'contradicts the cash and the floor');
  });
}
function stressRules(d, err){
  const base = d.liquidity, opening = d.liquidityOpening, scenarios = has(d, 'liquidityStress') ? d.liquidityStress : [], floor = exact(d.validationPolicy.liquidityFloor);
  twiceIn(scenarios.map(s => s.name)).forEach(n => err('C14', 'liquidityStress', `duplicate scenario ${n}`));
  scenarios.forEach((s, i) => {
    const at = `liquidityStress[${i}]`;
    if(!(s.outflowMultiplier >= 0 && s.outflowMultiplier <= 10 && s.inflowHaircutPct >= 0 && s.inflowHaircutPct <= 100)) err('C14', at, 'factors out of range');
    if(s.startingCash !== opening.cash) err('C14', `${at}.startingCash`, 'not the opening cash');
    if(!sameList(s.path.map(p => p.period), base.map(b => b.period))){ err('C14', `${at}.path`, 'periods differ from the base forecast'); return; }
    const cut = exact(s.inflowHaircutPct), keep = sub({ m: 1n, e: 0 }, { m: cut.m, e: cut.e - 2 }), times = exact(s.outflowMultiplier);
    let cash = exact(opening.cash), low = cash, lowPeriod = opening.asOf, breach = cmp(cash, floor) < 0 ? opening.asOf : null;
    s.path.forEach((p, j) => {
      const inflows = mul(exact(base[j].inflows), keep), outflows = mul(exact(base[j].outflows), times), net = sub(inflows, outflows);
      cash = add(cash, net);
      const under = cmp(cash, floor) < 0;
      if(toDouble(inflows) !== p.inflows || toDouble(outflows) !== p.outflows || toDouble(net) !== p.netFlow || toDouble(cash) !== p.projectedCash)
        err('C14', `${at}.path[${j}]`, 'not the base flows scaled by the scenario and carried forward');
      if(p.status !== (under ? 'CONSTRAINT' : 'OK')) err('C14', `${at}.path[${j}].status`, 'contradicts the cash and the floor');
      if(under && breach === null) breach = p.period;
      const order = cmp(cash, low);
      if(order < 0 || (order === 0 && byPoint(p.period, lowPeriod) < 0)){ low = cash; lowPeriod = p.period; }
    });
    if(s.lowestCash !== toDouble(low) || s.lowestPeriod !== lowPeriod) err('C14', `${at}.lowestCash`, 'not the lowest point of the path');
    if(s.firstBreach !== breach) err('C14', `${at}.firstBreach`, 'not the first period below the floor');
    if(s.fundingGap !== toDouble(over(floor, low))) err('C14', `${at}.fundingGap`, 'not the floor minus the lowest cash');
  });
}
function openingRules(d, err){
  const o = d.liquidityOpening, first = d.liquidity[0], at = 'liquidityOpening', local = own(d.reporting, 'cutoffLocal');
  if(!DAY.test(o.asOf) || (local !== undefined && o.asOf !== [...local].slice(0, 10).join(''))) err('C15', `${at}.asOf`, 'not the date of the data cutoff');
  if(o.floor !== d.validationPolicy.liquidityFloor) err('C15', `${at}.floor`, 'not the policy floor');
  const sleeve = d.policy.find(p => p.asset === o.assetClass);
  if(!sleeve || sleeve.marketValue !== o.cash) err('C15', `${at}.cash`, 'not the market value of the cash sleeve');
  if(toDouble(add(exact(o.cash), sub(exact(first.inflows), exact(first.outflows)))) !== first.projectedCash) err('C15', `${at}.cash`, 'not the start of the liquidity forecast');
  if(!CASH_STATUS.includes(o.status) || (o.status === 'CONSTRAINT') !== (o.cash < o.floor)) err('C15', `${at}.status`, 'contradicts the cash and the floor');
  const gap = o.status === 'CONSTRAINT' ? toDouble(sub(exact(o.floor), exact(o.cash))) : 0;
  if(o.shortfall !== gap || o.shortfall < 0) err('C15', `${at}.shortfall`, 'not the floor minus the cash when below it, else 0');
}
function stageRules(d){
  const errs = [], err = (code, path, message) => errs.push(fault(code, path, message)), policy = d.policy, runId = d.reporting.runId;
  for(const [block, field] of [['exceptions','id'],['reviewQueue','id'],['runs','id'],['inputs','file'],['policy','asset']])
    twiceIn(d[block].map(r => r[field])).forEach(v => err('C01', block, `duplicate ${v}`));
  const known = new Set(d.exceptions.map(e => e.id));
  d.reviewQueue.forEach((r, i) => { if(!known.has(r.linked)) err('C02', `reviewQueue[${i}].linked`, 'links to an unknown exception'); });
  d.exceptions.forEach((e, i) => {
    if(e.facts.run !== runId) err('C03', `exceptions[${i}].facts.run`, 'not the reported run');
    if(e.severity !== null && !SEVERITIES.includes(e.severity)) err('C09', `exceptions[${i}].severity`, 'unknown value');
    if(!EXCEPTION_STATUS.includes(e.status)) err('C09', `exceptions[${i}].status`, 'unknown value');
  });
  const run = d.runs.find(r => r.id === runId);
  if(!run || run.status !== 'DRAFT_CREATED' || run.approval !== 'DRAFT_UNAPPROVED') err('C04', 'runs', 'the reported run is missing, not a created draft, or approved');
  d.runs.forEach((r, i) => { if(!RUN_STATES.includes(r.status)) err('C09', `runs[${i}].status`, 'unknown value'); });
  const tolerance = 0.05*policy.length + 1e-9;
  if(Math.abs(policy.reduce((t, p) => t + p.current, 0) - 100) > tolerance) err('C06', 'policy', 'current weights do not sum to 100%');
  if(Math.abs(policy.reduce((t, p) => t + p.target, 0) - 100) > tolerance) err('C11', 'policy', 'targets do not sum to 100%');
  /* A weight is undefined for a book of zero, a duplicate class or a holder that is not a class (section 2.8, R3-1): C01,
     EXPOSURE_TOTAL or WEIGHT_MISMATCH reports that fault, and the comparison is not made here. */
  const names = policy.map(p => p.asset), twice = twiceIn(names), usable = totalOf(d).m !== 0n && Number.isFinite(toDouble(totalOf(d)));
  /* Under O-4 the weight is exact: a duplicate enters the total twice, and a total of zero or beyond a double is no usable
     total (EXPOSURE_TOTAL), so in each case every weight is undefined. */
  const weighed = new Set(usable && !twice.size ? names : []);
  const buffer = d.validationPolicy.allocationWatchBufferPp, total = totalOf(d), byClass = new Map(policy.map(p => [p.asset, p]));
  policy.forEach((p, i) => {
    if(!(0 <= p.min && p.min <= p.target && p.target <= p.max && p.max <= 100 && 0 <= p.current && p.current <= 100)) err('C05', `policy[${i}]`, 'limits not in order, or a weight outside 0 to 100');
    const listed = BAND_STATUS.includes(p.status);
    if(!listed) err('C09', `policy[${i}].status`, 'unknown value');
    if(!listed || (weighed.has(p.asset) && p.status !== band(p, buffer, total))) err('C12', `policy[${i}].status`, 'contradicts the band and the watch buffer');
    if(Math.abs(p.current - p.target - p.drift) > 1e-6) err('C12', `policy[${i}].drift`, 'not current minus target');
  });
  d.concentration.forEach((c, i) => {
    if(!['within','breach'].includes(c.status) || (weighed.has(c.holder) && (above(byClass.get(c.holder), total, add(exact(c.limitPct), MARGIN)) > 0) !== (c.status === 'breach'))) err('C10', `concentration[${i}].status`, 'contradicts the weight and the cap');
  });
  const m = d.manifest, hashes = [['manifest.fullHash', m.fullHash], ...d.inputs.map((r, i) => [`inputs[${i}].sha256`, r.sha256]), ...(has(m, 'configSha256') ? [['manifest.configSha256', m.configSha256]] : [])];
  hashes.forEach(([at, v]) => { if(!SHA256.test(v)) err('C13', at, 'not a SHA-256'); });
  if(m.inputsHashed !== d.inputs.length || m.verified > m.inputsHashed) err('C13', 'manifest', 'counts disagree with the inputs');
  liquidityRules(d, err); stressRules(d, err); openingRules(d, err);
  return errs;
}

/* ---------- stages 6 and 7: total and money ---------- */
function stageTotal(d){
  const total = totalOf(d), nearest = toDouble(total);
  return total.m === 0n || !Number.isFinite(nearest) || d.reporting.totalMarketValue !== nearest
    ? [fault('EXPOSURE_TOTAL', 'reporting.totalMarketValue', 'not the nearest double of the exact sum, or no usable total')] : [];
}
function exposureState(d, codes){
  /* the state the block must have, by precedence (section 4.1) */
  if(codes.length) return { status: 'WITHHELD', codes };
  if(d.policy.some(p => points(p.asset) > MAX_LABEL)) return { status: 'NOT_CALCULATED', code: 'LABEL_TOO_LONG' };
  if(d.policy.length > MAX_CLASSES) return { status: 'NOT_CALCULATED', code: 'TOO_MANY_CLASSES' };
  if(d.policy.some(p => canonical(exact(p.marketValue)).length > MAX_OPERAND)) return { status: 'NOT_CALCULATED', code: 'VALUE_TOO_LONG' };
  return { status: 'CALCULATED' };
}
function stageMoney(d){
  const errs = [], total = totalOf(d), cap = d.validationPolicy.concentrationCapPct;
  const allowed = mul({ m: 501n, e: -9 }, total);           /* 5e-7 + 1e-9 percentage point, times the total */
  const rows = new Map(d.concentration.map(c => [c.holder, c])), names = new Set(d.policy.map(p => p.asset));
  if(d.concentration.length !== d.policy.length || rows.size !== names.size || ![...rows.keys()].every(h => names.has(h))) errs.push(fault('WEIGHT_MISMATCH', 'concentration', 'not exactly one row per asset class'));
  d.concentration.forEach((c, i) => { if(c.limitPct !== cap) errs.push(fault('WEIGHT_MISMATCH', `concentration[${i}].limitPct`, 'not the concentration cap')); });
  d.policy.forEach((p, i) => {
    const value = exact(p.marketValue), gap = sub(mul(exact(p.current), total), { m: value.m, e: value.e + 2 }), row = rows.get(p.asset);
    if(cmp({ m: gap.m < 0n ? -gap.m : gap.m, e: gap.e }, allowed) > 0) errs.push(fault('WEIGHT_MISMATCH', `policy[${i}].current`, 'not the weight given by the market values'));
    if(row && row.observed !== p.current) errs.push(fault('WEIGHT_MISMATCH', `policy[${i}].asset`, 'concentration[].observed differs from current'));
    if(!['OK','BREACH'].includes(p.concentrationStatus) || (row && (p.concentrationStatus === 'BREACH') !== (row.status === 'breach'))) errs.push(fault('CONCENTRATION_STATUS', `policy[${i}].concentrationStatus`, 'contradicts the concentration row'));
  });
  const block = d.economicExposure, currency = d.reporting.currency, want = exposureState(d, clearance(inputs3(d)));
  if(!CURRENCIES.has(currency) || block.currency !== currency) errs.push(fault('CURRENCY', 'reporting.currency', "outside the pinned ISO 4217 list, or not the block's currency"));
  if(block.status !== want.status || own(block, 'code') !== want.code || (want.codes && !sameList(block.codes, want.codes))) errs.push(fault('EXPOSURE_STATUS', 'economicExposure.status', `recomputed: ${want.status} ${want.code || want.codes || ''}`.trim()));
  return errs;
}

/* ---------- stage 8: the block ---------- */
const stageClasses = d => sameList(d.economicExposure.assets.map(a => a.asset), d.policy.map(p => p.asset)) ? []
  : [fault('EXPOSURE_CLASSES', 'economicExposure.assets', 'not the classes of policy[], in the same order')];
function readingError(text){
  /* why a written limit cannot be used (section 4.2), or null; the text has the written form and at most 256 characters */
  const [, sign, digits, , exponent] = WRITTEN.exec(text);
  if(sign === '-' && /[1-9]/.test(digits)) return 'NEGATIVE';
  if(exponent && (exponent.replace(/^0+/, '').length > 4 || Number(exponent) > MAX_OPERAND)) return 'TOO_LONG';
  const value = dec(text);
  if(canonical(value).length > MAX_OPERAND) return 'TOO_LONG';
  return cmp(value, { m: 100n, e: 0 }) > 0 ? 'PERCENT_RANGE' : null;
}
function limitsOf(d){
  const b = d.economicExposure, at = 'economicExposure';
  return [[`${at}.concentrationPct`, b.concentrationPct, d.validationPolicy.concentrationCapPct, 'concentrationPct'],
    ...b.assets.flatMap((a, i) => [[`${at}.assets[${i}].minimumPct`, a.minimumPct, d.policy[i].min, `${a.asset}: minimumPct`],
      [`${at}.assets[${i}].maximumPct`, a.maximumPct, d.policy[i].max, `${a.asset}: maximumPct`]])];
}
function stageOperands(d){
  const errs = [], block = d.economicExposure, n = d.policy.length, used = { 'portfolio.csv': [], 'policy.csv': [] };
  if(!['settings:max_asset_class_concentration_pct', 'config:monitoring.max_asset_class_concentration_pct'].includes(block.concentrationPct.pointer.setting))
    errs.push(fault('POINTER', 'economicExposure.concentrationPct.pointer', 'not one of the two settings'));
  const basis = f => d.inputs.find(r => r.file === f).asOfBasis, weakest = [basis('portfolio.csv'), basis('policy.csv')].includes('DECLARED') ? 'DECLARED' : 'FILE';
  block.assets.forEach((a, i) => {
    const at = `economicExposure.assets[${i}]`, low = a.minimumPct, high = a.maximumPct;
    const records = [['marketValue','portfolio.csv','market_value'],['minimumPct','policy.csv','min_pct'],['maximumPct','policy.csv','max_pct']].map(([key, name, column]) => {
      const p = a[key].pointer;
      if(p.inputFile !== name || p.column !== column) errs.push(fault('POINTER', `${at}.${key}.pointer`, `not ${name}, ${column}`));
      return p.record; });
    used['portfolio.csv'].push(records[0]); used['policy.csv'].push(records[1]);
    if(records[1] !== records[2]) errs.push(fault('POINTER', at, 'the two limits are not on the same record'));
    if(a.dateBasis !== weakest) errs.push(fault('DATE_BASIS', `${at}.dateBasis`, `recomputed: ${weakest}`));
    /* directive F, point 3: the exact canonical writing of the number, not merely a text with the same double */
    if(a.marketValue.text !== canonical(exact(d.policy[i].marketValue))) errs.push(fault('CROSS_CHECK', `${at}.marketValue`, 'the text is not the canonical writing of the number of the file'));
    if(has(low, 'text') && has(high, 'text') && cmp(dec(low.text), dec(high.text)) > 0) errs.push(fault('LIMIT_ORDER', at, 'the exact minimum is above the exact maximum'));
    if(low.error === 'LIMIT_ORDER' || high.error === 'LIMIT_ORDER'){
      const lexemes = [low, high].map(o => o.error === 'LIMIT_ORDER' && has(o, 'lexeme') ? o.lexeme : null);
      if(!(lexemes.every(t => t !== null && WRITTEN.test(t) && readingError(t) === null) && cmp(dec(lexemes[0]), dec(lexemes[1])) > 0))
        errs.push(fault('REFUSAL_UNJUSTIFIED', at, 'LIMIT_ORDER needs both lexemes, the minimum above the maximum'));
    }
  });
  for(const [name, records] of Object.entries(used))
    if(new Set(records).size !== n || !records.every(r => r >= 2 && r <= n + 1)) errs.push(fault('POINTER', 'economicExposure.assets', `records of ${name} are not exactly 2 to ${n+1}`));
  for(const [at, o, number] of limitsOf(d)){
    if(has(o, 'text')){
      /* a text above 100 whose double is 100 must be INVALID (PERCENT_RANGE); given as text it is refused here */
      if(Number(o.text) !== number || readingError(o.text) !== null) errs.push(fault('CROSS_CHECK', at, 'the text is not a usable writing of the number of the file'));
    } else if(o.reason === 'INVALID'){
      if(!has(o, 'lexeme')){ if(o.error !== 'TOO_LONG') errs.push(fault('REFUSAL_UNJUSTIFIED', at, 'an omitted lexeme can only be TOO_LONG')); continue; }
      if(!WRITTEN.test(o.lexeme)){ errs.push(fault('CROSS_CHECK', at, 'the lexeme is not a written number')); continue; }
      if(Number(o.lexeme) !== number) errs.push(fault('CROSS_CHECK', at, 'the lexeme is not the number of the file'));
      if(o.error !== 'LIMIT_ORDER' && readingError(o.lexeme) !== o.error) errs.push(fault('REFUSAL_UNJUSTIFIED', at, 'the lexeme does not give the stated error'));
      if(o.error === 'LIMIT_ORDER' && at.endsWith('concentrationPct')) errs.push(fault('REFUSAL_UNJUSTIFIED', at, 'the cap has no order'));
    }
  }
  return errs;
}
function stageReplay(d){
  const errs = [], block = d.economicExposure, total = totalOf(d);
  if(block.portfolioTotal.amount !== canonical(total)) errs.push(fault('EXPOSURE_TOTAL', 'economicExposure.portfolioTotal', `recomputed: ${canonical(total)}`));
  block.assets.forEach((a, i) => {
    const held = exact(d.policy[i].marketValue), amounts = {};
    for(const [key, o, above] of [['upper', a.maximumPct, true], ['lower', a.minimumPct, false], ['concentration', block.concentrationPct, true]]){
      const at = `economicExposure.assets[${i}].${key}`, figure = a[key];
      if(!has(o, 'text')){ if(figure.state !== 'UNAVAILABLE' || figure.reason !== o.reason) errs.push(fault('EXPOSURE_ABSENT', at, 'must be UNAVAILABLE with the reason of its limit')); continue; }
      const limit = percentOf(total, dec(o.text)); amounts[key] = above ? over(held, limit) : over(limit, held);
      if(figure.state !== 'AVAILABLE') errs.push(fault('EXPOSURE_ABSENT', at, 'UNAVAILABLE although its limit is known'));
      else if(figure.amount !== canonical(amounts[key]) || figure.limitAmount !== canonical(limit)) errs.push(fault('EXPOSURE_AMOUNT', at, `recomputed: ${canonical(amounts[key])}, limit ${canonical(limit)}`));
    }
    const overlap = amounts.upper && amounts.concentration ? amounts.upper.m !== 0n && amounts.concentration.m !== 0n : null;
    if(a.overlap !== overlap) errs.push(fault('EXPOSURE_OVERLAP', `economicExposure.assets[${i}].overlap`, 'differs from the replay'));
  });
  return errs;
}

/* ---------- warnings ---------- */
function warnings3(d, checks){
  const out = [], warn = (code, path, message) => out.push(fault(code, path, message)), o = d.liquidityOpening;
  const found = (category, text) => d.exceptions.some(e => e.category === category && e.title.includes(text));
  d.policy.forEach((p, i) => { if(p.status === 'BREACH' && !found('Allocation', p.asset)) warn('W01', `policy[${i}]`, `${p.asset} breaches its band with no exception`); });
  d.liquidity.forEach((r, i) => { if(r.status === 'CONSTRAINT' && !found('Liquidity', r.period)) warn('W02', `liquidity[${i}]`, `${r.period} constraint with no exception`); });
  if(o.status === 'CONSTRAINT' && !found('Liquidity', o.asOf)) warn('W02', 'liquidityOpening', `opening ${o.asOf} constraint with no exception`);
  checks.forEach((c, i) => {
    if(c.age_h !== null && (c.declared_h === null || Math.abs(c.declared_h - c.age_h) > 1)) warn('W03', `inputs[${i}].freshness`, `${c.file}: declared age differs from the computed age`);
    if(c.computed_status !== c.declared_status) warn('W04', `inputs[${i}].status`, `${c.file}: declared ${c.declared_status}, computed ${c.computed_status}`);
  });
  d.concentration.forEach((c, i) => { if(c.status === 'breach' && !found('Concentration', c.holder)) warn('W05', `concentration[${i}]`, `${c.holder} above cap with no exception`); });
  if(d.runs.find(r => r.id === d.reporting.runId).findings !== d.exceptions.length) warn('W06', 'runs', 'the findings count differs from the exceptions');
  if(d.economicExposure.status === 'CALCULATED') for(const [at, operand, , name] of limitsOf(d))
    if(!has(operand, 'text') && !has(operand, 'lexeme')) warn('W10', at, `${name}: the reason for the missing limit cannot be checked from the file`);
  return out;
}

/* ---------- verdict ---------- */
const STAGES = [['3', stageStructure], ['4', stageInputs], ['5', stageRules], ['6', stageTotal], ['7', stageMoney]];
const BLOCK_STAGES = [['8a', stageClasses], ['8b', stageOperands], ['8c', stageReplay]];
const report = (state, fileVersion, more) => ({ contract_version: VERSION, file_version: fileVersion, state, contract_accepted: state === BLOCKED || state === CLEARED,
  data_quality_cleared: state === CLEARED, stage: null, codes: [], errors: [], warning_codes: [], warnings: [], failing_inputs: [], inputs: [], sourceCheck: 'NOT_RUN', ...more });
const refused = (state, stage, errors, fileVersion=null) => report(state, fileVersion, { stage, errors, codes: sortedCodes(errors) });
function evaluate3(d){
  for(const [stage, check] of STAGES){ const errs = check(d); if(errs.length) return refused(REJECTED, stage, errs, VERSION); }
  if(d.economicExposure.status === 'CALCULATED')
    for(const [stage, check] of BLOCK_STAGES){ const errs = check(d); if(errs.length) return refused(REJECTED, stage, errs, VERSION); }
  const checks = inputs3(d), failing = checks.filter(c => c.codes.length).map(c => c.file), warnings = warnings3(d, checks);
  const notes = ['Structural and consistency validation only: who wrote the file, and the source files themselves, are not checked.'];
  if(checks.some(c => c.freshness_status === 'EXEMPT')) notes.push('meta.json is marked GENERATED by the file; this check cannot prove who wrote it.');
  return report(failing.length ? BLOCKED : CLEARED, VERSION, { warnings, warning_codes: sortedCodes(warnings), failing_inputs: failing, inputs: checks,
    freshness_max_h: d.validationPolicy.freshnessMaxH, notes });
}
/* O-2: in a 2.x file, a required input whose declared status is VALID never had an established date */
const undated2 = d => d.inputs.filter(i => own(INPUT_KINDS, i.file) !== undefined && i.status === 'VALID').map(i => i.file);
function evaluate2(d, version){
  if(has(d, 'economicExposure')) return refused(REJECTED, '3', [fault('EXPOSURE_SHAPE', 'economicExposure', 'no 2.x engine writes this block')], version);
  let structure, checks = [], invariants = [];
  try{
    structure = old.checkSchema(d);
    if(!structure.length){
      checks = old.checkInputs(d);
      invariants = old.runInvariants(d, { checks, mismatches: checks.filter(c => c.mismatch), ageMismatches: checks.filter(c => c.ageMismatch) });
    }
  }catch(err){ return refused(REJECTED, '3', [fault('STRUCTURE', '$', `the 2.x checks could not run: ${err.name}`)], version); }
  const rows = level => invariants.filter(c => c.level === level).flatMap(c => c.violations.map(v => fault(c.id, '', v)));
  const errors = [...structure.map(e => fault(e.c || 'STRUCTURE', e.p, e.m)), ...rows('error')];
  const warnings = [...rows('warning'), ...Object.keys(d).filter(k => !KEYS_2X.includes(k)).map(k => fault('W08', k, 'unknown block: not covered by the verdict'))];
  const undated = errors.length ? [] : undated2(d);
  const failing = structure.length ? [] : d.inputs.map(i => i.file).filter((f, i) => ['STALE','PARTIAL','INVALID'].includes(checks[i].computed) || undated.includes(f));
  const listed = old.requiredListed(d);
  return report(errors.length ? REJECTED : failing.length ? BLOCKED : CLEARED, version, { stage: structure.length ? '3' : errors.length ? '5' : null, errors, codes: sortedCodes(errors),
    warnings, warning_codes: sortedCodes(warnings), failing_inputs: failing, inputs: checks.map(c => undated.includes(c.file) ? { ...c, computed: 'UNDATED' } : c),
    freshness_max_h: own(own(d, 'validationPolicy'), 'freshnessMaxH') ?? null,
    notes: ['date basis not recorded', ...(listed < 6 ? [`incomplete input list: ${listed} of 6 required files listed`] : [])], undated_inputs: undated, required_files_listed: listed });
}
/* The verdict on the text, or on the bytes, of a run file. Never throws, whatever the file holds. */
function evaluateText(text){
  let d; try{ d = readText(text); }catch(err){ return refused(UNREADABLE, '1', [fault('UNREADABLE', '$', String(err.message || err))]); }
  const version = own(d, 'contractVersion');
  if(version === VERSION) return evaluate3(d);
  if(isText(version) && VERSIONS_2X.includes(version)) return evaluate2(d, version);
  return refused(REJECTED, '2', [fault('UNSUPPORTED_VERSION', 'contractVersion', 'supported: 2.0.0, 2.1.0, 2.2.0, 3.0.0')]);
}
function evaluateBytes(bytes){
  let text; try{ text = new TextDecoder('utf-8', { fatal: true }).decode(bytes); }catch(_){ return refused(UNREADABLE, '1', [fault('UNREADABLE', '$', 'not UTF-8')]); }
  return evaluateText(text);
}
return { VERSION, SHAPE3, FACTS, FACTS_COMMON, FACTS_OPENING, CURRENCIES, LABEL_FAULT, CATEGORIES, MATERIALITIES, REVIEW_STATES, INPUT_SCHEMAS, evaluateText, evaluateBytes, undated2,
  totalOf, toDouble, canonical };   // the last three for the group 8 test of the exact total (section 6.1)
})();
if(typeof module !== 'undefined' && module.exports) module.exports = CONTRACT3;
