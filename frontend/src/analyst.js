/* ============================================================
   ANALYST
   Off until someone consents in this workspace. The browser calls only our server; the server calls the model.
   A text arrives here only after the Control accepted it. Texts stay in this page's memory.
   ============================================================ */
const AN_LABEL = 'Drafted by AI · checked by Control · not approved';
const AN = { id: null, status: null, error: null, author: '', open: false, preview: null, busy: null, results: {}, saving: false, formError: null };
const AN_MSG = {
  KEY_MISSING: 'No API key: set ANTHROPIC_API_KEY in the environment of the server, then restart it.',
  SDK_MISSING: "The provider's SDK is not installed: pip install -e '.[llm]', then restart the server.",
  UNSAFE_ENVIRONMENT: 'ANTHROPIC_LOG or ANTHROPIC_CUSTOM_HEADERS is set: remove it, so that nothing is logged or added to requests.',
  CONSENT_MISSING: 'Consent is missing, or what is sent has changed since it was given.', CONSENT_REVOKED: 'Consent was revoked: the reply was discarded.',
  REVIEW_CAP_REACHED: 'The number of calls allowed for this review is reached.', DAY_CAP_REACHED: 'The number of calls allowed today is reached.',
  TIMEOUT: 'The provider did not answer in time. Nothing is displayed.', RATE_LIMITED: 'The provider limits requests for now.',
  AUTH: 'The provider refused the API key.', UNAVAILABLE: 'The provider could not be reached or refused the request.', DECLINED: 'The provider declined the request.',
  TRUNCATED: 'The reply was cut short and is discarded.', BAD_REPLY: 'The reply is unusable and is discarded.',
  CONTROL_UNAVAILABLE: 'The Control could not run or record its verdict. Nothing is displayed.', JOURNAL_UNAVAILABLE: 'The journal of calls cannot be written or fails verification. Nothing is displayed.',
  CONFIG_INVALID: 'config/analyst.yaml is missing or invalid.', NOTHING_TO_SAY: 'No template applies here.', NETWORK: 'No confirmation from the local engine.'
};
const anMsg = c => AN_MSG[c] || 'Something went wrong. Nothing is displayed.';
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
  Object.assign(AN, { id, status: null, error: null, open: false, preview: null, busy: null, results: {}, formError: null });
  if (id) anLoad();
}
async function anLoad() {
  const id = AN.id, j = await anCall('/api/analyst');
  if (AN.id !== id) return;
  AN.status = j.ok ? j : null; AN.error = j.ok ? null : j.code;
  decRefresh();
}
function anFieldsHtml() {
  return `<table class="tbl tight"><thead><tr><th>Part of run_output.json</th><th>Fields sent</th></tr></thead><tbody>${Object.entries(AN.status.fields).map(([k, v]) =>
    `<tr><td class="mono">${esc(k)}</td><td class="mono mut">${v.map(esc).join(', ')}</td></tr>`).join('')}</tbody></table>`;
}
function anConsentHtml() {
  const s = AN.status, p = AN.preview;
  return `<div class="an-consent">
    <p class="prose">On each click, and only then, these fields of the run are sent to <b>${esc(s.provider)}</b> (model <span class="mono">${esc(s.model)}</span>). Never sent: the CSV files, the institution, asset, scenario, manager and item names, comments and descriptions. The figures themselves are sent. A second attempt adds only the reason codes of the refusal.</p>
    <div class="scroll-x">${anFieldsHtml()}</div>
    <div class="dec-h">Exactly what would be sent for this review's summary</div>
    ${p ? (p.ok ? `<pre class="an-pre mono" data-an-preview>${esc(p.system)}\n\n${esc(p.user)}\n\n${esc(JSON.stringify(p.schema))}</pre>` : `<p class="note t-crit">${esc(anMsg(p.code))}</p>`) : '<p class="note">Loading…</p>'}
    ${p && p.ok ? `<form class="dec-form" data-an-consent-form autocomplete="off">
      <label class="su-field"><span>Your name (self-declared)</span><input name="an-author" maxlength="120" required value="${esc(AN.author)}"></label>
      <div class="dec-wide dec-actions"><button class="btn primary sm" type="submit" ${AN.saving ? 'disabled' : ''}>I consent: enable the Analyst</button>
        <button class="btn ghost sm" type="button" data-an-consent-close>Cancel</button>
        <span class="note">Recorded with your name and the time; revocable at any moment. If the provider, the model or the fields change, it is asked again.</span></div>
      ${AN.formError ? `<div class="su-err dec-wide" role="alert">${esc(AN.formError)}</div>` : ''}
    </form>` : '<button class="btn ghost sm" data-an-consent-close>Cancel</button>'}
  </div>`;
}
function anResultHtml(t) {
  const r = AN.results[anKey(t)]; if (!r) return '';
  if (r.status === 'ACCEPTED') return `<div class="an-text" data-an-text><span class="tag info"><span class="dot info"></span>${AN_LABEL}</span><p class="prose">${esc(r.text)}</p>
    <p class="note">${esc(r.model)} · ${r.inputTokens} input and ${r.outputTokens} output tokens · not kept after this page is closed</p></div>`;
  if (r.status === 'REFUSED') return `<div class="callout dec-alert" role="alert" data-an-refused><b>${r.refusedBy === 'CONTROL' ? 'Refused by the Control.' : 'Refused before the Control: the reply does not follow the templates.'}</b> Nothing is displayed. ${plural(r.attempts, 'attempt')}, abandoned.
    <ul>${r.reasons.slice(0, 10).map(x => `<li><span class="mono">${esc(x.code)}</span>${x.message ? ` · ${esc(x.message)}` : ''}${x.line ? ` · line ${x.line}, column ${x.column}` : ''}</li>`).join('')}</ul></div>`;
  return `<div class="callout dec-alert" role="alert" data-an-error><b>No draft.</b> ${esc(anMsg(r.code))}</div>`;
}
function anButton(t) {
  const s = AN.status, busy = AN.busy === anKey(t);
  return `<div class="dec-actions"><button class="btn sm" data-an-generate="${esc(JSON.stringify(t))}" ${!s.ready || AN.busy ? 'disabled' : ''}>${busy ? 'Drafting…' : AN.results[anKey(t)] ? 'Draft again' : t.kind === 'summary' ? 'Draft the week’s summary' : 'Explain this finding'}</button>
    <span class="note">${s.ready ? `Sends the listed fields to ${esc(s.provider)}. One click, at most two calls.` : esc(anMsg(s.notReady))}</span></div>`;
}
function anBody(t) {
  if (AN.error) return `<p class="note t-crit" role="alert">${esc(anMsg(AN.error))}</p>`;
  if (!AN.status) return '<p class="note">Loading…</p>';
  if (!AN.status.active) return t.kind === 'summary'
    ? (AN.open ? anConsentHtml() : `<p class="prose">Off. No language model is called and nothing is sent.${AN.status.registerOk ? '' : ' <span class="t-crit">The consent register fails verification.</span>'}</p><button class="btn sm" data-an-consent-open>See what would be sent</button>`)
    : '<p class="note">Off. Enable it from the Overview.</p>';
  return anButton(t) + anResultHtml(t);
}
function analystCard() {
  if (!decReview()) return '';
  const s = AN.status, last = s && s.active ? s.history[s.history.length - 1] : null;
  return `<section class="card an" id="analyst" aria-label="Analyst">
    <div class="card-h"><div><div class="card-t">Analyst</div><div class="card-s">${AN_LABEL}</div></div></div>
    <div class="card-b">${anBody({ kind: 'summary' })}
    ${last ? `<form class="dec-actions an-revoke" data-an-revoke-form><span class="note">Consent: ${esc(last.author)} (self-declared), ${decTime(last.recordedAt)}</span>
      <input class="an-name" name="an-author" maxlength="120" required placeholder="Your name" aria-label="Your name" value="${esc(AN.author)}"><button class="btn ghost sm" type="submit" data-an-revoke>Revoke consent</button></form>
      ${AN.formError ? `<div class="su-err" role="alert">${esc(AN.formError)}</div>` : ''}` : ''}</div>
  </section>`;
}
function analystSection(excId) {
  if (!decReview()) return '';
  return `<div class="sec an"><div class="sec-h"><span class="sec-t">Analyst</span><span class="sec-s">${AN_LABEL}</span></div>${anBody({ kind: 'finding', id: excId })}</div>`;
}
async function anConsent(action) {
  if (AN.saving) return;
  const id = AN.id; AN.saving = true; AN.formError = null;
  const j = await anCall('/api/analyst/consent', { action, author: AN.author.trim(), scope: AN.status.scope });
  AN.saving = false;
  if (AN.id !== id) return;
  if (j.ok) { AN.status = j; AN.open = false; AN.preview = null; if (action === 'REVOKE') AN.results = {}; toast(action === 'GRANT' ? 'Analyst enabled in this workspace' : 'Consent revoked: the Analyst is off'); decRefresh(); }
  else { AN.formError = j.code === 'BAD_REQUEST' ? j.error : anMsg(j.code); await anLoad(); }
}
async function anGenerate(t) {
  if (AN.busy) return;
  const id = AN.id, k = anKey(t);
  AN.busy = k; delete AN.results[k]; decRefresh();
  const j = await anCall(`/api/reviews/${encodeURIComponent(id)}/analyst`, t);
  if (AN.id !== id) return;
  AN.busy = null;
  if (AN.status && AN.status.active) AN.results[k] = j;   // a reply that arrives after a revocation is not shown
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
