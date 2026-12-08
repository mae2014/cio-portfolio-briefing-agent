/* ============================================================
   INTEGRITY
   At start-up the local server verifies every chain of the workspace (decision registers, Control journals,
   Analyst journals). A broken one is named here, on every screen, with its review; every other review opens and
   reads as usual. The page repairs nothing: details and line numbers come from `cio-control verify`.
   ============================================================ */
const INTEGRITY = { state: null };
async function integrityLoad() {
  try { const r = await fetch('/api/integrity', { cache: 'no-store' }); const j = await r.json(); INTEGRITY.state = j.ok ? j.integrity : null; }
  catch (_) { INTEGRITY.state = null; }
  integrityBar();
}
const INTEGRITY_KEY = { decisions: 'ui.integrity_decisions', controls: 'ui.integrity_controls', review: 'ui.integrity_review',
  analyst_calls: 'ui.integrity_analyst_calls', analyst_consent: 'ui.integrity_analyst_consent' };
function integrityLine(p) {
  const r = p.review, name = r ? `<span data-quote>${esc(r.institution || r.id)}</span>${r.period ? ` · ${esc(periodOf(r.period))}` : ''}` : '';
  return `<li data-integrity="${esc(p.journal)}"${r ? ` data-review="${esc(r.id)}"` : ''}>${tr(INTEGRITY_KEY[p.journal] || 'ui.integrity_review', { review: name })}</li>`;
}
/* Drawn after each render: the words follow the language; the band pushes the screen down by its own height. */
function integrityBar() {
  const s = INTEGRITY.state, show = !!(s && !s.ok && s.problems && s.problems.length);
  let bar = document.getElementById('integrity-bar');
  document.documentElement.classList.toggle('has-integrity', show);
  if (!show) { bar?.remove(); document.documentElement.style.removeProperty('--integrity-h'); return; }
  if (!bar) { bar = document.createElement('div'); bar.id = 'integrity-bar'; bar.className = 'integrity-bar'; bar.setAttribute('role', 'alert'); document.querySelector('.work').prepend(bar); }
  bar.innerHTML = `<b>${tr('ui.integrity_title')}</b><ul>${s.problems.map(integrityLine).join('')}</ul>
    <span>${tr('ui.integrity_others')} ${tr('ui.integrity_details', { command: '<span class="mono" lang="en">cio-control verify</span>' })}</span>`;
  document.documentElement.style.setProperty('--integrity-h', bar.offsetHeight + 'px');
}
window.addEventListener('resize', () => { if (document.getElementById('integrity-bar')) integrityBar(); });
