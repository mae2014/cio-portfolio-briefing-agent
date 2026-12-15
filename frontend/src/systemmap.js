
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
  s += smText(smP(-H + 14, H, Z_GATE - 16), trn('ui.1_check_n_checks', checksN).toUpperCase(), 'l');
  s += smText(smP(H, H - 14, Z_GATE - 16), tr('ui.a_of_b_passed', { a: FMT.count(DB.manifest.verified), b: FMT.count(DB.manifest.inputsHashed) }), 'r');

  /* --- layer 3: deterministic engine --- */
  s += smSlab(Z_ENG, T, 'sm-l3');
  for (let g = -H + 38; g < H; g += 38) {
    s += smLine(smP(g, -H, Z_ENG), smP(g, H, Z_ENG), 'sm-grid');
    s += smLine(smP(-H, g, Z_ENG), smP(H, g, Z_ENG), 'sm-grid');
  }
  const N = {
    hub:  { x: 0,    y: 0,    lab: tr('ui.manifest'), go: 'data' },
    alloc:{ x: -114, y: -100, lab: `${tr('ui.allocation')} · ${trn('ui.no_breach_1_breach_n_breaches', F.allocBreaches.length)}`, go: 'policy', tone: F.allocBreaches.length ? 'crit' : '' },
    conc: { x: 100,  y: -118, lab: `${tr('ui.concentration')} · ${trn('ui.no_breach_1_breach_n_breaches', DB.concentration.filter(c => c.status === 'breach').length)}`, go: 'policy' },
    liq:  { x: -128, y: 76,   lab: `${tr('ui.cash_floor')} · ${moneyM(DB.validationPolicy.liquidityFloor)}`, go: 'policy', tone: (DB.liquidityOpening?.status === 'CONSTRAINT' || DB.liquidity.some(l => l.status === 'CONSTRAINT')) ? 'crit' : '' },
    stress:{ x: 118, y: 40,   lab: trn('ui.no_stress_scenario_1_stress_scenario_n_str', stressN), go: 'briefing' },
    exc:  { x: 36,   y: 128,  lab: trn('ui.no_open_finding_1_open_finding_n_open_find', openN), go: 'exceptions', tone: openN ? 'crit' : '' }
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
  s += smText(smP(-H + 14, H, Z_ENG - 16), `${tr('ui.rules_engine').toUpperCase()} · ${(String(DB.reporting.engineVersion).match(/v?\d+\.\d+\.\d+/) || [''])[0]}`, 'l');
  s += smText(smP(H, H - 14, Z_ENG - 16), trn('ui.no_findings_1_finding_n_findings', DB.exceptions.length).toUpperCase(), 'r');

  /* --- data packets climbing through the layers --- */
  [[-120, H - 6], [-20, H - 6], [H - 6, 60], [H - 6, -60]].forEach(([x, y], i) => {
    const a = smP(x, y, Z_IN + 14), b = smP(x, y, Z_ENG + 2);
    s += smLine(a, b, 'sm-pipe');
    s += `<circle class="sm-pk" r="3" visibility="hidden"><set attributeName="visibility" to="visible" begin="${(i * 0.9).toFixed(1)}s"/><set attributeName="visibility" to="hidden" begin="${(i * 0.9 + 7.2).toFixed(1)}s"/><animateMotion dur="3.6s" begin="${(i * 0.9).toFixed(1)}s" repeatCount="2" fill="remove" path="M${a[0].toFixed(1)} ${a[1].toFixed(1)} L${b[0].toFixed(1)} ${b[1].toFixed(1)}"/></circle>`;
  });

  /* --- layer 4: decision artefacts (drafts) + human approval --- */
  const P = [
    { x: -150, y: -40,  lab: tr('ui.committee_briefing').toUpperCase(), go: 'briefing', from: 'hub' },
    { x: -40,  y: -175, lab: tr('ui.findings_register').toUpperCase(), go: 'exceptions', from: 'exc' },
    { x: 95,   y: -150, lab: tr('ui.decision_requests').toUpperCase(), go: 'exceptions', from: 'exc' },
    { x: 165,  y: -30,  lab: tr('ui.audit_record').toUpperCase(), go: 'runs', from: 'hub' }
  ];
  P.forEach((p, i) => {
    const top = smP(p.x, p.y + 36, Z_PAN), n = N[p.from], bot = smP(n.x, n.y, Z_ENG + (p.from === 'hub' ? 26 : 18));
    s += `<path class="sm-route" d="${smPath([bot, top])}"/>`;
    s += `<circle class="sm-pk sm-pk-up" r="2.6" visibility="hidden"><set attributeName="visibility" to="visible" begin="${(0.6 + i * 0.7).toFixed(1)}s"/><set attributeName="visibility" to="hidden" begin="${(6.2 + i * 0.7).toFixed(1)}s"/><animateMotion dur="2.8s" begin="${(0.6 + i * 0.7).toFixed(1)}s" repeatCount="2" fill="remove" path="${smPath([bot, top])}"/></circle>`;
  });
  P.forEach((p, i) => { s += smPanel(p.x, p.y, Z_PAN, 104, 72, p.lab, p.go, i * 0.8); });

  const hu = smP(30, 60, Z_PAN + 20);
  s += `<g class="sm-human" data-goto="exceptions">
    <circle cx="${hu[0]}" cy="${hu[1]}" r="24"/>
    <circle class="sm-hd" cx="${hu[0]}" cy="${hu[1] - 7}" r="6"/>
    <path class="sm-hd" d="M${hu[0] - 11} ${hu[1] + 14} Q${hu[0]} ${hu[1] - 2} ${hu[0] + 11} ${hu[1] + 14}"/>
  </g>`;
  s += smPill([hu[0], hu[1] - 40], decSaid(), 'ok', 'exceptions');
  P.slice(1, 3).forEach(p => { const t = smP(p.x, p.y + 36, Z_PAN); s += smLine(t, [hu[0], hu[1] - 24], 'sm-dash'); });

  /* --- pills on engine nodes (drawn last, stay readable) --- */
  Object.values(N).forEach(n => { const p = smP(n.x, n.y, Z_ENG + 46); s += smPill(p, n.lab, n.tone || '', n.go); });

  /* --- exception object card (flat), leader to the exceptions node --- */
  let card = '';
  if (ex0) {
    const cx0 = 8, cy0 = 470, w = 248;
    const K0 = findOf(ex0), devMain = K0.dev(ex0)[0] || '—';
    const rows = [[tr('ui.category'), catName(ex0.category)], [tr('ui.observed'), K0.observed(ex0) || '—'], [tr('ui.permitted'), K0.permitted(ex0) || '—'], [tr('ui.deviation'), devMain, 1],
      [tr('ui.owner'), ownerName(ex0.owner, ex0)], [tr('ui.materiality'), ex0.severity ? label(ex0.severity) : tr('ui.not_rated')], [tr('ui.status'), label(ex0.status), 1]];
    card = `<g class="sm-card" data-goto-exc="${esc(ex0.id)}">
      <rect x="${cx0}" y="${cy0}" width="${w}" height="${56 + rows.length * 21}" rx="4"/>
      <text class="sm-card-k" x="${cx0 + 14}" y="${cy0 + 20}">${tr('ui.finding').toUpperCase()}</text>
      <text class="sm-card-id" x="${cx0 + 14}" y="${cy0 + 36}">${esc(ex0.id)}</text>
      ${rows.map(([k, v, hot], i) => `<text class="sm-card-l" x="${cx0 + 14}" y="${cy0 + 62 + i * 21}">${esc(k)}</text>
        <circle class="sm-dot ${hot ? 'crit' : 'ok'}" cx="${cx0 + 104}" cy="${cy0 + 58 + i * 21}" r="3"/>
        <text class="sm-card-v" x="${cx0 + 114}" y="${cy0 + 62 + i * 21}">${esc(String(v).length > 26 ? String(v).slice(0, 25) + '…' : v)}</text>`).join('')}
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
  const caps = cap(Z_PAN, 30, tr('ui.decisions').toUpperCase(), tr('ui.people_decide'))
    + cap(Z_ENG, 14, tr('ui.rules_engine').toUpperCase(), tr('ui.same_files_same_result'))
    + cap(Z_GATE, 14, tr('ui.data_checks').toUpperCase(), tr('ui.one_failure_blocks_the_run'))
    + cap(Z_IN, 14, tr('ui.files').toUpperCase(), tr('ui.fingerprints_in_a_manifest'));

  return `<svg class="sm" viewBox="0 0 1200 860" role="img" aria-labelledby="sm-t sm-d" preserveAspectRatio="xMidYMid meet">
    <title id="sm-t">${tr('ui.from_the_files_to_the_briefing')}</title>
    <desc id="sm-d">${tr('ui.four_layers_files_data_checks_rules_engine')}</desc>
    ${s}${card}${caps}
  </svg>`;
}

function renderSystem() {
  const F = facts();
  const openN = DB.exceptions.filter(e => OPEN_STATES.includes(e.status)).length;
  const layers = [
    ['01', tr('ui.files'), tr('ui.a_of_b_files_match_their_fingerprint', { a: FMT.count(DB.manifest.verified), b: FMT.count(DB.manifest.inputsHashed) }), 'data', tr('ui.open_data_checks')],
    ['02', tr('ui.data_checks'), tr('ui.format_age_and_consistency_are_checked_bef'), 'checks', tr('ui.open_technical_checks')],
    ['03', tr('ui.rules_engine'), tr('ui.ranges_concentration_cap_cash_floor_stress'), 'policy', tr('ui.open_policy')],
    ['04', tr('ui.decisions'), tr('ui.the_briefing_the_findings_and_the_decision'), 'briefing', tr('ui.open_briefing')]
  ];
  return `
  <div class="head">
    <div>
      <div class="eyebrow">${sourceLine()}</div>
      <h1 class="title">${tr('ui.how_it_works')}</h1>
      <p class="lede">${tr('ui.select_a_part_to_open_it')}</p>
    </div>
  </div>
  <section class="card c12 sm-wrap">${renderSystemMapSVG()}</section>
  <div class="sm-layers">${layers.map(([n, t, d, go, cta]) => `
    <div class="sm-layer"><div class="sm-n">${n}</div><div class="sm-lt">${t}</div><p>${esc(d)}</p>
      <a href="#" data-goto="${go}" class="sm-go">${cta}</a></div>`).join('')}
  </div>
  ${foot()}`;
}
function smAfterRender() {
  const svg = document.querySelector('svg.sm');
  if (!svg) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches && svg.pauseAnimations) svg.pauseAnimations();
}
