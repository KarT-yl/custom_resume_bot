/* Lever (jobs.lever.co and jobs.eu.lever.co, /apply pages). See research/lever.md. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const flat = s => String(s == null ? '' : s).toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const txt = el => {
    if (!el) return '';
    const c = el.cloneNode(true); all(c, '.required, svg, script, style, input, select, textarea').forEach(x => x.remove());
    return (c.textContent || '').replace(/✱/g, '').replace(/\s+/g, ' ').trim();
  };
  const shown = el => {
    if (!el || !el.isConnected || !el.getClientRects().length) return false;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.opacity === '0') return false; }
    return true;
  };
  const NAMES = {
    name: 'full_name', email: 'email', phone: 'phone', location: 'location', org: 'current_company', resume: 'resume', pronouns: 'pronouns',
    'eeo[gender]': 'gender', 'eeo[race]': 'race', 'eeo[veteran]': 'veteran', 'eeo[disability]': 'disability',
  };
  // Link names are the employer's own words ("LinkedIn", "LinkedIn account or any other links", "Portfolio").
  const keyOf = name => {
    if (NAMES[name]) return NAMES[name];
    const link = (/^urls\[(.+)\]$/.exec(name) || [])[1]; if (!link) return null;
    return /^linked ?in\b/i.test(link) ? 'linkedin' : /^git ?hub\b/i.test(link) ? 'github' : /^(?:portfolio|(?:personal )?website)$/i.test(link) ? 'website' : null;
  };
  // These two sit beside the disability form as plain "Name" and "Date". They are a signature, so they get their own labels.
  const SIGN = { 'eeo[disabilitySignature]': 'Disability form signature: typed name', 'eeo[disabilitySignatureDate]': 'Disability form signature: date signed' };
  const BOX = '.application-question, .application-additional';
  const choice = i => ({ el: i, label: txt(i.parentElement.querySelector('.application-answer-alternative')) || i.value });

  // Two questions with the same words ("If other, please specify:") must not share one saved
  // answer, so they are numbered. Help names the question before each; its words stay out of the label, where rules would match them.
  const tellApart = list => {
    const plain = list.map(f => f.label), same = i => list.map((f, j) => j).filter(j => !list[j].key && flat(plain[j]) === flat(plain[i]));
    list.forEach((f, i) => {
      const twins = f.key ? [] : same(i); if (twins.length < 2) return;
      f.label = `${plain[i]} (${twins.indexOf(i) + 1} of ${twins.length})`;
      f.help = [i ? `Comes after "${plain[i - 1]}".` : '', f.help].filter(Boolean).join(' ');
    });
    return list;
  };

  const fieldsIn = doc => {
    const form = doc.querySelector('#application-form'), out = [], seen = new Set();
    if (!form) return out;
    for (const el of all(form, 'input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea')) {
      const box = el.closest(BOX); if (!box || seen.has(el) || !shown(box)) continue;
      const kind = el.type, group = kind === 'radio' || kind === 'checkbox';
      // The visible control can be a styled stand-in, so only plain boxes must be visible themselves (custom pronouns, signature).
      if (!group && kind !== 'file' && el.tagName !== 'SELECT' && !shown(el)) continue;
      const lab = box.querySelector('.application-label .text') || box.querySelector('.application-label');
      let label = txt(lab) || txt(box.parentElement.querySelector(`label[for="${el.id || '-'}"]`));
      const f = { key: keyOf(el.name), help: txt(box.querySelector('.description')) || undefined };

      if (group) {
        // One question, one container: every box of this kind in it belongs together ("Custom" pronouns has no name).
        const mates = all(box, `input[type=${kind}]`).filter(i => i.name === el.name || !i.name); mates.forEach(i => seen.add(i));
        const required = mates.some(i => i.required) || !!(lab && lab.parentElement.querySelector('.required'));
        if (kind === 'checkbox' && mates.length === 1 && !label) { out.push({ ...f, type: 'checkbox', required, el, label: txt(el.closest('label')) || el.name }); continue; }
        out.push({ ...f, label, type: kind === 'radio' ? 'radio' : 'checkboxes', required, el: box, options: mates.map(choice) }); continue;
      }
      if (el.id === 'customPronounsTextField') { out.push({ ...f, key: null, type: 'text', required: false, el, label: 'Custom pronouns' }); continue; }
      const names = new Set(all(box, 'input:not([type=hidden]), select, textarea').map(i => i.name));
      if (names.size > 1) label = [label, el.placeholder || el.getAttribute('aria-label') || el.name].filter(Boolean).join(': ');
      const type = kind === 'file' ? 'file' : el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : el.name === 'location' ? 'combobox' : 'text';
      const required = el.required || !!(lab && lab.parentElement.querySelector('.required'));
      out.push({ ...f, type, required, el, label: SIGN[el.name] || label || el.placeholder || el.name, ...(type === 'select' ? { options: [...el.options].filter(o => o.value).map(o => ({ label: o.text })) } : {}) });
    }
    return out;
  };

  // Places: "Austin, Texas" and "Austin, TX, USA" are the same place. City must match exactly, the rest must agree,
  // and two matches mean no pick.
  const STATES = Object.fromEntries('al:alabama,ak:alaska,az:arizona,ar:arkansas,ca:california,co:colorado,ct:connecticut,de:delaware,dc:district of columbia,fl:florida,ga:georgia,hi:hawaii,id:idaho,il:illinois,in:indiana,ia:iowa,ks:kansas,ky:kentucky,la:louisiana,me:maine,md:maryland,ma:massachusetts,mi:michigan,mn:minnesota,ms:mississippi,mo:missouri,mt:montana,ne:nebraska,nv:nevada,nh:new hampshire,nj:new jersey,nm:new mexico,ny:new york,nc:north carolina,nd:north dakota,oh:ohio,ok:oklahoma,or:oregon,pa:pennsylvania,ri:rhode island,sc:south carolina,sd:south dakota,tn:tennessee,tx:texas,ut:utah,vt:vermont,va:virginia,wa:washington,wv:west virginia,wi:wisconsin,wy:wyoming'.split(',').map(p => p.split(':')));
  const LANDS = { us: 'united states', usa: 'united states', 'united states of america': 'united states', uk: 'united kingdom', gbr: 'united kingdom', can: 'canada', ind: 'india', aus: 'australia', irl: 'ireland', deu: 'germany', fra: 'france' };
  const parts = s => String(s).split(',').map(flat).filter(Boolean).map((p, i) => LANDS[p] || (i ? STATES[p] || p : p === 'new york city' ? 'new york' : p));
  const samePlace = (want, option) => {
    const a = parts(want), b = parts(option); if (a.length < 2 || a[0] !== b[0]) return false;
    let at = 0; return a.slice(1).every(p => { const i = b.indexOf(p, at + 1); if (i < 0) return false; at = i; return true; });
  };
  const pickPlace = (options, wants) => {
    for (const w of wants) { const hit = options.filter(o => flat(txt(o)) === flat(w)); if (hit.length) return [hit[0], w]; }
    for (const w of wants) { const hit = options.filter(o => samePlace(w, txt(o))); if (hit.length === 1) return [hit[0], w]; }
    return null;
  };
  const chosen = () => document.getElementById('selected-location');
  const picked = new WeakMap(); // box -> { shown, wanted } when the option is the same place in other words

  // Lever searches on a key press, not on typing events, and empties the box if it loses focus while the list is open.
  const fillLocation = async (f, value, u) => {
    const el = f.el, wants = [].concat(value).map(String).filter(Boolean), form = el.form || document;
    const css = sel => { const x = form.querySelector(sel); return !!x && getComputedStyle(x).display !== 'none'; };
    await u.waitFor(() => !css('.resume-upload-working'), 20000); // resume reading rewrites this field when it ends
    const cities = wants.filter(w => w.includes(',')).map(w => w.split(',')[0].trim());
    for (const q of [...new Set([...wants.slice(0, 3), ...cities])]) {
      el.focus({ preventScroll: true });
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, q.slice(0, 100));
      if (chosen()) chosen().value = '';
      el.dispatchEvent(new InputEvent('input', { bubbles: true, data: q, inputType: 'insertText' }));
      el.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, key: q.slice(-1) }));
      await u.sleep(650); // Lever waits half a second before it searches
      const list = () => all(form, '.dropdown-results .dropdown-location');
      await u.waitFor(() => !css('.dropdown-loading-results') && (list().length || css('.dropdown-no-results')), 6000);
      const hit = pickPlace(list(), wants); if (!hit) continue;
      const name = txt(hit[0]); u.click(hit[0]); // it picks on mousedown, which click() sends first
      if (!await u.waitFor(() => el.value === name && chosen() && chosen().value, 1500)) return false;
      if (flat(name) !== flat(hit[1])) picked.set(el, { shown: name, wanted: hit[1] });
      el.blur(); return true;
    }
    el.dispatchEvent(new FocusEvent('blur')); el.blur(); return false; // Lever clears the unpicked text itself
  };

  CrewFill.register({
    name: 'lever',
    // Same markup on both hosts. It is missing on the job description page, where there is nothing to fill.
    match: (loc, doc) => !!doc.querySelector('form#application-form .application-question'),
    step: () => 'single',
    fields: doc => tellApart(fieldsIn(doc)),
    fill: async (f, value, u) => f.type === 'combobox' ? fillLocation(f, value, u) : undefined,
    read: f => {
      if (f.type === 'combobox') { // text without a stored choice is not an answer
        if (!chosen() || !chosen().value) return '';
        const p = picked.get(f.el); return p && p.shown === f.el.value ? p.wanted : f.el.value;
      }
      if (f.type === 'file') return f.el.files && f.el.files.length ? f.el.files[0].name : txt(f.el.parentElement.querySelector('.filename'));
      return undefined;
    },
    // hCaptcha is loaded invisibly on every form. Only an open challenge needs a person.
    blockers: doc => all(doc, 'iframe[src*="hcaptcha"], iframe[src*="recaptcha"], iframe[src*="turnstile"]').some(i => {
      const r = i.getBoundingClientRect(); return r.width > 100 && r.height > 60 && r.bottom > -500 && shown(i);
    }) ? ['captcha'] : [],
    errors: doc => all(doc, '.error-message').filter(shown).map(e => ({ label: txt((e.closest(BOX) || e).querySelector('.application-label')), message: txt(e) })).filter(x => x.message),
  });
})();
