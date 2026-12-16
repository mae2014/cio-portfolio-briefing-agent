/* ============================================================
   COMMITTEE DECISIONS
   Recorded next to a saved review by the local server (decisions.jsonl, append-only, hash chain).
   A record states what a person declared. It changes nothing in the engine output and executes nothing.
   ============================================================ */
const DECISION_LABEL = { get APPROVE() { return tr('ui.approve'); }, get REJECT() { return tr('ui.reject'); }, get DEFER() { return tr('ui.defer'); }, get ESCALATE() { return tr('ui.escalate'); } };
const DECISION_TONE = { APPROVE: 'ok', REJECT: 'crit', DEFER: 'warn', ESCALATE: 'info' };
const DEC = { id: null, data: null, error: null, saving: false, drafts: {}, errors: {}, author: '', open: null, stacked: null };

const decReview = () => MODE === 'app' && SOURCE.kind === 'local' && SOURCE.folder ? DB.reporting.runId : null;
const decUrl = id => `/api/reviews/${encodeURIComponent(id)}/decisions`;
/* Called on every render: loads the register once per saved review. */
function decisionsEnsure() {
  const id = decReview();
  if (id === DEC.id) return;
  decReset(id);
  if (id) decisionsLoad(id);
}
const decReset = id => Object.assign(DEC, { id, data: null, error: null, saving: false, drafts: {}, errors: {}, open: null, stacked: null });
async function decisionsLoad(id, quiet = false) {
  let data = null, error = null;
  try {
    const r = await fetch(decUrl(id), { cache: 'no-store' }); const j = await r.json();
    if (j.ok) data = j; else error = srvMsg(j.error) || tr('ui.the_decision_register_could_not_be_read');
  } catch (_) { error = tr('ui.the_local_engine_did_not_answer'); }
  if (DEC.id !== id) return;
  Object.assign(DEC, { data, error });
  if (!quiet) decRefresh();
}
/* Re-render in place: keeps scroll, focus and drafts. */
function decRefresh() {
  if (MODE !== 'app') return;
  const main = $('#main'), top = main.scrollTop, a = document.activeElement;
  const key = a && a.name && a.form && a.form.dataset.decForm ? [a.form.dataset.decForm, a.name, a.selectionStart] : null;
  render();
  main.scrollTop = top;
  if (key) {
    const el = document.querySelector(`[data-dec-form="${CSS.escape(key[0])}"] [name="${key[1]}"]`);
    if (el) { el.focus({ preventScroll: true }); try { if (key[2] != null) el.setSelectionRange(key[2], key[2]); } catch (_) {} }
  }
}
const decOk = () => !!(DEC.data && DEC.data.chain.ok);
const decHistory = item => DEC.data ? DEC.data.decisions.filter(d => d.item === item) : [];
const decCurrent = item => decOk() ? DEC.data.decisions.find(d => d.seq === DEC.data.current[item]) : null;
/* "x of y decided"; null when this run is not a saved review (nothing can be recorded). */
function decProgress() {
  if (!decReview()) return null;
  if (DEC.error) return tr('ui.register_unavailable');
  if (!DEC.data) return tr('ui.loading');
  if (!decOk()) return tr('ui.register_altered');
  return DEC.data.decided === 0 ? tr('ui.none_recorded') : tr('ui.a_of_b_recorded', { a: FMT.count(DEC.data.decided), b: FMT.count(DEC.data.total) });
}
const decTag = item => { const c = decCurrent(item); return c ? `<span class="tag ${DECISION_TONE[c.decision]}" data-dec-state="${esc(item)}"><span class="dot ${DECISION_TONE[c.decision]}"></span>${DECISION_LABEL[c.decision]}</span>` : ''; };
const decTime = s => esc(FMT.moment(s));
function decAlert() {
  if (!DEC.data || decOk()) return '';
  return `<div class="callout dec-alert" role="alert"><b>${tr('ui.the_decision_register_has_been_altered')}</b> ${tr('ui.recording_is_stopped_and_no_decision_is_co')} <span class="mono" lang="en">${esc(DEC.data.chain.error)}</span></div>`;
}
function decHistoryHtml(item) {
  const list = decHistory(item), cur = decCurrent(item);
  if (!list.length) return `<p class="mut dec-none">${tr('ui.no_decision_recorded')}</p>`;
  return `<div class="trail dec-trail">${[...list].reverse().map(d => `<div class="tev" data-dec-seq="${d.seq}"><span class="p"></span><div>
    <div class="h"><b>${DECISION_LABEL[d.decision]}${cur && cur.seq === d.seq ? ` · ${tr('ui.in_force')}` : decOk() ? ` · ${tr('ui.replaced')}` : ''}</b><span class="mut3">${decTime(d.recordedAt)}</span></div>
    <div class="w"><span data-quote>${esc(d.author)}</span> <span class="mut3">(${tr('ui.name_given_by_the_person')})</span></div>
    ${d.comment ? `<div class="w dec-comment" data-quote>${esc(d.comment)}</div>` : ''}</div></div>`).join('')}</div>`;
}
function decPanel(item) {
  if (!decReview()) return DEMO ? demoNote('ui.demo_decisions_off') : `<p class="note">${tr('ui.decisions_are_recorded_on_a_review_saved_b')}</p>`;
  if (DEC.error) return `<p class="note t-crit" role="alert">${esc(DEC.error)}</p><button class="btn sm" data-dec-retry>${tr('ui.try_again')}</button>`;
  if (!DEC.data) return `<p class="note">${tr('ui.loading')}</p>`;
  const d = DEC.drafts[item] || {}, author = d.author ?? DEC.author, dec = d.decision || '', need = !!dec && dec !== 'APPROVE';
  const off = DEC.saving ? 'disabled' : '';
  const form = !decOk() ? decAlert() : `<form class="dec-form" data-dec-form="${esc(item)}" autocomplete="off">
      <label class="su-field"><span>${tr('ui.decision')}</span><select name="decision" required ${off}><option value="">${tr('ui.choose')}</option>${Object.entries(DECISION_LABEL).map(([k, l]) => `<option value="${k}" ${k === dec ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <label class="su-field"><span>${tr('ui.your_name')}</span><input name="author" maxlength="120" required value="${esc(author)}" ${off}></label>
      <label class="su-field dec-wide"><span data-dec-clabel>${need ? tr('ui.comment_required') : tr('ui.comment_required_except_to_approve')}</span><textarea name="comment" rows="3" maxlength="2000" ${need ? 'required' : ''} ${off}>${esc(d.comment || '')}</textarea></label>
      <div class="dec-wide dec-actions"><button class="btn primary sm" type="submit" ${off}>${DEC.saving ? tr('ui.recording') : decCurrent(item) ? tr('ui.record_correction') : tr('ui.record_decision')}</button>
        <span class="note">${tr('ui.recorded_decisions_cannot_be_edited_a_corr')}</span></div>
      ${DEC.errors[item] ? `<div class="su-err dec-wide" role="alert">${esc(DEC.errors[item])}</div>` : ''}
    </form>`;
  return `${form}${decArt(item)}<div class="dec-h">${tr('ui.decisions_recorded')}</div>${decHistoryHtml(item)}${decReceiptHtml()}`;
}
/* Receipt of the register: its short head fingerprint and the time of the last decision, to keep outside this computer
   (minutes, e-mail). Checked later in Data checks or with `cio-control verify --expect`, it reveals a changed last line
   or removed final lines, which the chain alone cannot. Shown after every recorded decision and at the foot of the note. */
const decReceipt = () => decOk() && DEC.data.receipt ? DEC.data.receipt : null;
/* Same local time as the history above it, with its offset named, so the minutes need no other context. */
const receiptTime = iso => { const m = String(DB.reporting.cutoffLocal || '').match(/([+-]\d{2}:\d{2})$/);
  return `${FMT.moment(iso)}${FX.NB}UTC${m && m[1] !== '+00:00' && m[1] !== '-00:00' ? m[1] : ''}`; };
function decReceiptHtml() {
  const r = decReceipt(); if (!r) return '';
  /* Plain by default: the time and Copy receipt; the 12 characters are one click away (Show), so the decision
     panel keeps no technical identifier until a person asks for it. */
  return `<div class="dec-receipt" data-receipt="${esc(r.text)}"><div class="dec-receipt-h"><span class="k">${tr('ui.register_receipt')}</span>
      <span data-receipt-time>${esc(receiptTime(r.recordedAt))}</span>
      <button class="btn ghost sm" data-copy="${esc(r.text)}" data-copy-what="${esc(tr('ui.register_receipt'))}">${tr('ui.copy_receipt')}</button></div>
    <details class="dec-receipt-fp"><summary>${tr('ui.show_receipt')}</summary>
      <span data-receipt-line>${tr('ui.receipt_at', { fp: `<span class="mono" translate="no">${esc(r.fingerprint)}</span>`, date: esc(receiptTime(r.recordedAt)) })}</span></details>
    <p class="note">${tr('ui.receipt_keep')}</p></div>`;
}
const decFooterText = () => { const r = decReceipt(); return r ? tr('ui.register_fingerprint_footer', { fp: r.fingerprint, date: receiptTime(r.recordedAt), id: DEC.id }) : ''; };

/* Detail of an exception: one panel per linked review item. */
function decSections(excId) {
  return DB.reviewQueue.filter(r => r.linked === excId).map(r => `<div class="sec dec" data-dec-panel="${esc(r.id)}">
    <div class="sec-h"><span class="sec-t">${tr('ui.decision')}</span>${decTag(r.id)}</div>${decPanel(r.id)}</div>`).join('');
}
/* Review queue: a button per row, and the same panel under the open row. */
const decToggle = item => decReview() ? `<button class="btn sm dec-toggle" data-dec-toggle="${esc(item)}" aria-expanded="${DEC.open === item}">${tr('ui.record_decision')}</button>` : '';
const decRow = (item, cols) => decReview() && DEC.open === item ? `<tr class="dec-row"><td colspan="${cols}"><div class="dec" data-dec-panel="${esc(item)}">${decPanel(item)}</div></td></tr>` : '';

/* Bring the block that was just stacked into view, above the confirmation message. */
function decReveal(item) {
  const art = document.querySelector(`[data-dec-panel="${CSS.escape(item)}"] .dec-art`), main = $('#main');
  const below = art ? art.getBoundingClientRect().bottom + 90 - main.getBoundingClientRect().bottom : 0;
  if (below > 0) main.scrollBy({ top: below, behavior: moBehavior() });
}
async function decSubmit(item) {
  const id = DEC.id, d = DEC.drafts[item] || {};
  if (DEC.saving || !id) return;
  const body = { item, decision: d.decision || '', author: (d.author ?? DEC.author).trim(), comment: (d.comment || '').trim() };
  DEC.saving = true; delete DEC.errors[item]; decRefresh();
  let error = null;
  try {
    const r = await fetch(decUrl(id), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json();
    if (DEC.id !== id) return;
    if (j.ok) { DEC.stacked = { item, before: j.chain.count - 1, fresh: true }; DEC.data = j; DEC.author = body.author; delete DEC.drafts[item]; toast(tr('ui.decision_recorded_x', { x: DECISION_LABEL[body.decision] })); }
    else error = srvMsg(j.error) || tr('ui.the_decision_was_not_recorded');
  } catch (_) { error = tr('ui.the_local_engine_did_not_answer_reload_bef'); }
  if (DEC.id !== id) return;
  DEC.saving = false;
  if (error) { DEC.errors[item] = error; await decisionsLoad(id); } else { decRefresh(); DEC.stacked.fresh = false; decReveal(item); moAttend(document.querySelector(`[data-due="${CSS.escape(item)}"]`)); moAttend(document.getElementById('dec-progress')?.closest('.stat')); }
}
document.addEventListener('submit', e => {
  const f = e.target.closest && e.target.closest('[data-dec-form]'); if (!f) return;
  e.preventDefault();
  decSubmit(f.dataset.decForm);
});
function decDraft(e) {
  const f = e.target.closest && e.target.closest('[data-dec-form]'); if (!f || !e.target.name) return;
  const d = DEC.drafts[f.dataset.decForm] ||= {};
  d[e.target.name] = e.target.value;
  if (e.target.name === 'decision') {
    const need = !!d.decision && d.decision !== 'APPROVE';
    f.elements.comment.required = need;
    f.querySelector('[data-dec-clabel]').textContent = d.decision ? (need ? tr('ui.comment_required') : tr('ui.comment_optional')) : tr('ui.comment_required_except_to_approve');
  }
}
document.addEventListener('input', decDraft);
document.addEventListener('change', decDraft);
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  const tg = t.closest('[data-dec-toggle]');
  if (tg) {
    e.preventDefault(); e.stopPropagation();   // the row itself opens the exception
    const item = tg.dataset.decToggle; DEC.open = DEC.open === item ? null : item; decRefresh();
    document.querySelector(`[data-dec-toggle="${CSS.escape(item)}"]`)?.focus({ preventScroll: true });
    return;
  }
  if (t.closest('[data-dec-retry]') && DEC.id) { DEC.error = null; decisionsLoad(DEC.id); }
}, true);

/* The decision log (an audit log's pattern): every recorded line of this review, newest first, with who (as the
   person declared it), what, on which item and when, and a search. It reads the register; it records nothing. */
const JOURNAL = { q: '' };
function decJournalRows() {
  const q = JOURNAL.q.trim().toLowerCase(), items = Object.fromEntries(DB.reviewQueue.map(r => [r.id, itemLabel(r)]));
  const rows = [...DEC.data.decisions].reverse().filter(d => !q || [d.author, DECISION_LABEL[d.decision], items[d.item] || d.item, d.comment].join(' ').toLowerCase().includes(q));
  if (!rows.length) return `<p class="mut">${tr('ui.log_none')}</p>`;
  return `<ol class="dec-log">${rows.map(d => `<li data-log-seq="${d.seq}"><div class="h"><span><span data-quote>${esc(d.author)}</span> – ${decTagOf(d.decision)}</span><span class="mut3">${decTime(d.recordedAt)}</span></div>
    <div class="w">${esc(items[d.item] || d.item)}</div>${d.comment ? `<div class="w mut" data-quote>${esc(d.comment)}</div>` : ''}</li>`).join('')}</ol>`;
}
const decTagOf = k => `<span class="tag ${DECISION_TONE[k]}"><span class="dot ${DECISION_TONE[k]}"></span>${DECISION_LABEL[k]}</span>`;
function decJournal() {
  if (!decReview() || !DEC.data || !DEC.data.decisions.length) return '';
  return `<section class="card" id="dec-journal">
    <div class="card-h"><div><div class="card-t">${tr('ui.log_title')}</div><div class="card-s">${tr('ui.log_lead')}</div></div></div>
    <div class="card-b"><label class="search" for="log-q"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input id="log-q" type="text" placeholder="${esc(tr('ui.log_search'))}" aria-label="${esc(tr('ui.log_search'))}" value="${esc(JOURNAL.q)}" autocomplete="off"></label>
      <div id="log-rows" aria-live="polite">${decJournalRows()}</div></div>
  </section>`;
}
document.addEventListener('input', e => { if (e.target && e.target.id === 'log-q') { JOURNAL.q = e.target.value; $('#log-rows').innerHTML = decJournalRows(); } });
