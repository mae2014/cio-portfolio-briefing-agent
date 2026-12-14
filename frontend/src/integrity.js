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

/* ============================================================
   RECEIPT CHECK (Data checks)
   Compares the decision register of the named review with a receipt kept outside this computer. The chain alone
   misses a changed last line and removed final lines; the receipt does not. The band above is left as it is: it
   reports the chains, this card reports the receipt.
   ============================================================ */
const RCPT = { value: '', busy: false, out: null };
const RCPT_FORM = /^\s*\d{8}T\d{6}Z-[0-9a-f]{12}\s*=\s*[0-9a-fA-F]{12,64}\s*$/;
function receiptOut() {
  const o = RCPT.out; if (!o) return '';
  const r = o.review, name = r ? `<span data-quote>${esc(r.institution || r.id)}</span>${r.period ? ` · ${esc(periodOf(r.period))}` : ''}` : '';
  const fp = `<span class="mono" translate="no">${esc((o.fingerprint || '').slice(0, 12))}</span>`;
  if (o.code === 'MATCH') return `<div class="rcpt-out t-ok" role="status" data-rcpt="MATCH">${tr('ui.receipt_matches', { k: FMT.count(o.entry), n: FMT.count(o.since) })}</div>`;
  if (o.code === 'MISMATCH') return `<div class="rcpt-out callout" role="alert" data-rcpt="MISMATCH"><b>${tr('ui.receipt_mismatch')}</b>${tr('ui.receipt_mismatch_d', { review: name, fp })}</div>`;
  const key = { BAD_FORM: 'ui.receipt_bad_form', NOT_FOUND: 'ui.receipt_unknown_review', CHAIN_FAILED: 'ui.receipt_chain_failed',
    UNREADABLE: 'ui.receipt_review_unreadable', OFFLINE: 'ui.the_local_engine_did_not_answer' }[o.code] || 'ui.the_local_engine_did_not_answer';
  return `<div class="rcpt-out t-crit" role="alert" data-rcpt="${esc(o.code)}">${tr(key)}</div>`;
}
function receiptCard() {
  const off = RCPT.busy ? 'disabled' : '';
  const body = DEMO ? demoNote('ui.demo_receipts_off') : !SETUP.server ? `<p class="note">${tr('ui.receipts_need_the_local_tool')}</p>`
    : `<form class="rcpt-form" data-rcpt-form autocomplete="off" novalidate>
        <label class="su-field"><span>${tr('ui.receipt')}</span><input name="receipt" spellcheck="false" autocapitalize="off" maxlength="160" value="${esc(RCPT.value)}" translate="no" ${off}></label>
        <button class="btn primary sm" type="submit" ${off}>${RCPT.busy ? tr('ui.checking') : tr('ui.check_receipt')}</button></form>${receiptOut()}`;
  return `<section class="card c12" id="receipt-check"><div class="card-h"><div><div class="card-t">${tr('ui.check_a_receipt')}</div><div class="card-s">${tr('ui.check_a_receipt_s')}</div></div></div>
    <div class="card-b">${body}</div></section>`;
}
async function receiptCheck(value) {
  if (RCPT.busy) return;
  RCPT.value = value;
  if (!RCPT_FORM.test(value)) { RCPT.out = { code: 'BAD_FORM' }; receiptRefresh(); return; }
  RCPT.busy = true; RCPT.out = null; receiptRefresh();
  let out;
  try {
    const r = await fetch(`/api/integrity?expect=${encodeURIComponent(value.trim())}`, { cache: 'no-store' }); const j = await r.json();
    out = j.ok && j.integrity.receipts && j.integrity.receipts[0] ? j.integrity.receipts[0] : { code: r.status === 400 ? 'BAD_FORM' : 'OFFLINE' };
  } catch (_) { out = { code: 'OFFLINE' }; }
  Object.assign(RCPT, { busy: false, out });
  receiptRefresh();
  document.querySelector('[data-rcpt-form] input')?.focus({ preventScroll: true });
}
function receiptRefresh() {
  const card = document.getElementById('receipt-check'); if (!card) return;
  card.outerHTML = receiptCard();
}
document.addEventListener('submit', e => {
  const f = e.target.closest && e.target.closest('[data-rcpt-form]'); if (!f) return;
  e.preventDefault();
  receiptCheck(f.elements.receipt.value);
});
document.addEventListener('input', e => { if (e.target.closest && e.target.closest('[data-rcpt-form]')) RCPT.value = e.target.value; });
