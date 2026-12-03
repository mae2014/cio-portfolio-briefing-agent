/* ============================================================
   PUBLIC DEMO
   Bundled only by scripts/build_demo.py, just before app.js, never in frontend/index.html. The demo shows one
   fictitious review and asks nobody for anything: no server, no file, no Analyst; decisions are not recorded,
   not even in memory. Functions are declared (not const) because app.js draws the first screen with them.
   ============================================================ */
/* Shown in a frame by another site, the page shows nothing (GitHub Pages cannot send frame-ancestors). */
if (window.top !== window.self) document.documentElement.classList.add('demo-framed');
document.documentElement.classList.add('is-demo');
function demoGuide() {
  return `<a href="${esc(DEMO.readme)}" target="_blank" rel="noopener noreferrer" data-demo-guide>${tr('ui.demo_installation_guide')}</a>`;
}
/* Where a feature is off: what is off, then where to install the local tool. */
function demoNote(key) {
  return `<p class="note demo-note" data-demo-off="${esc(key)}">${tr(key)} ${tr('ui.demo_install_locally')} ${demoGuide()}</p>`;
}
function demoRefuse() { overlaysClose(); toast(`${tr('ui.demo_not_available')} ${tr('ui.demo_install_locally')}`); }
/* The band sits above the header, on every screen; applyStatic() writes its words in the current language. */
(function demoBar() {
  const bar = document.createElement('div');
  bar.className = 'demo-bar'; bar.id = 'demo-bar'; bar.setAttribute('role', 'note');
  bar.innerHTML = '<b data-i18n="ui.demo_fictitious_data"></b><span class="demo-more" data-i18n="ui.demo_install_locally"></span>'
    + '<a target="_blank" rel="noopener noreferrer" data-demo-guide data-i18n="ui.demo_installation_guide"></a>';
  bar.querySelector('a').href = DEMO.readme;
  document.querySelector('.work').prepend(bar);
})();
