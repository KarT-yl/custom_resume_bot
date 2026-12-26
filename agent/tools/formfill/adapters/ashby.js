/* Ashby (jobs.ashbyhq.com, and the same page inside a company site's iframe). See research/ashby.md. */
(() => {
  'use strict';
  const C = 'ashby-application-form-';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const txt = el => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const flat = s => String(s == null ? '' : s).toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const shown = el => {
    if (!el || !el.isConnected || !el.getClientRects().length) return false;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.opacity === '0') return false; }
    return true;
  };

  // Employers relabel Ashby's built-in fields (Zapier's "Name" field is "Preferred First Name"),
  // so a built-in path only counts when the question still asks for the same thing.
  const SYSTEM = {
    _systemfield_name: ['full_name', /^(?:(?:your|full|legal) )*name$/],
    _systemfield_email: ['email', /e ?mail/],
    _systemfield_resume: ['resume', /resume|cv|curriculum/],
    _systemfield_location: ['location', /^(?:(?:your|current|candidate) )*location$|^where are you (?:currently )?(?:located|based)$/],
    _systemfield_eeoc_gender: ['gender', /gender|sex/],
    _systemfield_eeoc_race: ['race', /race|ethnic/],
    _systemfield_eeoc_veteran_status: ['veteran', /veteran/],
    _systemfield_eeoc_disability_status: ['disability', /disab/],
  };
  const keyOf = (path, label) => { const s = SYSTEM[path]; return s && s[1].test(flat(label)) ? s[0] : null; };

  const choice = i => ({ el: i, label: txt((i.labels && i.labels[0]) || i.closest('label')) || i.value });
  const EDU = [['school', '-school'], ['degree', '-degree'], ['field_of_study', '-major'], ['start', '-startDate'], ['end', '-endDate'], ['current', '-isCurrent']];

  const eduRows = doc => {
    const out = [];
    for (const e of all(doc, '[data-field-path]')) {
      if (!e.querySelector('label[for$="-school"]')) continue;
      const rows = all(e, `.${C}input-education-entry`);
      out.push(...(rows.length ? rows : [e]));
    }
    return out;
  };

  // Ids repeat across education rows, so everything is looked up inside its own row.
  const eduFields = (row, index, required) => EDU.map(([key, end]) => {
    const lab = row.querySelector(`label[for$="${end}"]`); if (!lab) return null;
    const box = lab.parentElement;
    const base = { key, label: txt(lab), required: key === 'school' && required, section: 'education', row: index };
    if (key === 'school') { const el = box.querySelector('[role=combobox]'); return el && { ...base, type: 'combobox', el }; }
    if (key === 'current') { const el = row.querySelector('input[type=checkbox]'); return el && { ...base, type: 'checkbox', el }; }
    if (key === 'start' || key === 'end') return box.querySelectorAll('select').length === 2 ? { ...base, type: 'date', el: box } : null;
    const el = box.querySelector('input'); return el && { ...base, type: 'text', el };
  }).filter(Boolean);

  const entryFields = (e, rows) => {
    const path = e.dataset.fieldPath, title = e.querySelector(`.${C}question-title`), label = txt(title);
    const required = /_required_/.test(title ? title.className : '') || !!e.querySelector('[required]');
    const f = { key: keyOf(path, label), label, required, help: txt(e.querySelector(`.${C}question-description`)) || undefined };
    const mine = rows.filter(r => e.contains(r));
    if (mine.length) return mine.flatMap(r => eduFields(r, rows.indexOf(r), required));

    const out = [], tel = e.querySelector('input[type=tel]');
    if (tel) {
      out.push({ ...f, type: 'text', el: tel });
      // Text-message consent sits inside the phone question with no question container of its own.
      const groups = new Map();
      for (const r of all(e, 'input[type=radio]')) groups.set(r.name, [...(groups.get(r.name) || []), r]);
      for (const [name, radios] of groups) out.push({
        key: null, type: 'radio', required: false, el: radios[0].closest('label').parentElement, options: radios.map(choice),
        label: /whats/i.test(name) ? 'Consent to WhatsApp messages' : 'Consent to text messages (SMS)',
        help: txt(e.querySelector(`.${C}texting-consent-description`)).slice(0, 400) || undefined,
      });
      return out;
    }
    // Yes/No is a pair of buttons. The hidden checkbox beside them is false for both "No" and "unanswered": never use it.
    const yesno = e.querySelector(`.${C}input-yesno`) || (e.querySelector('button[data-option]') || {}).parentElement;
    if (yesno) return [{ ...f, type: 'radio', el: yesno, options: all(yesno, 'button[data-option]').map(el => ({ el, label: txt(el) })) }];
    const box = e.querySelector('[role=combobox]'); if (box) return [{ ...f, type: 'combobox', el: box }];
    const radios = all(e, 'input[type=radio]'); if (radios.length) return [{ ...f, type: 'radio', el: e.querySelector('fieldset') || e, options: radios.map(choice) }];
    const checks = all(e, 'input[type=checkbox]'); if (checks.length) return [{ ...f, type: 'checkboxes', el: e.querySelector('fieldset') || e, options: checks.map(choice) }];
    const file = e.querySelector('input[type=file]'); if (file) return [{ ...f, type: 'file', el: file }];
    const date = e.querySelector(`.${C}input-date, .react-datepicker__input-container input`); if (date) return [{ ...f, type: 'date', el: date }];
    const area = e.querySelector('textarea, [contenteditable=true]'); if (area) return [{ ...f, type: 'textarea', el: area }];
    const sel = e.querySelector('select'); if (sel) return [{ ...f, type: 'select', el: sel }];
    const input = e.querySelector('input:not([type=hidden])'); if (input) return [{ ...f, type: 'text', el: input }];
    return [];
  };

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

  // Places: "Austin, TX" and "Austin, Texas, United States" are the same place. City must match exactly, the rest must
  // agree, and two matches mean no pick.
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

  const popupOf = el => { const id = el.getAttribute('aria-controls'); return id ? el.ownerDocument.getElementById(id) : null; };
  const optionsIn = pop => all(pop, '[role=option]');
  const settled = el => {
    const pop = popupOf(el); if (!pop || pop.querySelector('[data-loading]')) return null;
    return optionsIn(pop).length || pop.querySelector('[data-empty]') ? pop : null;
  };
  // Leaving the box makes Ashby throw away typed text that was not picked, so this never blurs while searching.
  const typeInto = (el, value) => {
    el.focus({ preventScroll: true });
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, value);
    el.dispatchEvent(new InputEvent('input', { bubbles: true, data: value, inputType: 'insertText' }));
  };
  const leave = el => { el.dispatchEvent(new FocusEvent('focusout', { bubbles: true })); el.blur(); };
  const picked = new WeakMap(); // box -> { shown, wanted } when the option is the same place in other words

  const fillCombo = async (f, value, u) => {
    const el = f.el, wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean);
    const isSelect = !!el.closest('fieldset'), isPlace = !isSelect && f.key !== 'school';
    const nameIn = o => o.querySelector('[class*="SchoolResultName"]') || o;
    const choose = async (o, wanted) => {
      const name = txt(nameIn(o)); u.click(o);
      const ok = () => el.getAttribute('aria-expanded') !== 'true' && flat(el.value) === flat(name);
      if (!await u.waitFor(ok, 2500)) return false;
      leave(el); await u.sleep(60); if (!ok()) return false; // a real pick survives leaving the box
      if (wanted !== undefined && flat(wanted) !== flat(name)) picked.set(el, { shown: el.value, wanted });
      return true;
    };
    const search = async q => { typeInto(el, q); await u.sleep(60); return u.waitFor(() => settled(el), 6000); };

    if (isSelect) { // more than 8 choices: the arrow button opens the whole list, no typing needed
      const arrow = el.parentElement.querySelector('button');
      if (!popupOf(el) && arrow) u.click(arrow);
      const pop = await u.waitFor(() => settled(el), 1500), o = pop && u.pick(optionsIn(pop), value);
      if (o) return choose(o);
    } else {
      const cities = isPlace ? wants.filter(w => w.includes(',')).map(w => w.split(',')[0].trim()) : [];
      for (const q of [...new Set([...wants.slice(0, 3), ...cities])]) {
        const pop = await search(q); if (!pop) continue;
        const names = optionsIn(pop).map(nameIn), hit = isPlace ? pickPlace(names, wants) : [u.pick(names, wants)];
        if (hit && hit[0]) return choose(hit[0].closest('[role=option]'), hit[1]);
      }
    }
    u.press(el, 'Escape'); leave(el); return false;
  };

  const ymd = v => {
    let m = /^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?/.exec(v); if (m) return [m[1], m[2], m[3]];
    m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(v); if (m) return [m[3], m[1], m[2]];
    m = /^(\d{1,2})\/(\d{4})$/.exec(v); return m ? [m[2], m[1]] : null;
  };
  const two = n => String(+n).padStart(2, '0');
  const choosePart = (sel, value) => {
    if (![...sel.options].some(o => o.value === value)) return false;
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(sel, value);
    sel.dispatchEvent(new Event('change', { bubbles: true })); return true;
  };
  const fillDate = async (f, value, u) => {
    const d = ymd(String([].concat(value)[0]).trim()); if (!d) return false;
    if (f.section) { // month and year lists; the year first, because it limits the months
      for (let turn = 0; turn < 2; turn++) {
        const [month, year] = all(f.el, 'select');
        if (!choosePart(year, String(+d[0]))) return false; await u.sleep(60);
        if (!choosePart(month, String(+d[1]))) return false; await u.sleep(60);
        const now = all(f.el, 'select'); if (+now[0].value === +d[1] && +now[1].value === +d[0]) return true;
      }
      return false;
    }
    if (!d[2]) return false; // this picker needs a full day
    // Escape closes the calendar and makes the box show the stored date. Enter would toggle the date off again.
    typeInto(f.el, `${two(d[1])}/${two(d[2])}/${d[0]}`); await u.sleep(60);
    u.press(f.el, 'Escape'); leave(f.el); return true;
  };

  CrewFill.register({
    name: 'ashby',
    // The markup is Ashby's own on every host, and is missing on the Overview tab, where there is nothing to fill.
    match: (loc, doc) => !!doc.querySelector(`.${C}container [data-field-path], [data-field-path][data-field-entry-id]`),
    step: () => 'single',
    fields: doc => {
      const rows = eduRows(doc);
      return tellApart(all(doc, '[data-field-path]').filter(shown).flatMap(e => entryFields(e, rows)));
    },
    fill: async (f, value, u) => {
      // "Autofill from resume" rebuilds the whole form when it finishes.
      const parsing = () => shown(document.querySelector(`.${C}autofill-input-pending-layer:not([data-state="hidden"])`));
      if (parsing()) { await u.waitFor(() => !parsing(), 20000); if (!f.el.isConnected) return false; }
      if (f.type === 'combobox') return fillCombo(f, value, u);
      if (f.type === 'date') return fillDate(f, value, u);
      return undefined;
    },
    read: f => {
      if (f.type === 'combobox') {
        if (f.el.getAttribute('aria-expanded') === 'true') return ''; // still searching: nothing is chosen yet
        const p = picked.get(f.el); return p && p.shown === f.el.value ? p.wanted : f.el.value;
      }
      if (f.type === 'date' && f.section) { const [m, y] = all(f.el, 'select'); return m.value && y.value ? `${y.value}-${two(m.value)}` : ''; }
      if (f.type === 'file') return all(f.el.closest('[data-field-path]'), `.${C}input-file-item-name`).map(txt).join(', ');
      return undefined;
    },
    rows: (section, doc) => section === 'education' ? eduRows(doc) : [],
    addRow: async (section, u) => {
      const b = section === 'education' && document.querySelector(`button.${C}input-education-add`);
      if (!b || b.disabled) return false;
      const n = eduRows(document).length; u.click(b);
      return !!await u.waitFor(() => eduRows(document).length > n, 2000);
    },
    // Every page loads an invisible reCAPTCHA badge. Only an open picture challenge needs a person.
    blockers: doc => all(doc, 'iframe[src*="recaptcha"], iframe[src*="hcaptcha"], iframe[src*="turnstile"]').some(i => {
      const r = i.getBoundingClientRect();
      return !i.closest('.grecaptcha-badge') && r.width > 100 && r.height > 60 && r.bottom > -500 && shown(i);
    }) ? ['captcha'] : [],
    errors: doc => {
      const out = [];
      for (const li of all(doc, `.${C}container [role=alert] li`)) {
        const b = li.querySelector('button'), label = txt(b);
        out.push({ label, message: b ? txt(li).slice(0, -label.length).replace(/:\s*$/, '') : txt(li) });
      }
      for (const e of all(doc, '[data-field-path] [class*="_validationError_"]')) out.push({ label: txt(e.closest('[data-field-path]').querySelector(`.${C}question-title`)), message: txt(e) });
      for (const e of all(doc, `.${C}failure-container, .${C}blocked-application-container`)) out.push({ label: '', message: txt(e) });
      return out.filter(x => x.message);
    },
  });
})();
