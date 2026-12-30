/* Crew Fill core: fills application forms by fixed rules. No AI, no network, never submits. See CONTRACT.md. */
(() => {
  'use strict';
  const adapters = [];
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const waitFor = async (fn, ms = 3000) => {
    const end = Date.now() + ms;
    for (;;) { const v = fn(); if (v) return v; if (Date.now() > end) return null; await sleep(60); }
  };
  const norm = t => String(t == null ? '' : t).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[\u2018\u2019'`]/g, '').replace(/\((?:required|optional)\)|\*/g, ' ')
    .replace(/[^a-z0-9+#]+/g, ' ').trim().replace(/ (?:required|optional)$/, '');
  const view = el => (el.ownerDocument && el.ownerDocument.defaultView) || window;
  const visible = el => {
    if (!el || !el.isConnected) return false;
    const r = el.getBoundingClientRect(), s = view(el).getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const text = el => el ? (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const labelOf = el => {
    if (!el) return '';
    const root = el.getRootNode(), by = el.getAttribute('aria-labelledby');
    if (by) { const t = by.split(/\s+/).map(i => text(root.getElementById && root.getElementById(i))).filter(Boolean).join(' '); if (t) return t; }
    if (el.labels && el.labels.length) { const t = text(el.labels[0]); if (t) return t; }
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    const fs = el.closest('fieldset'); if (fs && fs.querySelector('legend')) return text(fs.querySelector('legend'));
    return (el.getAttribute('placeholder') || el.getAttribute('name') || '').trim();
  };
  const fire = (el, type, Kind = 'Event', init = {}) => {
    const w = view(el), C = w[Kind] || Event;
    el.dispatchEvent(new C(type, { bubbles: true, cancelable: true, composed: true, ...init }));
  };
  const click = el => {
    if (el.scrollIntoView) el.scrollIntoView({ block: 'center' });
    const r = el.getBoundingClientRect(), at = { clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0 };
    fire(el, 'pointerdown', 'PointerEvent', at); fire(el, 'mousedown', 'MouseEvent', at);
    // Focusing a menu option blurs its box and closes the menu before the pick lands.
    if (el.focus && el.getAttribute('role') !== 'option') el.focus({ preventScroll: true });
    fire(el, 'pointerup', 'PointerEvent', at); fire(el, 'mouseup', 'MouseEvent', at);
    el.click();
  };
  const CODES = { Enter: 13, Escape: 27, Tab: 9, ArrowDown: 40, ArrowUp: 38, Backspace: 8, ' ': 32 };
  const press = (el, key) => ['keydown', 'keypress', 'keyup'].forEach(t =>
    (t !== 'keypress' || key === 'Enter' || key.length === 1) &&
    fire(el, t, 'KeyboardEvent', { key, code: key === ' ' ? 'Space' : key, keyCode: CODES[key] || key.toUpperCase().charCodeAt(0), which: CODES[key] || 0 }));
  const native = (el, value) => {
    const w = view(el), P = el.tagName === 'TEXTAREA' ? w.HTMLTextAreaElement : el.tagName === 'SELECT' ? w.HTMLSelectElement : w.HTMLInputElement;
    Object.getOwnPropertyDescriptor(P.prototype, 'value').set.call(el, value);
  };
  const setValue = (el, value, blur = true) => {
    el.focus({ preventScroll: true });
    if (el.isContentEditable) { el.textContent = value; fire(el, 'input', 'InputEvent', { data: value, inputType: 'insertText' }); }
    else { native(el, String(value)); fire(el, 'input', 'InputEvent', { data: String(value), inputType: 'insertText' }); fire(el, 'change'); }
    if (blur) { fire(el, 'blur', 'FocusEvent'); fire(el, 'focusout', 'FocusEvent'); el.blur(); }
  };
  const optLabel = o => o.label !== undefined && !(o instanceof Element) ? o.label : (o.tagName === 'OPTION' ? o.text : text(o) || labelOf(o));
  // Exact text first, then the only option that starts with the wanted words. Two candidates mean no pick.
  const pick = (options, wanted, exactOnly) => {
    const list = [...options].map(o => ({ o, n: norm(optLabel(o)) }));
    for (const w of [].concat(wanted === true ? 'Yes' : wanted === false ? 'No' : wanted)) {
      const n = norm(w); if (!n) continue;
      const exact = list.filter(x => x.n === n);
      if (exact.length) return exact[0].o;
      if (exactOnly) continue;
      const start = list.filter(x => x.n.startsWith(n + ' '));
      if (start.length === 1) return start[0].o;
    }
    return null;
  };

  // Labels that mean the same thing on every portal. Whole-label matches only.
  const KEYS = [
    ['first_name', /^(?:legal )?(?:first|given) name(?: s)?$|^(?:legal )?first(?: legal)? name$/],
    ['last_name', /^(?:legal )?(?:last|family) name(?: s)?$|^(?:legal )?surname$/],
    ['full_name', /^(?:(?:your |full |legal |full legal )?name|first and last name|candidate name)$/],
    ['preferred_name', /^preferred (?:first )?name$|^(?:nickname|name you go by|what is your preferred (?:first )?name)$/],
    ['email', /^(?:your |confirm(?: your)? |personal |primary )?e ?mail(?: address)?$/],
    ['phone', /^(?:your |primary |contact |mobile |cell )?(?:phone|telephone|mobile|cell)(?: phone)?(?: number)?$/],
    ['phone_type', /^phone (?:device )?type$|^device type$/],
    ['phone_country', /^(?:country )?(?:phone|dial|country) code$|^country phone code$/],
    ['address1', /^(?:street |home |mailing )?address(?: line)?(?: 1)?$/],
    ['address2', /^address(?: line)? 2$|^(?:apt|apartment|suite|unit)(?: .{0,20})?$/],
    ['city', /^(?:current |home )?city$|^city of residence$/],
    ['state', /^state$|^state (?:or )?province(?: region)?$|^state of residence$/],
    ['postal_code', /^(?:zip|postal)(?: code)?$|^zip(?: code)? (?:or )?postal(?: code)?$|^postal(?: code)? (?:or )?zip(?: code)?$/],
    ['country', /^(?:current )?country(?: region| of residence)?$/],
    ['location', /^(?:current |candidate )?location(?: city)?$|^where are you (?:currently )?(?:located|based)$|^city (?:and )?state$/],
    ['linkedin', /^(?:your )?linked ?in(?: profile)?(?: url| link| address)?$/],
    ['github', /^(?:your )?git ?hub(?: profile)?(?: url| link)?$/],
    ['website', /^(?:personal |portfolio )?(?:website|portfolio)(?: url| link)?$/],
    ['resume', /^(?:upload |attach )?(?:your )?(?:resume|cv|resume (?:or )?cv|curriculum vitae)$/],
    ['cover_letter', /^(?:upload |attach )?(?:your )?cover letter$/],
    ['source', /^how did you (?:first )?(?:hear|find out|learn) about (?:us|this|the|our)(?: .{0,40})?$/],
    ['current_company', /^(?:current|most recent|current or most recent) (?:company|employer|organization)(?: name)?$/],
    ['current_title', /^(?:current|most recent|current or most recent) (?:job )?(?:title|position|role)$/],
    ['pronouns', /^(?:your |preferred )?pronouns$/],
    ['gender', /^(?:gender|sex|gender identity|what is your gender)$/],
    ['race', /^(?:race|ethnicity|race (?:and |or )?ethnicity|ethnicity race)$/],
    ['hispanic', /^(?:are you )?hispanic(?: or)? latino?$/],
    ['veteran', /^(?:protected )?veteran(?: status)?$/],
    ['disability', /^disability(?: status)?$/],
  ];
  const ROW_KEYS = [
    ['job_title', /^(?:job |position )?title$|^(?:position|role)$/], ['company', /^(?:company|employer|organization)(?: name)?$/],
    ['job_location', /^(?:job )?location$|^city$/], ['start', /^(?:start(?: date)?|from)$/], ['end', /^(?:end(?: date)?|to)(?: actual or expected)?$|^graduation date$/],
    ['current', /^i (?:currently|presently|still) work here$|^current(?:ly)?(?: .{0,25})?$/], ['description', /^(?:role |job )?description$|^responsibilities$/],
    ['school', /^(?:school|university|institution|college)(?: .{0,20})?$/], ['degree', /^degree(?: type)?$/],
    ['field_of_study', /^(?:field of study|major|discipline|area of study)$/], ['gpa', /^(?:overall )?(?:gpa|result)(?: gpa)?$/],
  ];
  const keyFor = (label, rowed) => { const n = norm(label); const hit = (rowed ? ROW_KEYS : KEYS).find(([, r]) => r.test(n)); return hit ? hit[0] : null; };

  // Agreements are never ticked by a general rule: only by an exact answer saved for this one job.
  const CONSENT = /\b(?:i (?:agree|consent|certify|acknowledge|understand|accept|confirm|attest|have read)|consent to|terms (?:and|of|&)|privacy (?:policy|notice)|by (?:checking|submitting|clicking|selecting))\b/i;
  const NO_AI = /(?:refrain from|do not|don't|without|not (?:be )?(?:permitted|allowed) to|prohibit\w*)[^.]{0,80}\b(?:AI|artificial intelligence|ChatGPT|generative)\b|\b(?:AI|ChatGPT)[- ](?:generated|written|assisted)[^.]{0,60}\b(?:not (?:accepted|allowed|permitted|considered)|disqualif\w*|reject\w*)/i;

  const answerFor = (f, data) => {
    if (f.section) {
      const entry = (data[f.section] || [])[f.row || 0]; if (!entry) return { skip: true };
      const k = f.key || keyFor(f.label, true);
      if ((data.required_only || []).includes(k) && !f.required) return {};
      return k && entry[k] !== undefined && entry[k] !== '' ? { value: entry[k], why: f.section + '.' + k } : {};
    }
    const n = norm(f.label), job = data.job || {};
    for (const [q, v] of Object.entries(job.questions || {})) if (norm(q) === n && v !== '') return { value: v, why: 'job answer' };
    if (CONSENT.test(f.label)) return { consent: true };
    const key = f.key || keyFor(f.label, false), all = { ...(data.answers || {}), ...(job.answers || {}) };
    const held = k => (data.required_only || []).includes(k) && !f.required;
    const got = k => all[k] === undefined || all[k] === '' ? {} : { value: f.type === 'date' && all[k + '_iso'] ? all[k + '_iso'] : all[k], why: k };
    // Legal and pay questions vary in wording ("without sponsorship", "current salary"), so a key alone is never enough.
    if (key && !['work_authorized', 'sponsorship', 'over_18', 'relocate', 'start_date', 'salary'].includes(key)) return held(key) ? {} : got(key);
    const hits = (data.rules || []).filter(r => new RegExp(r.match, 'i').test(n) && !(r.not && new RegExp(r.not, 'i').test(n)));
    if (hits.length && hits.every(r => JSON.stringify(r.value) === JSON.stringify(hits[0].value))) {
      const v = hits[0].value; return typeof v === 'string' && v[0] === '$' ? got(v.slice(1)) : { value: v, why: 'rule ' + hits[0].name };
    }
    return hits.length ? { conflict: true } : {};
  };

  const util = { sleep, waitFor, visible, labelOf, norm, setValue, press, click, pick, text };
  const isOn = el => el.checked === true || el.getAttribute('aria-checked') === 'true' || el.getAttribute('aria-pressed') === 'true';
  const optionsOf = f => f.options && f.options.length ? f.options : f.el.tagName === 'SELECT' ? [...f.el.options] :
    [...f.el.querySelectorAll('input[type=radio],input[type=checkbox],[role=radio],[role=checkbox]')].map(el => ({ el, label: labelOf(el) }));
  const optionEl = o => o.el || o;
  const readDefault = f => {
    if (f.type === 'radio') { const o = optionsOf(f).find(x => optionEl(x) && isOn(optionEl(x))); return o ? optLabel(o) : ''; }
    if (f.type === 'checkboxes') return optionsOf(f).filter(x => isOn(optionEl(x))).map(optLabel);
    if (f.type === 'checkbox') return isOn(f.el);
    if (f.type === 'select' && f.el.tagName === 'SELECT') return f.el.selectedIndex >= 0 && f.el.value !== '' ? f.el.options[f.el.selectedIndex].text : '';
    if (f.type === 'file') return f.el.files && f.el.files.length ? f.el.files[0].name : '';
    return 'value' in f.el ? f.el.value : text(f.el);
  };
  const read = (A, f) => { let v; try { v = A.read && A.read(f); } catch (e) { v = undefined; } return v === undefined ? readDefault(f) : v; };
  // "Analyst" must not become "Analyst II", nor a university its hospital.
  const strict = f => ['school', 'company', 'job_title', 'field_of_study'].includes(f.key || (f.section && keyFor(f.label, true)));
  const digits = s => String(s).replace(/\D/g, '');
  const same = (f, shown, value) => {
    if (typeof value === 'boolean' && typeof shown === 'boolean') return shown === value;
    const wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value);
    // A list is several answers in a multi-pick box, but alternative wordings of one answer on a known field.
    if (f.type === 'checkboxes' || (Array.isArray(shown) && !f.key)) { const s = [].concat(shown).map(norm); return wants.every(w => s.some(x => x === norm(w) || x.startsWith(norm(w) + ' '))); }
    const s = norm([].concat(shown).join(' ')); if (!s) return false;
    if (['text', 'textarea', 'date'].includes(f.type)) {
      if (/phone/.test(f.key || '')) { const a = digits(s), b = digits(wants[0]); return !!a && (a === b || a.endsWith(b) || b.endsWith(a)); }
      if (f.type === 'date') { const nums = t => (String(t).match(/\d+/g) || []).map(Number), have = nums(s); return have.length > 0 && nums(wants[0]).every(x => have.includes(x)); }
      return wants.some(w => norm(w) === s);
    }
    return wants.some(w => s === norm(w) || (!strict(f) && s.startsWith(norm(w) + ' ')));
  };
  const openOptions = f => {
    const id = f.el.getAttribute('aria-controls') || f.el.getAttribute('aria-owns');
    const box = id && f.el.getRootNode().getElementById && f.el.getRootNode().getElementById(id);
    return [...(box || f.el.ownerDocument).querySelectorAll('[role=option]')].filter(visible);
  };
  const fillDefault = async (f, value) => {
    if (f.type === 'text' || f.type === 'textarea') { setValue(f.el, String([].concat(value)[0])); return true; }
    if (f.type === 'date') {
      const [y, m, d = '01'] = String(value).split('-'); const ph = (f.el.placeholder || '').toLowerCase();
      if (!m && f.el.type !== 'number') return false;
      setValue(f.el, f.el.type === 'date' ? `${y}-${m}-${d}` : f.el.type === 'month' ? `${y}-${m}` : /^mm.yyyy/.test(ph) ? `${m}/${y}` : /^yyyy/.test(ph) ? `${y}-${m}-${d}` : `${m}/${d}/${y}`); return true;
    }
    if (f.type === 'checkbox') { if (isOn(f.el) !== !!value) click(f.el); return true; }
    if (f.type === 'radio') { const o = pick(optionsOf(f), value); if (!o) return false; if (!isOn(optionEl(o))) click(optionEl(o)); return true; }
    if (f.type === 'checkboxes') {
      const picks = [].concat(value).map(v => pick(optionsOf(f), v)); if (picks.some(p => !p)) return false;
      for (const p of picks) if (!isOn(optionEl(p))) { click(optionEl(p)); await sleep(60); } return true;
    }
    if (f.type === 'select' && f.el.tagName === 'SELECT') {
      const o = pick([...f.el.options].filter(x => !x.disabled), value, strict(f)); if (!o) return false;
      f.el.focus(); native(f.el, o.value); fire(f.el, 'input'); fire(f.el, 'change'); fire(f.el, 'blur', 'FocusEvent'); return true;
    }
    for (const want of [].concat(value === true ? 'Yes' : value === false ? 'No' : value)) {
      click(f.el); await waitFor(() => openOptions(f).length, 900);
      let o = pick(openOptions(f), want, strict(f));
      if (!o && f.el.tagName === 'INPUT') { setValue(f.el, String(want), false); o = await waitFor(() => pick(openOptions(f), want, strict(f)), 3000); }
      if (o) { click(o); await sleep(120); return true; }
      if (f.el.tagName === 'INPUT') setValue(f.el, '', false);
      press(f.el, 'Escape'); await sleep(80);
    }
    return false;
  };

  // Resume and letter come with the pack for this job. Any other file request is left for a person.
  const attach = async (f, data) => {
    const file = (data.files || {})[f.key || keyFor(f.label, false)];
    const input = f.el.tagName === 'INPUT' ? f.el : f.el.querySelector('input[type=file]');
    if (!file || !input) return '';
    const w = view(input), bytes = Uint8Array.from(atob(file.b64), c => c.charCodeAt(0));
    const dt = new w.DataTransfer(); dt.items.add(new w.File([bytes], file.name, { type: 'application/pdf' }));
    input.files = dt.files; fire(input, 'input'); fire(input, 'change');
    // Portals often remove the input after taking the file, so the file name on the page also counts.
    const shown = await waitFor(() => (document.body.innerText || '').includes(file.name) || (input.isConnected && input.files.length), 8000);
    return shown ? file.name : '';
  };
  const quiet = (still = 1200, max = 12000) => new Promise(done => {
    let t; const end = () => { o.disconnect(); clearTimeout(t); clearTimeout(cap); done(); };
    const o = new MutationObserver(() => { clearTimeout(t); t = setTimeout(end, still); }), cap = setTimeout(end, max);
    o.observe(document.body, { childList: true, subtree: true, attributes: true }); t = setTimeout(end, still);
  });

  // The site's address decides first: some portals share form ids. Page markers are for forms on employers' own sites.
  const HOSTS = { workday: /\.(?:myworkdayjobs|myworkdaysite)\.com$/, greenhouse: /\.greenhouse\.io$/, ashby: /^jobs\.ashbyhq\.com$/, lever: /^jobs\.(?:eu\.)?lever\.co$/, smartrecruiters: /\.smartrecruiters\.com$/, oracle: /\.oraclecloud\.com$/, icims: /\.icims\.com$/, successfactors: /\.successfactors\.(?:com|eu)$/, eightfold: /\.eightfold\.ai$/, rippling: /\.rippling\.com$/ };
  const find = () => {
    const ok = a => { try { return a.match(location, document); } catch (e) { return false; } };
    const home = adapters.find(a => HOSTS[a.name] && HOSTS[a.name].test(location.hostname)), last = adapters.filter(a => a.name === 'generic');
    return (home ? [home] : adapters.filter(a => a.name !== 'generic')).concat(last).find(ok);
  };
  // Passwords, one-time codes and hidden robot traps are dropped here, whatever an adapter returns.
  const offLimits = el => el.type === 'password' || el.type === 'hidden' || /one-time-code|password/.test(el.autocomplete || '') || !!el.closest('[data-automation-id=beecatcher]');
  const listed = A => (A.fields(document) || []).filter(f => f && f.el && !offLimits(f.el));
  const rowIndex = (A, f) => { if (typeof f.row === 'number') return f.row; if (!f.section || !A.rows) return 0; return Math.max(0, A.rows(f.section, document).findIndex(r => { for (let e = f.el; e; e = e.parentNode || e.host) if (e === r) return true; return false; })); };
  const optionLabels = f => { try { return optionsOf(f).map(optLabel).filter(Boolean).slice(0, 25); } catch (e) { return []; } };

  const scan = () => {
    const A = find(); if (!A) return { platform: null };
    return { platform: A.name, step: A.step ? A.step(document) : 'single', blockers: A.blockers ? A.blockers(document) : [],
      fields: listed(A).map(f => ({ label: f.label, key: f.key || keyFor(f.label, !!f.section), type: f.type, required: !!f.required, section: f.section, row: f.section ? rowIndex(A, f) : undefined, options: optionLabels(f), filled: !!norm([].concat(read(A, f)).join(' ')) })) };
  };

  let busy = false;
  const run = async (data, opts = {}) => {
    const co = norm((data.job || {}).company), page = norm(document.title + ' ' + location.href + ' ' + (document.body.innerText || ''));
    if (co && !(' ' + page + ' ').includes(' ' + co + ' ') && !page.replace(/ /g, '').includes(co.replace(/ /g, '')) && !opts.force) return { error: `This pack is for ${data.job.company}, which this page does not mention. Nothing was filled.` };
    if (busy) return { error: 'already running' };
    busy = true;
    try {
      const A = find(); if (!A) return { platform: null, error: 'No known application form on this page' };
      const rep = { platform: A.name, step: A.step ? A.step(document) : 'single', filled: [], already: [], failed: [], needAnswer: [], optionalBlank: [], agreements: [], files: [], blockers: A.blockers ? A.blockers(document) : [], errors: [], warnings: [] };
      if (NO_AI.test(document.body.innerText || '')) rep.warnings.push('Page mentions limits on AI use: read it before going on');
      if (rep.blockers.some(b => b !== 'captcha')) return rep;
      // Files go first: portals read the resume and then rebuild or overwrite the form.
      const sent = {};
      for (const f of listed(A).filter(f => f.type === 'file')) {
        const k = norm(f.label) + '|' + (f.key || ''); if (sent[k] !== undefined) continue;
        sent[k] = read(A, f) || await attach(f, data) || '';
        if (sent[k]) await quiet();
      }
      for (const s of ['experience', 'education']) {
        const want = (data[s] || []).length; if (!want || !A.rows || !A.addRow) continue;
        for (let guard = 0; guard < want && A.rows(s, document).length < want; guard++) {
          const n = A.rows(s, document).length;
          if (!await A.addRow(s, util) || !await waitFor(() => A.rows(s, document).length > n, 3000)) break;
        }
        const have = A.rows(s, document).length;
        if (have > want) rep.warnings.push(`${have} ${s} rows on the page, ${want} expected: check for leftovers from resume parsing`);
        if (have < want && have > 0) rep.warnings.push(`only ${have} of ${want} ${s} rows present`);
      }
      const done = new Set(), kept = new Map(); const idOf = (f, i) => [f.section || '', f.section ? rowIndex(A, f) : '', norm(f.label), f.key || '', f.section ? '' : (f.boxId || f.el.id || f.el.name || i)].join('|');
      // Answers can reveal more questions, so look again until nothing new appears.
      for (let pass = 0; pass < 5; pass++) {
        let fresh = 0; const fields = listed(A);
        for (let i = 0; i < fields.length; i++) {
          let f = fields[i]; const id = idOf(f, i); if (done.has(id)) continue; done.add(id); fresh++;
          if (!f.el.isConnected) { f = listed(A).find((g, j) => idOf(g, j) === id); if (!f) continue; }
          f.row = f.section ? rowIndex(A, f) : f.row;
          const name = (f.section ? `${f.section} ${f.row + 1}: ` : '') + f.label, a = answerFor(f, data);
          if (a.skip) continue;
          // One tick box takes only yes or no. Written answers are turned into that, so "No" never ticks it.
          if (f.type === 'checkbox' && a.value !== undefined && typeof a.value !== 'boolean') { const w = [].concat(a.value).map(norm); a.value = w.some(x => x === 'yes' || x === 'true') ? true : w.some(x => x === 'no' || x === 'false') ? false : undefined; }
          if (f.type === 'file') { rep.files.push({ label: name, required: !!f.required, attached: sent[norm(f.label) + '|' + (f.key || '')] || read(A, f) || '' }); continue; }
          if (a.consent) { if (!norm([].concat(read(A, f)).join(' ').replace('false', ''))) rep.agreements.push({ text: f.label, required: !!f.required }); continue; }
          if (a.value === undefined) {
            const shown = read(A, f); if (shown === true || norm([].concat(shown).join(' ').replace('false', ''))) { rep.already.push(name); continue; }
            (f.required || a.conflict ? rep.needAnswer : rep.optionalBlank).push({ label: name, type: f.type, options: optionLabels(f) }); continue;
          }
          if (same(f, read(A, f), a.value)) { rep.already.push(name); continue; }
          let ok = false, why = '';
          try {
            let r = A.fill ? await A.fill(f, a.value, util) : undefined;
            if (r === undefined) r = await fillDefault(f, a.value);
            if (r === false) why = 'no exact option'; else ok = !!await waitFor(() => same(f, read(A, f), a.value), 1500);
            if (r !== false && !ok) why = 'page does not show the value';
          } catch (e) { why = String(e.message || e).slice(0, 120); }
          if (ok) { rep.filled.push(name); kept.set(id, { name, value: a.value }); } else rep.failed.push({ label: name, required: !!f.required, why, options: optionLabels(f) });
          await sleep(40);
        }
        if (!fresh) break; await sleep(250);
      }
      // One answer can reset another (Workday does this), so check them all again at the end and refill once.
      const lost = () => listed(A).map((f, i) => ({ f, k: kept.get(idOf(f, i)) })).filter(x => x.k && !same(x.f, read(A, x.f), x.k.value));
      for (const { f, k } of lost()) { let r = A.fill ? await A.fill(f, k.value, util) : undefined; if (r === undefined) await fillDefault(f, k.value); await sleep(150); }
      for (const { f, k } of lost()) { rep.filled = rep.filled.filter(n => n !== k.name); rep.failed.push({ label: k.name, required: !!f.required, why: 'the page cleared it again' }); }
      rep.errors = A.errors ? A.errors(document) : [];
      rep.ready = !rep.failed.some(x => x.required) && !rep.needAnswer.length && !rep.agreements.some(x => x.required) && !rep.blockers.length && !rep.files.some(x => x.required && !x.attached);
      return rep;
    } finally { busy = false; }
  };

  // Short plain report: labels only, never the answers.
  const summary = r => {
    if (r.error) return r.error;
    const L = [`${r.platform}, ${r.step}: ${r.ready ? 'READY to check' : 'NEEDS ATTENTION'}`, `Filled ${r.filled.length}, already right ${r.already.length}`];
    const add = (t, xs, f = x => x) => xs.length && L.push(`${t}:`, ...xs.map(x => '  - ' + f(x)));
    const q = x => x.label + (x.required === false ? ' (optional)' : '') + (x.why ? `: ${x.why}` : '') + (x.options && x.options.length ? ` [${x.options.slice(0, 12).join(' | ')}]` : '');
    add('STOP, human check', r.blockers); add('Needs an answer', r.needAnswer, q); add('Could not fill', r.failed, q);
    add('Agreement to read', r.agreements, x => (x.required ? 'required: ' : 'optional: ') + x.text);
    add('Files', r.files, x => `${x.label}: ${x.attached || (x.required ? 'MISSING' : 'none')}`);
    add('Optional, left blank', r.optionalBlank, x => x.label); add('Page errors', r.errors, x => `${x.label || ''}: ${x.message || ''}`); add('Warning', r.warnings);
    return L.join('\n');
  };

  globalThis.CrewFill = { summary, register: a => adapters.push(a), run, scan, util, adapters, _: { answerFor, keyFor, same, pick, norm } };
})();
