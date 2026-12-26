/* SmartRecruiters "Easy apply" (jobs.smartrecruiters.com/oneclick-ui). Controls are spl-* elements with open shadow roots. See research/other-portals.md. */
(() => {
  'use strict';
  const deep = (root, sel, out = []) => {
    for (const e of root.querySelectorAll('*')) { if (e.matches(sel)) out.push(e); if (e.shadowRoot) deep(e.shadowRoot, sel, out); }
    return out;
  };
  const up = (el, sel) => { for (let e = el; e; e = e.getRootNode().host) { const hit = e.closest(sel); if (hit) return hit; } return null; };
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const clean = s => String(s || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim();
  const HOSTS = 'spl-input,spl-number-field,spl-textarea,spl-phone-field,spl-autocomplete,spl-multiselect-autocomplete,spl-select,spl-radio-group,spl-checkbox,spl-date-field,spl-dropzone';
  // Top-level controls in page order. An autocomplete holds its own spl-input, so a found control is not searched further.
  const hosts = (root, out = []) => {
    for (const e of root.children) {
      if (e.matches(HOSTS)) { out.push(e); continue; }
      if (e.shadowRoot) hosts(e.shadowRoot, out);
      hosts(e, out);
    }
    return out;
  };
  const inner = (host, sel) => deep(host.shadowRoot || host, sel)[0] || deep(host, sel)[0];
  const IDS = [
    [/^first-name-input$/, 'first_name'], [/^last-name-input$/, 'last_name'], [/^(?:confirm-)?email-input$/, 'email'], [/^linkedin-input$/, 'linkedin'], [/^website-input$/, 'website'],
    [/^exp-title-/, 'job_title'], [/^exp-company-/, 'company'], [/^exp-desc-/, 'description'], [/^exp-from-/, 'start'], [/^exp-to-/, 'end'],
    [/^edu-institution-/, 'school'], [/^edu-major-/, 'field_of_study'], [/^edu-degree-/, 'degree'], [/^edu-desc-/, 'description'], [/^edu-from-/, 'start'], [/^edu-to-/, 'end'],
  ];
  const TESTS = {
    'personal-info-location': 'location', 'personal-info-phone': 'phone', 'experience-form-location': 'job_location', 'experience-date-from': 'start', 'experience-date-to': 'end', 'experience-current': 'current',
    'experience-description': 'description', 'education-date-from': 'start', 'education-date-to': 'end', 'education-current': 'current', 'education-major': 'field_of_study', 'education-degree': 'degree',
    'education-description': 'description', 'resume-upload': 'resume',
  };
  const keyOf = (host, el) => {
    for (const id of [host.id, el && el.id]) { const hit = id && IDS.find(([r]) => r.test(id)); if (hit) return hit[1]; }
    const box = up(host, Object.keys(TESTS).map(t => `[data-test="${t}"]`).join(',')); return box ? TESTS[box.getAttribute('data-test')] : null;
  };
  const slotText = h => { const s = h && [...h.children].find(c => c.getAttribute('slot') === 'label-content'); return clean(s && s.textContent); };
  const labelOf = (host, el) => {
    const own = slotText(host) || clean(host.getAttribute('label') || (typeof host.label === 'string' ? host.label : ''));
    const lab = own || clean((inner(host, 'label') || {}).textContent) || clean((el && el.getAttribute('aria-label')) || host.getAttribute('aria-label') || host.getAttribute('placeholder'));
    const q = up(host, 'sr-question-custom-form-field'), question = q && slotText(q); // pay, languages, shifts, gender and ethnicity sit together under one question
    return question && norm(question) !== norm(lab) ? `${question}: ${lab}` : lab;
  };
  const norm = s => clean(s).toLowerCase();
  const ENTRY = '[data-test="experience-entry"],[data-test="education-entry"]';
  const editing = row => deep(row, '[data-test="experience-edit-form"],[data-test="education-edit-form"]').length > 0;
  const rows = (section, doc) => deep(doc, `[data-test="${section}-entry"]`);

  const fieldsIn = doc => {
    const out = [], app = deep(doc, 'oc-app-root')[0] || doc.body;
    for (const host of hosts({ children: [app] })) {
      const tag = host.tagName.toLowerCase(), row = up(host, ENTRY);
      const base = { host, ...(row ? (s => ({ section: s, row: rows(s, doc).indexOf(row) }))(row.getAttribute('data-test').split('-')[0]) : {}) };
      const need = el => host.hasAttribute('required') || !!(el && el.getAttribute('aria-required') === 'true');
      if (tag === 'spl-dropzone') {
        const el = inner(host, 'input[type=file]'), main = up(host, '[data-test="resume-upload"],[data-test="resume-upload-container"]'); if (!el || !shown(host)) continue;
        const box = up(host, '[data-test="resume-upload-container"]'), star = !!box && /\*/.test((deep(box, '[data-test="section-title"]')[0] || {}).parentElement?.textContent || '');
        out.push({ ...base, key: main ? 'resume' : null, type: 'file', el, required: need(el) || star, label: main ? 'Resume' : slotText(up(host, 'sr-question-custom-form-field,spl-form-field')) || 'Resume to prefill the form' }); continue;
      }
      if (tag === 'spl-phone-field') {
        const sel = inner(host, 'spl-select'), code = sel && inner(sel, 'button[role=combobox]'), num = inner(host, 'input[type=tel]');
        if (code) out.push({ ...base, host: sel, key: 'phone_country', type: 'combobox', el: code, label: 'Phone country code', required: false });
        if (num) out.push({ ...base, key: 'phone', type: 'text', el: num, label: labelOf(host, num) || 'Phone number', required: need(num) }); continue;
      }
      if (tag === 'spl-radio-group') {
        const options = [...host.querySelectorAll('spl-radio')].map(r => ({ el: inner(r, 'input[type=radio],[role=radio]') || r, label: clean(r.getAttribute('label') || r.textContent) }));
        if (options.length) out.push({ ...base, key: null, type: 'radio', el: host, options, label: labelOf(host), required: need() }); continue;
      }
      const el = inner(host, tag === 'spl-textarea' ? 'textarea' : tag === 'spl-select' ? 'button[role=combobox],[role=combobox]' : 'input'); if (!el || el.disabled || !shown(host)) continue;
      const type = { 'spl-textarea': 'textarea', 'spl-checkbox': 'checkbox', 'spl-date-field': 'date', 'spl-select': 'combobox', 'spl-autocomplete': 'combobox', 'spl-multiselect-autocomplete': 'combobox' }[tag] || 'text';
      const f = { ...base, key: keyOf(host, el), type, el, label: labelOf(host, el), required: need(el) };
      if (f.key === 'location' && /postal|\bzip\b/i.test(f.label)) f.key = 'postal_code'; // some postings ask for a postal code in the same box
      if (up(host, 'sr-question-field-eeo')) f.key = /gender|\bsex\b/i.test(f.label.split(': ').pop()) ? 'gender' : /ethnic|race/i.test(f.label.split(': ').pop()) ? 'race' : null;
      if (tag === 'spl-multiselect-autocomplete') f.many = true;
      out.push(f);
    }
    return out;
  };

  // Places: "Austin, Texas" and "Austin, TX, USA" are the same place. The city must match exactly and the rest must agree.
  const STATES = Object.fromEntries('al:alabama,ak:alaska,az:arizona,ar:arkansas,ca:california,co:colorado,ct:connecticut,de:delaware,dc:district of columbia,fl:florida,ga:georgia,hi:hawaii,id:idaho,il:illinois,in:indiana,ia:iowa,ks:kansas,ky:kentucky,la:louisiana,me:maine,md:maryland,ma:massachusetts,mi:michigan,mn:minnesota,ms:mississippi,mo:missouri,mt:montana,ne:nebraska,nv:nevada,nh:new hampshire,nj:new jersey,nm:new mexico,ny:new york,nc:north carolina,nd:north dakota,oh:ohio,ok:oklahoma,or:oregon,pa:pennsylvania,ri:rhode island,sc:south carolina,sd:south dakota,tn:tennessee,tx:texas,ut:utah,vt:vermont,va:virginia,wa:washington,wv:west virginia,wi:wisconsin,wy:wyoming,us:united states,usa:united states'.split(',').map(p => p.split(':')));
  const parts = s => String(s).split(',').map(norm).filter(Boolean).map((p, i) => i ? STATES[p] || p : p);
  const samePlace = (want, option) => { const a = parts(want), b = parts(option); let at = 0; return a.length > 1 && a[0] === b[0] && a.slice(1).every(p => { const i = b.indexOf(p, at + 1); if (i < 0) return false; at = i; return true; }); };
  const OWN = /^(?:job_title|company|school|field_of_study)$/;
  const picked = new WeakMap(); // input -> { shown, wanted } when the option is the same place in other words
  const optionsIn = host => [...deep(host.shadowRoot || host, 'spl-select-option'), ...host.querySelectorAll('spl-select-option')]
    .map(o => ({ o, label: clean(o.getAttribute('label') || (typeof o.label === 'string' ? o.label : '') || o.textContent), el: inner(o, '[role=option]') || o })).filter(x => shown(x.el) && !x.o.hasAttribute('disabled'));

  const fillList = async (f, value, u) => {
    const host = f.host, wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean), typed = f.el.tagName === 'INPUT', place = /location/.test(f.key || '');
    if (f.many && wants.length > 1) return false; // several choices in one list: left for a person
    const match = () => {
      const list = optionsIn(host);
      // A place needs its state to agree, and a title, company or school must be the exact words: "Analyst" is not "Analyst II".
      if (place || OWN.test(f.key || '')) for (const w of wants) { const x = list.find(o => u.norm(o.label) === u.norm(w)); if (x) return [x, null]; }
      else { const hit = u.pick(list, wants); return hit ? [hit, null] : null; }
      if (place) for (const w of wants) { const same = list.filter(x => samePlace(w, x.label)); if (same.length === 1) return [same[0], w]; }
      return null;
    };
    const was = typed ? f.el.value : '';
    u.click(f.el); await u.waitFor(() => optionsIn(host).length, typed ? 600 : 1500);
    let hit = match();
    const tries = place ? [...wants, ...wants.filter(w => w.includes(',')).map(w => w.split(',')[0])] : wants;
    for (const q of typed && !hit ? [...new Set(tries)] : []) { u.setValue(f.el, q, false); hit = await u.waitFor(match, place ? 4000 : 2500); if (hit) break; }
    if (!hit) { if (typed && f.el.value !== was) u.setValue(f.el, was, false); u.press(f.el, 'Escape'); return false; }
    u.click(hit[0].el); await u.sleep(150);
    if (hit[1]) picked.set(f.el, { shown: f.el.value, wanted: hit[1] });
    return true;
  };

  CrewFill.register({
    name: 'smartrecruiters',
    match: (loc, doc) => /(^|\.)smartrecruiters\.com$/.test(loc.hostname) && /oneclick-ui/.test(loc.pathname) || !!doc.querySelector('oc-oneclick-form, oc-app-root, sr-screening-questions-form'),
    step: doc => deep(doc, 'oc-personal-information').length ? 'My Information' : deep(doc, 'sr-screening-questions-form').length ? 'Screening questions' : 'single',
    fields: fieldsIn,
    fill: async (f, value, u) => f.type === 'combobox' ? fillList(f, value, u) : undefined,
    read: f => {
      if (f.type === 'file') {
        if (f.el.files && f.el.files.length) return f.el.files[0].name;
        const box = f.key === 'resume' ? up(f.host, '[data-test="resume-upload-container"]') : null; if (!box) return '';
        const hit = deep(box, 'spl-upload, a, span, p').map(e => clean(e.getAttribute('filename') || e.textContent)).find(t => /^[^,]{1,120}\.(?:pdf|docx?|rtf|txt|odt)$/i.test(t)); return hit || '';
      }
      if (f.type !== 'combobox') return undefined;
      if (f.el.tagName === 'INPUT') {
        if (f.many) return deep(f.host.shadowRoot || f.host, 'spl-chip, spl-tag, [class*="chip"]').map(e => clean(e.getAttribute('label') || e.textContent)).filter(Boolean).join(', ') || f.el.value;
        const p = picked.get(f.el); return p && p.shown === f.el.value ? p.wanted : f.el.value;
      }
      const v = f.host.getAttribute('value') || f.host.value, o = v && [...f.host.querySelectorAll('spl-select-option')].find(x => x.getAttribute('value') === String(v));
      return o ? clean(o.getAttribute('label') || o.textContent) : '';
    },
    rows,
    // New rows open at the top, so they are only added while none has been saved yet. Each row's own Save is left to a person.
    addRow: async (section, u) => {
      if (rows(section, document).some(r => !editing(r))) return false;
      const box = deep(document, `[data-test="add-${section}"]`)[0], b = box && inner(box, 'button'); if (!b) return false;
      u.click(b); return true;
    },
    blockers: doc => deep(doc, 'iframe').some(i => /captcha-delivery|recaptcha\/api2\/bframe|hcaptcha|turnstile/.test(i.src) && shown(i) && i.getBoundingClientRect().height > 60) ? ['captcha'] : [],
    errors: doc => {
      const out = deep(doc, '.c-spl-form-field-error, [data-test="validation-summary-message"]').filter(shown).map(e => ({ label: labelOf(up(e, HOSTS) || e), message: clean(e.textContent) })).filter(x => x.message);
      for (const s of ['experience', 'education']) { const n = rows(s, doc).filter(editing).length; if (n) out.push({ label: s, message: `${n} open row(s): press Save on each one before Next` }); }
      return out;
    },
  });
})();
