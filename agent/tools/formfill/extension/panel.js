(async () => {
  if (document.getElementById('crew-fill-panel') || !globalThis.CrewFill) return;
  const ask = full => chrome.runtime.sendMessage({ want: 'pack', full });
  const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
  const usable = () => { try { return CrewFill.scan().fields?.length > 1; } catch (e) { return false; } };
  const show = async () => {
    const pack = await ask(false); if (!pack || document.getElementById('crew-fill-panel')) return;
    const report = make('pre', { id: 'crew-fill-report' });
    const button = make('button', { id: 'crew-fill-button', type: 'button', textContent: 'Fill this page' });
    const close = make('button', { type: 'button', textContent: 'Hide', ariaLabel: 'Hide Crew Fill' });
    const host = make('div', { id: 'crew-fill-panel' }, make('strong', { textContent: 'Crew Fill' }), make('div', { textContent: `${pack.job.company}: ${pack.job.title} (#${pack.job.id})` }), button, close, report);
    host.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:2147483647;width:300px;padding:12px;background:#fff;color:#111;border:1px solid #888;border-radius:8px;font:13px/1.4 system-ui';
    report.style.cssText = 'white-space:pre-wrap;max-height:240px;overflow:auto;margin:8px 0 0;font:12px/1.4 system-ui;color:#111;background:#fff';
    for (const b of [button, close]) b.style.cssText = 'margin:8px 8px 0 0;padding:6px 12px;border:1px solid #333;border-radius:6px;background:#eee;color:#111;font:13px system-ui;cursor:pointer';
    close.addEventListener('click', () => host.remove());
    button.addEventListener('click', async e => {
      if (!e.isTrusted) return;               // the page itself cannot press this
      button.disabled = true; report.textContent = 'Filling...';
      try { report.textContent = CrewFill.summary(await CrewFill.run(await ask(true))); }
      catch (err) { report.textContent = 'Stopped: ' + err.message; }
      button.disabled = false;
    });
    document.documentElement.append(host);
  };
  // Forms and wizard steps load late, so wait for one instead of checking once.
  let timer; const check = () => { if (!document.getElementById('crew-fill-panel') && usable()) { watch.disconnect(); show(); } };
  const watch = new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(check, 700); });
  watch.observe(document.documentElement, { childList: true, subtree: true }); check();
})();
