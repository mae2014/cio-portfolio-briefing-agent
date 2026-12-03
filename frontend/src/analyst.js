/* ============================================================
   ANALYST
   Off until someone consents in this workspace. The browser calls only our server; the server calls the model.
   A text arrives here only after the Control accepted it. Texts stay in this page's memory.
   ============================================================ */
const AN_LABEL = () => tr('ui.drafted_from_fixed_sentences_every_figure');
const AN = { id: null, status: null, error: null, author: '', open: false, preview: null, busy: null, results: {}, saving: false, formError: null };
const AN_MSG = {
  KEY_MISSING: () => tr('ui.no_api_key_set_anthropic_api_key_on_the_se'),
  SDK_MISSING: () => tr('ui.the_provider_library_is_not_installed_inst'),
  UNSAFE_ENVIRONMENT: () => tr('ui.anthropic_log_or_anthropic_custom_headers'),
  CONSENT_MISSING: () => tr('ui.consent_is_missing_or_what_is_sent_has_cha'), CONSENT_REVOKED: () => tr('ui.consent_was_revoked_the_reply_was_discarde'),
  REVIEW_CAP_REACHED: () => tr('ui.the_number_of_calls_for_this_review_is_rea'), DAY_CAP_REACHED: () => tr('ui.the_number_of_calls_for_today_is_reached'),
  TIMEOUT: () => tr('ui.the_provider_did_not_answer_in_time'), RATE_LIMITED: () => tr('ui.the_provider_limits_requests_for_now'),
  AUTH: () => tr('ui.the_provider_refused_the_api_key'), UNAVAILABLE: () => tr('ui.the_provider_did_not_answer_or_refused_the'), DECLINED: () => tr('ui.the_provider_declined_the_request'),
  TRUNCATED: () => tr('ui.the_reply_was_cut_short_and_discarded'), BAD_REPLY: () => tr('ui.the_reply_was_not_usable_and_was_discarded'),
  CONTROL_UNAVAILABLE: () => tr('ui.the_control_could_not_check_or_record_the'), JOURNAL_UNAVAILABLE: () => tr('ui.the_journal_of_calls_cannot_be_written_or'),
  CONFIG_INVALID: () => tr('ui.the_analyst_settings_are_missing_or_not_va'), NOTHING_TO_SAY: () => tr('ui.no_sentence_applies_here'), NETWORK: () => tr('ui.the_local_engine_did_not_answer')
};
const anMsg = c => AN_MSG[c] ? AN_MSG[c]() : tr('ui.nothing_is_displayed');
const anKey = t => t.kind === 'summary' ? 'summary' : 'finding:' + t.id;
const anQuery = t => new URLSearchParams(t).toString();
async function anCall(url, body) {
  try {
    const r = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' });
    return await r.json();
  } catch (_) { return { ok: false, code: 'NETWORK' }; }
}
/* Called on every render: one status read per saved review. Reading never calls the model. */
function analystEnsure() {
  const id = decReview();
  if (id === AN.id) return;
  anReset(id);
  if (id) anLoad();
}
const anReset = id => Object.assign(AN, { id, status: null, error: null, open: false, preview: null, busy: null, results: {}, formError: null });
async function anLoad(quiet = false) {
  const id = AN.id, j = await anCall('/api/analyst');
  if (AN.id !== id) return;
  AN.status = j.ok ? j : null; AN.error = j.ok ? null : j.code;
  if (!quiet) decRefresh();
}
function anFieldsHtml() {
  return `<table class="tbl tight"><thead><tr><th>${tr('ui.part_of_the_review')}</th><th>${tr('ui.fields_sent')}</th></tr></thead><tbody>${Object.entries(AN.status.fields).map(([k, v]) =>
    `<tr><td class="mono">${esc(k)}</td><td class="mono mut">${v.map(esc).join(', ')}</td></tr>`).join('')}</tbody></table>`;
}
function anConsentHtml() {
  const s = AN.status, p = AN.preview;
  return `<div class="an-consent">
    <p class="prose">${tr('ui.on_each_click_the_fields_below_are_sent_to', { provider: `<b>${esc(s.provider)}</b>`, model: `<span class="mono">${esc(s.model)}</span>` })}</p>
    <div class="scroll-x">${anFieldsHtml()}</div>
    <div class="dec-h">${tr('ui.what_would_be_sent')}</div>
    ${p ? (p.ok ? `<pre class="an-pre mono" lang="en" data-an-preview>${esc(p.system)}\n\n${esc(p.user)}\n\n${esc(JSON.stringify(p.schema))}</pre>` : `<p class="note t-crit">${esc(anMsg(p.code))}</p>`) : `<p class="note">${tr('ui.loading')}</p>`}
    ${p && p.ok ? `<form class="dec-form" data-an-consent-form autocomplete="off">
      <label class="su-field"><span>${tr('ui.your_name')}</span><input name="an-author" maxlength="120" required value="${esc(AN.author)}"></label>
      <div class="dec-wide dec-actions"><button class="btn primary sm" type="submit" ${AN.saving ? 'disabled' : ''}>${tr('ui.enable_analyst')}</button>
        <button class="btn ghost sm" type="button" data-an-consent-close>${tr('ui.cancel')}</button>
        <span class="note">${tr('ui.your_consent_is_recorded_with_your_name_an')}</span></div>
      ${AN.formError ? `<div class="su-err dec-wide" role="alert">${esc(AN.formError)}</div>` : ''}
    </form>` : `<button class="btn ghost sm" data-an-consent-close>${tr('ui.cancel')}</button>`}
  </div>`;
}
function anResultHtml(t) {
  const r = AN.results[anKey(t)]; if (!r) return '';
  if (r.status === 'ACCEPTED') return `<div class="an-text" data-an-text><p class="prose">${esc(r.text)}</p>
    <p class="note">${esc(AN_LABEL())}</p></div>`;
  if (r.status === 'REFUSED') return `<div class="callout dec-alert" role="alert" data-an-refused><b>${r.refusedBy === 'CONTROL' ? tr('ui.refused_by_the_control') : tr('ui.refused_the_reply_does_not_follow_the_fixe')}</b> ${tr('ui.nothing_is_displayed')} ${trn('ui.1_attempt_n_attempts', r.attempts)}.
    <ul>${r.reasons.slice(0, 10).map(x => `<li><span class="mono">${esc(x.code)}</span>${x.line ? ` ${tr('ui.line_a_column_b', { a: x.line, b: x.column })}` : ''}</li>`).join('')}</ul></div>`;
  return `<div class="callout dec-alert" role="alert" data-an-error><b>${tr('ui.no_summary')}</b> ${esc(anMsg(r.code))}</div>`;
}
function anButton(t) {
  const s = AN.status, busy = AN.busy === anKey(t);
  return `<div class="dec-actions"><button class="btn sm" data-an-generate="${esc(JSON.stringify(t))}" ${!s.ready || AN.busy ? 'disabled' : ''}>${busy ? tr('ui.drafting') : AN.results[anKey(t)] ? tr('ui.draft_again') : t.kind === 'summary' ? tr('ui.draft_summary') : tr('ui.explain_finding')}</button>
    <span class="note">${s.ready ? esc(tr('ui.sent_to_provider_two_calls_at_most', { provider: s.provider })) : esc(anMsg(s.notReady))}</span></div>`;
}
function anBody(t) {
  if (AN.error) return `<p class="note t-crit" role="alert">${esc(anMsg(AN.error))}</p>`;
  if (!AN.status) return `<p class="note">${tr('ui.loading')}</p>`;
  if (!AN.status.active) return t.kind === 'summary'
    ? (AN.open ? anConsentHtml() : `<p class="prose">${tr('ui.nothing_is_sent_until_you_enable_it')}${AN.status.registerOk ? '' : ` <span class="t-crit">${tr('ui.the_consent_register_was_altered')}</span>`}</p><button class="btn sm" data-an-consent-open>${tr('ui.view_what_is_sent')}</button>`)
    : `<p class="note">${tr('ui.off_enable_it_from_the_overview')}</p>`;
  return anButton(t) + anResultHtml(t);
}
function analystCard() {
  if (!decReview()) return DEMO ? `<div class="line an-line" id="analyst" aria-label="${esc(tr('ui.analyst_summary'))}">${demoNote('ui.demo_analyst_off')}</div>` : '';
  const s = AN.status, last = s && s.active ? s.history[s.history.length - 1] : null;
  /* off: a quiet line, not a card; it becomes the card while what is sent is shown */
  if (!AN.error && (!s || (!s.active && !AN.open))) return `<div class="line an-line" id="analyst" aria-label="${esc(tr('ui.analyst_summary'))}">${s
    ? `<span title="${esc(tr('ui.nothing_is_sent_until_you_enable_it'))}">${tr('ui.analyst_summary_off')}${s.registerOk ? '' : ` <span class="t-crit">${tr('ui.the_consent_register_was_altered')}</span>`}</span><button class="lk" data-an-consent-open>${tr('ui.view_what_is_sent')}</button>`
    : `<span class="note">${tr('ui.loading')}</span>`}</div>`;
  return `<section class="card an" id="analyst" aria-label="${esc(tr('ui.analyst_summary'))}">
    <div class="card-h"><div><div class="card-t">${!s || s.active ? tr('ui.analyst_summary') : tr('ui.analyst_summary_off')}</div>${s && s.active ? `<div class="card-s">${esc(AN_LABEL())}</div>` : ''}</div></div>
    <div class="card-b">${anBody({ kind: 'summary' })}
    ${last ? `<form class="dec-actions an-revoke" data-an-revoke-form><span class="note">${tr('ui.consent')}: <span data-quote>${esc(last.author)}</span>, ${decTime(last.recordedAt)}</span>
      <input class="an-name" name="an-author" maxlength="120" required placeholder="${esc(tr('ui.your_name'))}" aria-label="${esc(tr('ui.your_name'))}" value="${esc(AN.author)}"><button class="btn ghost sm" type="submit" data-an-revoke>${tr('ui.revoke_consent')}</button></form>
      ${AN.formError ? `<div class="su-err" role="alert">${esc(AN.formError)}</div>` : ''}` : ''}</div>
  </section>`;
}
function analystSection(excId) {
  if (!decReview()) return '';
  return `<div class="sec an"><div class="sec-h"><span class="sec-t">${tr('ui.analyst_summary')}</span></div>${anBody({ kind: 'finding', id: excId })}</div>`;
}
async function anConsent(action) {
  if (AN.saving) return;
  const id = AN.id; AN.saving = true; AN.formError = null;
  const j = await anCall('/api/analyst/consent', { action, author: AN.author.trim(), scope: AN.status.scope });
  AN.saving = false;
  if (AN.id !== id) return;
  if (j.ok) { AN.status = j; AN.open = false; AN.preview = null; if (action === 'REVOKE') AN.results = {}; toast(action === 'GRANT' ? tr('ui.analyst_enabled') : tr('ui.analyst_off')); decRefresh(); }
  else { AN.formError = j.code === 'BAD_REQUEST' ? srvMsg(j.error) || tr('ui.the_request_was_refused') : anMsg(j.code); await anLoad(); }
}
async function anGenerate(t) {
  if (AN.busy) return;
  const id = AN.id, k = anKey(t), lang = LANG;
  AN.busy = k; delete AN.results[k]; decRefresh();
  const j = await anCall(`/api/reviews/${encodeURIComponent(id)}/analyst`, { ...t, lang });
  if (AN.id !== id) return;
  AN.busy = null;
  if (AN.status && AN.status.active && lang === LANG) AN.results[k] = j;   // a reply that arrives after a revocation is not shown
  if (j.code === 'CONSENT_MISSING' || j.code === 'CONSENT_REVOKED') { AN.results = {}; await anLoad(); } else decRefresh();
}
document.addEventListener('submit', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('[data-an-consent-form]')) { e.preventDefault(); anConsent('GRANT'); }
  if (t.closest('[data-an-revoke-form]')) { e.preventDefault(); anConsent('REVOKE'); }
});
document.addEventListener('input', e => { if (e.target.name === 'an-author') AN.author = e.target.value; });
document.addEventListener('click', async e => {
  const t = e.target; if (!t.closest) return;
  const g = t.closest('[data-an-generate]');
  if (g) { anGenerate(JSON.parse(g.dataset.anGenerate)); return; }
  if (t.closest('[data-an-consent-close]')) { AN.open = false; AN.preview = null; AN.formError = null; decRefresh(); return; }
  if (t.closest('[data-an-consent-open]')) {
    const id = AN.id; AN.open = true; decRefresh();
    const j = await anCall(`/api/reviews/${encodeURIComponent(id)}/analyst/preview?${anQuery({ kind: 'summary' })}`);
    if (AN.id === id && AN.open) { AN.preview = j; decRefresh(); }
  }
});
