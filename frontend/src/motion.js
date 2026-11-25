/* ============================================================
   MOTION AND SCROLL
   One sequence on arrival; after that, movement only answers a gesture. Nothing animates a figure or delays reading:
   text is true at every frame, and the alert is never invisible. Reduced motion removes movement, not functions.
   ============================================================ */
const MO = { seen: new Set(), y: 0, up: false, arrived: false, drawn: null, places: {}, popping: false, navRect: null };
const moBehavior = () => REDUCED() ? 'instant' : 'smooth';
const moMain = () => $('#main');
const moTop = () => moMain().scrollTo({ top: 0, behavior: moBehavior() });
const moAlarm = () => { if (MODE !== 'app') return false; const F = facts(); return !!(F.allocBreaches.length || F.concBreaches.length || F.constraints.length || F.highCompliance.length); };

/* ---------- arrival and page change; a refresh moves nothing ---------- */
const MO_KINDS = ['first', 'enter', 'enter-down', 'enter-up'];
function moEnter(kind) {
  const p = $('#page'); p.classList.remove(...MO_KINDS);
  if (REDUCED() || !kind) return;
  void p.offsetWidth; p.style.setProperty('--el', '0s'); MO.t0 = performance.now(); p.classList.add(...kind.split(' '));
  clearTimeout(p._mo); p._mo = setTimeout(() => { p.classList.remove(...MO_KINDS); p.style.removeProperty('--el'); }, kind === 'first' ? 1700 : 300);
}

/* Pages travel the way the menu is laid out: further down enters from below. */
const moRank = r => [...NAV, ['Details', DETAIL_PAGES]].flatMap(([, items]) => items.map(([k]) => k)).indexOf(r);
const moWay = (from, to) => `enter ${moRank(to) >= moRank(from) ? 'enter-down' : 'enter-up'}`;

/* ---------- cards below the first screen arrive when they are reached, once per review ---------- */
const MO_TARGETS = '#page .grid > .card, #page .stats, #page > .card.an';
let moIO = null;
const moKey = (e, i) => `${DB.reporting.runId}/${currentRoute}/${i}`;
function moReveal(e, delay = 0) {
  if (!e.classList.contains('rv-wait')) return;
  MO.seen.add(e._key); e.style.setProperty('--rv', `${delay}ms`); e.classList.remove('rv-wait'); e.classList.add('rv-in');
  setTimeout(() => e.classList.remove('rv-in'), 1700 + delay);
}
function moCards() {
  moIO?.disconnect();
  if (MODE !== 'app' || REDUCED() || !('IntersectionObserver' in window)) return;
  const m = moMain(), limit = m.clientHeight * .86;
  moIO = new IntersectionObserver(es => es.filter(x => x.isIntersecting).forEach((x, n) => { moIO.unobserve(x.target); moReveal(x.target, n * 80); }), { root: m, rootMargin: '0px 0px -8% 0px', threshold: 0 });
  document.querySelectorAll(MO_TARGETS).forEach((e, i) => {
    e._key = moKey(e, i);
    if (MO.seen.has(e._key)) return;
    if (e.getBoundingClientRect().top < limit) { MO.seen.add(e._key); return; }
    e.classList.add('rv-wait'); moIO.observe(e);
  });
}
document.addEventListener('focusin', e => { const w = e.target.closest && e.target.closest('.rv-wait'); if (w) moReveal(w); });

/* ---------- light on the alert ---------- */
document.addEventListener('pointermove', e => {
  if (e.pointerType === 'touch' || REDUCED()) return;
  const p = e.target.closest && e.target.closest('.summary.alarm'); if (!p) return;
  const r = p.getBoundingClientRect(); p.style.setProperty('--mx', `${Math.round(e.clientX - r.left)}px`); p.style.setProperty('--my', `${Math.round(e.clientY - r.top)}px`);
}, { passive: true });

/* ---------- header, alert pill, back to top ---------- */
function moScroll() {
  const m = moMain(), y = m.scrollTop, max = m.scrollHeight - m.clientHeight;
  document.body.classList.toggle('scrolled', y > 8);
  const panel = document.querySelector('.summary.alarm'), gone = panel ? panel.getBoundingClientRect().bottom < 88 : true;
  if (panel && !REDUCED()) { const k = Math.min(1, y / Math.max(1, panel.offsetTop + panel.offsetHeight)); panel.style.transform = k > 0 ? `scale(${(1 - k * .06).toFixed(4)})` : ''; }   // it steps back as it leaves
  $('#attn').classList.toggle('on', moAlarm() && gone);
  if (Math.abs(y - MO.y) > 6) { MO.up = y < MO.y; MO.y = y; }          // offered on the way up, never over what is being read
  $('#totop').classList.toggle('on', MODE === 'app' && MO.up && y > m.clientHeight * 1.2);
  $('#progress').style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`;
}
let moTick = false;
function moOnScroll() { if (!moTick) { moTick = true; requestAnimationFrame(() => { moTick = false; moScroll(); }); } }

/* ---------- wide tables say that they continue ---------- */
function moEdges() {
  document.querySelectorAll('.scroll-x').forEach(x => {
    const set = () => { const r = x.scrollWidth - x.clientWidth - x.scrollLeft; x.classList.toggle('more-r', r > 2); x.classList.toggle('more-l', x.scrollLeft > 2); };
    if (!x._mo) { x._mo = true; x.addEventListener('scroll', set, { passive: true }); }
    set();
  });
}

/* ---------- the chart draws when it is reached, once per review ---------- */
let moSeen = null;
function moChart() {
  const c = $('#liq-chart'); moSeen?.disconnect(); if (!c) return;
  if (REDUCED() || MO.drawn === DB.reporting.runId || !('IntersectionObserver' in window)) { c.classList.add('in', 'still'); return; }
  moSeen = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { c.classList.add('in'); moSeen.disconnect(); setTimeout(() => { MO.drawn = DB.reporting.runId; }, 3000); } }, { root: moMain(), rootMargin: '-80px 0px -60px 0px', threshold: .3 });
  moSeen.observe(c);
}

/* ---------- the active page pill slides from the previous one ---------- */
function moNavBefore() { const a = document.querySelector('#nav .nav-item.active:not(.rv)'); MO.navRect = a ? a.getBoundingClientRect() : null; }
function moNavAfter() {
  const a = document.querySelector('#nav .nav-item.active:not(.rv)'), from = MO.navRect; if (!a || !from || REDUCED() || !a.animate) return;
  const to = a.getBoundingClientRect(); if (Math.abs(to.top - from.top) < 2 || !to.height) return;
  const dy = from.top - to.top;
  a.animate([{ opacity: .5, transform: `translateY(${Math.max(-30, Math.min(30, dy))}px)` }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(.2,.8,.2,1)' });
}

/* ---------- a figure is as large as its box allows, never larger ---------- */
function fitFigure(v) {
  v.style.fontSize = '';
  const room = v.clientWidth, need = v.scrollWidth; if (!room || need <= room) return;
  let px = parseFloat(getComputedStyle(v).fontSize) * room / need;
  for (let i = 0; i < 12; i++) { v.style.fontSize = `${Math.max(12, Math.floor(px * 10) / 10)}px`; if (v.scrollWidth <= v.clientWidth || px <= 12) return; px *= .97; }
}
function moFigures() { document.querySelectorAll('#page .stat .v, #page .fig .v, #page .liq-row .v').forEach(fitFigure); }

/* ---------- after every render ---------- */
function moAfterRender() { const p = $('#page'); if (p.classList.contains('first')) p.style.setProperty('--el', `${((performance.now() - MO.t0) / 1000).toFixed(3)}s`);   // a load continues the arrival where it was
  moFigures(); moCards(); moEdges(); moChart(); moScroll(); }

/* ---------- places: each history entry remembers its page, its finding and its scroll ---------- */
const moState = () => ({ route: currentRoute, sel: currentRoute === 'exceptions' ? EXC_STATE.sel : null, y: moMain().scrollTop });
function moRemember() { try { history.replaceState(moState(), '', location.href); } catch (_) {} }
function moPush(route) { try { history.pushState({ route, sel: null, y: 0 }, '', '#' + route); } catch (_) {} }
try { history.scrollRestoration = 'manual'; } catch (_) {}
window.addEventListener('popstate', e => {
  const route = e.state?.route || location.hash.slice(1);
  if (MODE !== 'app' || !ROUTES[route]) return;
  MO.popping = true;
  goto(route, route === 'exceptions' && e.state?.sel && DB.exceptions.some(x => x.id === e.state.sel) ? e.state.sel : undefined);
  MO.popping = false;
  moMain().scrollTo({ top: e.state?.y || 0, behavior: 'instant' }); moScroll();
});
let moSave = null;
function moSaveSoon() { clearTimeout(moSave); moSave = setTimeout(() => { if (MODE === 'app') moRemember(); }, 160); }

/* ---------- choosing a finding ---------- */
function moDetail() {
  const d = $('#exc-detail'), h = d?.querySelector('.dhead'); if (!h) return;
  if (d.animate && !REDUCED()) d.animate([{ opacity: .35, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: 'cubic-bezier(.2,.8,.2,1)' });
  const oneColumn = getComputedStyle(document.querySelector('.split')).gridTemplateColumns.split(' ').length === 1;
  const top = h.getBoundingClientRect().top;
  if (oneColumn || top < 80) moMain().scrollTo({ top: moMain().scrollTop + top - 92, behavior: moBehavior() });
}

document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('#attn')) { if (currentRoute === 'overview') moTop(); else goto('overview'); return; }
  if (t.closest('#totop')) { moTop(); moMain().focus({ preventScroll: true }); return; }
  if (t.closest('[data-to-list]')) { document.querySelector('.ri.on')?.scrollIntoView({ block: 'center', behavior: moBehavior() }); document.querySelector('.ri.on')?.focus({ preventScroll: true }); }
});
function moBoot() {
  moMain().addEventListener('scroll', () => { moOnScroll(); moSaveSoon(); }, { passive: true });
  window.addEventListener('resize', () => { moFigures(); moEdges(); moOnScroll(); });
  document.fonts?.ready.then(() => { moFigures(); moEdges(); moScroll(); });
}
