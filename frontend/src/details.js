/* ============================================================
   DETAILS AND HELP
   Technical facts live here: identifiers, states, fingerprints, sources. Main screens use plain words only.
   ============================================================ */
const DETAIL_PAGES = [['runs', 'Runs and audit'], ['checks', 'Technical checks'], ['system', 'How it works']];
const dtRow = (k, v) => `<div><div class="k">${esc(k)}</div><div class="v m">${v}</div></div>`;
const dtCopy = (v, what) => v ? `${esc(v)} <button class="btn ghost sm" data-copy="${esc(v)}" data-copy-what="${esc(what)}">Copy</button>` : '—';

function detailsReview() {
  const r = DB.reporting, blocked = V.state === 'BLOCKED_DATA_QUALITY';
  return `<section><h3>This review</h3>
    <div id="sys"><div class="vstate ${blocked ? 'blocked' : ''}">
      <span class="a ${blocked ? 't-crit' : V.state === 'BUNDLED_SAMPLE' ? 't-warn' : 't-info'}">${V.state}</span>
      <span class="b">${esc(VSTATE_TEXT[V.state]())}</span></div>
      <div class="sys">${SOURCE.kind === 'bundled' ? 'Synthetic sample data, bundled with the page' : SOURCE.kind === 'local' ? 'Your files · processed on this computer' : `Imported file · unattested · ${esc(SOURCE.name)}`}</div>
      <div class="sys">${esc(r.engineVersion.replace(/^.* v/, 'Engine v'))}</div>
      ${SOURCE.kind === 'local' && SOURCE.folder ? `<div class="sys">Saved on this computer</div><div class="sys mono">${esc(SOURCE.folder)}</div>` : ''}</div>
    <div class="kv">
      ${dtRow('Run', dtCopy(r.runId, 'run ID'))}${dtRow('Data cutoff', esc(r.cutoffLocal || r.cutoff))}
      ${dtRow('Dataset', esc(r.datasetId || '—'))}${dtRow('Policy version', esc(r.policyVersion ?? 'not provided'))}
      ${dtRow('Engine', esc(r.engineVersion))}${dtRow('Contract', 'v' + esc(DB.contractVersion))}
      ${dtRow(`Briefing (${DB.artifacts?.briefing || 'briefing.md'}) SHA-256`, dtCopy(DB.artifacts?.briefingSha256, 'briefing SHA-256'))}
      ${dtRow('Manifest SHA-256', dtCopy(DB.manifest.fullHash, 'manifest hash'))}
      ${dtRow('Audit record', esc(DB.artifacts?.audit || '—'))}${dtRow('Source files matched by SHA-256', `${DB.manifest.verified}/${DB.manifest.inputsHashed}`)}
    </div></section>`;
}
function detailsDecisions() {
  if (!DEC.data || !DEC.data.chain.count) return '';
  return `<section><h3>Decision register</h3><div class="kv">${dtRow('Fingerprint (SHA-256 of the last line)', dtCopy(DEC.data.chain.head, 'register fingerprint'))}${dtRow('Entries', DEC.data.chain.count)}</div>
    <p class="note">Note the fingerprint in the minutes: it reveals lines removed later.</p></section>`;
}
function detailsFinding() {
  if (currentRoute !== 'exceptions') return '';
  const s = DB.exceptions.find(e => e.id === EXC_STATE.sel); if (!s) return '';
  const items = DB.reviewQueue.filter(r => r.linked === s.id);
  return `<section><h3>Selected finding</h3><p class="prose">${esc(s.title)}</p>
    <div class="kv">${dtRow('Identifier', dtCopy(s.id, 'ID'))}${dtRow('Review item', items.map(r => esc(r.id)).join(', ') || 'None')}
      ${dtRow('Rule', esc(s.rule))}${dtRow('Rule reference', esc(s.ruleRef))}
      ${dtRow('Input files', sourcesOf(s).map(f => `${esc(f)} <span class="${V.failingFiles.includes(f) ? 't-warn' : 't-ok'}">${V.failingFiles.includes(f) ? 'fails' : 'passes'}</span>`).join('<br>'))}
      ${dtRow('Run', `<a href="#" data-goto-run="${esc(s.facts.run)}">${esc(s.facts.run)}</a>`)}</div>
    <div class="dec-h">Trail · recorded events only</div>
    <div class="trail">${(s.trail || []).map(t => `<div class="tev"><span class="p"></span><div><div class="h"><b>${esc(label(t.state))}</b><span class="mono mut3">${esc(t.ts)}</span></div><div class="w">${esc(t.note)}</div></div></div>`).join('') || '<p class="mut">No events recorded.</p>'}</div>
    <div class="sec-h"><span class="sec-t">System facts</span><button class="btn sm" data-copy-json="${esc(s.id)}">Copy JSON</button></div>
    <div class="scroll-x"><table class="tbl facts"><tbody>${Object.entries(s.facts).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}</tbody></table></div></section>`;
}
function detailsRules() {
  return `<section><h3>Rule to finding to review item</h3>${DB.exceptions.length ? DB.exceptions.map(e => { const r = DB.reviewQueue.find(x => x.linked === e.id); return `<div class="link-row"><span class="mono">${esc(e.rule)}</span><span class="mut3">→</span><a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a>${r ? `<span class="mut3">→ ${esc(r.id)}</span>` : ''}</div>`; }).join('') : '<p class="mut">No findings in this run.</p>'}</section>`;
}
function renderDetails() {
  const body = MODE === 'setup'
    ? `<section><h3>Workspace</h3><div class="kv">${dtRow('Local engine', SETUP.server ? `Engine v${esc(SETUP.server.engine)}` : 'Not detected')}${dtRow('Reviews saved in', SETUP.server ? esc(SETUP.server.workspace) + '/reviews' : '—')}</div></section>`
    : detailsFinding() + detailsReview() + detailsDecisions() + detailsRules()
      + `<section><h3>Technical pages</h3><div class="dt-links">${DETAIL_PAGES.map(([k, l]) => `<button class="btn sm" data-goto="${k}">${esc(l)}</button>`).join('')}</div></section>`;
  $('#details-body').innerHTML = body;
}
function detailsOpen() { helpClose(); renderDetails(); openOverlay('#details'); $('#details-close').focus(); $('#details-btn').setAttribute('aria-expanded', 'true'); }
function helpClose() { $('#help-menu').hidden = true; $('#help-btn').setAttribute('aria-expanded', 'false'); }
function helpToggle() { const open = $('#help-menu').hidden; $('#help-menu').hidden = !open; $('#help-btn').setAttribute('aria-expanded', String(open)); if (open) $('#help-menu button')?.focus(); }
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('#details-btn')) { detailsOpen(); return; }
  if (t.closest('#help-btn')) { helpToggle(); return; }
  if (!$('#help-menu').hidden) helpClose();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('#help-menu').hidden) { helpClose(); $('#help-btn').focus(); return; }
  if (e.key !== 'Tab' || !$('#details').classList.contains('open')) return;
  const f = [...$('#details').querySelectorAll('button,a[href]')].filter(x => x.getClientRects().length), i = f.indexOf(document.activeElement);
  if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
  else if (!e.shiftKey && (i === f.length - 1 || i < 0)) { e.preventDefault(); f[0].focus(); }
});
