/* Crew Fill: Workday (*.myworkdayjobs.com, *.myworkdaysite.com, and company pages that embed the same apply flow).
   Field names and widget behaviour: research/workday.md. "new" = apply flow read 2026-12-25 (version 2026.50.40),
   "old" = the naming used until about 2024, kept because nothing is lost by still accepting it. */
(() => {
  'use strict';
  const id = (name, op = '') => `[data-automation-id${op}="${name}"]`;
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const auto = el => (el && el.getAttribute('data-automation-id')) || '';
  const text = el => el ? (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const clean = s => String(s || '').replace(/\s+/g, ' ').replace(/[\s*]+$/, '').trim();
  const shown = el => {
    if (!el || !el.isConnected) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
  };
  const wants = v => [].concat(v).map(x => x === true ? 'Yes' : x === false ? 'No' : String(x == null ? '' : x).trim()).filter(Boolean);

  // ---- names. Compared in lower case, without the formField- prefix. New name first, then the old ones.
  const KEYS = {
    source: 'source', sourceprompt: 'source', sourcedropdown: 'source',
    country: 'country', countrydropdown: 'country',
    'legalname--firstname': 'first_name', legalnamesection_firstname: 'first_name',
    'legalname--lastname': 'last_name', legalnamesection_lastname: 'last_name',
    'preferredname--firstname': 'preferred_name', preferrednamesection_firstname: 'preferred_name',
    addressline1: 'address1', addresssection_addressline1: 'address1',
    addressline2: 'address2', addresssection_addressline2: 'address2',
    city: 'city', addresssection_city: 'city',
    countryregion: 'state', addresssection_countryregion: 'state',
    postalcode: 'postal_code', addresssection_postalcode: 'postal_code',
    emailaddress: 'email', email: 'email',
    phonetype: 'phone_type', 'phone-device-type': 'phone_type',
    countryphonecode: 'phone_country', 'country-phone-code': 'phone_country',
    phonenumber: 'phone', 'phone-number': 'phone',
    linkedinaccount: 'linkedin', linkedinquestion: 'linkedin',
    gender: 'gender', genderdropdown: 'gender',
    ethnicity: 'race', ethnicitymulti: 'race', ethnicitydropdown: 'race',
    hispanicorlatino: 'hispanic', veteranstatus: 'veteran', disabilitystatus: 'disability',
    'selfidentifieddisabilitydata--name': 'full_name',
  };
  const ROW_KEYS = {
    experience: { jobtitle: 'job_title', companyname: 'company', company: 'company', location: 'job_location', startdate: 'start', enddate: 'end',
      currentlyworkhere: 'current', roledescription: 'description', description: 'description' },
    education: { school: 'school', schoolname: 'school', schoolitem: 'school', degree: 'degree', fieldofstudy: 'field_of_study', 'field-of-study': 'field_of_study',
      gradeaverage: 'gpa', gpa: 'gpa', firstyearattended: 'start', lastyearattended: 'end' },
  };
  // prefix: "workExperience-7--jobTitle" (new ids) and "workExperience-1" (old panels). head: employers rename section headings.
  const SECTIONS = {
    experience: { prefix: /^workExperience-[^-]+/i, head: /experience|employment|work history/i, old: 'workExperienceSection' },
    education: { prefix: /^education-[^-]+/i, head: /education|academic/i, old: 'educationSection' },
    languages: { prefix: /^languages?-[^-]+/i, head: /^languages?\b/i, old: 'languageSection' },
    certifications: { prefix: /^certifications?-[^-]+/i, head: /certification|licen[cs]e/i, old: 'certificationSection' },
    websites: { prefix: /^(?:webAddress|websitePanelSet)-[^-]+/i, head: /^websites?\b/i, old: 'websiteSection' },
  };
  const BUTTON = 'button[aria-haspopup="listbox"]';
  const SEARCH = 'input[data-uxi-widget-type="selectinput"], [data-automation-id="multiselectInputContainer"] input, input[data-automation-id="searchBox"]';
  const PART = 'input[data-automation-id^="dateSection"]';
  const TICK = 'input[type="radio"], input[type="checkbox"]';
  const FIELD = id('formField-', '^');

  // ---- reading the page
  const root = doc => doc.querySelector(id('applyFlowPage')) || doc.body;
  const boxes = doc => all(root(doc), FIELD).filter(c => shown(c) && !c.querySelector(FIELD));
  const fkit = c => c.getAttribute('data-fkit-id') || '';
  const control = c => c.querySelector(`${PART}, ${SEARCH}, ${BUTTON}, textarea, input:not([type="hidden"])`);
  const names = c => {
    const x = control(c), out = [auto(c).replace(/^formField-/, ''), fkit(c), x && x.name, x && x.id, auto(x)].filter(Boolean);
    // Names in local script (Japanese, Chinese...) can carry the id of the normal name box, so the container's name decides.
    if (/local2?$/i.test(out[0])) return [out[0].toLowerCase()];
    // "workExperience-7--jobTitle" and "address--city" also count by what follows the first "--".
    return [...new Set(out.flatMap(n => n.includes('--') ? [n, n.replace(/^.*?--/, '')] : [n]).map(n => n.toLowerCase()))];
  };
  const heading = el => {
    const g = el.closest('[role="group"][aria-labelledby]');
    const h = g && el.ownerDocument.getElementById(g.getAttribute('aria-labelledby').split(' ')[0]);
    return clean(text(h));
  };
  const rowOf = c => {
    const x = control(c), ids = [fkit(c), x && x.id].filter(i => i && i.includes('--'));
    const panel = c.closest('[role="group"][aria-labelledby$="-panel"]');
    for (const [section, s] of Object.entries(SECTIONS)) {
      const own = ids.map(i => (i.match(s.prefix) || [])[0]).find(Boolean);
      let old = own ? null : c.parentElement; while (old && !s.prefix.test(auto(old))) old = old.parentElement;
      if (own || old) return { section, el: panel || old || c.parentElement, id: own || auto(old) };
    }
    const title = panel ? heading(c) : '';
    const named = /\d$/.test(title) && Object.entries(SECTIONS).find(([, s]) => s.head.test(title));
    return named ? { section: named[0], el: panel, id: title } : null;
  };
  const boxId = c => [auto(c), fkit(c), (rowOf(c) || {}).id || ''].join('|');
  const options = c => all(c, TICK).map(el => {
    const l = (el.id && all(c, 'label').find(x => x.htmlFor === el.id)) || el.closest('label');
    return { el, label: clean(text(l) || el.getAttribute('aria-label')) };
  });
  const labelOf = c => {
    const ticks = new Set(all(c, TICK).map(t => t.id).filter(Boolean)), group = all(c, TICK).length > 1;
    // Looked up inside the container only: Workday can give two inputs on one page the same id.
    const l = all(c, 'legend, label').find(x => clean(text(x)) && !(group && (ticks.has(x.htmlFor) || x.querySelector(TICK))));
    if (l) return clean(text(l));
    const x = control(c), by = x && x.getAttribute('aria-labelledby');
    const t = by && clean(by.split(/\s+/).map(i => text(c.ownerDocument.getElementById(i))).join(' '));
    // A dropdown's aria-label is "<label> <current value> Required"; with a rich-text question the label part is missing.
    const aria = x && !x.matches(BUTTON) && clean(x.getAttribute('aria-label'));
    return t || aria || clean(text(c.querySelector(id('richText')))) || heading(c);
  };
  const typeOf = c => {
    const ticks = all(c, TICK);
    if (c.querySelector(PART)) return 'date';
    if (c.querySelector(SEARCH)) return /skill/i.test(auto(c) + fkit(c)) ? 'checkboxes' : 'combobox';
    if (c.querySelector(BUTTON)) return 'select';
    if (ticks.some(t => t.type === 'radio')) return 'radio';
    // Disability and race are tick boxes that allow one answer: after a tick Workday disables the others.
    if (ticks.length > 1) return ticks.some(t => t.disabled) || names(c).some(n => ['disability', 'race'].includes(KEYS[n])) ? 'radio' : 'checkboxes';
    if (ticks.length) return 'checkbox';
    if (c.querySelector('textarea')) return 'textarea';
    const i = c.querySelector('input:not([type="hidden"]):not([type="password"]):not([type="file"])');
    return i ? 'text' : null;
  };
  const describe = (c, rows) => {
    const type = typeOf(c); if (!type) return null;
    const label = labelOf(c), r = rowOf(c), ns = names(c);
    const f = { key: ns.map(n => (r ? ROW_KEYS[r.section] || {} : KEYS)[n]).find(Boolean) || null, label, type,
      required: !!c.querySelector('[aria-required="true"], [required]') || /\*\s*$/.test(text(c.querySelector('legend, label'))),
      el: ['text', 'textarea', 'checkbox', 'select', 'combobox'].includes(type) ? control(c) : c, box: c, boxId: boxId(c) };
    if (type === 'select') f.el = c.querySelector(BUTTON);
    if (type === 'date' || (type === 'checkboxes' && !c.querySelector(TICK))) f.el = control(c); // has an id of its own, the box has not
    if (type === 'radio' || (type === 'checkboxes' && c.querySelector(TICK))) f.options = options(c);
    if (r) {
      const list = rows[r.section] = rows[r.section] || [];
      if (!list.includes(r.id)) list.push(r.id);
      // Core keeps answers per row for these two only. Other rows are named in the label, so a required one still gets reported.
      if (ROW_KEYS[r.section]) { f.section = r.section; f.row = list.indexOf(r.id); }
      else f.label = `${r.section} ${list.indexOf(r.id) + 1}: ${label}`;
    }
    // Workday refuses any other date here.
    if (ns.includes('datesignedon')) f.help = "Signature date: Workday accepts only today's date";
    return f;
  };
  const uploads = doc => all(root(doc), 'input[type="file"]').map(el => {
    const c = el.closest(FIELD), own = c ? labelOf(c) : '', generic = /^(?:upload|drop|select|attach)|^$/i.test(own);
    const label = (generic ? heading(el) : own) || (doc.querySelector(id('applyFlowAutoFillPage')) ? 'Resume/CV' : own) || 'File upload';
    // Every upload on Workday shares one automation id, so only the wording says which document it is for.
    const key = c && /^resumeAttachments--/i.test(fkit(c)) ? 'resume' : /cover letter/i.test(label) ? 'cover_letter' : /resume|r\u00e9sum\u00e9|\bcv\b/i.test(label) ? 'resume' : null;
    const near = c || el.parentElement, group = el.closest('[role="group"][aria-labelledby]'), title = group && doc.getElementById(group.getAttribute('aria-labelledby').split(' ')[0]);
    return { key, label, type: 'file', el, required: !!near.querySelector('[aria-required="true"], [required]') || /\*/.test(text(near.querySelector('legend, label')) + text(title)) };
  });
  const loose = doc => all(root(doc), 'input[type="checkbox"]').filter(el => !el.closest(FIELD) && !el.closest('[role="listbox"]') && shown(el.parentElement)).map(el => {
    const l = (el.labels && el.labels[0]) || el.parentElement.parentElement;
    return { key: null, label: clean(text(l)) || auto(el), type: 'checkbox', el, required: el.required || el.getAttribute('aria-required') === 'true' };
  });

  // Workday swaps parts of a field after a change, so always work on what is on the page now.
  const live = f => !f.box || f.box.isConnected ? f.box : boxes(document).find(c => boxId(c) === f.boxId) || f.box;
  const chips = c => all(c, id('selectedItem')).map(text).filter(Boolean);
  const partOf = (c, n) => c.querySelector(`input[data-automation-id^="dateSection${n}"]`);
  const partValue = (c, n) => {
    const el = partOf(c, n); if (!el) return null;
    const now = el.getAttribute('aria-valuenow'); if (now) return Number(now);
    const face = c.querySelector(id(`dateSection${n}-display`)), t = face ? text(face) : el.value;
    return /^\d+$/.test(t) ? Number(t) : 0;
  };
  const parseDate = v => {
    const s = String([].concat(v)[0] || '').trim(); let m;
    if ((m = s.match(/^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?$/))) return { Year: +m[1], Month: +m[2] || 0, Day: +m[3] || 0, raw: s };
    if ((m = s.match(/^(\d{1,2})\/(?:(\d{1,2})\/)?(\d{4})$/))) return { Year: +m[3], Month: +m[1], Day: +m[2] || 0, raw: s };
    return null;
  };
  const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const given = new Map(); // dates this script put in, by field: a box may ask for less than was supplied (year only)
  const holds = (c, d) => ['Month', 'Day', 'Year'].every(n => !partOf(c, n) || partValue(c, n) === d[n]);

  const read = f => {
    const c = live(f);
    if (f.type === 'file') {
      const near = f.el.closest(FIELD) || f.el.closest('[role="group"]') || root(document);
      const failed = i => i.querySelector(id('file-upload-failed'));
      return all(near, id('file-upload-item')).filter(i => !failed(i)).map(i => text(i.querySelector(id('file-upload-item-name'))) || text(i)).join(', ');
    }
    if (!c) return undefined;
    if (f.type === 'text' || f.type === 'textarea') return control(c) ? control(c).value : '';
    if (f.type === 'select') { const b = c.querySelector(BUTTON), t = text(b); return !b || /^select one$/i.test(t) || b.getAttribute('value') === '' ? '' : t; }
    if (f.type === 'combobox') return chips(c).join(', ');
    if (f.type === 'checkbox') return !!(c.querySelector(TICK) || {}).checked;
    if (f.type === 'date') {
      const d = given.get(f.boxId); if (d && holds(c, d)) return d.raw;
      // Month as a word: core compares digits in any order, and 06/2012 must not pass for 02/2016.
      const [m, day, y] = ['Month', 'Day', 'Year'].map(n => partValue(c, n));
      return [m && (MONTHS[m - 1] || m), day, y].filter(Boolean).join(' ');
    }
    if (c.querySelector(SEARCH)) return chips(c);
    const on = options(c).filter(o => o.el.checked).map(o => o.label);
    return f.type === 'radio' ? on[0] || '' : on;
  };

  // ---- popups. They are drawn at the end of <body>, not inside the field.
  // Chosen answers sit in a listbox too (selectedItemList); taking that for the open menu is a common bug.
  const promptList = () => all(document, `${id('activeListContainer')}, [role="listbox"]`)
    .filter(l => shown(l) && !l.closest(id('multiselectInputContainer')) && !l.closest(id('selectedItemList')) && l.querySelector(id('promptOption'))).pop() || null;
  const loading = () => all(document, id('wd-LoadingPanel')).some(shown);
  const rowsIn = list => list ? all(list, id('promptOption')).filter(o => !o.querySelector(id('promptOption'))).map(el => {
    const item = el.closest('[role="option"]') || el, leaf = el.closest('[data-uxi-multiselectlistitem-hassidecharm]');
    return { el, item, label: el.getAttribute('data-automation-label') || text(el), folder: !!leaf && leaf.getAttribute('data-uxi-multiselectlistitem-hassidecharm') === 'true' };
  }).filter(r => r.label && r.item.id !== 'menuItem-' && !/^no items\.?$/i.test(r.label)) : [];
  const signature = () => rowsIn(promptList()).map(r => r.label).join('|');
  const closeMenus = async util => {
    const open = () => promptList() || document.querySelector(`${BUTTON}[aria-expanded="true"]`);
    if (!open()) return;
    util.press(document.activeElement || document.body, 'Escape');
    if (await util.waitFor(() => !open(), 350)) return;
    for (const t of ['mousedown', 'mouseup', 'click']) document.body.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true }));
    if (await util.waitFor(() => !open(), 600)) return;
    const b = document.querySelector(`${BUTTON}[aria-expanded="true"]`); if (b) util.click(b);
    await util.waitFor(() => !open(), 600);
  };
  const best = (labels, list, util, exact) => {
    for (const w of list) {
      const hit = util.pick(labels.map(label => ({ label })), w);
      if (hit && (!exact || util.norm(hit.label) === util.norm(w))) return hit.label;
    }
    return null;
  };

  // ---- text. A text area is only stored on focusout, a text box also redraws itself then.
  const fillText = async (f, value, util) => {
    const el = control(live(f)); let v = String([].concat(value)[0]);
    if (f.key === 'phone' && /^\+/.test(v)) {
      const code = boxes(document).filter(c => names(c).some(n => KEYS[n] === 'phone_country')).flatMap(chips).map(t => (t.match(/\((\+\d+)\)/) || [])[1]).find(Boolean);
      if (code && v.startsWith(code)) v = v.slice(code.length).trim();
    }
    util.setValue(el, v);
    await util.sleep(80);
    return true;
  };

  // ---- dropdown button with a list
  const fillSelect = async (f, value, util) => {
    const button = () => live(f).querySelector(BUTTON);
    // The last question's list is still on the page for a moment while it closes: only ever use this button's own list.
    const lists = () => all(document, '[role="listbox"]').filter(l => shown(l) && !l.closest(FIELD)), before = lists();
    const menu = () => {
      const own = button().getAttribute('aria-controls');
      if (own) return [document.getElementById(own)].find(shown);
      return button().getAttribute('aria-expanded') === 'true' ? lists().filter(l => !before.includes(l)).pop() : null;
    };
    const items = () => all(menu() || document.createElement('i'), '[role="option"]').filter(o => o.getAttribute('aria-disabled') !== 'true' && text(o));
    await closeMenus(util);
    for (let tries = 0; tries < 2 && !items().length; tries++) { util.click(button()); await util.waitFor(() => items().length, 2500); }
    if (!items().length) throw new Error('the list did not open');
    f.options = items().map(o => ({ label: text(o) }));
    const label = best(f.options.map(o => o.label), wants(value), util);
    if (!label) { await closeMenus(util); return false; }
    util.click(items().find(o => text(o) === label));
    await util.waitFor(() => text(button()) === label, 2000);
    await closeMenus(util);
    // Country rebuilds the name and address fields.
    if (f.key === 'country') { let last = ''; await util.waitFor(() => { const now = boxes(document).map(auto).join(); const same = now === last; last = now; return same; }, 1500); await util.sleep(400); }
    return true;
  };

  // ---- search box with choices (school, field of study, skills, how did you hear, phone code)
  const fillPrompt = async (f, value, util) => {
    if (innerWidth <= 576) throw new Error('window too narrow: Workday switches to its phone layout below 577 px');
    // "Example University" must not become "Example University - Downtown": these need the whole name.
    const input = () => live(f).querySelector(SEARCH), exact = f.type === 'checkboxes' || ['school', 'field_of_study'].includes(f.key);
    const has = label => chips(live(f)).some(c => util.norm(c) === util.norm(label));
    const type = t => {
      const el = input(); el.focus({ preventScroll: true });
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, t);
      el.dispatchEvent(new InputEvent('input', { bubbles: true, data: t, inputType: 'insertText' }));
    };
    const settle = async (was, ms) => { // the list for this step: changed or loaded, then still for a moment
      let sawLoad = false, last = null, since = Date.now(); const end = Date.now() + ms, before = chips(live(f)).join('|');
      while (Date.now() < end) {
        if (chips(live(f)).join('|') !== before) return;
        const busy = loading(), now = signature(); sawLoad = sawLoad || busy;
        if (busy || now !== last) { last = now; since = Date.now(); }
        // "No Items." also shows while results are still on their way, so an empty list gets more time.
        if (!busy && (now !== was || sawLoad) && Date.now() - since > (now || sawLoad ? 250 : 2000)) return;
        await util.sleep(50);
      }
    };
    // The list draws only the rows in view, so walk through it before deciding that a match is the only one.
    const walk = async visit => {
      const list = promptList(); if (!list) return;
      const box = [list, ...all(list, '*'), list.parentElement].find(e => e && e.scrollHeight > e.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(e).overflowY));
      if (box && box.scrollTop) { box.scrollTop = 0; await util.sleep(80); }
      for (let i = 0; i < 150; i++) {
        if (visit(rowsIn(promptList())) || !box) return;
        const at = box.scrollTop; box.scrollTop += Math.max(40, box.clientHeight * 0.8); await util.sleep(60);
        if (box.scrollTop === at) return;
      }
    };
    const labels = async () => { const out = new Set(); await walk(rs => { rs.forEach(r => !r.folder && out.add(r.label)); }); return [...out]; };
    const take = async label => {
      let row = null; await walk(rs => (row = rs.find(r => r.label === label && !r.folder))); if (!row) return false;
      util.click(row.el); // the click handler sits just above promptOption; clicking the outer role=option does nothing
      return !!await util.waitFor(() => has(label), 2500);
    };
    const openTop = async () => { const was = signature(); util.click(input()); await settle(was, 5000); return rowsIn(promptList()); };

    const search = async word => {
      const before = chips(live(f)), was = signature();
      type(word); await util.sleep(60);
      util.press(input(), 'Enter'); // searches when Enter is released; Tab and clicking away only close the list
      await settle(was, 8000);
      const added = chips(live(f)).filter(c => !before.includes(c));
      if (added.length) { // a single result is chosen by Workday itself, right or wrong
        if (best(added, f.type === 'checkboxes' ? [word] : wants(value), util, exact)) return true;
        const wrong = all(live(f), id('selectedItem')).find(e => text(e) === added[0]), x = wrong && wrong.querySelector(id('DELETE_charm'));
        if (x) { util.click(x); await util.waitFor(() => !has(added[0]), 1500); }
        if (has(added[0])) throw new Error('Workday chose a wrong entry by itself: remove it');
        return false;
      }
      const found = await labels(), label = best(found, f.type === 'checkboxes' ? [word] : wants(value), util, exact);
      f.options = found.slice(0, 25).map(l => ({ label: l }));
      return label ? take(label) : false;
    };
    const browse = async (top, list) => { // categories, each with its own list
      const folders = top.map(r => r.label).slice(0, 20), where = new Map();
      const enter = async name => {
        const rows = await openTop(), row = rows.find(r => r.folder && r.label === name); if (!row) return [];
        const was = signature(); util.click(row.el); await settle(was, 5000); return labels();
      };
      for (const name of folders) {
        for (const l of await enter(name)) where.set(l, [...(where.get(l) || []), name]);
        if ([...where.keys()].some(l => util.norm(l) === util.norm(list[0]))) break;
      }
      f.options = [...where.keys()].map(l => ({ label: l }));
      const label = best([...where.keys()], list, util, exact); if (!label || where.get(label).length > 1) return false;
      await enter(where.get(label)[0]); return take(label);
    };
    const one = async list => {
      const top = await openTop(), flat = top.length && !top.some(r => r.folder);
      if (flat && Number(top[0].item.getAttribute('aria-setsize') || 999) <= 80) {
        const found = await labels(), label = best(found, list, util, exact); f.options = found.slice(0, 25).map(l => ({ label: l }));
        if (label) return take(label);
      }
      for (const w of list) if (await search(w)) return true;
      return top.some(r => r.folder) ? browse(top, list) : false;
    };

    await closeMenus(util);
    let ok = true;
    if (f.type !== 'checkboxes') ok = await one(wants(value));
    else for (const w of wants(value)) if (!has(w)) ok = await search(w) && ok;
    await closeMenus(util);
    if (input() && input().value) type('');
    return ok;
  };

  // ---- dates. Each part is its own box. The next part must wait until the page shows the last one, or it overwrites it;
  // leaving the group half filled stores nothing and shows "Invalid Date". So: part by part, one focusout at the end.
  const fillDate = async (f, value, util) => {
    const d = parseDate(value), c = () => live(f), parts = ['Month', 'Day', 'Year'].filter(n => partOf(c(), n));
    if (!d || parts.some(n => !d[n])) return false;
    given.set(f.boxId, d);
    const bad = () => all(c(), id('inputAlert')).some(e => /invalid/i.test(text(e)));
    const put = (el, v) => Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, String(v));
    const ways = [
      (el, v) => { put(el, v); el.dispatchEvent(new InputEvent('input', { bubbles: true, data: String(v), inputType: 'insertText' })); },
      (el, v) => { put(el, v - 1); util.press(el, 'ArrowUp'); },
      async (el, v, n) => { for (const ch of String(v).padStart(n === 'Year' ? 4 : 2, '0')) { util.press(el, ch); await util.sleep(30); } },
    ];
    for (let round = 0; round < 2; round++) {
      for (const n of parts) for (const way of ways) {
        if (partValue(c(), n) === d[n]) break;
        const el = partOf(c(), n); el.focus({ preventScroll: true }); await util.sleep(20);
        await way(el, d[n], n); await util.waitFor(() => partValue(c(), n) === d[n], 350); await util.sleep(40);
      }
      const last = partOf(c(), parts[parts.length - 1]);
      last.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: null })); last.blur(); await util.sleep(120);
      if (holds(c(), d) && !bad()) return true;
    }
    // Last resort for month + year: the little calendar, which stores the date itself.
    const icon = c().querySelector(id('dateIcon')); if (parts.includes('Day') || !d.Month || !icon) return true;
    util.click(icon);
    const pick = () => all(document, id('monthPicker')).find(shown), year = () => +(text(pick() && pick().querySelector(id('monthPickerSpinner'))).match(/\d{4}/) || [0])[0];
    if (!await util.waitFor(() => pick() && year(), 1500)) return true;
    for (let i = 0; i < 80 && year() !== d.Year; i++) { const y = year(); util.click(pick().querySelector(`[data-uxi-monthpicker-action="${y > d.Year ? 'prevYear' : 'nextYear'}"], ${id(y > d.Year ? 'monthPickerLeftSpinner' : 'monthPickerRightSpinner')}`)); await util.waitFor(() => year() !== y, 500); }
    const tile = year() === d.Year && all(pick(), id('monthPickerTile'))[d.Month - 1]; if (tile) { util.click(tile); await util.sleep(150); }
    return true;
  };

  // ---- tick boxes. With one answer allowed, the old one has to be cleared before the others can be ticked.
  const fillTicks = async (f, value, util) => {
    const now = () => options(live(f)), names = now().map(o => o.label), one = f.type === 'radio';
    const labels = one ? [best(names, wants(value), util)] : wants(value).map(w => best(names, [w], util));
    if (labels.some(l => !l)) return false;
    const other = one && now().find(o => o.el.checked && o.label !== labels[0]);
    if (other) { util.click(other.el); await util.waitFor(() => !now().some(o => o.el.checked), 1500); }
    for (const label of labels) {
      const mine = () => now().find(o => o.label === label).el; await util.waitFor(() => !mine().disabled, 1500);
      if (!mine().checked) { util.click(mine()); await util.waitFor(() => mine().checked, 800); await util.sleep(50); }
    }
    return true;
  };

  const PAGES = [['applyFlowMyInfoPage', 'My Information'], ['contactInformationPage', 'My Information'], ['applyFlowMyExpPage', 'My Experience'], ['myExperiencePage', 'My Experience'],
    ['applyFlowPrimaryQuestionsPage', 'Application Questions'], ['applyFlowSecondaryQuestionsPage', 'Application Questions 2'], ['applyFlowSupplementaryQuestionsPage', 'Application Questions 3'],
    ['applyFlowVoluntaryDisclosuresPage', 'Voluntary Disclosures'], ['voluntaryDisclosuresPage', 'Voluntary Disclosures'], ['applyFlowSelfIdentifyPage', 'Self Identify'], ['selfIdentificationPage', 'Self Identify'],
    ['applyFlowReviewPage', 'Review'], ['applyFlowAutoFillPage', 'Autofill with Resume'], ['applyFlowMyAvailabilityPage', 'My Availability'], ['takeAssessmentPage', 'Take Assessment'], ['alreadyAppliedPage', 'Already applied']];
  const step = doc => {
    const page = PAGES.find(([n]) => doc.querySelector(id(n))); if (page) return page[1];
    if (doc.querySelector(id('applyFlowLoadingPage'))) return 'Loading';
    const bar = text(doc.querySelector(id('progressBarActiveStep'))).replace(/^.*?\bstep \d+ of \d+\s*/i, '');
    return bar || (doc.querySelector(id('adventureButton')) ? 'Job posting' : 'Unknown');
  };
  const blockers = doc => {
    const on = sel => all(doc, sel).some(shown), out = [];
    if (on(id('createAccountSubmitButton')) || on(id('verifyPassword'))) out.push('create-account');
    else if (on(`${id('signInContent')}, ${id('signInSubmitButton')}, ${id('SignInWithEmailButton')}, input[type="password"]`)) out.push('signin');
    if (on('input[autocomplete="one-time-code"]')) out.push('code');
    if (all(doc, 'iframe[src*="captcha"], iframe[src*="turnstile"], iframe[src*="challenges.cloudflare"], iframe[src*="arkoselabs"]').some(f => shown(f) && f.getBoundingClientRect().height > 60)) out.push('captcha');
    return out;
  };

  CrewFill.register({
    name: 'workday',
    match: (loc, doc) => /(^|\.)(myworkdayjobs(-impl)?|myworkdaysite)\.com$/i.test(loc.hostname) || !!doc.querySelector(`${id('applyFlow', '^')}, ${id('contactInformationPage')}, ${id('myExperiencePage')}`),
    step, blockers, read,
    // The hidden "beecatcher" box (name="website") is a trap for robots. It is outside every formField, so it is never listed.
    fields: doc => {
      if (step(doc) === 'Review' || blockers(doc).some(b => b !== 'captcha')) return [];
      const rows = {};
      const list = [...boxes(doc).filter(c => !c.querySelector('input[type="file"], input[type="password"]')).map(c => describe(c, rows)).filter(Boolean), ...loose(doc)];
      // Uploads first: core tells fields without an id apart by position, and that must not move when a question appears.
      return [...uploads(doc), ...list.sort((a, b) => a.el.compareDocumentPosition(b.el) & 4 ? -1 : 1)];
    },
    fill: async (f, value, util) => {
      if (!f.box) return undefined;
      if (f.type === 'text' || f.type === 'textarea') return fillText(f, value, util);
      if (f.type === 'select') return fillSelect(f, value, util);
      if (f.type === 'date') return fillDate(f, value, util);
      if (live(f).querySelector(SEARCH)) return fillPrompt(f, value, util);
      if (f.type !== 'checkbox' && live(f).querySelector('input[type="checkbox"]')) return fillTicks(f, value, util);
      return undefined;
    },
    rows: (section, doc) => {
      const out = new Map();
      for (const c of boxes(doc)) { const r = rowOf(c); if (r && r.section === section && !out.has(r.id)) out.set(r.id, r.el instanceof Element ? r.el : c.parentElement); }
      return [...out.values()];
    },
    addRow: async (section, util) => {
      const s = SECTIONS[section]; if (!s) return false;
      const adds = all(root(document), 'button').filter(b => shown(b) && !b.disabled && (/^add(-button)?$/i.test(auto(b)) || /^add( another)?$/i.test(text(b))));
      const title = b => {
        const old = b.closest(Object.values(SECTIONS).map(x => id(x.old)).join(',')); if (old) return auto(old) === s.old;
        const g = b.closest('[role="group"][aria-labelledby$="-section"]');
        return s.head.test(g ? heading(b) : (b.getAttribute('aria-label') || '').replace(/^add( another)?\s*/i, ''));
      };
      // Rows already there show which Add button is theirs, whatever the employer called the section.
      const row = CrewFill.adapters.find(a => a.name === 'workday').rows(section, document).pop();
      const mine = row ? adds.filter(b => b.compareDocumentPosition(row) & 2).slice(0, 1) : adds.filter(title);
      if (mine.length !== 1) return false;
      util.click(mine[0]); return true;
    },
    errors: doc => {
      const out = all(root(doc), id('inputAlert')).filter(shown).map(e => ({ label: e.closest(FIELD) ? labelOf(e.closest(FIELD)) : '', message: text(e) }));
      for (const i of all(doc, id('file-upload-failed'))) out.push({ label: 'File upload', message: 'failed: ' + text(i.closest(id('file-upload-item')) || i) });
      if (!out.length) for (const e of all(doc, `${id('errorHeading')}, ${id('errorMessage')}`).filter(shown)) out.push({ label: '', message: text(e) });
      return out;
    },
  });
})();
