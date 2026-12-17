/* ============================================================
   CLARITY HELPERS AND THE SIDE PANEL
   One screen answers one question. A value that is the same on most rows is said once above the list and shown only
   on the rows that differ. Every state is followed by its action. Detail opens in a side panel, never at the bottom of
   a long page; the panel holds the same figures as before, nothing is dropped.
   ============================================================ */

/* Only a compliant state may be said once above a list. An alert state (breach, watch, below the floor, open, rated or
   not rated) stays on every row with its button, however many rows share it. */
const CALM = { band: s => s === 'OK', cash: s => s === 'OK', finding: s => s === 'RESOLVED' || s === 'CLOSED', never: () => false };
/* The compliant value most rows share, when more than half share it; nothing when the shared value is an alert. */
function common(list, key, calm) {
  const n = new Map(); list.forEach(x => { const k = key(x); n.set(k, (n.get(k) || 0) + 1); });
  let value, most = 0; n.forEach((c, k) => { if (c > most) { most = c; value = k; } });
  return most * 2 > list.length && calm(value) ? { value, all: most === list.length } : { value: undefined, all: false };
}
/* The action beside an alert on a row: its finding when there is one, otherwise the side panel. */
const slugOf = s => String(s).toUpperCase().replace(/[^A-Z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const rowAct = (id, panel, at) => DB.exceptions.some(e => e.id === id)
  ? `<button class="btn ghost sm" data-goto-exc="${esc(id)}">${tr('ui.see')}</button>`
  : `<button class="btn ghost sm" data-panel="${panel}"${at ? ` data-panel-at="${esc(at)}"` : ''}>${tr('ui.see')}</button>`;
const differs = (c, v) => c.value === undefined || v !== c.value;
/* "Unless stated: …" or "All: …", once above a list; empty when nothing is shared. */
const sharedLine = parts => { const p = parts.filter(x => x && x.text); if (!p.length) return '';
  const all = p.every(x => x.all); return esc(tr(all ? 'ui.all_x' : 'ui.unless_stated_x', { x: p.map(x => x.text).join(' · ') })); };

/* A state is never shown alone: a state word, then what to do. */
const STATE_WORD = { todo: () => tr('ui.state_todo'), doing: () => tr('ui.state_doing'), done: () => tr('ui.state_done') };
const STATE_TONE = { todo: 'warn', doing: 'info', done: 'ok' };
const stateLine = (s, action) => `<span class="sa" data-state="${s}"><b class="sa-s t-${STATE_TONE[s]}">${STATE_WORD[s]()}</b><span class="sa-sep" aria-hidden="true"> · </span><span class="sa-a">${action}</span></span>`;

/* ---------- side panel ---------- */
const PANEL = { topic: null, at: null };
function panelBody() {
  const vp = DB.validationPolicy;
  if (PANEL.topic === 'allocation') {
    const conc = DB.concentration || [];
    return `<section><h3>${tr('ui.allocation_against_policy')}</h3><p class="note">${tr('ui.bar_range_tick_target_dot_current_weight')}</p>
      <div class="scroll-x"><table class="tbl tight"><thead><tr><th>${tr('ui.asset_class')}</th><th class="num">${tr('ui.target')}</th><th class="num">${tr('ui.current')}</th><th class="num">${tr('ui.drift')}</th></tr></thead>
      <tbody>${DB.policy.map(p => `<tr data-panel-asset="${esc(p.asset)}" class="${PANEL.at === p.asset ? 'on' : ''}"><td class="nw">${esc(p.asset)}<div class="sub">${tr('ui.range')} ${FMT.span(p.min, p.max)} · ${bandTag(p)}</div></td>
        <td class="num mut3">${pct(p.target)}</td><td class="num">${pct(p.current)}</td>
        <td class="num ${p.status === 'BREACH' ? 't-crit' : p.status === 'WATCH' ? 't-warn' : 'mut3'}">${pp(p.drift)}</td></tr>`).join('')}</tbody></table></div></section>
      <section><h3>${tr('ui.concentration')}</h3><p class="note">${tr('ui.cap_per_asset_class_x', { x: FMT.one(vp.concentrationCapPct) })}</p>
      <div class="scroll-x"><table class="tbl tight"><thead><tr><th>${tr('ui.asset_class')}</th><th class="num">${tr('ui.observed')}</th><th>${tr('ui.status')}</th></tr></thead>
      <tbody>${conc.map(c => `<tr><td>${esc(c.holder)}</td><td class="num ${c.status === 'breach' ? 't-crit' : ''}">${pct(c.observed)}</td><td>${capTag(c.status === 'breach')}</td></tr>`).join('')}</tbody></table></div>
      <div class="dt-links"><button class="btn sm" data-goto="policy">${tr('ui.open_policy')}</button></div></section>`;
  }
  if (PANEL.topic === 'liquidity') {
    const F = facts(), liqCol = FMT.column(F.stress.flatMap(s => [s.lowestCash, s.fundingGap]));
    const S = Math.max(vp.liquidityFloor * 1.6, ...DB.liquidity.map(x => x.projectedCash)) * 1.05;
    return `<section><h3>${tr('ui.liquidity_outlook')}</h3><p class="note">${tr('ui.cumulative_projected_cash_cash_floor_floor', { floor: esc(money(vp.liquidityFloor)) })}</p>
      <div class="liq">${DB.liquidity.map(l => { const bad = l.status === 'CONSTRAINT'; return `<div class="liq-row" data-period="${esc(l.period)}">
        <div class="top"><span class="h">${tr('date.projected', { date: FMT.day(l.period) })} · ${tr('ui.net_flow_x', { x: esc(FMT.signed(l.netFlow)) })}</span><span class="v ${bad ? 't-crit' : ''}" data-k="projectedCash">${esc(moneyM(l.projectedCash))}</span></div>
        <div class="liq-track" role="img" aria-label="${esc(tr('ui.date_projected_cash_cash_cash_floor_floor', { date: FMT.dayYear(l.period), cash: money(l.projectedCash), floor: money(l.floor) }))}">
          <div class="liq-fill ${bad ? 'bad' : ''}" style="width:${Math.max(0, Math.min(l.projectedCash / S * 100, 100))}%"></div>
          <div class="liq-min" style="left:${l.floor / S * 100}%"></div></div>
        <div class="n">${bad ? tr('ui.below_cash_floor') : tr('ui.above_cash_floor')}${l.note ? ` · ${tr('ui.note_from_file')} <span data-quote>${quoted(l.note)}</span>` : ''}</div></div>`; }).join('')}</div></section>
      ${F.stress.length ? `<section><h3>${tr('ui.stress_scenario')}</h3><p class="note">${tr('ui.stress_scenarios_forecast_flows_scaled_sam')}</p>
      <table class="tbl tight stress"><thead><tr><th>${tr('ui.stress_scenario')}</th><th class="num">${tr('ui.lowest_cash')}<div class="sub">${esc(liqCol.header)}</div></th><th class="num">${tr('ui.gap_to_cash_floor')}<div class="sub">${esc(liqCol.header)}</div></th></tr></thead><tbody>
      ${F.stress.map(st => `<tr data-scenario="${esc(st.name)}"><td>${esc(scenName(st.name))}<div class="sub">${esc(scenLabel(st))}</div></td>
        <td class="num ${st.lowestCash < 0 ? 't-crit' : st.firstBreach ? 't-warn' : ''}" data-k="lowestCash">${esc(liqCol.cell(st.lowestCash))}</td>
        <td class="num" data-k="fundingGap">${esc(liqCol.cell(st.fundingGap))}</td></tr>`).join('')}</tbody></table></section>` : ''}`;
  }
  if (PANEL.topic === 'finding') {
    const e = DB.exceptions.find(x => x.id === PANEL.at); if (!e) return '';
    return `<section data-panel-finding="${esc(e.id)}"><div class="kv quotes">${quoteHtml(quotesOf(e))}
      <div><div class="k">${tr('ui.owner')}</div><div class="v">${esc(ownerName(e.owner, e))}</div></div>
      <div><div class="k">${tr('ui.due')}</div><div class="v">${FMT.dayYear(e.timeline?.reviewDue)}</div></div></div>
      <div class="dt-links"><button class="btn sm" data-goto-exc="${esc(e.id)}">${tr('ui.open_finding')}</button></div></section>`;
  }
  return '';
}
const findingTitle = () => { const e = DB.exceptions.find(x => x.id === PANEL.at); return e ? (e.category === 'Manager Oversight' ? rowName(e) : excTitle(e)) : ''; };
const PANEL_TITLE = { allocation: () => tr('ui.allocation_against_policy'), liquidity: () => tr('ui.liquidity_outlook'), finding: findingTitle };
function panelRender() {
  if (!PANEL.topic) return;
  $('#panel-t').textContent = PANEL_TITLE[PANEL.topic]();
  $('#panel-body').innerHTML = panelBody();
  moFigures(); moEdges();
}
function panelOpen(topic, at) {
  PANEL.topic = topic; PANEL.at = at || null;
  panelRender(); openOverlay('#panel'); $('#panel-close').focus();
  if (at) document.querySelector(`[data-panel-asset="${CSS.escape(at)}"]`)?.scrollIntoView({ block: 'nearest' });
}
document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  const p = t.closest('[data-panel]');
  if (p) { e.preventDefault(); e.stopPropagation(); panelOpen(p.dataset.panel, p.dataset.panelAt); return; }
  if (t.closest('#panel-close')) { overlaysClose(); return; }
  /* a decision named in the alert: its form opens on the overview, in the list where it belongs */
  const go = t.closest('[data-dec-go]');
  if (go) {
    e.preventDefault(); const item = go.dataset.decGo;
    if (!decReview()) { const r = DB.reviewQueue.find(x => x.id === item); if (r?.linked) goto('exceptions', r.linked); return; }
    if (currentRoute !== 'overview') goto('overview');
    if (DEC.open !== item) { DEC.open = item; decRefresh(); }
    const row = document.querySelector(`[data-dec-panel="${CSS.escape(item)}"]`) || document.querySelector(`[data-dec-toggle="${CSS.escape(item)}"]`);
    row?.scrollIntoView({ block: 'center', behavior: moBehavior() });
    moAttend(row?.closest('tr')?.previousElementSibling || row);
    document.querySelector(`[data-dec-panel="${CSS.escape(item)}"] [name=decision]`)?.focus({ preventScroll: true });
  }
}, true);
document.addEventListener('keydown', e => {
  if (e.key !== 'Tab' || !$('#panel').classList.contains('open')) return;
  const f = [...$('#panel').querySelectorAll('button,a[href]')].filter(x => x.getClientRects().length), i = f.indexOf(document.activeElement);
  if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
  else if (!e.shiftKey && (i === f.length - 1 || i < 0)) { e.preventDefault(); f[0].focus(); }
});
