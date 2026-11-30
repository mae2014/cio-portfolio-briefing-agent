/* ============================================================
   LANGUAGE AND FORMATS (docs/EDITORIAL.md)
   tr() reads the catalogue (src/cio_agent/locales, embedded by the build as CATALOG). FMT is the only place where an
   amount, a percentage or a date becomes text; same rule as src/cio_agent/formats.py (tests compare the two).
   ============================================================ */
let LANG = (() => { try { const v = JSON.parse(localStorage.getItem('cio.lang')); return v === 'fr' ? 'fr' : 'en'; } catch (_) { return 'en'; } })();
const tr = (key, params) => { const s = CATALOG[LANG][key]; return (s === undefined ? key : s).replace(/\{(\w+)\}/g, (m, k) => params && k in params ? params[k] : m); };
/* "one|many" or "none|one|many" */
const trn = (key, n, params) => { const f = (CATALOG[LANG][key] ?? key).split('|'), one = LANG === 'fr' ? n < 2 : n === 1;
  const s = f.length === 3 ? (n === 0 ? f[0] : one ? f[1] : f[2]) : one ? f[0] : f[1];
  return s.replace(/\{(\w+)\}/g, (m, k) => k === 'n' ? FMT.count(n) : params && k in params ? params[k] : m); };
const FX = {
  NB: ' ', units: { en: [[1e6, 'm'], [1e9, 'bn'], [1e12, 'tn']], fr: [[1e6, 'M'], [1e9, 'Md']] },
  months: { en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], fr: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'] },
  words: { en: ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'], fr: ['Aucun', 'Un', 'Deux', 'Trois', 'Quatre', 'Cinq', 'Six', 'Sept', 'Huit', 'Neuf', 'Dix', 'Onze', 'Douze'] },
  fixed: (v, d) => Math.abs(v).toFixed(d),
  digits: s => { const [w, r] = s.split('.'); return w.replace(/\B(?=(\d{3})+$)/g, LANG === 'en' ? ',' : ' ') + (r ? (LANG === 'en' ? '.' : ',') + r : ''); },
  sign: (v, s, plus) => (!/[1-9]/.test(s) ? '' : v < 0 ? '−' : plus ? '+' : '') + s,
  short(v, extra = 0) {
    const size = Math.abs(v);
    if (Math.floor(size + .5) < 1e6) return FX.sign(v, FX.digits(FX.fixed(size, Math.min(extra, 2))));
    let scaled, name;
    for ([scaled, name] of FX.units[LANG].map(([u, n]) => [size / u, n]))
      for (const d of [2, 1, 0]) if (+FX.fixed(scaled, d) < 10 ** (3 - d)) return FX.sign(v, FX.digits(FX.fixed(scaled, d + extra))) + FX.NB + name;
    return FX.sign(v, FX.digits(FX.fixed(scaled, extra))) + FX.NB + name;
  },
  ymd: s => { const m = String(s ?? '').match(/(\d{4})-(\d{2})-(\d{2})/); return m ? [+m[1], +m[2], +m[3]] : null; },
  limit: () => typeof DB === 'undefined' ? null : DB.validationPolicy?.liquidityFloor ?? null,
  limits: () => typeof DB === 'undefined' ? [] : [...DB.policy.flatMap(p => [p.min, p.max]), DB.validationPolicy.concentrationCapPct]
};
const FMT = {
  num: (v, d = 0, plus = false) => FX.sign(v, FX.digits(FX.fixed(v, d)), plus),
  count: n => FX.sign(n, FX.digits(FX.fixed(n, 0))),
  short(v, limit = FX.limit()) {
    if (limit != null && v !== limit) for (let e = 0; e < 10; e++) { const s = FX.short(v, e); if (s !== FX.short(limit, e)) return s; }
    return FX.short(v);
  },
  money: (v, limit = FX.limit()) => FMT.short(v, limit) + FX.NB + DB.reporting.currency,
  signed: v => { const s = FMT.short(v, null); return (v > 0 && /[1-9]/.test(s) ? '+' : '') + s + FX.NB + DB.reporting.currency; },
  full: v => FMT.num(v, Number.isInteger(v) ? 0 : 2) + FX.NB + DB.reporting.currency,
  column(values, limit = FX.limit()) {
    const top = Math.max(0, ...values.map(Math.abs)), U = FX.units[LANG];
    const [unit, name] = [...U].reverse().find(([u]) => Math.floor(top + .5) >= u) || [1, ''];
    let d = name ? 2 : 0;
    const raw = v => FMT.num(v / unit, d);
    while (d && d < 4 && values.some(v => v && !/[1-9]/.test(raw(v)))) d++;
    if (limit != null) while (d < 9 && values.some(v => v !== limit && raw(v) === raw(limit))) d++;
    return { header: (LANG === 'en' ? [DB.reporting.currency, name] : [name, DB.reporting.currency]).filter(Boolean).join(' '), cell: (v, plus = false) => FMT.num(v / unit, d, plus) };
  },
  pct(v, table = false, limits = FX.limits()) {
    let d = table ? 2 : 1; const L = limits.filter(x => x !== v);
    while (d < 6 && L.some(x => FX.fixed(x, d) === FX.fixed(v, d))) d++;
    return FMT.num(v, d) + FX.NB + '%';
  },
  points(v) { let d = 2; while (d < 6 && v && !/[1-9]/.test(FX.fixed(v, d))) d++; return FMT.num(v, d, true) + FX.NB + (LANG === 'en' ? 'pp' : 'pts'); },
  plain: v => { let s = FX.fixed(v, 6); if (s.includes('.')) s = s.replace(/0+$/, '').replace(/\.$/, ''); return FX.sign(v, FX.digits(s)); },
  one: v => FMT.plain(v) + FX.NB + '%',
  span: (a, b) => `${FMT.plain(a)}–${FMT.plain(b)}${FX.NB}%`,
  day: s => { const d = FX.ymd(s); return d ? `${d[2]}${FX.NB}${FX.months[LANG][d[1] - 1]}` : '—'; },
  dayYear: s => { const d = FX.ymd(s); return d ? `${FMT.day(s)}${FX.NB}${d[0]}` : '—'; },
  dayTable: s => { const d = FX.ymd(s); return !d ? '—' : LANG === 'en' ? FMT.dayYear(s) : `${String(d[2]).padStart(2, '0')}/${String(d[1]).padStart(2, '0')}/${d[0]}`; },
  period(a, b) {
    const A = FX.ymd(a), B = FX.ymd(b); if (!A || !B) return '—';
    return A[0] === B[0] && A[1] === B[1] ? `${A[2]}–${FMT.dayYear(b)}` : `${A[0] === B[0] ? FMT.day(a) : FMT.dayYear(a)} – ${FMT.dayYear(b)}`;
  },
  words: (n, fem = false) => { const w = FX.words[LANG][n]; return w === undefined ? FMT.count(n) : fem && LANG === 'fr' ? (n === 1 ? 'Une' : n === 0 ? 'Aucune' : w) : w; },
  times: v => '×' + FMT.plain(v),
  /* Local time of the review: the offset of its data cutoff. The zone is named only when the review gives a place. */
  moment(iso) {
    const ms = Date.parse(String(iso).replace(' UTC', 'Z').replace(' ', 'T')); if (isNaN(ms)) return '—';
    const m = String(DB.reporting.cutoffLocal || '').match(/([+-])(\d{2}):(\d{2})$/), off = m ? (m[1] === '-' ? -1 : 1) * (+m[2] * 60 + +m[3]) : 0;
    const s = new Date(ms + off * 6e4).toISOString();
    return `${FMT.dayYear(s)}, ${s.slice(11, 16)}`;
  },
  cutoff() { const c = DB.reporting.cutoffLocal || '', p = DB.reporting.place; return `${FMT.dayYear(c)}, ${c.slice(11, 16)}${p ? ` (${p})` : ''}`; },
  age: h => h == null ? '—' : Math.abs(h) < 72 ? trn('fmt.hours', Math.round(h)) : trn('fmt.days', Math.round(h / 24))
};
