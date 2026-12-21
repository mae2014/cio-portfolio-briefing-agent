/* ============================================================
   LIQUIDITY CHART (interactive, no library)
   Every figure is a value of the run; the gap is that value minus the floor of the same date. Nothing is interpolated:
   the pointer snaps to the dates of the run. The scale never moves and text is never animated; only opacity is.
   ============================================================ */
const LC = { hidden: new Set(), i: null, series: [], points: [], geo: null };
const lcSigned = n => FMT.signed(n);
/* the start point is the opening position (contract 2.2): its key 'opening' resolves to the LIQ-OPENING finding */
const lcFinding = period => period === 'opening' ? DB.exceptions.find(e => e.id === 'LIQ-OPENING')
  : period && DB.exceptions.find(e => e.category === 'Liquidity' && (e.facts?.input_rows === `period = ${period}` || e.title.endsWith(' ' + period)));
function liqChart() {
  const vp = DB.validationPolicy, cashRow = DB.policy.find(p => /cash/i.test(p.asset));
  const start = DB.liquidityOpening?.cash ?? (DB.liquidityStress || [])[0]?.startingCash ?? cashRow?.marketValue;
  if (start == null || !DB.liquidity.length) return '';
  LC.i = null;
  LC.points = [{ label: tr('ui.start'), full: tr('ui.start_at_the_data_cutoff'), period: DB.liquidityOpening ? 'opening' : null, floor: vp.liquidityFloor },
    ...DB.liquidity.map(l => ({ label: fmtDay(l.period), full: FMT.dayYear(l.period), period: l.period, floor: l.floor }))];
  const worst = facts().worstStress;
  const series = LC.series = [{ name: tr('ui.forecast'), id: 'forecast', v: [start, ...DB.liquidity.map(l => l.projectedCash)], cls: 'base' },
    ...(DB.liquidityStress || []).map(s => ({ name: scenName(s.name), id: s.name, v: [s.startingCash, ...s.path.map(p => p.projectedCash)], cls: s === worst ? 'worst' : 'stress' }))];
  const all = series.flatMap(s => s.v).concat([vp.liquidityFloor, 0]);
  const lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08;
  const W = innerWidth < 600 ? 340 : 440, H = innerWidth < 600 ? 240 : 220, L = 56, R = 58, T = 14, B = 26, n = LC.points.length;
  const x = i => L + i * (W - L - R) / (n - 1);
  const y = v => T + (hi + pad - v) / (hi - lo + 2 * pad) * (H - T - B);
  LC.geo = { x, W };
  const ticks = []; const mag = Math.pow(10, Math.floor(Math.log10((hi - lo) || 1))), step = mag * ((hi - lo) / mag > 5 ? 2 : 1);
  for (let v = Math.ceil((lo - pad) / step) * step; v <= hi + pad; v += step) ticks.push(v);
  const axis = FMT.column(ticks, null);
  const ends = series.map(s => ({ s, y: y(s.v[s.v.length - 1]) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
  const endY = s => ends.find(e => e.s === s).y , fl = y(vp.liquidityFloor);
  /* where a curve first goes below the floor, as a share of the width: the zone pulses once when the drawing gets there */
  const cross = series.reduce((best, s) => { for (let i = 1; i < n; i++) if (s.v[i - 1] >= LC.points[i - 1].floor && s.v[i] < LC.points[i].floor) { const at = (i - 1 + (s.v[i - 1] - vp.liquidityFloor) / ((s.v[i - 1] - s.v[i]) || 1)) / (n - 1); return best === null ? at : Math.min(best, at); } return best; }, null);
  const group = (s, k) => `<g class="lc-s ${LC.hidden.has(s.id) ? 'off' : ''}" data-series="${esc(s.id)}">
      <path class="lc-l ${s.cls}" d="${s.v.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ')}"/>
      ${s.v.map((v, i) => `<circle class="lc-d ${s.cls}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.cls === 'base' ? 3.4 : 2.4}"/>`).join('')}
      <text class="lc-end ${s.cls}" x="${W - R + 8}" y="${(endY(s) + 4).toFixed(1)}">${moneyM(s.v.at(-1))}</text>
      ${s.v.map((v, i) => { const p = LC.points[i]; return v < p.floor && lcFinding(p.period) ? `<circle class="lc-hit" data-lc-period="${esc(p.period)}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="9"/>` : ''; }).join('')}</g>`;
  return `<figure class="lc" id="liq-chart">
    <div class="lc-plot" tabindex="0" role="group" aria-label="${esc(tr('ui.projected_cash_by_date_left_and_right_arro'))}">
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(tr('ui.projected_cash_from_a_to_b_cash_floor_floo', { a: money(start), b: money(series[0].v.at(-1)), floor: money(vp.liquidityFloor) }))}">
      <rect class="lc-below" x="${L}" y="${fl.toFixed(1)}" width="${W - L - R}" height="${(H - B - fl).toFixed(1)}"/>
      ${ticks.map(v => `<line class="lc-grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="lc-ax" x="${L - 8}" y="${(y(v) + 3.5).toFixed(1)}" text-anchor="end">${v === 0 ? '0' : esc(axis.cell(v))}</text>`).join('')}
      ${lo < 0 ? `<line class="lc-zero" x1="${L}" x2="${W - R}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}"/>` : ''}
      <line class="lc-floor" x1="${L}" x2="${W - R}" y1="${fl.toFixed(1)}" y2="${fl.toFixed(1)}"/>
      <text class="lc-fl" x="${W - R - 4}" text-anchor="end" y="${(fl - 6).toFixed(1)}">${esc(tr('ui.cash_floor_floor', { floor: money(vp.liquidityFloor) }))}</text>
      <text class="lc-ax" x="${L - 8}" y="10" text-anchor="end">${esc(axis.header)}</text>
      ${LC.points.map((p, i) => `<text class="lc-ax" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(p.label)}</text>`).join('')}
      ${cross === null ? '' : `<rect class="lc-pulse" style="--p:${(.2 + cross * 1.3).toFixed(2)}s" x="${L}" y="${fl.toFixed(1)}" width="${W - L - R}" height="${(H - B - fl).toFixed(1)}"/>`}
      ${lcNotes(series[0], x, y, T, H - B, W - R)}
      <line class="lc-cursor" x1="${L}" x2="${L}" y1="${T}" y2="${H - B}"/>
      ${series.map((s, k) => [s, k]).reverse().map(([s, k]) => group(s, k)).join('')}
    </svg><div class="lc-veil" style="left:${((L - 8) / W * 100).toFixed(2)}%;right:${((R - 8) / W * 100).toFixed(2)}%;top:${((T - 6) / H * 100).toFixed(2)}%;bottom:${(B / H * 100).toFixed(2)}%"></div><div class="lc-guide" style="top:${(T / H * 100).toFixed(2)}%;height:${((H - T - B) / H * 100).toFixed(2)}%"></div><div class="lc-tip"></div></div>
    <div class="lc-leg"><span class="base"><i></i>${tr('ui.forecast')}</span>${series.slice(1).map(s => `<button type="button" class="${s.cls}" data-lc-toggle="${esc(s.id)}" aria-pressed="${!LC.hidden.has(s.id)}"><i></i>${esc(s.name)}</button>`).join('')}<span class="floor"><i></i>${tr('ui.cash_floor')}</span></div>
    <div class="sr-only" aria-live="polite"></div>
    <figcaption>${tr('ui.solid_line_forecast_dashed_stress_scenario')}</figcaption>
  </figure>`;
}
/* Written on the chart itself: the forecast's lowest point and the first date below the floor. */
function lcNotes(s, x, y, top, bottom, right) {
  const v = s.v, low = v.indexOf(Math.min(...v)), below = v.findIndex((c, i) => i === 0
    ? DB.liquidityOpening?.status === 'CONSTRAINT'
    : DB.liquidityOpening
      ? DB.liquidity[i - 1].status === 'CONSTRAINT'
      : c < LC.points[i].floor);
  let out = '';
  if (below >= 0) {
    const px = x(below), end = px > right - 120;
    out += `<line class="lc-mark" x1="${px.toFixed(1)}" x2="${px.toFixed(1)}" y1="${top}" y2="${bottom}"/>
      <text class="lc-note crit" data-note="below" x="${(px + (end ? -6 : 6)).toFixed(1)}" y="${(bottom - 6).toFixed(1)}" text-anchor="${end ? 'end' : 'start'}">${esc(tr('date.below_from', { date: below === 0 ? FMT.day(DB.liquidityOpening.asOf) : LC.points[below].label }))}</text>`;
  }
  if (low > 0 || (low === 0 && DB.liquidityOpening)) {
    const px = x(low), py = y(v[low]), up = py > bottom - 34, end = px > right - 90;
    out += `<text class="lc-note" data-note="low" x="${(px + (end ? -8 : 8)).toFixed(1)}" y="${(up ? py - 10 : py + 16).toFixed(1)}" text-anchor="${end ? 'end' : 'start'}">${esc(tr('date.lowest_on', { date: low === 0 ? FMT.day(DB.liquidityOpening.asOf) : LC.points[low].label }))}</text>`;
  }
  return out;
}
LC.show = i => {
  const tip = document.querySelector('.lc-tip'), cur = document.querySelector('.lc-cursor'); if (!tip || !LC.points[i]) return;
  const p = LC.points[i], rows = LC.series.filter(s => !LC.hidden.has(s.id)), found = lcFinding(p.period) && rows.some(s => s.v[i] < p.floor);
  LC.i = i;
  tip.innerHTML = `<b>${esc(p.full)}</b><table><thead><tr><th></th><th>${tr('ui.cash')}</th><th>${esc(tr('ui.against_the_cash_floor_of_floor', { floor: money(p.floor) }))}</th></tr></thead><tbody>${rows.map(s => `<tr data-tip="${esc(s.id)}"><td>${esc(s.name)}</td><td>${esc(money(s.v[i]))}</td><td class="${s.v[i] < p.floor ? 't-crit' : ''}">${esc(lcSigned(s.v[i] - p.floor))}</td></tr>`).join('')}</tbody></table>${found ? `<span>${tr('ui.enter_open_the_finding')}</span>` : ''}`;
  tip.dataset.i = i;
  const px = LC.geo.x(i); cur.setAttribute('x1', px); cur.setAttribute('x2', px); cur.classList.add('on');
  tip.classList.add('on');
  const w = tip.parentElement.clientWidth, at = px / LC.geo.W * w, tw = tip.offsetWidth;
  tip.style.left = Math.max(0, Math.min(w - tw, at + 12 + tw > w ? at - 12 - tw : at + 12)) + 'px';
};
LC.hide = () => { LC.i = null; document.querySelector('.lc-tip')?.classList.remove('on'); document.querySelector('.lc-cursor')?.classList.remove('on'); document.querySelector('.lc-guide')?.classList.remove('on'); };
LC.say = () => { const l = document.querySelector('#liq-chart [aria-live]'), p = LC.points[LC.i]; if (l && p) l.textContent = `${p.full}. ` + LC.series.filter(s => !LC.hidden.has(s.id)).map(s => tr('ui.name_cash_gap_against_the_cash_floor', { name: s.name, cash: money(s.v[LC.i]), gap: lcSigned(s.v[LC.i] - p.floor) })).join('. '); };
LC.open = i => { const p = LC.points[i], f = p && lcFinding(p.period); if (f && LC.series.some(s => !LC.hidden.has(s.id) && s.v[i] < p.floor)) goto('exceptions', f.id); };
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
