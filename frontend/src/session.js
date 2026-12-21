/* ============================================================
   SESSION (SEC-001). `cio-control` opens the page with a one-time code in the fragment (#c=...). The code is exchanged
   once for a session token, kept in this tab only (sessionStorage), and sent with every call as X-CIO-Session.
   The page itself holds no workspace data; every /api/ call needs the session. On file://, GitHub Pages or the demo
   there is no code and nothing is called.
   ============================================================ */
const SESSION = (() => {
  const KEY = 'cio.session';
  const read = () => { try { return sessionStorage.getItem(KEY); } catch (_) { return null; } };
  const keep = t => { try { sessionStorage.setItem(KEY, t); } catch (_) {} };
  const launchCode = () => (/^#c=([A-Za-z0-9_-]{16,64})$/.exec(location.hash) || [])[1];
  /* True once the code has given a session. The code leaves the address bar and the history first, whatever the answer. */
  const exchange = code => {
    history.replaceState(null, '', location.pathname + location.search);
    return fetch('/api/session', { method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code }) })
      .then(r => r.json()).then(j => { if (!j.ok || !j.token) return false; keep(j.token); return true; }).catch(() => false);
  };
  const first = launchCode();
  const ready = first ? exchange(first) : Promise.resolve(false);
  /* A new link opened in a tab that already shows CIO Control changes only the fragment: the browser loads nothing.
     The code is exchanged here, then the page is read again with the new session. A refused code changes nothing. */
  window.addEventListener('hashchange', e => {
    const code = launchCode(); if (!code) return;
    e.stopImmediatePropagation();
    exchange(code).then(ok => { if (ok) location.reload(); });
  });
  return { ready, token: read, state: { ended: false } };
})();
/* Every call to the local server goes through api(): it waits for the exchange and adds the session. */
async function api(url, opts = {}) {
  await SESSION.ready;
  const t = SESSION.token();
  const r = await fetch(url, { ...opts, headers: { ...(opts.headers || {}), ...(t ? { 'X-CIO-Session': t } : {}) } });
  if (r.status === 401) SESSION.state.ended = true;
  return r;
}
