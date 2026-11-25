/* ============================================================
   COMMITTEE DECISIONS
   Recorded next to a saved review by the local server (decisions.jsonl, append-only, hash chain).
   A record states what a person declared. It changes nothing in the engine output and executes nothing.
   ============================================================ */
const DECISION_LABEL = { APPROVE: 'Approve', REJECT: 'Reject', DEFER: 'Defer', ESCALATE: 'Escalate' };
const DECISION_TONE = { APPROVE: 'ok', REJECT: 'crit', DEFER: 'warn', ESCALATE: 'info' };
const DEC = { id: null, data: null, error: null, saving: false, drafts: {}, errors: {}, author: '', open: null, stacked: null };

const decReview = () => MODE === 'app' && SOURCE.kind === 'local' && SOURCE.folder ? DB.reporting.runId : null;
const decUrl = id => `/api/reviews/${encodeURIComponent(id)}/decisions`;
/* Called on every render: loads the register once per saved review. */
function decisionsEnsure() {
  const id = decReview();
  if (id === DEC.id) return;
  Object.assign(DEC, { id, data: null, error: null, saving: false, drafts: {}, errors: {}, open: null, stacked: null });
  if (id) decisionsLoad(id);
}
async function decisionsLoad(id) {
  let data = null, error = null;
  try {
    const r = await fetch(decUrl(id), { cache: 'no-store' }); const j = await r.json();
    if (j.ok) data = j; else error = j.error || 'The decision register could not be read.';
  } catch (_) { error = 'The local engine could not be reached.'; }
  if (DEC.id !== id) return;
  Object.assign(DEC, { data, error });
  decRefresh();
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
  if (DEC.error) return 'Decision register unavailable';
  if (!DEC.data) return 'Loading decisions…';
  if (!decOk()) return 'Decision register altered';
  return `${DEC.data.decided} of ${DEC.data.total} decided`;
}
const decTag = item => { const c = decCurrent(item); return c ? `<span class="tag ${DECISION_TONE[c.decision]}" data-dec-state="${esc(item)}"><span class="dot ${DECISION_TONE[c.decision]}"></span>${DECISION_LABEL[c.decision]}</span>` : ''; };
const decTime = s => esc(String(s).replace('T', ' ').replace('+00:00', ' UTC'));
function decAlert() {
  if (!DEC.data || decOk()) return '';
  return `<div class="callout dec-alert" role="alert"><b>The decision register has been altered.</b> ${esc(DEC.data.chain.error)}. Recording is stopped and no decision is counted until the file is investigated.</div>`;
}
function decHistoryHtml(item) {
  const list = decHistory(item), cur = decCurrent(item);
  if (!list.length) return '<p class="mut dec-none">No decision recorded for this item.</p>';
  return `<div class="trail dec-trail">${[...list].reverse().map(d => `<div class="tev" data-dec-seq="${d.seq}"><span class="p"></span><div>
    <div class="h"><b>${DECISION_LABEL[d.decision]}${cur && cur.seq === d.seq ? ' · in force' : decOk() ? ' · replaced' : ''}</b><span class="mono mut3">${decTime(d.recordedAt)}</span></div>
    <div class="w">${esc(d.author)} <span class="mut3">(self-declared)</span></div>
    ${d.comment ? `<div class="w dec-comment">${esc(d.comment)}</div>` : ''}</div></div>`).join('')}</div>`;
}
function decPanel(item) {
  if (!decReview()) return '<p class="note">Decisions can be recorded only on a review saved by the local engine.</p>';
  if (DEC.error) return `<p class="note t-crit" role="alert">${esc(DEC.error)}</p><button class="btn sm" data-dec-retry>Try again</button>`;
  if (!DEC.data) return '<p class="note">Loading decisions…</p>';
  const d = DEC.drafts[item] || {}, author = d.author ?? DEC.author, dec = d.decision || '', need = !!dec && dec !== 'APPROVE';
  const off = DEC.saving ? 'disabled' : '';
  const form = !decOk() ? decAlert() : `<form class="dec-form" data-dec-form="${esc(item)}" autocomplete="off">
      <label class="su-field"><span>Decision</span><select name="decision" required ${off}><option value="">Choose…</option>${Object.entries(DECISION_LABEL).map(([k, l]) => `<option value="${k}" ${k === dec ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <label class="su-field"><span>Your name (self-declared)</span><input name="author" maxlength="120" required value="${esc(author)}" ${off}></label>
      <label class="su-field dec-wide"><span data-dec-clabel>${need ? 'Comment (required)' : 'Comment (required except to approve)'}</span><textarea name="comment" rows="3" maxlength="2000" ${need ? 'required' : ''} ${off}>${esc(d.comment || '')}</textarea></label>
      <div class="dec-wide dec-actions"><button class="btn primary sm" type="submit" ${off}>${DEC.saving ? 'Recording…' : decCurrent(item) ? 'Record a correction' : 'Record decision'}</button>
        <span class="note">Cannot be edited or deleted; a correction is a new entry. Executes nothing.</span></div>
      ${DEC.errors[item] ? `<div class="su-err dec-wide" role="alert">${esc(DEC.errors[item])}</div>` : ''}
    </form>`;
  const head = decOk() && DEC.data.chain.count ? '<p class="note">Register checked. Its control code, to note in the minutes, is in Details.</p>' : '';
  return `${form}${decArt(item)}<div class="dec-h">Decision history</div>${decHistoryHtml(item)}${head}`;
}
/* Detail of an exception: one panel per linked review item. */
function decSections(excId) {
  return DB.reviewQueue.filter(r => r.linked === excId).map(r => `<div class="sec dec" data-dec-panel="${esc(r.id)}">
    <div class="sec-h"><span class="sec-t">Record decision</span>${decTag(r.id) || '<span class="sec-s">A statement by people; the draft stays unapproved</span>'}</div>${decPanel(r.id)}</div>`).join('');
}
/* Review queue: a button per row, and the same panel under the open row. */
const decToggle = item => decReview() ? `<button class="btn sm dec-toggle" data-dec-toggle="${esc(item)}" aria-expanded="${DEC.open === item}">Record decision</button>` : '';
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
    if (j.ok) { DEC.stacked = { item, before: j.chain.count - 1, fresh: true }; DEC.data = j; DEC.author = body.author; delete DEC.drafts[item]; toast(`${DECISION_LABEL[body.decision]} recorded`); }
    else error = j.error || 'The decision was not recorded.';
  } catch (_) { error = 'No confirmation from the local engine. Reload to check before trying again.'; }
  if (DEC.id !== id) return;
  DEC.saving = false;
  if (error) { DEC.errors[item] = error; await decisionsLoad(id); } else { decRefresh(); DEC.stacked.fresh = false; decReveal(item); }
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
    f.querySelector('[data-dec-clabel]').textContent = d.decision ? (need ? 'Comment (required)' : 'Comment (optional)') : 'Comment (required except to approve)';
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
