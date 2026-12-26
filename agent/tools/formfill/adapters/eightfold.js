/* Eightfold career sites (*.eightfold.ai and company domains such as explore.jobs.netflix.net), /careers/apply. See research/other-portals.md. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const txt = el => {
    if (!el) return '';
    const c = el.cloneNode(true); all(c, 'button, input, svg, style, script').forEach(x => x.remove());
    return (c.textContent || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim();
  };
  // Ids read "<Section_name>_<field>", for example Contact_Information_firstname.
  const KEYS = [
    [/_first_?name$/i, 'first_name'], [/_last_?name$/i, 'last_name'], [/_preferred_?name$/i, 'preferred_name'], [/^Contact_Information_email$/i, 'email'], [/phone-country-code$/i, 'phone_country'], [/^Contact_Information_phone$/i, 'phone'],
    [/^Contact_Information_country$/i, 'country'], [/^Contact_Information_city$/i, 'city'], [/^Contact_Information_state$/i, 'state'], [/^Contact_Information_(?:zip|zip_?code|postal_?code)$/i, 'postal_code'], [/^Contact_Information_address$/i, 'address1'],
    [/_linkedin(?:_url)?$/i, 'linkedin'], [/^Resume_resume$/i, 'resume'], [/_cover_?letter$/i, 'cover_letter'],
  ];
  const keyOf = (id, label) => { const k = KEYS.find(([r]) => r.test(id)); return k ? k[1] : /^url \(linkedin/i.test(label) ? 'linkedin' : null; };
  const submit = doc => doc.querySelector('[data-test-id="submitApplicationButton"]');
  const formOf = doc => { const b = submit(doc), any = doc.querySelector('[id^="Contact_Information_"]'); return (b && b.closest('form')) || (any && any.closest('form')) || null; };
  const byLabel = el => (el.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => txt(el.ownerDocument.getElementById(i))).filter(Boolean).join(' ');
  const star = l => !!l && (/\*/.test(l.textContent) || !!l.querySelector('[class*="required"]'));

  const fieldsIn = doc => {
    const form = formOf(doc), out = [], seen = new Set(); if (!form) return out;
    for (const el of all(form, 'input:not([type=hidden]), textarea, select')) {
      if (seen.has(el) || el.disabled || /recaptcha/.test(el.name || el.id)) continue;
      const wrap = el.closest('[data-test-id]'), kind = el.type;
      if (kind === 'file') {
        let box = el; while (box.parentElement && box !== form && !all(box, 'label[id$="_label"]').length) box = box.parentElement;
        const l = box === form ? null : box.querySelector('label[id$="_label"]'), id = l ? l.id.replace(/_label$/, '') : '', label = txt(l) || 'File';
        out.push({ key: keyOf(id, label), type: 'file', el, box: box === form ? el.parentElement : box, label, required: el.required || star(l) || id === 'Resume_resume' }); continue;
      }
      if (kind === 'radio' || kind === 'checkbox') {
        const mates = all(form, `input[type=${kind}]`).filter(i => el.name ? i.name === el.name : i === el); mates.forEach(m => seen.add(m));
        const group = el.closest('fieldset, [role=radiogroup], [role=group]'), one = i => txt(i.labels && i.labels[0]) || i.getAttribute('aria-label') || byLabel(i) || i.value;
        if (!mates.some(m => shown(m) || shown(m.labels && m.labels[0]))) continue;
        if (kind === 'checkbox' && mates.length === 1) { out.push({ key: null, type: 'checkbox', el, label: one(el), required: el.required || el.getAttribute('aria-required') === 'true' }); continue; }
        const l = group && (group.querySelector('legend') || null);
        out.push({ key: null, type: kind === 'radio' ? 'radio' : 'checkboxes', el: group || el.parentElement, label: (group && byLabel(group)) || txt(l) || '', required: mates.some(m => m.required) || star(l) || !!(group && group.getAttribute('aria-required') === 'true'), options: mates.map(m => ({ el: m, label: one(m) })) }); continue;
      }
      if (!shown(el)) continue;
      const id = el.id && !/^input-\d+$/.test(el.id) ? el.id : wrap ? wrap.dataset.testId : '', l = doc.getElementById(id + '_label');
      let label = txt(l) || byLabel(el) || txt(el.labels && el.labels[0]) || el.getAttribute('aria-label') || el.placeholder || '';
      if (/phone-country-code$/.test(id)) label = 'Phone country code';
      const list = el.getAttribute('role') === 'combobox';
      out.push({ key: keyOf(id, label), type: list ? 'combobox' : el.tagName === 'TEXTAREA' ? 'textarea' : el.tagName === 'SELECT' ? 'select' : 'text', el, label, required: el.required || el.getAttribute('aria-required') === 'true' });
    }
    return out;
  };
  // Phone codes read "(+1) United States of America" with a flag. Picking the one already shown would clear it.
  const land = t => String(t || '').replace(/\(?\+\d[\d\s-]*\)?/g, ' ').replace(/[^\p{L}\p{M}\s.,'()-]/gu, ' ').replace(/\s+/g, ' ').trim();
  const applyPage = loc => /\/careers\/apply\/?$/.test(loc.pathname) && /[?&](?:pid|domain)=/.test(loc.search);

  CrewFill.register({
    name: 'eightfold',
    match: (loc, doc) => !!submit(doc) || !!doc.querySelector('form [id^="Contact_Information_"]') || applyPage(loc),
    step: () => 'single',
    fields: fieldsIn,
    fill: async (f, value, u) => {
      if (f.key !== 'phone_country' && f.key !== 'country') return undefined;
      const wants = [].concat(value).map(String).filter(Boolean); if (wants.some(w => /^(?:US|USA|United States)$/i.test(w))) wants.push('United States of America');
      const opts = () => { const b = document.getElementById(f.el.getAttribute('aria-controls') || '-'); return b ? all(b, '[role=option]').filter(shown).map(el => ({ el, label: land(el.textContent) })) : []; };
      const find = () => { const o = opts(); for (const w of wants) { const x = o.find(y => u.norm(y.label) === u.norm(w)); if (x) return x; } return null; };
      const was = f.el.value; u.click(f.el); await u.waitFor(() => opts().length, 1200);
      let hit = find(); for (const w of hit ? [] : wants) { u.setValue(f.el, w, false); hit = await u.waitFor(find, 1500); if (hit) break; }
      if (!hit) { if (f.el.value !== was) u.setValue(f.el, was, false); u.press(f.el, 'Escape'); return false; }
      u.click(hit.el); await u.sleep(120); return true;
    },
    read: f => {
      if (f.key === 'phone_country') return land(f.el.value);
      if (f.type !== 'file' || (f.el.files && f.el.files.length)) return undefined;
      const m = (f.box.innerText || '').split('\n').map(s => s.trim()).find(s => /^[^,]{1,120}\.(?:pdf|docx?|rtf|txt|odt)$/i.test(s) && s[0] !== '.'); return m || '';
    },
    // Some employers (Microsoft) show only sign-in choices here until the person is signed in.
    blockers: doc => {
      const out = [];
      if (all(doc, 'iframe[src*="recaptcha/api2/bframe"], iframe[src*="recaptcha/enterprise/bframe"], iframe[src*="hcaptcha"]').some(i => shown(i) && i.getBoundingClientRect().top > -500)) out.push('captcha');
      if (!formOf(doc) && /sign in (?:using|with)|create an account/i.test(doc.body.innerText || '')) out.push('signin');
      return out;
    },
    errors: doc => { const form = formOf(doc), ask = doc.querySelector('[data-test-id="confirm-upload-resume"]'); if (shown(ask)) return [{ label: 'Resume', message: 'A data privacy agreement is open. Read it and choose; the resume uploads only if you agree. Then run again.' }]; return form ? all(form, '[aria-invalid=true]').filter(shown).map(e => ({ label: byLabel(e) || txt(e.labels && e.labels[0]) || e.id, message: (e.getAttribute('aria-describedby') || '').split(/\s+/).map(i => txt(doc.getElementById(i))).filter(Boolean).join(' ') || 'marked invalid' })) : []; },
  });
})();
