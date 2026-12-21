'use strict';
/* Independent replay of an exposure report (EVI-001). Reads a JSON array of report texts on stdin; for each one, returns
   the list of disagreements. BigInt on scaled integers: no decimal library, no float, no code shared with Python. */
const TEXT = /^(0|[1-9][0-9]*)(\.[0-9]*[1-9])?$/;
const big = (t, w) => {
  if (typeof t !== 'string' || t.length > 2000 || !TEXT.test(t)) throw Error(`${w}: not canonical decimal text`);
  const [a, b = ''] = t.split('.'); return { n: BigInt(a + b), s: b.length };
};
const at = (x, s) => x.n * 10n ** BigInt(s - x.s);
const show = (n, s) => { if (n === 0n) return '0'; const d = n.toString().padStart(s + 1, '0');
  return s ? (d.slice(0, -s) + '.' + d.slice(-s)).replace(/0+$/, '').replace(/\.$/, '') : d; };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function replay(r) {
  const bad = [], differ = (w, got, want) => { if (!same(got, want)) bad.push(`${w}: ${JSON.stringify(got)} instead of ${JSON.stringify(want)}`); };
  differ('method', r.method, 'evi-exposure/1'); differ('measure', r.measure, 'CAPITAL_EXPOSURE'); differ('additive', r.additive, false);
  const gone = o => o.text === null, why = o => ({ reason: o.reason, source: o.source });
  const held = r.assets.map(a => a.marketValue), lost = held.filter(gone);
  let s = 0, T = 0n;
  if (!lost.length) { const v = held.map((o, i) => big(o.text, `assets.${i}.marketValue`)); s = Math.max(...v.map(x => x.s)); T = v.reduce((t, x) => t + at(x, s), 0n); }
  if (!lost.length && T === 0n) bad.push('total: zero');
  differ('total', r.total, lost.length ? { absent: lost.map(why), state: 'UNAVAILABLE', totalUnknown: true } : { amount: show(T, s), state: 'AVAILABLE' });
  const names = r.assets.map(a => a.asset); if (new Set(names).size !== names.length) bad.push('assets: duplicate');
  r.assets.forEach((a, i) => {
    const figure = (o, sign) => {
      const absent = [a.marketValue, o].filter(gone).map(why);
      if (absent.length || lost.length) return { absent, state: 'UNAVAILABLE', totalUnknown: lost.length > 0 };
      const p = big(o.text, o.source); if (p.n > 100n * 10n ** BigInt(p.s)) throw Error(`${o.source}: above 100`);
      const k = s + p.s + 2, limit = T * p.n, gap = sign * (at(big(a.marketValue.text, 'value'), k) - limit);   // limit = T x p / 100, over 10^k
      return { amount: show(gap > 0n ? gap : 0n, k), limit: show(limit, k), state: 'AVAILABLE' };
    };
    const up = figure(a.maximumPct, 1n), low = figure(a.minimumPct, -1n), cap = figure(r.concentrationPct, 1n);
    differ(`assets.${i}.upper`, a.upper, up); differ(`assets.${i}.lower`, a.lower, low); differ(`assets.${i}.concentration`, a.concentration, cap);
    differ(`assets.${i}.overlap`, a.overlap, up.state !== 'AVAILABLE' || cap.state !== 'AVAILABLE' ? null : up.amount !== '0' && cap.amount !== '0');
  });
  return bad;
}
const out = JSON.parse(require('node:fs').readFileSync(0, 'utf8')).map(t => { try { return replay(JSON.parse(t)); } catch (e) { return [String(e.message || e)]; } });
console.log(JSON.stringify(out));
