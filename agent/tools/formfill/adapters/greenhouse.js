/* Greenhouse adapter: job-boards.greenhouse.io, its /embed/job_app form, and the EU host. See research/greenhouse.md. */
(() => {
  'use strict';
  const HOST = /^(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io$/;
  const FRAME = 'iframe#grnhse_iframe, iframe[src*="greenhouse.io/embed/job_app"]';
  const KEYS = {
    first_name: 'first_name', last_name: 'last_name', preferred_name: 'preferred_name', email: 'email', phone: 'phone',
    country: 'phone_country', 'candidate-location': 'location', resume: 'resume', cover_letter: 'cover_letter',
    gender: 'gender', hispanic_ethnicity: 'hispanic', race: 'race', veteran_status: 'veteran', disability_status: 'disability',
  };
  const ROWS = { experience: '.employment-form', education: '.education--form' };
  const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];

  const U = () => globalThis.CrewFill.util;
  const text = el => (el ? el.textContent || '' : '').replace(/\s+/g, ' ').trim();
  const label = el => text(el).replace(/\s*\*$/, '');
  const byId = (doc, id) => doc.getElementById(id);
  // Lever uses the same form id, so its question class rules it out.
  const form = doc => { const f = doc.querySelector('form#application-form, form.application--form'); return f && !f.querySelector('.application-question') ? f : null; };

  // ---- reading the page ----
  const shell = input => input.closest('.select__container') || input.closest('.select') || input.parentElement;
  const isMulti = input => !!shell(input).querySelector('.select__value-container--is-multi');
  const isCountry = input => input.id === 'country' && !!input.closest('.phone-input');
  const chosen = input => {
    const box = shell(input);
    if (isMulti(input)) return [...box.querySelectorAll('.select__multi-value__label')].map(text);
    const one = box.querySelector('.select__single-value');
    if (!one) return '';
    if (!isCountry(input)) return text(one);
    // The page shows only "+1" here, which is shared by the US, Canada and others. The flag says which country it is.
    const flag = one.querySelector('[class*="iti__"]');
    const iso = flag && (String(flag.className).match(/\biti__([a-z]{2})\b/) || [])[1];
    const name = iso && input.ownerDocument.querySelector(`.iti__country[data-country-code="${iso}"] .iti__country-name`);
    return name ? `${text(name)} ${text(one)}` : text(one);
  };

  const memory = new WeakMap(); // date input -> what was put there, so "2025-01-15" can be confirmed by "January" + "2025"
  const monthOf = input => (input && MONTHS.indexOf(U().norm(chosen(input))) + 1) || 0;
  const readDate = f => {
    const y = f.year ? f.year.value : '', shown = f.month ? chosen(f.month) : '', was = memory.get(f.el);
    if (was && was.y === y && was.shown === shown) return was.value;
    const m = monthOf(f.month);
    return [y, m ? String(m).padStart(2, '0') : ''].filter(Boolean).join('-');
  };
  const readFile = f => {
    const name = f.box.querySelector('.file-upload__filename'); if (name) return text(name);
    const typed = f.box.querySelector('textarea'); return typed && typed.value.trim() ? 'typed in by hand' : '';
  };

  // Choices the page already carries. Only visible to a script in the page's own world; an extension world gets none.
  const pageOptions = doc => {
    const out = { hispanic_ethnicity: ['Yes', 'No', 'Decline To Self Identify'] };
    try {
      const post = Object.values(doc.defaultView.__remixContext.state.loaderData).find(v => v && v.jobPost).jobPost;
      const groups = [post.questions, ...(post.eeoc_sections || []).map(s => s.questions)];
      for (const q of groups.flat()) for (const x of (q && q.fields) || []) if (x.values && x.values.length) out[x.name] = x.values.map(v => v.label);
      for (const q of (post.demographic_questions || {}).questions || []) out[q.id] = q.answer_options.map(o => o.name);
    } catch (e) { /* not available here */ }
    return out;
  };

  const fields = doc => {
    const root = form(doc);
    if (!root) {
      const frame = doc.querySelector(FRAME); if (!frame) return [];
      let url = frame.src;
      try { const u = new URL(url), q = u.searchParams; if (q.get('for') && q.get('token')) url = `${u.origin}/embed/job_app?for=${q.get('for')}&token=${q.get('token')}`; } catch (e) { /* keep as is */ }
      return [{ key: null, label: `The form is in a frame. Open it in its own tab and fill there: ${url}`, type: 'text', required: true, el: frame, framed: true }];
    }
    const known = pageOptions(doc), out = [];
    const need = el => el.getAttribute('aria-required') === 'true' || el.required === true;
    const add = (id, el, type, more = {}) => {
      const lab = byId(doc, id + '-label'), help = text(byId(doc, id + '-description')).slice(0, 300);
      const f = { key: KEYS[id] || null, label: label(lab) || U().labelOf(el).replace(/\s*\*$/, ''), type, required: need(el), el, ...more };
      if (id === 'country') f.label = 'Phone country';
      if (help) f.help = help;
      if (known[id] && !f.options) f.options = known[id].map(l => ({ label: l }));
      out.push(f); return f;
    };
    const plain = (el, more) => {
      if (el.matches('.select__input')) {
        const key = el.id === 'country' && !isCountry(el) ? { key: null } : {};
        return add(el.id, el, 'combobox', { ...key, ...more, identity: !!el.closest('.demographic--container, .eeoc__container') });
      }
      if (el.id.endsWith('-freeform')) return add(el.id, el, 'text', { label: `${label(byId(doc, el.id.replace(/-freeform$/, '') + '-label'))}: own words`, ...more });
      return add(el.id, el, el.tagName === 'TEXTAREA' ? 'textarea' : 'text', more);
    };
    const tick = (box, more) => {
      const el = box.querySelector('input'); if (!el) return;
      const lab = box.querySelector('label');
      add(el.id, el, 'checkbox', { label: label(lab), required: need(el) || !!box.querySelector('.required'), ...more });
    };
    const row = (box, section) => {
      const index = [...root.querySelectorAll(ROWS[section])].indexOf(box), at = { section, row: index };
      const get = stem => [...box.querySelectorAll('input')].find(i => new RegExp(`^${stem}-+\\d+$`).test(i.id));
      const one = (stem, key) => { const el = get(stem); if (el) plain(el, { ...at, key }); };
      const date = (stem, key, title, extra) => {
        const month = get(`${stem}-month`), year = get(`${stem}-year`), el = month || year; if (!el) return;
        const f = add(el.id, el, 'date', { ...at, key, label: title, month, year });
        // Ticking "Current role" turns the end date off, so ask at the moment of use, not when listed.
        if (extra) { const base = f.required; Object.defineProperty(f, 'required', { enumerable: true, get: () => base && !extra() }); }
      };
      if (section === 'education') {
        one('school', 'school'); one('degree', 'degree'); one('discipline', 'field_of_study');
        date('start', 'start', 'Start date'); date('end', 'end', 'End date');
      } else {
        one('company-name', 'company'); one('title', 'job_title'); date('start-date', 'start', 'Start date');
        const now = [...box.querySelectorAll('.checkbox')].find(x => /^current-role/.test(x.id));
        if (now) tick(now, { ...at, key: 'current' });
        date('end-date', 'end', 'End date', () => !!(now && now.querySelector('input').checked));
      }
    };
    const inside = '.file-upload, .checkbox, .employment-form, .education--form, #email-verification, .iti__dropdown-content, .application--turnstile, .grecaptcha-badge';
    for (const el of root.querySelectorAll('input, textarea, .file-upload, .checkbox, .employment-form, .education--form')) {
      if (el.parentElement.closest(inside)) continue;
      if (el.matches('.employment-form')) row(el, 'experience');
      else if (el.matches('.education--form')) row(el, 'education');
      else if (el.matches('.file-upload')) {
        const file = el.querySelector('input[type=file]'), id = file ? file.id : (el.getAttribute('aria-labelledby') || '').replace(/^upload-label-/, '');
        add(id, file || el, 'file', { label: label(byId(doc, 'upload-label-' + id)), required: need(el), box: el });
      } else if (el.matches('fieldset.checkbox')) {
        const options = [...el.querySelectorAll('input')].map(i => ({ el: i, label: label(i.labels && i.labels[0]) }));
        add(el.id, el, 'checkboxes', { label: label(el.querySelector('legend')), options });
      } else if (el.matches('.checkbox')) tick(el);
      else if (el.id && !/^(?:hidden|submit|button|search)$/.test(el.type) && el.getAttribute('aria-hidden') !== 'true') plain(el);
    }
    return out;
  };

  // ---- filling ----
  // Until the page's own script takes over, typed values are thrown away. That start-up can wait for a drawn frame,
  // so a hidden tab may never get there.
  let live = false, gaveUp = false;
  const started = doc => {
    if (live) return true;
    const selects = [...doc.querySelectorAll('input.select__input')], phone = byId(doc, 'phone');
    live = !!doc.querySelector('.iti') || selects.some(i => (i.getAttribute('aria-describedby') || '').split(' ').includes(i.id + '-error'))
      || (!selects.length && !phone && doc.readyState === 'complete');
    return live;
  };
  const ready = async (doc, util) => {
    if (started(doc) || (!gaveUp && await util.waitFor(() => started(doc), 8000))) return;
    gaveUp = true; throw new Error('page has not started: bring this tab to the front and run again');
  };

  const type = (input, value) => { // no blur: leaving the box closes the menu and clears the search
    Object.getOwnPropertyDescriptor(input.ownerDocument.defaultView.HTMLInputElement.prototype, 'value').set.call(input, value);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  };
  const isOpen = input => input.getAttribute('aria-expanded') === 'true';
  const open = async (input, util) => {
    if (isOpen(input)) return;
    util.click(input); if (await util.waitFor(() => isOpen(input), 700)) return; // the mouse-up toggles the menu
    util.press(input, 'ArrowDown'); if (await util.waitFor(() => isOpen(input), 700)) return;
    throw new Error('menu did not open');
  };
  const close = (input, util) => { if (input.value) type(input, ''); if (isOpen(input)) util.press(input, 'Escape'); };
  const choices = input => [...shell(input).querySelectorAll('.select__option')].filter(o => o.getAttribute('aria-disabled') !== 'true');
  const loading = input => !!shell(input).querySelector('.select__loading-indicator');
  const noCode = s => String(s).replace(/\(?\+\d[\d\s-]*\)?\s*$/, '');

  const exact = (input, wants, util) => {
    const clean = s => util.norm(isCountry(input) ? noCode(s) : s), list = choices(input);
    for (const w of wants) { const n = clean(w), hit = n && list.find(o => clean(text(o)) === n); if (hit) return hit; }
    return null;
  };
  // Unique "starts with" is allowed only on a complete list; a city needs at least "City, State".
  const closeEnough = (input, wants, util) => {
    if (isCountry(input) || /^school-/.test(input.id)) return null;
    const ok = input.id === 'candidate-location' ? wants.filter(w => w.includes(',')) : wants;
    return ok.length ? util.pick(choices(input), ok) : null;
  };

  const findOption = async (input, wants, util) => {
    await open(input, util);
    if (input.id !== 'candidate-location') {
      const hit = await util.waitFor(() => exact(input, wants, util) || (choices(input).length && !loading(input) && 'listed'), 6000);
      if (hit && hit !== 'listed') return hit;
      if (!/^school-/.test(input.id)) return closeEnough(input, wants, util);
    }
    // Lists that search a server. A typed search is only a filter: the choice is still made by its full text.
    const searches = [...new Set(input.id === 'candidate-location' ? [wants[0], wants[0].split(',')[0].trim(), ...wants.slice(1)] : wants)].slice(0, 5);
    for (const q of searches) {
      if (input.disabled) throw new Error('the search service for this list is down');
      type(input, q);
      if (!isOpen(input)) await open(input, util);
      const hit = await util.waitFor(() => exact(input, wants, util), 700) // the search starts after a short pause
        || await util.waitFor(() => exact(input, wants, util) || (!loading(input) && 'done'), 7000);
      const o = hit && hit !== 'done' ? hit : closeEnough(input, wants, util);
      if (o) return o;
    }
    return null;
  };

  // Click the option itself. Return would take whatever is highlighted, and a full pointer sequence would
  // move focus to the option, which closes the menu before the click lands.
  const take = async (input, option, util) => {
    const want = util.norm(isCountry(input) ? noCode(text(option)) : text(option));
    const shows = () => [].concat(chosen(input)).some(s => util.norm(isCountry(input) ? noCode(s) : s) === want);
    option.click();
    if (!await util.waitFor(shows, 6000)) throw new Error('the choice did not stay');
  };

  const fillSelect = async (f, value, util) => {
    const input = f.el, wants = [].concat(value).map(v => v === true ? 'Yes' : v === false ? 'No' : String(v)).filter(Boolean);
    if (!wants.length) return false;
    if (input.disabled) throw new Error('this list is switched off');
    try {
      if (!isMulti(input)) {
        const o = await findOption(input, wants, util); if (!o) return false;
        await take(input, o, util); return true;
      }
      // Identity questions get a list of wordings for one answer; other multi-selects get every answer listed.
      const groups = f.identity ? [wants] : wants.map(w => [w]);
      const had = chosen(input).map(util.norm), wanted = wants.map(util.norm);
      if (had.some(h => !wanted.includes(h))) throw new Error('other choices are already selected: check them by hand');
      const left = groups.filter(g => !chosen(input).some(c => g.some(w => util.norm(w) === util.norm(c))));
      for (const g of left) if (!await findOption(input, g, util)) return false; // all of them exist, or none is picked
      for (const g of left) await take(input, await findOption(input, g, util), util); // each pick closes the menu
      return true;
    } finally { close(input, util); }
  };

  const fillDate = async (f, value, util) => {
    const [y, m] = String(value).split('-');
    if (!/^\d{4}$/.test(y)) return false;
    if (f.year) util.setValue(f.year, y);
    if (f.month) {
      if (!m) throw new Error('the month was not supplied');
      try {
        await open(f.month, util);
        const list = await util.waitFor(() => choices(f.month).length && choices(f.month), 2000) || [];
        if (list.length !== 12) return false; // by position, so it also works on boards in other languages
        await take(f.month, list[Number(m) - 1], util);
      } finally { close(f.month, util); }
    }
    memory.set(f.el, { value, y: f.year ? f.year.value : '', shown: f.month ? chosen(f.month) : '' });
    return !f.year || f.year.value === y;
  };

  CrewFill.register({
    name: 'greenhouse',
    match: (loc, doc) => HOST.test(loc.hostname) || !!form(doc) || !!doc.querySelector(FRAME),
    step: doc => {
      if (doc.querySelector('#email-verification')) return 'security code';
      if (form(doc)) return 'single';
      if (HOST.test(doc.location.hostname) && /\/confirmation\/?$/.test(doc.location.pathname)) return 'submitted';
      return doc.querySelector(FRAME) ? 'embedded' : 'no form';
    },
    fields,
    fill: async (f, value, util) => {
      if (f.framed) return false;
      await ready(f.el.ownerDocument, util);
      if (f.type === 'combobox') return fillSelect(f, value, util);
      if (f.type === 'date') return fillDate(f, value, util);
      if (f.type === 'text' || f.type === 'textarea') {
        const v = String([].concat(value)[0]);
        if (f.el.maxLength > 0 && v.length > f.el.maxLength) throw new Error(`answer is ${v.length} characters, the limit is ${f.el.maxLength}`);
      }
      return undefined;
    },
    read: f => f.framed ? '' : f.type === 'combobox' ? chosen(f.el) : f.type === 'date' ? readDate(f) : f.type === 'file' ? readFile(f) : undefined,
    rows: (section, doc) => ROWS[section] ? [...doc.querySelectorAll(ROWS[section])] : [],
    addRow: async (section, util) => {
      const first = ROWS[section] && document.querySelector(ROWS[section]); if (!first) return false;
      await ready(document, util);
      const button = first.parentElement.querySelector(':scope > .add-another-button'); if (!button) return false;
      const n = document.querySelectorAll(ROWS[section]).length;
      util.click(button);
      return !!await util.waitFor(() => document.querySelectorAll(ROWS[section]).length > n, 3000);
    },
    blockers: doc => {
      const { visible } = U(), out = [], shown = el => visible(el) && el.getBoundingClientRect().bottom > 0;
      if ([...doc.querySelectorAll('#email-verification, input[id^="security-input-"]')].some(visible)) out.push('code');
      // The small reCAPTCHA badge is on every page and is not a challenge; the challenge is its "bframe".
      const puzzle = [...doc.querySelectorAll('iframe[src*="/bframe"], iframe[src*="hcaptcha.com"][src*="challenge"]')].some(el => shown(el) && el.offsetHeight > 100);
      const box = doc.querySelector('.application--turnstile'), token = box && box.querySelector('[name="cf-turnstile-response"]');
      if (puzzle || (box && shown(box) && box.offsetHeight > 30 && token && !token.value)) out.push('captcha');
      return out;
    },
    errors: doc => [...doc.querySelectorAll('.helper-text--error, .error-message')].filter(el => text(el)).map(el => {
      const id = (el.id || '').replace(/-error$/, '');
      const lab = id && (byId(doc, id + '-label') || byId(doc, 'upload-label-' + id) || (byId(doc, id) || el).querySelector('legend, label'));
      return { label: lab ? label(lab) : '', message: text(el) };
    }),
  });
})();
