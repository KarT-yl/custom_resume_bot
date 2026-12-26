/* iCIMS (careers-<company>.icims.com; the form sits in the same-site iframe #icims_content_iframe). See research/other-portals.md.
   Markup facts come from notes in nusyislam/application-autofill (MIT licence, (c) 2026 Nusaybah Islam); no code copied. Not yet run on a live form. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && el.ownerDocument.defaultView.getComputedStyle(el).visibility !== 'hidden';
  const clean = s => String(s || '').replace(/\*/g, '').replace(/\s+/g, ' ').replace(/\s*required\.?\s*$/i, '').trim();
  const txt = el => el ? clean(el.innerText || el.textContent) : '';
  // The top page is only a frame around the form. When the form is on another site's page, inject into the iframe itself.
  const pageOf = doc => {
    if (doc.querySelector('.iCIMS_TableRow, .iCIMS_InfoData')) return doc;
    for (const f of all(doc, 'iframe#icims_content_iframe, iframe[name=icims_content_iframe], iframe[src*="icims.com"]')) { try { const d = f.contentDocument; if (d && d.querySelector('.iCIMS_TableRow, .iCIMS_InfoData, input[type=password], #enterEmailSubmitButton')) return d; } catch (e) { /* other site */ } }
    return null;
  };
  const GROUP = 'fieldset.iCIMS_CollectionGroup';
  const legend = g => txt(g && g.querySelector('legend')).replace(/\(\d+\)/g, '').trim();
  const sectionOf = g => { const l = legend(g); return !g ? null : /education|college|university|school/i.test(l) ? 'education' : /work|employ|experience|job history/i.test(l) ? 'experience' : null; };
  const rows = (section, doc) => { const d = pageOf(doc); return d ? all(d, GROUP).filter(g => shown(g) && sectionOf(g) === section) : []; };
  const by = (sel, end) => sel.ownerDocument.getElementById(sel.id + end);
  const isWidget = el => el.tagName === 'SELECT' && el.getAttribute('icimsdropdown-enabled') === '1' && !!by(el, '_icimsDropdown');
  const placeholder = t => /^(?:-+ ?)?(?:select|make a selection|choose|please select)\b/i.test(t);

  const fieldsIn = doc => {
    const d = pageOf(doc), out = [], seen = new Set(); if (!d) return out;
    for (const el of all(d, 'input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=image]):not([type=reset]):not([type=search]), select, textarea')) {
      if (seen.has(el) || el.disabled || el.matches('.dropdown-search') || el.closest('header, nav, footer, [role=search]')) continue;
      const widget = isWidget(el), kind = el.type, choice = kind === 'radio' || kind === 'checkbox', face = widget ? by(el, '_icimsDropdown') : el;
      if (!choice && kind !== 'file' && !shown(face)) continue;
      const data = el.closest('.iCIMS_InfoData'), row = data && data.parentElement, cell = row && [...row.children].find(c => c.classList.contains('iCIMS_InfoField'));
      const own = txt(el.id && d.querySelector(`label[for="${CSS.escape(el.id)}"]`)), group = el.closest(GROUP), section = sectionOf(group);
      const star = /\*/.test((cell && cell.textContent) || '') || el.required || el.getAttribute('aria-required') === 'true';
      let label = txt(cell) || own || clean(el.getAttribute('aria-label') || el.title || el.placeholder);
      if (choice) {
        const mates = kind === 'radio' ? all(d, 'input[type=radio]').filter(i => i.name === el.name) : data ? all(data, 'input[type=checkbox]') : [el]; mates.forEach(m => seen.add(m));
        if (!mates.some(m => shown(m) || shown(m.labels && m.labels[0]))) continue;
        const one = i => txt(i.labels && i.labels[0]) || i.value;
        if (kind === 'checkbox' && mates.length === 1) { out.push({ key: null, type: 'checkbox', el, label: label && own && own !== label ? `${label}: ${own}` : label || own, required: star, ...(section ? { section } : {}) }); continue; }
        out.push({ key: null, type: kind === 'radio' ? 'radio' : 'checkboxes', el: data || el.parentElement, label, required: star, options: mates.map(m => ({ el: m, label: one(m) })), ...(section ? { section } : {}) }); continue;
      }
      // One row can hold several controls (Month, Day, Year): the part's own label is added.
      const parts = data ? all(data, 'input:not([type=hidden]):not(.dropdown-search), select, textarea').filter(e => shown(isWidget(e) ? by(e, '_icimsDropdown') : e)) : [];
      if (parts.length > 1 && own && own !== label) label = `${label} - ${own}`;
      const lead = legend(group);
      if (group && !section) label = /^phones?$/i.test(lead) && /^(?:type|number)\b/i.test(label) ? (/^type/i.test(label) ? 'Phone type' : 'Phone number') : /^address(?:es)?$/i.test(lead) ? label : `${lead}: ${label}`;
      out.push({ key: kind === 'file' && /resume/i.test(el.id + el.name + label) ? 'resume' : null, type: kind === 'file' ? 'file' : widget ? 'combobox' : el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : 'text',
        el: face, select: widget ? el : null, label, required: star, ...(section ? { section } : {}) });
    }
    return out;
  };

  const box = f => by(f.select, '_icimsDropdown_ctnr');
  const results = f => box(f) && shown(box(f)) ? all(box(f), 'li.dropdown-result').filter(li => shown(li) && li.getAttribute('dropdown-index') !== '-1' && !li.querySelector('.dropdown-placeholder')) : [];

  CrewFill.register({
    name: 'icims',
    match: (loc, doc) => /(^|\.)icims\.com$/.test(loc.hostname) ? !!pageOf(doc) || !!doc.querySelector('input[type=password]') : !!pageOf(doc),
    step: doc => { const d = pageOf(doc) || doc; return txt(d.querySelector('.iCIMS_StepActive, .iCIMS_Header, h1')).slice(0, 60) || 'single'; },
    fields: fieldsIn,
    // iCIMS draws its own list over a hidden select. Long lists load from the server as you type.
    fill: async (f, value, u) => {
      if (!f.select) return undefined;
      const wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean);
      const opts = () => results(f).map(el => ({ el, label: txt(el) }));
      if (!results(f).length) u.click(f.el);
      await u.waitFor(() => results(f).length, 1500);
      let hit = u.pick(opts(), wants); const search = box(f) && box(f).querySelector('input.dropdown-search');
      for (const w of !hit && search && shown(search) ? wants : []) { u.setValue(search, w, false); u.press(search, w.slice(-1)); hit = await u.waitFor(() => u.pick(opts(), w), 3500); if (hit) break; }
      if (!hit) { u.press(search || f.el, 'Escape'); return false; }
      u.click(hit.el); await u.sleep(120); return true;
    },
    read: f => {
      if (f.type === 'file') { const d = f.el.ownerDocument, base = (f.el.id || f.el.name || '').replace(/_File$/, ''), l = d.getElementById(base + '_FileNameLabel'); return (f.el.files && f.el.files[0] && f.el.files[0].name) || (shown(l) ? txt(l) : ''); }
      if (!f.select) return undefined;
      const face = by(f.select, '_fakeSelected_icimsDropdown') || f.el, t = txt(face); return face.querySelector('.dropdown-placeholder') || placeholder(t) ? '' : t;
    },
    rows,
    addRow: async (section, u) => {
      const d = pageOf(document); if (!d) return false;
      const want = section === 'education' ? /education|college|university|school/i : /work|employ|experience/i;
      const links = all(d, 'a, button').filter(a => /^\+?\s*add (?:more|another)/i.test(txt(a)) && want.test(txt(a)) && shown(a));
      if (links.length !== 1) return false; u.click(links[0]); return true;
    },
    // A page with a password and nothing but account fields is the account step. On a combined page the rest is still filled.
    blockers: doc => {
      const d = pageOf(doc) || doc, out = [], pw = all(d, 'input[type=password]').filter(shown);
      if (all(d, 'iframe[src*="captcha"], iframe[src*="turnstile"]').some(i => shown(i) && i.getBoundingClientRect().height > 60)) out.push('captcha');
      if (shown(d.querySelector('#enterEmailSubmitButton'))) out.push('signin'); // the email step before the form; its Next runs an hCaptcha
      if (pw.length && !fieldsIn(doc).some(f => f.el.type !== 'password' && !/pass|log ?in|user|e-?mail|security|secret|first|last|name|confirm|re-?enter/i.test(f.label))) out.push(pw.length > 1 ? 'create-account' : 'signin');
      return out;
    },
    errors: doc => {
      const d = pageOf(doc) || doc, out = all(d, '.iCIMS_ErrorMsg, .iCIMS_Error, [role=alert]').filter(shown).map(e => ({ label: '', message: txt(e) })).filter(x => x.message);
      if (all(d, 'input[type=password]').some(shown)) out.push({ label: 'Password', message: 'This page also asks for a login password: type it yourself' });
      return out;
    },
  });
})();
