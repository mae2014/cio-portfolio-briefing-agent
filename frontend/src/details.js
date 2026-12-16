/* ============================================================
   DETAILS AND HELP
   Technical facts live here: identifiers, states, fingerprints, sources. Main screens use plain words only.
   ============================================================ */
const DETAIL_PAGES = () => [['runs', tr('ui.runs_and_audit')], ['checks', tr('ui.technical_checks')], ['system', tr('ui.how_it_works')]];
const dtRow = (k, v) => `<div><div class="k">${/^<span/.test(k) ? k : esc(k)}</div><div class="v m">${v}</div></div>`;
const dtCopy = (v, what) => v ? `${esc(v)} <button class="btn ghost sm" data-copy="${esc(v)}" data-copy-what="${esc(what)}">${tr('ui.copy')}</button>` : '—';

function detailsReview() {
  const r = DB.reporting, blocked = V.state === 'BLOCKED_DATA_QUALITY';
  return `<section><h3>${tr('ui.this_review')}</h3>
    <div id="sys"><div class="vstate ${blocked ? 'blocked' : ''}">
      <span class="a mono ${blocked ? 't-crit' : V.state === 'BUNDLED_SAMPLE' ? 't-warn' : 't-info'}">${V.state}</span>
      <span class="b">${esc(VSTATE_TEXT[V.state]())}</span></div>
      <div class="sys">${SOURCE.kind === 'bundled' ? tr('ui.sample_data') : SOURCE.kind === 'local' ? tr('ui.your_files') : `${tr('ui.opened_from_a_file')}: ${esc(SOURCE.name)}`}</div>
      <div class="sys">${tr('ui.engine')} ${esc(r.engineVersion.replace(/^.* v/, 'v'))}</div>
      ${SOURCE.kind === 'local' && SOURCE.folder ? `<div class="sys">${tr('ui.saved_on_this_computer')}</div><div class="sys mono">${esc(SOURCE.folder)}</div>` : ''}</div>
    <div class="kv">
      ${dtRow(tr('ui.run'), dtCopy(r.runId, tr('ui.run')))}${dtRow(tr('ui.data_cutoff'), esc(r.cutoffLocal || r.cutoff))}
      ${dtRow(tr('ui.dataset'), esc(r.datasetId || '—'))}${dtRow(tr('ui.policy_version'), esc(r.policyVersion ?? '—'))}
      ${r.totalMarketValue != null ? dtRow(tr('ui.market_value'), esc(FMT.full(r.totalMarketValue))) : ''}${dtRow(tr('ui.cash_floor'), esc(FMT.full(DB.validationPolicy.liquidityFloor)))}
      ${dtRow(tr('ui.engine'), esc(r.engineVersion))}${dtRow(tr('ui.contract'), 'v' + esc(DB.contractVersion))}
      ${dtRow(`<span class="mono">${esc(DB.artifacts?.briefing || 'briefing.md')}</span> SHA-256`, dtCopy(DB.artifacts?.briefingSha256, 'SHA-256'))}
      ${dtRow('<span class="mono">data_manifest.json</span> SHA-256', dtCopy(DB.manifest.fullHash, 'SHA-256'))}
      ${dtRow(tr('ui.audit_record'), esc(DB.artifacts?.audit || '—'))}${dtRow(tr('ui.files_matching_their_fingerprint'), `${FMT.count(DB.manifest.verified)}/${FMT.count(DB.manifest.inputsHashed)}`)}
    </div></section>`;
}
function detailsDecisions() {
  if (!DEC.data || !DEC.data.chain.count) return '';
  return `<section><h3>${tr('ui.decision_register')}</h3><div class="kv">${dtRow(tr('ui.fingerprint_sha_256_of_the_last_line'), dtCopy(DEC.data.chain.head, tr('ui.decision_register')))}${dtRow(tr('ui.entries'), FMT.count(DEC.data.chain.count))}</div>
    <p class="note">${tr('ui.note_it_in_the_minutes_it_reveals_lines_re')}</p></section>`;
}
function detailsFinding() {
  if (currentRoute !== 'exceptions') return '';
  const s = DB.exceptions.find(e => e.id === EXC_STATE.sel); if (!s) return '';
  const items = DB.reviewQueue.filter(r => r.linked === s.id);
  return `<section><h3>${tr('ui.finding')}</h3><p class="prose">${esc(excTitle(s))}</p>
    <div class="kv">${dtRow(tr('ui.identifier'), dtCopy(s.id, tr('ui.identifier')))}${dtRow(tr('ui.decision_request'), items.map(r => esc(r.id)).join(', ') || tr('ui.none'))}
      ${dtRow(tr('ui.rule'), esc(s.rule))}${dtRow(tr('ui.rule_reference'), `<span lang="en">${esc(s.ruleRef)}</span>`)}
      ${dtRow(tr('ui.files'), sourcesOf(s).map(f => { const h = DB.inputs.find(i => i.file === f)?.sha256; return `${esc(f)} <span class="${V.failingFiles.includes(f) ? 't-warn' : 't-ok'}">${V.failingFiles.includes(f) ? tr('ui.failed') : tr('ui.passed_2')}</span>${h ? `<div class="mut3" title="${esc(h)}">SHA-256 ${esc(short(h))}</div>` : ''}`; }).join('<br>'))}
      ${dtRow(tr('ui.run'), `<a href="#" data-goto-run="${esc(s.facts.run)}">${esc(s.facts.run)}</a>`)}</div>
    <div class="dec-h">${tr('ui.recorded_events')}</div>
    <div class="trail">${(s.trail || []).map(t => `<div class="tev"><span class="p"></span><div><div class="h"><b>${esc(label(t.state))}</b><span class="mono mut3">${esc(t.ts)}</span></div><div class="w mono" lang="en">${esc(t.note)}</div></div></div>`).join('') || `<p class="mut">${tr('ui.none')}</p>`}</div>
    <div class="sec-h"><span class="sec-t">${tr('ui.system_facts')}</span><button class="btn sm" data-copy-json="${esc(s.id)}">${tr('ui.copy_json')}</button></div>
    <div class="scroll-x"><table class="tbl facts"><tbody>${Object.entries(s.facts).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}</tbody></table></div></section>`;
}
function detailsRules() {
  return `<section><h3>${tr('ui.rule_finding_decision_request')}</h3>${DB.exceptions.length ? DB.exceptions.map(e => { const r = DB.reviewQueue.find(x => x.linked === e.id); return `<div class="link-row"><span class="mono">${esc(e.rule)}</span><span class="mut3">→</span><a href="#" data-goto-exc="${esc(e.id)}" class="mono">${esc(e.id)}</a>${r ? `<span class="mut3">→ ${esc(r.id)}</span>` : ''}</div>`; }).join('') : `<p class="mut">${tr('ui.no_findings_in_this_review')}</p>`}</section>`;
}
function renderDetails() {
  const body = MODE === 'setup'
    ? `<section><h3>${tr('ui.workspace')}</h3><div class="kv">${dtRow(tr('ui.local_engine'), SETUP.server ? `v${esc(SETUP.server.engine)}` : tr('ui.not_detected'))}${dtRow(tr('ui.reviews_saved_in'), SETUP.server ? esc(SETUP.server.workspace) + '/reviews' : '—')}</div></section>`
    : detailsFinding() + detailsReview() + detailsDecisions() + detailsRules()
      + `<section><h3>${tr('ui.technical_pages')}</h3><div class="dt-links">${DETAIL_PAGES().map(([k, l]) => `<button class="btn sm" data-goto="${k}">${esc(l)}</button>`).join('')}</div></section>`;
  $('#details-body').innerHTML = body;
}
function detailsOpen() { helpClose(); renderDetails(); openOverlay('#details'); $('#details-close').focus(); $('#details-btn').setAttribute('aria-expanded', 'true'); }
function helpClose() { $('#help-menu').hidden = true; $('#help-btn').setAttribute('aria-expanded', 'false'); }
function helpToggle() { const open = $('#help-menu').hidden; $('#help-menu').hidden = !open; $('#help-btn').setAttribute('aria-expanded', String(open)); if (open) $('#help-menu button')?.focus(); }
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('#details-btn') || t.closest('[data-open-details]')) { detailsOpen(); return; }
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
