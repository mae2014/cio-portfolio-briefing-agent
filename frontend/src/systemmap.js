
/* ============================================================
   SYSTEM MAP — animated axonometric view of the pipeline
   Original drawing. Every figure shown comes from the run output (DB).
   ============================================================ */
const SM = { C: 0.866, cx: 600, cy: 606, H: 190 };
const smP = (x, y, z) => [SM.cx + (x - y) * SM.C, SM.cy + (x + y) * 0.5 - z];
const smPts = pts => pts.map(p => p.map(n => n.toFixed(1)).join(',')).join(' ');
const smPoly = (pts, cls, extra = '') => `<polygon class="${cls}" points="${smPts(pts)}" ${extra}/>`;
const smLine = (a, b, cls, extra = '') => `<line class="${cls}" x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" ${extra}/>`;
const smPath = pts => 'M' + pts.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' L');

function smSlab(z, t, cls) {
  const h = SM.H;
  return `<g class="sm-slab ${cls}">
    ${smPoly([smP(-h, h, z), smP(h, h, z), smP(h, h, z - t), smP(-h, h, z - t)], 'sm-fl')}
    ${smPoly([smP(h, h, z), smP(h, -h, z), smP(h, -h, z - t), smP(h, h, z - t)], 'sm-fr')}
    ${smPoly([smP(-h, -h, z), smP(h, -h, z), smP(h, h, z), smP(-h, h, z)], 'sm-ft')}
  </g>`;
}
function smBox(x, y, z, a, ht, cls = '') {
  const s = a / 2;
  return `<g class="sm-box ${cls}">
    ${smPoly([smP(x - s, y + s, z), smP(x + s, y + s, z), smP(x + s, y + s, z + ht), smP(x - s, y + s, z + ht)], 'sm-fl')}
    ${smPoly([smP(x + s, y + s, z), smP(x + s, y - s, z), smP(x + s, y - s, z + ht), smP(x + s, y + s, z + ht)], 'sm-fr')}
    ${smPoly([smP(x - s, y - s, z + ht), smP(x + s, y - s, z + ht), smP(x + s, y + s, z + ht), smP(x - s, y + s, z + ht)], 'sm-ft')}
  </g>`;
}
/* text lying on a face: 'l' = left face direction, 'r' = right face direction, 't' = flat on the top plane along x */
function smText(pt, txt, dir, cls = 'sm-lbl') {
  const m = dir === 'l' ? `matrix(${SM.C},0.5,0,1,${pt[0]},${pt[1]})` : dir === 'r' ? `matrix(${SM.C},-0.5,0,1,${pt[0]},${pt[1]})`
    : `matrix(${SM.C},0.5,${-SM.C},0.5,${pt[0]},${pt[1]})`;
  return `<text class="${cls}" transform="${m}">${esc(txt)}</text>`;
}
function smPill(pt, txt, tone = '', goto = '') {
  const w = Math.max(56, txt.length * 6.4 + 18), x = pt[0] - w / 2, y = pt[1] - 11;
  return `<g class="sm-pill ${tone}" ${goto ? `data-goto="${goto}"` : ''}>
    <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="22" rx="11"/>
    <text x="${pt[0].toFixed(1)}" y="${(pt[1] + 4).toFixed(1)}" text-anchor="middle">${esc(txt)}</text></g>`;
}
function smPanel(x, y, z, w, d, label, goto, delay) {
  const a = smP(x - w / 2, y - d / 2, z), b = smP(x + w / 2, y - d / 2, z), c = smP(x + w / 2, y + d / 2, z), e = smP(x - w / 2, y + d / 2, z);
  let lines = '';
  for (let i = 1; i <= 4; i++) {
    const yy = y - d / 2 + d * (i / 5.2) + 6, len = [0.8, 0.55, 0.7, 0.4][i - 1];
    lines += smLine(smP(x - w / 2 + 10, yy, z), smP(x - w / 2 + 10 + (w - 20) * len, yy, z), 'sm-txt');
  }
  const head = smLine(smP(x - w / 2, y - d / 2 + 12, z), smP(x + w / 2, y - d / 2 + 12, z), 'sm-edge');
  return `<g class="sm-panel" data-goto="${goto}" style="animation-delay:${delay}s">
    ${smPoly([a, b, c, e], 'sm-pt')}${head}${lines}
    ${smText(smP(x - w / 2 + 6, y + d / 2, z - 14), label, 'l', 'sm-lbl sm-lbl-s')}</g>`;
}

function renderSystemMapSVG() {
  const H = SM.H, Z_IN = 0, Z_GATE = 90, Z_ENG = 180, Z_PAN = 440, T = 24;
  const F = facts();
  const ex0 = DB.exceptions[0];
  const files = DB.inputs.map(i => i.file);
  const checksN = (typeof CONTRACT_RULE_COUNT !== 'undefined' ? CONTRACT_RULE_COUNT : 20);
  const verified = `${DB.manifest.verified}/${DB.manifest.inputsHashed}`;
  const stressN = (DB.liquidityStress || []).length;
  const openN = DB.exceptions.filter(e => OPEN_STATES.includes(e.status)).length;

  let s = '';
  /* --- layer 1: source data --- */
  s += smSlab(Z_IN, T, 'sm-l1');
  files.forEach((f, i) => {
    const onLeft = i < Math.ceil(files.length / 2), k = onLeft ? i : i - Math.ceil(files.length / 2);
    const x = onLeft ? -150 + k * 92 : H - 36, y = onLeft ? H - 36 : 120 - k * 92;
    s += smBox(x, y, Z_IN, 26, 8, 'sm-file');
    s += smBox(x, y, Z_IN + 8, 26, 4, 'sm-file');
  });
  s += smText(smP(-H + 14, H, Z_IN - 16), files.slice(0, 3).join(' · '), 'l');
  s += smText(smP(H, H - 14, Z_IN - 16), files.slice(3).join(' · '), 'r');

  /* --- layer 2: validation gate --- */
  s += smSlab(Z_GATE, T, 'sm-l2');
  for (let i = 0; i < checksN; i++) {
    const onLeft = i < checksN / 2, k = onLeft ? i : i - checksN / 2, step = (2 * H - 40) / (checksN / 2 - 1);
    const pt = onLeft ? smP(-H + 20 + k * step, H - 22, Z_GATE) : smP(H - 22, H - 20 - k * step, Z_GATE);
    s += `<ellipse class="sm-chk" cx="${pt[0].toFixed(1)}" cy="${pt[1].toFixed(1)}" rx="4.2" ry="2.4" style="animation-delay:${(i * 0.12).toFixed(2)}s"/>`;
  }
  s += smText(smP(-H + 14, H, Z_GATE - 16), `${checksN} CHECKS · FAILS CLOSED`, 'l');
  s += smText(smP(H, H - 14, Z_GATE - 16), `SHA-256 ${verified}`, 'r');

  /* --- layer 3: deterministic engine --- */
  s += smSlab(Z_ENG, T, 'sm-l3');
  for (let g = -H + 38; g < H; g += 38) {
    s += smLine(smP(g, -H, Z_ENG), smP(g, H, Z_ENG), 'sm-grid');
    s += smLine(smP(-H, g, Z_ENG), smP(H, g, Z_ENG), 'sm-grid');
  }
  const N = {
    hub:  { x: 0,    y: 0,    lab: `Manifest · ${verified}`, go: 'data' },
    alloc:{ x: -114, y: -100, lab: `Allocation · ${F.allocBreaches.length} breach${F.allocBreaches.length === 1 ? '' : 'es'}`, go: 'policy', tone: F.allocBreaches.length ? 'crit' : '' },
    conc: { x: 100,  y: -118, lab: `Concentration · ${DB.concentration.filter(c => c.status === 'breach').length} over cap`, go: 'policy' },
    liq:  { x: -128, y: 76,   lab: `Liquidity · floor ${moneyM(DB.validationPolicy.liquidityFloor)}`, go: 'policy', tone: DB.liquidity.some(l => l.status === 'CONSTRAINT') ? 'crit' : '' },
    stress:{ x: 118, y: 40,   lab: `Stress · ${stressN} scenario${stressN === 1 ? '' : 's'}`, go: 'briefing' },
    exc:  { x: 36,   y: 128,  lab: `Exceptions · ${openN} open`, go: 'exceptions', tone: openN ? 'crit' : '' }
  };
  const flows = [];
  ['alloc', 'conc', 'liq', 'stress', 'exc'].forEach(k => {
    const n = N[k];
    flows.push(smPath([smP(0, 0, Z_ENG), smP(n.x, 0, Z_ENG), smP(n.x, n.y, Z_ENG)]));
  });
  flows.forEach(d => { s += `<path class="sm-route" d="${d}"/><path class="sm-flow" d="${d}"/>`; });
  Object.entries(N).forEach(([k, n]) => {
    s += `<g data-goto="${n.go}" class="sm-node ${n.tone || ''}">${smBox(n.x, n.y, Z_ENG, k === 'hub' ? 34 : 24, k === 'hub' ? 26 : 18)}</g>`;
  });
  const ep = smP(N.exc.x, N.exc.y, Z_ENG + 9);
  if (openN) s += `<ellipse class="sm-ring" cx="${ep[0].toFixed(1)}" cy="${ep[1].toFixed(1)}" rx="30" ry="17"/>`;
  s += smText(smP(-H + 14, H, Z_ENG - 16), `RULES ENGINE · ${(String(DB.reporting.engineVersion).match(/v?\d+\.\d+\.\d+/) || [''])[0]}`, 'l');
  s += smText(smP(H, H - 14, Z_ENG - 16), `${DB.exceptions.length} FINDINGS`, 'r');

  /* --- data packets climbing through the layers --- */
  [[-120, H - 6], [-20, H - 6], [H - 6, 60], [H - 6, -60]].forEach(([x, y], i) => {
    const a = smP(x, y, Z_IN + 14), b = smP(x, y, Z_ENG + 2);
    s += smLine(a, b, 'sm-pipe');
    s += `<circle class="sm-pk" r="3" visibility="hidden"><set attributeName="visibility" to="visible" begin="${(i * 0.9).toFixed(1)}s"/><set attributeName="visibility" to="hidden" begin="${(i * 0.9 + 7.2).toFixed(1)}s"/><animateMotion dur="3.6s" begin="${(i * 0.9).toFixed(1)}s" repeatCount="2" fill="remove" path="M${a[0].toFixed(1)} ${a[1].toFixed(1)} L${b[0].toFixed(1)} ${b[1].toFixed(1)}"/></circle>`;
  });

  /* --- layer 4: decision artefacts (drafts) + human approval --- */
  const P = [
    { x: -150, y: -40,  lab: 'IC BRIEFING · DRAFT', go: 'briefing', from: 'hub' },
    { x: -40,  y: -175, lab: 'EXCEPTION REGISTER', go: 'exceptions', from: 'exc' },
    { x: 95,   y: -150, lab: `REVIEW QUEUE · ${DB.reviewQueue.length}`, go: 'exceptions', from: 'exc' },
    { x: 165,  y: -30,  lab: 'AUDIT RECORD', go: 'runs', from: 'hub' }
  ];
  P.forEach((p, i) => {
    const top = smP(p.x, p.y + 36, Z_PAN), n = N[p.from], bot = smP(n.x, n.y, Z_ENG + (p.from === 'hub' ? 26 : 18));
    s += `<path class="sm-route" d="${smPath([bot, top])}"/>`;
    s += `<circle class="sm-pk sm-pk-up" r="2.6" visibility="hidden"><set attributeName="visibility" to="visible" begin="${(0.6 + i * 0.7).toFixed(1)}s"/><set attributeName="visibility" to="hidden" begin="${(6.2 + i * 0.7).toFixed(1)}s"/><animateMotion dur="2.8s" begin="${(0.6 + i * 0.7).toFixed(1)}s" repeatCount="2" fill="remove" path="${smPath([bot, top])}"/></circle>`;
  });
  P.forEach((p, i) => { s += smPanel(p.x, p.y, Z_PAN, 104, 72, p.lab, p.go, i * 0.8); });

  const hu = smP(30, 60, Z_PAN + 20);
  const approved = DB.reviewQueue.filter(r => /approv/i.test(r.state) && !/unapprov/i.test(r.state)).length;
  s += `<g class="sm-human" data-goto="exceptions">
    <circle cx="${hu[0]}" cy="${hu[1]}" r="24"/>
    <circle class="sm-hd" cx="${hu[0]}" cy="${hu[1] - 7}" r="6"/>
    <path class="sm-hd" d="M${hu[0] - 11} ${hu[1] + 14} Q${hu[0]} ${hu[1] - 2} ${hu[0] + 11} ${hu[1] + 14}"/>
  </g>`;
  s += smPill([hu[0], hu[1] - 40], decProgress() || `Human approval · ${approved} of ${DB.reviewQueue.length}`, 'ok', 'exceptions');
  P.slice(1, 3).forEach(p => { const t = smP(p.x, p.y + 36, Z_PAN); s += smLine(t, [hu[0], hu[1] - 24], 'sm-dash'); });

  /* --- pills on engine nodes (drawn last, stay readable) --- */
  Object.values(N).forEach(n => { const p = smP(n.x, n.y, Z_ENG + 46); s += smPill(p, n.lab, n.tone || '', n.go); });

  /* --- exception object card (flat), leader to the exceptions node --- */
  let card = '';
  if (ex0) {
    const cx0 = 8, cy0 = 470, w = 248;
    const devMain = String(ex0.deviation || '').split(' · ')[0].replace(/ (max|min) .*/, ' $1');
    const rows = [['Category', ex0.category], ['Observed', ex0.observed], ['Permitted', ex0.permitted], ['Deviation', devMain],
      ['Owner', ex0.owner], ['Severity', ex0.severity || 'Pending · committee'], ['Status', label(ex0.status)]];
    card = `<g class="sm-card" data-goto-exc="${esc(ex0.id)}">
      <rect x="${cx0}" y="${cy0}" width="${w}" height="${56 + rows.length * 21}" rx="4"/>
      <text class="sm-card-k" x="${cx0 + 14}" y="${cy0 + 20}">EXCEPTION OBJECT</text>
      <text class="sm-card-id" x="${cx0 + 14}" y="${cy0 + 36}">${esc(ex0.id)}</text>
      ${rows.map(([k, v], i) => `<text class="sm-card-l" x="${cx0 + 14}" y="${cy0 + 62 + i * 21}">${esc(k)}</text>
        <circle class="sm-dot ${k === 'Deviation' || k === 'Status' ? 'crit' : 'ok'}" cx="${cx0 + 104}" cy="${cy0 + 58 + i * 21}" r="3"/>
        <text class="sm-card-v" x="${cx0 + 114}" y="${cy0 + 62 + i * 21}">${esc(String(v).slice(0, 24))}</text>`).join('')}
    </g>`;
    const lead = smP(N.exc.x, N.exc.y, Z_ENG);
    card += `<path class="sm-lead" d="M${cx0 + w} ${cy0 + 30} L${cx0 + w + 40} ${cy0 + 30} L${lead[0].toFixed(1)} ${lead[1].toFixed(1)}"/>`;
  }

  /* --- layer captions with leaders (right) --- */
  const cap = (z, y, t1, t2) => {
    const v = smP(H, -H, z), x2 = 1000;
    return `<path class="sm-lead" d="M${(v[0] + 8).toFixed(1)} ${(v[1] + y).toFixed(1)} L${x2 - 10} ${(v[1] + y).toFixed(1)}"/>
      <text class="sm-cap" x="${x2}" y="${(v[1] + y + 4).toFixed(1)}">${t1}</text>
      <text class="sm-cap-s" x="${x2}" y="${(v[1] + y + 20).toFixed(1)}">${t2}</text>`;
  };
  const caps = cap(Z_PAN, 30, 'DECISION LAYER', 'Drafts only · people approve')
    + cap(Z_ENG, 14, 'RULES ENGINE', 'Same inputs, same output')
    + cap(Z_GATE, 14, 'VALIDATION GATE', 'Blocks the run if a check fails')
    + cap(Z_IN, 14, 'SOURCE DATA', 'Hashed into a manifest');

  return `<svg class="sm" viewBox="0 0 1200 860" role="img" aria-labelledby="sm-t sm-d" preserveAspectRatio="xMidYMid meet">
    <title id="sm-t">How CIO Control turns source files into a reviewable briefing</title>
    <desc id="sm-d">Four layers: ${files.length} source files are hashed; ${checksN} contract checks gate the run; a deterministic rules engine computes allocation, concentration, liquidity and stress; it drafts a briefing, an exception register, a review queue and an audit record, which only people can approve. This run: ${DB.exceptions.length} findings, ${openN} open, ${approved} of ${DB.reviewQueue.length} review items approved.</desc>
    ${s}${card}${caps}
  </svg>`;
}

function renderSystem() {
  const F = facts();
  const openN = DB.exceptions.filter(e => OPEN_STATES.includes(e.status)).length;
  const layers = [
    ['01', 'Source data', `${DB.inputs.length} files, each fingerprinted with SHA-256 and listed in a manifest. ${DB.manifest.verified}/${DB.manifest.inputsHashed} matched in this run.`, 'data', 'Data quality'],
    ['02', 'Validation gate', 'Schema, freshness and consistency checks run before any rule. One failure blocks the briefing and is recorded as such.', 'data', 'Checks'],
    ['03', 'Rules engine', `Allocation bands, concentration caps, cash floor and stress scenarios. ${DB.exceptions.length} findings, ${F.allocBreaches.length} allocation breach${F.allocBreaches.length === 1 ? '' : 'es'}.`, 'policy', 'Policy & limits'],
    ['04', 'Decision layer', `A draft briefing, ${openN} open exceptions and ${DB.reviewQueue.length} review items. Nothing is approved or executed by the system.`, 'briefing', 'IC briefing']
  ];
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}<span>Live view of the run on screen</span></div>
      <h1 class="title">How it works</h1>
      <p class="lede">From source files to a committee-ready draft, in four layers. Every number on the drawing is read from the run output; select a part to open it.</p>
    </div>
  </div>
  <section class="card c12 sm-wrap">${renderSystemMapSVG()}</section>
  <div class="sm-layers">${layers.map(([n, t, d, go, cta]) => `
    <div class="sm-layer"><div class="sm-n">${n}</div><div class="sm-lt">${t}</div><p>${esc(d)}</p>
      <a href="#" data-goto="${go}" class="sm-go">${cta} →</a></div>`).join('')}
  </div>
  ${foot()}`;
}
function smAfterRender() {
  const svg = document.querySelector('svg.sm');
  if (!svg) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches && svg.pauseAnimations) svg.pauseAnimations();
}
