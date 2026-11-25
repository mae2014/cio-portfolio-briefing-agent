/* ============================================================
   LIQUIDITY CHART (interactive, no library)
   Every figure is a value of the run; the gap is that value minus the floor of the same date. Nothing is interpolated:
   the pointer snaps to the dates of the run. The scale never moves and text is never animated; only opacity is.
   ============================================================ */
const LC = { hidden: new Set(), i: null, series: [], points: [], geo: null };
const lcSigned = n => (n > 0 ? '+' : n < 0 ? '−' : '') + money(Math.abs(n));
const lcFinding = period => period && DB.exceptions.find(e => e.category === 'Liquidity' && (e.facts?.input_rows === `period = ${period}` || e.title.endsWith(' ' + period)));
function liqChart() {
  const vp = DB.validationPolicy, cashRow = DB.policy.find(p => /cash/i.test(p.asset));
  const start = (DB.liquidityStress || [])[0]?.startingCash ?? cashRow?.marketValue;
  if (start == null || !DB.liquidity.length) return '';
  LC.i = null;
  LC.points = [{ label: 'Start', full: 'Start, at the data cutoff', period: null, floor: vp.liquidityFloor },
    ...DB.liquidity.map(l => ({ label: fmtDay(l.period), full: `${fmtDay(l.period)} ${l.period.slice(0, 4)}`, period: l.period, floor: l.floor }))];
  const worst = facts().worstStress;
  const series = LC.series = [{ name: 'Forecast', v: [start, ...DB.liquidity.map(l => l.projectedCash)], cls: 'base' },
    ...(DB.liquidityStress || []).map(s => ({ name: s.name, v: [s.startingCash, ...s.path.map(p => p.projectedCash)], cls: s === worst ? 'worst' : 'stress' }))];
  const all = series.flatMap(s => s.v).concat([vp.liquidityFloor, 0]);
  const lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08;
  const W = 440, H = 220, L = 56, R = 58, T = 14, B = 26, n = LC.points.length;
  const x = i => L + i * (W - L - R) / (n - 1);
  const y = v => T + (hi + pad - v) / (hi - lo + 2 * pad) * (H - T - B);
  LC.geo = { x, W };
  const ticks = []; const mag = Math.pow(10, Math.floor(Math.log10((hi - lo) || 1))), step = mag * ((hi - lo) / mag > 5 ? 2 : 1);
  for (let v = Math.ceil((lo - pad) / step) * step; v <= hi + pad; v += step) ticks.push(v);
  const ends = series.map(s => ({ s, y: y(s.v[s.v.length - 1]) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
  const endY = s => ends.find(e => e.s === s).y , fl = y(vp.liquidityFloor);
  /* where a curve first goes below the floor, as a share of the width: the zone pulses once when the drawing gets there */
  const cross = series.reduce((best, s) => { for (let i = 1; i < n; i++) if (s.v[i - 1] >= LC.points[i - 1].floor && s.v[i] < LC.points[i].floor) { const at = (i - 1 + (s.v[i - 1] - vp.liquidityFloor) / ((s.v[i - 1] - s.v[i]) || 1)) / (n - 1); return best === null ? at : Math.min(best, at); } return best; }, null);
  const group = (s, k) => `<g class="lc-s ${LC.hidden.has(s.name) ? 'off' : ''}" data-series="${esc(s.name)}">
      <path class="lc-l ${s.cls}" d="${s.v.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ')}"/>
      ${s.v.map((v, i) => `<circle class="lc-d ${s.cls}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.cls === 'base' ? 3.4 : 2.4}"/>`).join('')}
      <text class="lc-end ${s.cls}" x="${W - R + 8}" y="${(endY(s) + 4).toFixed(1)}">${moneyM(s.v.at(-1))}</text>
      ${s.v.map((v, i) => { const p = LC.points[i]; return v < p.floor && lcFinding(p.period) ? `<circle class="lc-hit" data-lc-period="${esc(p.period)}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="9"/>` : ''; }).join('')}</g>`;
  return `<figure class="lc" id="liq-chart">
    <div class="lc-plot" tabindex="0" role="group" aria-label="Projected cash by date. Use the left and right arrows to read each date, Enter to open its finding.">
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Projected cash from ${moneyM(start)}: forecast reaches ${moneyM(series[0].v.at(-1))}; floor ${moneyM(vp.liquidityFloor)}${worst ? `; worst stress ${esc(worst.name)} reaches ${moneyM(worst.lowestCash)}` : ''}.">
      <rect class="lc-below" x="${L}" y="${fl.toFixed(1)}" width="${W - L - R}" height="${(H - B - fl).toFixed(1)}"/>
      ${ticks.map(v => `<line class="lc-grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="lc-ax" x="${L - 8}" y="${(y(v) + 3.5).toFixed(1)}" text-anchor="end">${moneyM(v)}</text>`).join('')}
      ${lo < 0 ? `<line class="lc-zero" x1="${L}" x2="${W - R}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}"/>` : ''}
      <line class="lc-floor" x1="${L}" x2="${W - R}" y1="${fl.toFixed(1)}" y2="${fl.toFixed(1)}"/>
      <text class="lc-fl" x="${W - R - 4}" text-anchor="end" y="${(fl - 6).toFixed(1)}">Floor ${moneyM(vp.liquidityFloor)}</text>
      ${LC.points.map((p, i) => `<text class="lc-ax" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(p.label)}</text>`).join('')}
      ${cross === null ? '' : `<rect class="lc-pulse" style="--p:${(.2 + cross * 1.3).toFixed(2)}s" x="${L}" y="${fl.toFixed(1)}" width="${W - L - R}" height="${(H - B - fl).toFixed(1)}"/>`}
      <line class="lc-cursor" x1="${L}" x2="${L}" y1="${T}" y2="${H - B}"/>
      ${series.map((s, k) => [s, k]).reverse().map(([s, k]) => group(s, k)).join('')}
    </svg><div class="lc-veil" style="left:${((L - 8) / W * 100).toFixed(2)}%;right:${((R - 8) / W * 100).toFixed(2)}%;top:${((T - 6) / H * 100).toFixed(2)}%;bottom:${(B / H * 100).toFixed(2)}%"></div><div class="lc-guide" style="top:${(T / H * 100).toFixed(2)}%;height:${((H - T - B) / H * 100).toFixed(2)}%"></div><div class="lc-tip"></div></div>
    <div class="lc-leg"><span class="base"><i></i>Forecast</span>${series.slice(1).map(s => `<button type="button" class="${s.cls}" data-lc-toggle="${esc(s.name)}" aria-pressed="${!LC.hidden.has(s.name)}"><i></i>${esc(s.name)}</button>`).join('')}<span class="floor"><i></i>Floor</span></div>
    <div class="sr-only" aria-live="polite"></div>
    <figcaption>Solid line: the cash forecast supplied with the review. Dashed: stress scenarios from the same starting cash; select one to hide or show it. Shaded: below the floor; select a point there to open its finding.</figcaption>
  </figure>`;
}
LC.show = i => {
  const tip = document.querySelector('.lc-tip'), cur = document.querySelector('.lc-cursor'); if (!tip || !LC.points[i]) return;
  const p = LC.points[i], rows = LC.series.filter(s => !LC.hidden.has(s.name)), found = lcFinding(p.period) && rows.some(s => s.v[i] < p.floor);
  LC.i = i;
  tip.innerHTML = `<b>${esc(p.full)}</b><table><thead><tr><th></th><th>Cash</th><th>Against the ${moneyM(p.floor)} floor</th></tr></thead><tbody>${rows.map(s => `<tr data-tip="${esc(s.name)}"><td>${esc(s.name)}</td><td>${money(s.v[i])}</td><td class="${s.v[i] < p.floor ? 't-crit' : ''}">${lcSigned(s.v[i] - p.floor)}</td></tr>`).join('')}</tbody></table>${found ? '<span>Select a point below the floor, or press Enter, to open the finding.</span>' : ''}`;
  tip.dataset.i = i;
  const px = LC.geo.x(i); cur.setAttribute('x1', px); cur.setAttribute('x2', px); cur.classList.add('on');
  tip.classList.add('on');
  const w = tip.parentElement.clientWidth, at = px / LC.geo.W * w, tw = tip.offsetWidth;
  tip.style.left = Math.max(0, Math.min(w - tw, at + 12 + tw > w ? at - 12 - tw : at + 12)) + 'px';
};
LC.hide = () => { LC.i = null; document.querySelector('.lc-tip')?.classList.remove('on'); document.querySelector('.lc-cursor')?.classList.remove('on'); document.querySelector('.lc-guide')?.classList.remove('on'); };
LC.say = () => { const l = document.querySelector('#liq-chart [aria-live]'), p = LC.points[LC.i]; if (l && p) l.textContent = `${p.full}. ` + LC.series.filter(s => !LC.hidden.has(s.name)).map(s => `${s.name}: ${money(s.v[LC.i])}, ${lcSigned(s.v[LC.i] - p.floor)} against the floor`).join('. '); };
LC.open = i => { const p = LC.points[i], f = p && lcFinding(p.period); if (f && LC.series.some(s => !LC.hidden.has(s.name) && s.v[i] < p.floor)) goto('exceptions', f.id); };
document.addEventListener('pointermove', e => {
  const plot = e.target.closest && e.target.closest('.lc-plot');
  if (!plot) { if (LC.i !== null && document.activeElement !== document.querySelector('.lc-plot')) LC.hide(); return; }
  const r = plot.querySelector('svg').getBoundingClientRect(), px = (e.clientX - r.left) / r.width * LC.geo.W;
  let best = 0; LC.points.forEach((_, i) => { if (Math.abs(LC.geo.x(i) - px) < Math.abs(LC.geo.x(best) - px)) best = i; });
  const g = plot.querySelector('.lc-guide'); g.style.transform = `translateX(${(e.clientX - plot.getBoundingClientRect().left).toFixed(1)}px)`; g.classList.add('on');   // follows the hand; the reading stays on a date
  if (best !== LC.i) LC.show(best);
});
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  const hit = t.closest('.lc-hit');
  if (hit) { const f = lcFinding(hit.dataset.lcPeriod); if (f) goto('exceptions', f.id); return; }
  const b = t.closest('[data-lc-toggle]'); if (!b) return;
  const name = b.dataset.lcToggle, on = LC.hidden.has(name);
  on ? LC.hidden.delete(name) : LC.hidden.add(name);
  b.setAttribute('aria-pressed', String(on));
  document.querySelectorAll('.lc-s').forEach(g => { if (g.dataset.series === name) g.classList.toggle('off', !on); });
  if (LC.i !== null) LC.show(LC.i);
});
document.addEventListener('keydown', e => {
  if (!e.target.classList?.contains('lc-plot')) return;
  const last = LC.points.length - 1, to = { ArrowRight: LC.i === null ? 0 : Math.min(last, LC.i + 1), ArrowLeft: LC.i === null ? last : Math.max(0, LC.i - 1), Home: 0, End: last }[e.key];
  if (to !== undefined) { e.preventDefault(); e.stopPropagation(); LC.show(to); LC.say(); }
  else if (e.key === 'Enter' && LC.i !== null) { e.preventDefault(); LC.open(LC.i); }
  else if (e.key === 'Escape') LC.hide();
});
document.addEventListener('focusout', e => { if (e.target.classList?.contains('lc-plot')) LC.hide(); });
