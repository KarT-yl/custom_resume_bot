/* Oracle Recruiting Cloud (*.oraclecloud.com/hcmUI/CandidateExperience and company domains that show it). See research/other-portals.md. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const txt = el => {
    if (!el) return '';
    const c = el.cloneNode(true); all(c, '[aria-hidden=true], button, input, select, textarea, svg, script, style').forEach(x => x.remove());
    return (c.textContent || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim();
  };
  // Every control carries its field name: name="lastName", id="lastName-12".
  const MAIN = {
    firstName: 'first_name', lastName: 'last_name', knownAs: 'preferred_name', email: 'email', 'primary-email': 'email', phoneNumber: 'phone',
    addressLine1: 'address1', addressLine2: 'address2', city: 'city', postalCode: 'postal_code', country: 'country',
  };
  const ROW = {
    employerName: 'company', jobTitle: 'job_title', startDate: 'start', endDate: 'end', currentJobFlag: 'current', responsibilities: 'description',
    educationalEstablishment: 'school', major: 'field_of_study', contentItemId: 'degree', gpa: 'gpa', averageGrade: 'gpa',
  };
  const nameOf = el => (el.getAttribute('name') || el.id || '').replace(/^(?:month|day|year)-/, '').replace(/-\d+(?:\|input)?$/, '');

  // One row form is open at a time, and it only counts after its own Save, which a person presses.
  const FORM = '.timeline-form-content, .timeline-form-dialog__content, .standard-apply-flow-timeline-form';
  const openForm = doc => all(doc, FORM).filter(shown).find((f, i, a) => !a.some(o => o !== f && o.contains(f)));
  const sectionOf = form => !form ? null : form.querySelector('[name=educationalEstablishment],[name=major],[name=graduatedFlag],[id^=educationalEstablishment],[id^=major]') ? 'education'
    : form.querySelector('[name=employerName],[name=jobTitle],[name=currentJobFlag],[id^=employerName],[id^=jobTitle]') ? 'experience' : 'other';
  const tiles = (section, doc) => all(doc, '.beautiful-timeline-item').filter(t => (section === 'education' ? /--educations?__/ : /--experiences?__/).test(t.className));
  const mark = section => 'crewfill' + section;
  const opened = (section, doc) => +(doc.documentElement.dataset[mark(section)] || 0);
  // Saved rows that this tool did not open came from a resume or an old profile. Their order is unknown, so nothing is added to them.
  const foreign = (section, doc) => {
    const saved = tiles(section, doc).length, open = sectionOf(openForm(doc)) === section ? 1 : 0;
    return saved > 0 && saved + open !== opened(section, doc) && saved !== opened(section, doc);
  };

  const MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split(' ');
  const monthNo = v => { const t = String(v || '').trim().toLowerCase(); const i = MONTHS.indexOf(t.slice(0, 3)); return i >= 0 ? i + 1 : /^\d{1,2}$/.test(t) ? +t : 0; };
  const datePart = (row, part) => row.querySelector(`[id^="${part}-"]:is(input,select)`) || row.querySelector(`.datepicker-row__input--${part} :is(input,select)`);
  const two = n => String(n).padStart(2, '0');

  const required = (box, el) => (el && (el.getAttribute('aria-required') === 'true' || el.required)) || !!box.querySelector('.input-row__label--required, .cx-select__label--required, .apply-flow-input-checkbox__label--required');
  const labelFor = (box, el) => {
    const l = box.querySelector('.input-row__label, .apply-flow-input-checkbox__label'); if (txt(l)) return txt(l);
    const by = el && el.getAttribute('aria-labelledby');
    if (by) { const t = by.split(/\s+/).map(i => txt(el.ownerDocument.getElementById(i))).filter(Boolean).join(' '); if (t) return t; }
    return (el && (el.getAttribute('aria-label') || el.placeholder)) || box.getAttribute('aria-label') || '';
  };

  // Phone codes read "+1 (United States)" or "United States (+1)" depending on the employer: compare by country name.
  const land = t => String(t || '').replace(/\(?\+\d[\d\s-]*\)?/g, ' ').replace(/[()]/g, ' ').replace(/\s+/g, ' ').trim();
  const GEO = '.geo-hierarchy-form-element';
  const listOf = el => { const b = el.ownerDocument.getElementById(el.getAttribute('aria-controls') || '-'); return b ? all(b, '[role=option],[role=gridcell]').filter(shown) : []; };

  const fieldsIn = doc => {
    const flow = doc.querySelector('.apply-flow') || doc.body, out = [], form = openForm(doc), section = sectionOf(form);
    const push = f => {
      if (form && form.contains(f.el)) {
        const raw = nameOf(f.probe || f.el);
        if (section === 'other') { f.label = 'New entry: ' + f.label; f.key = null; }
        else { f.section = section; f.key = ROW[raw] || null; f.row = foreign(section, doc) ? 999 : Math.max(0, opened(section, doc) - 1); }
      } else if (f.key === undefined) f.key = MAIN[nameOf(f.probe || f.el)] || null;
      delete f.probe; out.push(f);
    };
    for (const box of all(flow, '.input-row')) {
      // "honey-pot" is a hidden trap for robots.
      if (box.parentElement.closest('.input-row') || box.classList.contains('input-row--invisible') || box.querySelector('[name^="honey-pot"]') || !shown(box)) continue;
      const phone = box.querySelector('.phone-row');
      if (box.classList.contains('datepicker-row') || box.querySelector('.datepicker-row__input')) {
        const probe = datePart(box, 'month') || datePart(box, 'year') || box.querySelector('input,select'); if (!probe) continue;
        push({ type: 'date', el: box, probe, label: labelFor(box, probe), required: required(box, probe) }); continue;
      }
      if (phone) {
        const code = phone.querySelector('.phone-row__prefix input, input[role=combobox]'), num = all(phone, 'input').find(i => i !== code);
        if (code) push({ key: 'phone_country', type: 'combobox', el: code, label: 'Phone country code', required: false });
        if (num) push({ key: 'phone', type: 'text', el: num, label: labelFor(box, num) || 'Phone number', required: required(box, num) });
        continue;
      }
      const pills = box.querySelector('.cx-select-pills-container');
      if (pills) {
        push({ type: pills.getAttribute('role') === 'radiogroup' ? 'radio' : 'checkboxes', el: pills, probe: box.querySelector('[name]') || pills, label: labelFor(box, pills) || pills.getAttribute('aria-label') || '',
          required: required(box, pills), options: all(pills, '.cx-select-pill-section').map(b => ({ el: b, label: txt(b.querySelector('.cx-select-pill-name') || b) })) }); continue;
      }
      const radios = all(box, 'input[type=radio]');
      if (radios.length) {
        push({ type: 'radio', el: box, probe: radios[0], label: labelFor(box, box), required: required(box, box) || radios.some(r => r.required),
          options: radios.map(r => ({ el: r, label: txt(box.querySelector(`label[for="${CSS.escape(r.id)}"]`)) || r.value })) }); continue;
      }
      const checks = all(box, 'input[type=checkbox]'), check = checks[0];
      if (checks.length > 1) {
        push({ type: 'checkboxes', el: box, probe: check, label: labelFor(box, box), required: required(box, box), options: checks.map(c => ({ el: c, label: txt(c.labels && c.labels[0]) || c.getAttribute('aria-label') || c.value })) }); continue;
      }
      if (check) { push({ type: 'checkbox', el: check, label: labelFor(box, check) || txt(box), required: required(box, check) || check.id === 'legal-disclaimer-checkbox' }); continue; }
      const el = all(box, 'input:not([type=hidden]):not([type=file]), textarea:not([aria-hidden=true]), select').find(i => shown(i) && !i.readOnly && !i.disabled); if (!el) continue;
      push({ type: el.tagName === 'TEXTAREA' ? 'textarea' : el.tagName === 'SELECT' ? 'select' : el.getAttribute('role') === 'combobox' ? 'combobox' : 'text', el, label: labelFor(box, el), required: required(box, el) });
    }
    for (const el of all(flow, 'input[type=file]')) {
      const block = el.closest('.apply-flow-block, .file-form-element, li') || el.parentElement; if (!shown(block)) continue;
      const title = [txt(block.querySelector('.apply-flow-block__title')), txt(block.querySelector('.file-form-element__label'))].filter(Boolean).join(': ');
      const about = `${el.id} ${el.name} ${el.className} ${title}`;
      out.push({ key: /cover.?letter/i.test(about) ? 'cover_letter' : /resume|cv\b/i.test(about) ? 'resume' : null, type: 'file', el, label: /awli|import/.test(el.className) ? 'Resume to prefill the form' : title || 'File', required: !!block.querySelector('[class*="required-star"]') && !/awli|import/.test(el.className) });
    }
    return out;
  };

  const choose = async (el, wanted, u) => { // one month, day or year list
    if (el.tagName === 'SELECT') { const o = u.pick([...el.options].filter(x => x.value), wanted); if (!o) return false; u.setValue(el, o.value); return true; }
    if (el.getAttribute('role') !== 'combobox') { u.setValue(el, wanted[0]); return true; }
    const list = () => listOf(el);
    u.click(el); await u.waitFor(() => list().length, 900);
    let o = u.pick(list(), wanted);
    if (!o) { u.setValue(el, wanted[0], false); o = await u.waitFor(() => u.pick(list(), wanted), 1500); }
    if (!o) { u.setValue(el, '', false); u.press(el, 'Escape'); return false; }
    u.click(o); await u.sleep(80); return true;
  };

  CrewFill.register({
    name: 'oracle',
    match: (loc, doc) => !!doc.querySelector('.apply-flow') || (/\/hcmUI\/CandidateExperience\//i.test(loc.pathname) && /\/apply(?:\/|$)/.test(loc.pathname)),
    step: doc => [...new Set(all(doc, '.apply-flow-block__title, .quick-apply-flow-block-title').filter(shown).map(txt).filter(Boolean))].join(' + ')
      || (doc.querySelector('.email-verification') ? 'Email and terms' : 'single'),
    fields: fieldsIn,
    fill: async (f, value, u) => {
      // Suggestion boxes also take free text. A company or school must be the exact words, never the nearest suggestion.
      // Picking an address suggestion would overwrite the city and ZIP, so the address stays as typed.
      if (f.type === 'combobox' && (f.key === 'address1' || f.el.classList.contains('cx-select-input--auto-suggest'))) {
        const want = String([].concat(value)[0]);
        u.click(f.el); u.setValue(f.el, want, false); if (f.key !== 'address1') await u.waitFor(() => listOf(f.el).length, 1200);
        const hit = f.key !== 'address1' && listOf(f.el).find(o => u.norm(o.textContent) === u.norm(want)); if (hit) u.click(hit); else { u.press(f.el, 'Escape'); f.el.blur(); }
        await u.sleep(300); return true; // reading the box back shows whether the text was kept
      }
      if (f.type === 'combobox') {
        const wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean), was = f.el.value, geo = f.el.closest(GEO);
        const opts = () => listOf(f.el).map(el => ({ el, label: f.key === 'phone_country' ? land(el.textContent) : txt(el) }));
        // "Austin" alone could be in several states. A longer item is only taken once another address box has narrowed the list.
        const narrowed = !geo || all(f.el.ownerDocument, GEO + ' input').some(i => i !== f.el && i.value) || /postal|zip/i.test(nameOf(f.el) + f.label);
        const find = () => { const o = u.pick(opts(), wants); return o && (narrowed || !o.label.includes(',')) ? o : null; };
        u.click(f.el); await u.waitFor(() => listOf(f.el).length, 1500);
        let hit = find();
        for (const w of hit ? [] : wants) { u.setValue(f.el, w, false); hit = await u.waitFor(find, 3000); if (hit) break; }
        if (!hit) { if (f.el.value !== was) u.setValue(f.el, was, false); u.press(f.el, 'Escape'); return false; }
        await u.sleep(250); hit = find() || hit; // a late answer can draw the list again
        u.click(hit.el); await u.sleep(150); return true;
      }
      if (f.type !== 'date') return undefined;
      const [y, m, d] = String([].concat(value)[0]).split('-'), day = datePart(f.el, 'day'), month = datePart(f.el, 'month'), year = datePart(f.el, 'year');
      if (!y || (month && !m) || (day && !d)) return false; // a missing day is not made up
      if (month) { const full = new Date(2000, m - 1, 1).toLocaleString('en-US', { month: 'long' }); if (!await choose(month, [full, full.slice(0, 3), String(+m), two(+m)], u)) return false; }
      if (day && !await choose(day, [String(+d), two(+d)], u)) return false;
      return year ? choose(year, [y], u) : true;
    },
    read: f => {
      if (f.type === 'file') { const m = ((f.el.closest('.apply-flow-block, .file-form-element, li') || f.el.parentElement).textContent || '').match(/[^\s/\\][^/\\\n]*?\.(?:pdf|docx?|rtf|txt|odt)\b/i); return (f.el.files && f.el.files[0] && f.el.files[0].name) || (m && !/^\.|,/.test(m[0]) ? m[0].trim() : ''); }
      if (f.key === 'phone_country') return land(f.el.value);
      if (f.type !== 'date') return undefined;
      const get = p => { const e = datePart(f.el, p); return e ? (e.tagName === 'SELECT' ? e.value && e.options[e.selectedIndex].text : e.value) : null; };
      const y = get('year'), m = get('month'), d = get('day'); if (!y || m === '' || d === '') return '';
      return [y, m === null ? null : two(monthNo(m)), d === null ? null : two(+d)].filter(Boolean).join('-');
    },
    rows: (section, doc) => { const f = openForm(doc); return [...tiles(section, doc), ...(sectionOf(f) === section ? [f] : [])]; },
    addRow: async (section, u) => {
      if (openForm(document) || tiles(section, document).length !== opened(section, document)) return false;
      const b = document.getElementById(`timeline-add-${section}-button`); if (!b || b.disabled || !u.visible(b)) return false;
      u.click(b); if (!await u.waitFor(() => sectionOf(openForm(document)) === section, 3000)) return false;
      document.documentElement.dataset[mark(section)] = opened(section, document) + 1; return true;
    },
    blockers: doc => {
      const out = [];
      if (all(doc, 'iframe[src*="captcha"], iframe[src*="turnstile"]').some(i => shown(i) && i.getBoundingClientRect().height > 60)) out.push('captcha');
      if (all(doc, '.apply-flow-pin-code-required, .pin-code-input__input, pin-form-element, [class*="pin-verification"]').some(shown)) out.push('code');
      if (all(doc, 'input[type=password]').some(shown)) out.push('signin');
      return out;
    },
    errors: doc => {
      const out = all(doc, '.input-row__validation').filter(shown).map(e => ({ label: txt((e.closest('.input-row') || e).querySelector('.input-row__label')), message: txt(e) })).filter(x => x.message);
      const section = sectionOf(openForm(doc));
      if (section && section !== 'other') out.push(foreign(section, doc)
        ? { label: section, message: 'Rows from a resume or old profile are already here, so this open row was left alone. Check them by hand.' }
        : { label: section, message: 'This row is filled but not saved. Press its own Save, then run again for the next row.' });
      return out;
    },
  });
})();
