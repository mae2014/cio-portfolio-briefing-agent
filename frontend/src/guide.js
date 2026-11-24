
/* ============================================================
   FIRST-RUN GUIDANCE: welcome tour, committee-prep path, liquidity chart
   Original drawings. Every figure is read from the run output (DB).
   ============================================================ */
const store = {
  get(k){ try { return JSON.parse(localStorage.getItem(k)); } catch(_) { return null; } },
  set(k, v){ try { localStorage.setItem(k, JSON.stringify(v)); } catch(_) {} }
};
const REDUCED = () => !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);

/* ---------- mini axonometric kit (shares the .sm styles) ---------- */
const isoK = (cx, cy, k) => (x, y, z) => [cx + (x - y) * 0.866 * k, cy + (x + y) * 0.5 * k - z * k];
function gSlab(P, h, z, t) {
  return `${smPoly([P(-h, h, z), P(h, h, z), P(h, h, z - t), P(-h, h, z - t)], 'sm-fl')}
    ${smPoly([P(h, h, z), P(h, -h, z), P(h, -h, z - t), P(h, h, z - t)], 'sm-fr')}
    ${smPoly([P(-h, -h, z), P(h, -h, z), P(h, h, z), P(-h, h, z)], 'sm-ft')}`;
}
function gBox(P, x, y, z, a, ht, cls = '') {
  const s = a / 2;
  return `<g class="sm-box ${cls}">
    ${smPoly([P(x - s, y + s, z), P(x + s, y + s, z), P(x + s, y + s, z + ht), P(x - s, y + s, z + ht)], 'sm-fl')}
    ${smPoly([P(x + s, y + s, z), P(x + s, y - s, z), P(x + s, y - s, z + ht), P(x + s, y + s, z + ht)], 'sm-fr')}
    ${smPoly([P(x - s, y - s, z + ht), P(x + s, y - s, z + ht), P(x + s, y + s, z + ht), P(x - s, y + s, z + ht)], 'sm-ft')}</g>`;
}
function gPanel(P, x, y, z, w, d) {
  let l = '';
  for (let i = 1; i <= 3; i++) { const yy = y - d / 2 + d * i / 4 + 2; l += smLine(P(x - w / 2 + 6, yy, z), P(x - w / 2 + 6 + (w - 12) * [0.8, 0.5, 0.65][i - 1], yy, z), 'sm-txt'); }
  return `<g class="sm-panel">${smPoly([P(x - w / 2, y - d / 2, z), P(x + w / 2, y - d / 2, z), P(x + w / 2, y + d / 2, z), P(x - w / 2, y + d / 2, z)], 'sm-pt')}${l}</g>`;
}
const gMove = (a, b, dur, begin, r = 2.6) => `<circle class="sm-pk" r="${r}" visibility="hidden"><set attributeName="visibility" to="visible" begin="${begin}s"/><animateMotion dur="${dur}s" begin="${begin}s" repeatCount="indefinite" path="${smPath([a, b])}"/></circle>`;
const gWrap = (inner, label) => `<svg class="sm sm-mini" viewBox="0 0 360 256" role="img" aria-label="${esc(label)}">${inner}</svg>`;

function tourArt(i) {
  const P = isoK(180, 132, 1);
  if (i === 0) { /* files become a draft */
    let s = gSlab(P, 88, 0, 12);
    [[-50, 40], [-50, 10], [-20, 52]].forEach(([x, y], k) => { s += gBox(P, x, y, 0, 20, 6, 'sm-file') + gBox(P, x, y, 6, 20, 4, 'sm-file'); });
    s += `<path class="sm-flow" d="${smPath([P(-30, 30, 4), P(30, 30, 4), P(30, -30, 4)])}"/>`;
    s += gBox(P, 34, -36, 0, 26, 18, 'sm-node');
    s += gPanel(P, 34, -36, 82, 70, 50);
    s += smLine(P(34, -36, 18), P(34, -11, 82), 'sm-dash');
    s += gMove(P(34, -36, 18), P(34, -11, 82), 2.2, 0.4);
    return gWrap(s, 'Source files flow through the engine into a draft briefing');
  }
  if (i === 1) { /* one breach among the checks */
    let s = gSlab(P, 88, 0, 12);
    const F = facts(), hot = F.allocBreaches.length || F.constraints.length;
    for (let gx = -1; gx <= 1; gx++) for (let gy = -1; gy <= 1; gy++) {
      const bad = hot && gx === 1 && gy === 0;
      s += `<g class="sm-node ${bad ? 'crit' : ''}">${gBox(P, gx * 48, gy * 48, 0, 22, bad ? 26 : 12)}</g>`;
    }
    const c = P(48, 0, 13);
    if (hot) s += `<ellipse class="sm-ring" cx="${c[0].toFixed(1)}" cy="${c[1].toFixed(1)}" rx="26" ry="15"/>`;
    const a = F.allocBreaches[0];
    s += smPill(P(48, 0, 62), a ? `${a.asset} · ${pct(a.current)}` : hot ? 'Cash below floor' : 'All within policy', hot ? 'crit' : 'ok');
    return gWrap(s, 'One position stands out from the rest of the portfolio');
  }
  if (i === 2) { /* layers with a hash beam */
    let s = gSlab(P, 80, -20, 10) + gSlab(P, 80, 14, 10) + gSlab(P, 80, 48, 10);
    for (let k = 0; k < 8; k++) { const q = P(-70 + k * 20, 72, 14); s += `<ellipse class="sm-chk" cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" rx="3.4" ry="2" style="animation-delay:${(k * 0.15).toFixed(2)}s"/>`; }
    s += gBox(P, 0, 0, 48, 24, 16, 'sm-node');
    s += smPill(P(0, 0, 100), `SHA-256 · ${DB.manifest.verified}/${DB.manifest.inputsHashed} matched`, 'ok');
    s += smLine(P(60, 72, -26), P(60, 72, 48), 'sm-pipe') + gMove(P(60, 72, -26), P(60, 72, 48), 2.4, 0.2);
    return gWrap(s, 'Inputs are hashed and checked before any rule runs');
  }
  /* i === 3: people decide */
  let s = gSlab(P, 88, 0, 12) + gPanel(P, 0, 10, 34, 90, 60);
  const h = P(0, 10, 112);
  s += `<g class="sm-human"><circle cx="${h[0]}" cy="${h[1]}" r="20"/><circle class="sm-hd" cx="${h[0]}" cy="${h[1] - 6}" r="5"/><path class="sm-hd" d="M${h[0] - 9} ${h[1] + 12} Q${h[0]} ${h[1] - 2} ${h[0] + 9} ${h[1] + 12}"/></g>`;
  s += smLine(P(0, 10, 34), [h[0], h[1] + 20], 'sm-dash');
  const approved = DB.reviewQueue.filter(r => /approv/i.test(r.state) && !/unapprov/i.test(r.state)).length;
  s += smPill([h[0] + 88, h[1] + 4], decProgress() || `${approved} of ${DB.reviewQueue.length} approved`, 'ok');
  return gWrap(s, 'A person reviews the draft; the system approves nothing');
}

/* ---------- welcome tour ---------- */
const TOUR = { i: 0, open: false, last: null };
function tourSteps() {
  const F = facts(), a = F.allocBreaches[0];
  const need = [a ? `${a.asset} is outside its permitted range` : null,
    F.constraints.length ? `projected cash falls below the ${moneyM(DB.validationPolicy.liquidityFloor)} floor on ${fmtDay(F.constraints[0].period)}` : null].filter(Boolean);
  return [
    { k: 'What this is', t: 'Your weekly portfolio review, prepared before the committee',
      d: `Every week the engine checks the portfolio against the investment policy and drafts the committee briefing. ${SOURCE.kind === 'bundled' ? 'You are looking at a sample run on synthetic data.' : SOURCE.kind === 'local' ? 'This is the first run on your files.' : ''}` },
    { k: 'Where to look first', t: need.length ? 'Start with what needs a decision' : 'Nothing needs a decision this week',
      d: need.length ? `This run: ${need.join('; ')}. The overview opens on it, and each finding links to its rule and its owner.` : 'No breach, no cash constraint and no high-materiality item. The briefing records it.',
      cta: need.length ? ['Show me', () => { tourClose(); goto('exceptions', DB.exceptions[0]?.id); }] : null },
    { k: 'Why you can rely on it', t: 'Every number traces back to a file',
      d: `${DB.manifest.verified} of ${DB.manifest.inputsHashed} source files matched their SHA-256 fingerprint, and the run passed its contract checks. If a check fails, no briefing is produced, and the screen says why.`,
      cta: ['See the evidence', () => { tourClose(); goto('data'); }] },
    { k: 'Who decides', t: 'The system drafts. People decide.',
      d: `Nothing here executes a trade, moves cash or approves an exception. The ${DB.reviewQueue.length} review items wait for their owners.`,
      cta: ['Prepare the committee', () => { tourClose(); goto('overview'); requestAnimationFrame(() => document.getElementById('prep')?.scrollIntoView({ block: 'center', behavior: REDUCED() ? 'auto' : 'smooth' })); }] }
  ];
}
function tourRender() {
  const S = tourSteps(), s = S[TOUR.i], last = TOUR.i === S.length - 1;
  $('#tour').innerHTML = `
    <div class="tour-art" aria-hidden="false">${tourArt(TOUR.i)}</div>
    <div class="tour-body">
      <div class="tour-k">${TOUR.i + 1} / ${S.length} · ${esc(s.k)}</div>
      <h2 id="tour-t">${esc(s.t)}</h2>
      <p>${esc(s.d)}</p>
      ${s.cta && !last ? `<a href="#" class="tour-link" data-tour-cta>${esc(s.cta[0])} →</a>` : ''}
      <div class="tour-dots" role="tablist" aria-label="Guide steps">${S.map((_, j) => `<button role="tab" aria-selected="${j === TOUR.i}" aria-label="Step ${j + 1}" class="${j === TOUR.i ? 'on' : ''}" data-tour-go="${j}"></button>`).join('')}</div>
      <div class="tour-act">
        <button class="btn ghost" data-tour-skip>${last ? 'Close' : 'Skip the guide'}</button>
        <span style="flex:1"></span>
        ${TOUR.i > 0 ? `<button class="btn" data-tour-prev>Back</button>` : ''}
        ${last ? (s.cta ? `<button class="btn primary" data-tour-cta>${esc(s.cta[0])}</button>` : '') : `<button class="btn primary" data-tour-next>Next</button>`}
      </div>
    </div>`;
  const svg = $('#tour svg.sm'); if (svg && REDUCED() && svg.pauseAnimations) svg.pauseAnimations();
  ($('#tour [data-tour-next]') || $('#tour button[data-tour-cta]') || $('#tour [data-tour-skip]'))?.focus();
}
function tourOpen(i = 0) {
  if (!$('#tour')) { const el = document.createElement('div'); el.id = 'tour'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', 'tour-t'); document.body.appendChild(el); }
  TOUR.last = document.activeElement; TOUR.i = i; TOUR.open = true;
  $('#scrim').classList.add('open'); $('#tour').classList.add('open'); tourRender();
}
function tourClose() {
  if (!TOUR.open) return;
  TOUR.open = false; store.set('cio.tour.v1', 'done');
  $('#tour')?.classList.remove('open'); $('#scrim').classList.remove('open');
  TOUR.last?.focus?.();
}
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('[data-tour-open]')) { e.preventDefault(); tourOpen(0); return; }
  if (!TOUR.open) return;
  const S = tourSteps();
  if (t.closest('[data-tour-next]')) { TOUR.i = Math.min(TOUR.i + 1, S.length - 1); tourRender(); }
  else if (t.closest('[data-tour-prev]')) { TOUR.i = Math.max(TOUR.i - 1, 0); tourRender(); }
  else if (t.closest('[data-tour-skip]') || t.closest('#scrim')) tourClose();
  else if (t.closest('[data-tour-cta]')) { e.preventDefault(); S[TOUR.i].cta[1](); }
  else { const g = t.closest('[data-tour-go]'); if (g) { TOUR.i = +g.dataset.tourGo; tourRender(); } }
}, true);
document.addEventListener('keydown', e => {
  if (!TOUR.open) return;
  const S = tourSteps();
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); tourClose(); }
  else if (e.key === 'ArrowRight' && TOUR.i < S.length - 1) { TOUR.i++; tourRender(); }
  else if (e.key === 'ArrowLeft' && TOUR.i > 0) { TOUR.i--; tourRender(); }
  else if (e.key === 'Tab') {
    const f = [...$('#tour').querySelectorAll('button,a[href]')]; if (!f.length) return;
    const i = f.indexOf(document.activeElement);
    if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
  }
}, true);

/* ---------- committee-prep path (overview) ---------- */
function prepSeen() { return store.get('cio.prep.' + DB.reporting.runId) || {}; }
function prepMark(k) { const s = prepSeen(); if (!s[k]) { s[k] = 1; store.set('cio.prep.' + DB.reporting.runId, s); } }
function guideTrack(route) { if (['exceptions', 'briefing', 'data'].includes(route)) prepMark(route); }
function renderPrep() {
  const F = facts(), seen = prepSeen(), ex0 = DB.exceptions[0], worst = F.worstStress;
  const steps = [
    { k: 'exceptions', t: ex0 ? 'Review the top finding' : 'Review the findings', s: ex0 ? ex0.title : 'No findings in this run', attr: ex0 ? `data-goto-exc="${esc(ex0.id)}"` : 'data-goto="exceptions"' },
    { k: 'liq', t: 'Check cash against the floor', s: worst ? `${esc(worst.name)}: lowest ${moneyM(worst.lowestCash)}` : `Floor ${moneyM(DB.validationPolicy.liquidityFloor)}`, attr: 'data-prep-liq' },
    { k: 'briefing', t: 'Read the draft briefing', s: '9 sections · draft, unapproved', attr: 'data-goto="briefing"' },
    { k: 'data', t: 'Confirm the data holds', s: `SHA-256 ${DB.manifest.verified}/${DB.manifest.inputsHashed} · ${V.failing.length ? V.failing.length + ' failing' : 'all checks pass'}`, attr: 'data-goto="data"' }
  ];
  const done = steps.filter(s => seen[s.k]).length;
  return `<section class="prep" id="prep" aria-label="Committee preparation">
    <div class="prep-h"><div><div class="card-t">Prepare the ${fmtDay(DB.reporting.committeeDate)} committee</div>
      <div class="card-s">Four steps, in the order a reviewer would take them · ${done} of ${steps.length} done on this device</div></div>
      <div class="prep-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${steps.length}" aria-valuenow="${done}"><i style="width:${done / steps.length * 100}%"></i></div></div>
    <ol class="prep-steps">${steps.map((s, i) => `<li><button class="prep-s ${seen[s.k] ? 'done' : ''}" ${s.attr}>
      <span class="prep-n">${seen[s.k] ? '✓' : i + 1}</span><span class="prep-t">${s.t}</span><span class="prep-x">${s.s}</span></button></li>`).join('')}</ol>
  </section>`;
}
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('[data-prep-liq]'); if (!b) return;
  e.preventDefault(); prepMark('liq');
  const c = document.getElementById('liq-chart'); c?.scrollIntoView({ block: 'center', behavior: REDUCED() ? 'auto' : 'smooth' });
  c?.classList.remove('flash'); void c?.offsetWidth; c?.classList.add('flash');
  b.classList.add('done'); b.querySelector('.prep-n').textContent = '✓';
});

/* ---------- liquidity chart: base path, stress paths, floor ---------- */
function liqChart() {
  const vp = DB.validationPolicy, cashRow = DB.policy.find(p => /cash/i.test(p.asset));
  const start = (DB.liquidityStress || [])[0]?.startingCash ?? cashRow?.marketValue;
  if (start == null || !DB.liquidity.length) return '';
  const labels = ['Start', ...DB.liquidity.map(l => fmtDay(l.period))];
  const series = [{ name: 'Forecast', v: [start, ...DB.liquidity.map(l => l.projectedCash)], cls: 'base' }];
  const worst = facts().worstStress;
  (DB.liquidityStress || []).forEach(s => series.push({ name: s.name, v: [s.startingCash, ...s.path.map(p => p.projectedCash)], cls: s === worst ? 'worst' : 'stress' }));
  const all = series.flatMap(s => s.v).concat([vp.liquidityFloor, 0]);
  const lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.08;
  const W = 440, H = 220, L = 46, R = 52, T = 14, B = 26;
  const x = i => L + i * (W - L - R) / (labels.length - 1);
  const y = v => T + (hi + pad - v) / (hi - lo + 2 * pad) * (H - T - B);
  const ticks = []; const step = Math.pow(10, Math.floor(Math.log10((hi - lo) || 1))) * ((hi - lo) / Math.pow(10, Math.floor(Math.log10((hi - lo) || 1))) > 5 ? 2 : 1);
  for (let v = Math.ceil((lo - pad) / step) * step; v <= hi + pad; v += step) ticks.push(v);
  const ends = series.map(s => ({ s, y: y(s.v[s.v.length - 1]) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
  const reduced = REDUCED();
  return `<figure class="lc" id="liq-chart">
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Projected cash from ${moneyM(start)}: forecast reaches ${moneyM(series[0].v.at(-1))}; floor ${moneyM(vp.liquidityFloor)}${worst ? `; worst stress ${esc(worst.name)} reaches ${moneyM(worst.lowestCash)}` : ''}.">
      <rect class="lc-below" x="${L}" y="${y(vp.liquidityFloor).toFixed(1)}" width="${W - L - R}" height="${(H - B - y(vp.liquidityFloor)).toFixed(1)}"/>
      ${ticks.map(v => `<line class="lc-grid" x1="${L}" x2="${W - R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="lc-ax" x="${L - 8}" y="${(y(v) + 3.5).toFixed(1)}" text-anchor="end">${moneyM(v)}</text>`).join('')}
      ${lo < 0 ? `<line class="lc-zero" x1="${L}" x2="${W - R}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}"/>` : ''}
      <line class="lc-floor" x1="${L}" x2="${W - R}" y1="${y(vp.liquidityFloor).toFixed(1)}" y2="${y(vp.liquidityFloor).toFixed(1)}"/>
      <text class="lc-fl" x="${W - R - 4}" text-anchor="end" y="${(y(vp.liquidityFloor) - 6).toFixed(1)}">Floor ${moneyM(vp.liquidityFloor)}</text>
      ${labels.map((l, i) => `<text class="lc-ax" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(l)}</text>`).join('')}
      ${series.slice().reverse().map((s, k) => `<path class="lc-l ${s.cls}" pathLength="1" style="animation-delay:${reduced ? 0 : (series.length - 1 - k) * 0.18}s" d="${s.v.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ')}"/>
        ${s.v.map((v, i) => `<circle class="lc-d ${s.cls}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.cls === 'base' ? 3.4 : 2.4}"><title>${esc(s.name)} · ${esc(labels[i])}: ${money(v)}</title></circle>`).join('')}`).join('')}
      ${ends.map(e => `<text class="lc-end ${e.s.cls}" x="${W - R + 8}" y="${(e.y + 4).toFixed(1)}">${moneyM(e.s.v.at(-1))}</text>`).join('')}
    </svg>
    <div class="lc-leg">${series.map(s => `<span class="${s.cls}"><i></i>${esc(s.name)}</span>`).join('')}<span class="floor"><i></i>Floor</span></div>
    <figcaption>Solid line: the cash forecast supplied with the run. Dashed: the engine's stress scenarios from the same starting cash. Shaded: below the floor.</figcaption>
  </figure>`;
}

/* ---------- figures settle in (CSS only: the text is always the true value) ---------- */
function settleFigures() {
  if (REDUCED() || store.get('cio.seen.figs') === DB.reporting.runId) return;
  store.set('cio.seen.figs', DB.reporting.runId);
  document.querySelectorAll('.stat').forEach((el, i) => { el.style.setProperty('--d', (i * 70) + 'ms'); el.classList.add('settle'); });
}
function guideAfterRender(route) {
  guideTrack(route);
  if (route === 'overview') settleFigures();
}
function guideBoot() {
  if (MODE !== 'app') return;
  if (!store.get('cio.tour.v1') && !/[?&]notour\b/.test(location.search)) setTimeout(() => tourOpen(0), REDUCED() ? 0 : 450);
}
