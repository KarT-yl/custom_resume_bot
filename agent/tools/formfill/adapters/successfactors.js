/* SAP SuccessFactors application page (career<n>.successfactors.com, *.sapsf.com). It opens only after a person signs in. See research/other-portals.md.
   Markup facts come from the live notes in shbernal/atsfill (MIT licence, (c) 2026 shbernal); no code copied. Not yet run on a live form. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const clean = s => String(s || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim();
  const txt = el => el ? clean(el.innerText || el.textContent) : '';
  const NAMES = { firstName: 'first_name', lastName: 'last_name', cellPhone: 'phone' };
  const PICK = 'input.rcmpaginatedselectinput, input[role=combobox]';
  const none = t => /^(?:no selection|-+ ?(?:select|none).*|please select.*|select(?: one)?)$/i.test(clean(t));
  const listOf = el => { const id = el.getAttribute('aria-owns') || el.getAttribute('aria-controls'), b = id && el.ownerDocument.getElementById(id); return b ? all(b, '[role=option]').filter(shown).map(li => ({ el: li.querySelector('a') || li, label: clean((li.querySelector('a[title]') || li).title || li.textContent) })).filter(o => o.label && !none(o.label)) : []; };

  const fieldsIn = doc => {
    const out = [];
    for (const box of all(doc, '.RCMFormField')) {
      if (box.parentElement.closest('.RCMFormField')) continue;
      const l = box.querySelector('label.rcmFormFieldLabel, .rcmFormFieldLabel'), label = txt(l); if (!shown(box) || !label) continue;
      const required = !!box.querySelector('.requiredField') || /\*/.test((l && l.textContent) || ''), base = { label, required };
      if (box.querySelector('.attachmentField')) { // the file box appears only after its own button is pressed
        const el = box.querySelector('input[type=file]') || box.querySelector('.attachmentField');
        out.push({ ...base, box, key: /cover ?letter/i.test(label) ? 'cover_letter' : /resume|cv\b|r\u00e9sum\u00e9/i.test(label) ? 'resume' : null, type: 'file', el }); continue;
      }
      const choices = kind => all(box, `input[type=${kind}]`), one = i => txt(i.labels && i.labels[0]) || i.getAttribute('aria-label') || i.value;
      if (choices('radio').length) { out.push({ ...base, key: null, type: 'radio', el: box, options: choices('radio').map(i => ({ el: i, label: one(i) })) }); continue; }
      const checks = choices('checkbox');
      if (checks.length) { out.push({ ...base, key: null, type: checks.length > 1 ? 'checkboxes' : 'checkbox', el: checks.length > 1 ? box : checks[0], ...(checks.length > 1 ? { options: checks.map(i => ({ el: i, label: one(i) })) } : {}) }); continue; }
      const el = box.querySelector(PICK) || all(box, 'textarea, select, input:not([type=hidden])').find(shown); if (!el || el.disabled) continue;
      out.push({ ...base, box, key: NAMES[el.name] || null, type: el.matches(PICK) ? 'combobox' : el.tagName === 'TEXTAREA' ? 'textarea' : el.tagName === 'SELECT' ? 'select' : 'text', el });
    }
    return out;
  };

  CrewFill.register({
    name: 'successfactors',
    match: (loc, doc) => !!doc.querySelector('.RCMFormField') || (/(^|\.)(?:successfactors\.(?:com|eu)|sapsf\.(?:com|eu|cn)|ns2cloud\.com)$/.test(loc.hostname) && !!doc.querySelector('input[type=password], #passcode')),
    step: doc => doc.querySelector('.RCMFormField') ? 'Application' : 'Account',
    fields: fieldsIn,
    // Lists open from the button beside the box. The state list fills only after the country is chosen, so it is given time.
    fill: async (f, value, u) => {
      if (f.type !== 'combobox') return undefined;
      const wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean), was = f.el.value, find = () => u.pick(listOf(f.el), wants);
      const button = all(f.box, 'button, a[role=button], [role=button]').find(b => shown(b) && !b.disabled) || f.el;
      u.click(button); if (!await u.waitFor(() => listOf(f.el).length, 2500)) { u.click(button); await u.waitFor(() => listOf(f.el).length, 1500); }
      let hit = find(); for (const w of hit || f.el.readOnly ? [] : wants) { u.setValue(f.el, w, false); hit = await u.waitFor(find, 2500); if (hit) break; }
      if (!hit) { if (f.el.value !== was) u.setValue(f.el, was, false); u.press(f.el, 'Escape'); return false; }
      u.click(hit.el); await u.sleep(200); return true;
    },
    read: f => {
      if (f.type === 'file') { const m = (f.box.innerText || '').split('\n').map(s => s.trim()).find(s => /^[^,/]{1,120}\.(?:pdf|docx?|rtf|txt|odt)$/i.test(s) && s[0] !== '.'); return m || ''; }
      return f.type === 'combobox' ? (none(f.el.value) ? '' : f.el.value) : undefined;
    },
    blockers: doc => {
      const out = [], see = sel => all(doc, sel).some(shown);
      if (see('#passcode')) out.push('code');
      if (see('#fbclc_pwd')) out.push('create-account'); else if (see('#password') && !doc.querySelector('.RCMFormField')) out.push('signin');
      return out;
    },
    errors: doc => {
      const out = all(doc, '.RCMFormField [role=alert], .RCMFormField .fieldError, .RCMFormField .errorMessage').filter(shown).map(e => ({ label: txt(e.closest('.RCMFormField').querySelector('.rcmFormFieldLabel')), message: txt(e) })).filter(x => x.message);
      if (all(doc, '[id$="_expandAllSections"]').some(shown) && all(doc, '.RCMFormField').some(b => !shown(b))) out.push({ label: 'Sections', message: 'Some sections are closed. Press "Expand all sections", then run again.' });
      if (shown(doc.querySelector('#fbqa_apply'))) out.push({ label: 'Quick Apply', message: 'One button here both creates an account and sends the application. Type the password yourself and check everything first.' });
      return out;
    },
  });
})();
