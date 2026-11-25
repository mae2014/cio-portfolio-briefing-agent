/* ============================================================
   SMALL AXONOMETRIC DRAWINGS (same kit and style as the system map)
   They show what is happening, never how far it is: no figure, no percentage. Only transform and opacity move.
   ============================================================ */
const artText = (p, t) => `<text class="art-t" x="${p[0].toFixed(1)}" y="${p[1].toFixed(1)}">${esc(t)}</text>`;

/* While the engine runs: the files cross the checks and the engine up to the briefing. */
function runArt() {
  const P = isoK(160, 236, .92), z = [0, 62, 124], names = ['Your files', 'Checks', 'Engine'];
  let s = '';
  z.forEach((h, i) => {
    s += gSlab(P, 78, h, 8) + artText([P(78, -78, h)[0] + 16, P(78, -78, h)[1] + 4], names[i]);
    if (i === 1) for (let k = 0; k < 6; k++) { const q = P(-60 + k * 24, 66, h); s += `<ellipse class="art-chk" cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" rx="3.6" ry="2.1"/>`; }
    if (i === 2) s += gBox(P, 0, 0, h, 40, 20, 'sm-node');
  });
  const top = P(0, 0, 124)[1] - P(0, 0, 196)[1];
  s += gPanel(P, 0, 0, 196, 112, 78) + artText([P(56, -39, 196)[0] + 18, P(56, -39, 196)[1] + 4], 'Briefing');
  [[-42, 42], [0, 48], [42, 42], [-42, -6], [42, -6]].forEach(([x, y], i) => { s += `<g class="run-file" style="--d:${i * .42}s;--up:${(-(P(0, 0, 0)[1] - P(0, 0, 186)[1])).toFixed(1)}px">${gBox(P, x, y, 2, 22, 7, 'sm-file')}</g>`; });
  return `<svg class="sm sm-mini run-art" viewBox="0 0 420 330" role="img" aria-label="Your files go through the checks and the engine, up to the briefing" data-top="${top.toFixed(0)}">${s}</svg>`;
}
const runBox = () => `<div class="run-box">${runArt()}<p role="status">Checking your files and preparing the draft. If one check fails, nothing is drafted and you are told why.</p></div>`;

/* A recorded decision: a block joins the register, linked to the previous one. */
function decArt(item) {
  const d = DEC.stacked; if (!d || d.item !== item) return '';
  const P = isoK(110, 138, .9), old = Math.min(4, Math.max(0, d.before)), h = 18;
  let s = gSlab(P, 62, 0, 8);
  for (let i = 0; i < old; i++) s += `<g>${gBox(P, 0, 0, i * (h + 6), 66, h, 'sm-node')}</g>` + (i ? decLink(P, i * (h + 6), '') : '');
  const z = old * (h + 6);
  s += (old ? decLink(P, z, 'chain') : `<g class="chain"></g>`) + `<g class="block-new">${gBox(P, 0, 0, z, 66, h, 'sm-node')}</g>`;
  return `<svg class="sm sm-mini dec-art ${d.fresh && !REDUCED() ? 'go' : ''}" viewBox="0 0 220 220" aria-hidden="true">${s}</svg>`;
}
function decLink(P, z, cls) {
  const a = P(33, 33, z - 3);
  return `<g class="${cls}"><ellipse class="art-link" cx="${a[0].toFixed(1)}" cy="${(a[1] - 5).toFixed(1)}" rx="5" ry="8"/><ellipse class="art-link" cx="${a[0].toFixed(1)}" cy="${(a[1] + 5).toFixed(1)}" rx="5" ry="8"/></g>`;
}
