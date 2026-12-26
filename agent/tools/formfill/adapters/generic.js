/* Any ordinary form: labels, aria names and fieldsets, through open shadow roots and same-site iframes. Core tries this one last. See research/other-portals.md. */
(() => {
  'use strict';
  const win = el => el.ownerDocument.defaultView || window;
  const shown = el => { if (!el || !el.isConnected || !el.getClientRects().length) return false; const r = el.getBoundingClientRect(), s = win(el).getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden'; };
  const clean = s => String(s || '').replace(/[*\u2731]/g, ' ').replace(/\s+/g, ' ').replace(/\s*\(?required\)?\s*$/i, '').trim();
  const txt = el => { // text without the options, buttons and help icons inside it
    if (!el) return '';
    const c = el.cloneNode(true); c.querySelectorAll('input,select,textarea,button,svg,style,script,[role=listbox],[role=option],[role=alert]').forEach(x => x.remove());
    return clean(c.textContent);
  };
  const CONTROLS = 'input,select,textarea,[role=combobox],[role=radio],[role=checkbox],[role=switch],button[aria-haspopup=listbox],[contenteditable=true][role=textbox]';
  const SKIP = 'header,nav,footer,[role=search],[role=navigation],[role=banner],#onetrust-consent-sdk,[id*="cookie" i],[class*="cookie-" i],[role=listbox],[aria-hidden=true]';
  // Traps for robots: hidden boxes named so that only a script would fill them.
  const TRAP = /honey|\bhp[-_]|beecatcher|bot[-_]?(?:field|trap)|leave (?:this )?(?:field )?(?:blank|empty)|if you are human|robots? only/i;
  const parentOf = e => e.parentElement || (e.getRootNode().host || null);
  const up = (el, sel) => { for (let e = el; e;) { const hit = e.closest(sel); if (hit) return hit; e = e.getRootNode().host; } return null; };
  const contains = (a, b) => { for (let e = b; e; e = parentOf(e)) if (e === a) return true; return false; };

  const collect = (root, out = []) => {
    for (const e of root.querySelectorAll('*')) {
      if (e.matches(CONTROLS)) out.push(e);
      if (e.shadowRoot) collect(e.shadowRoot, out);
      if (e.tagName === 'IFRAME') { let d = null; try { d = e.contentDocument; } catch (x) { /* other site */ } if (d && d.body && shown(e)) collect(d, out); }
    }
    return out;
  };
  const byId = (el, id) => { const r = el.getRootNode(); return (r.getElementById && r.getElementById(id)) || el.ownerDocument.getElementById(id); };
  const refs = (el, attr) => (el.getAttribute(attr) || '').split(/\s+/).filter(Boolean).map(i => txt(byId(el, i))).filter(Boolean).join(' ');
  const direct = el => refs(el, 'aria-labelledby') || [...(el.labels || [])].map(txt).find(Boolean) || clean(el.getAttribute('aria-label')) || '';
  const GROUP = 'fieldset,[role=radiogroup],[role=group]';
  const groupName = g => g ? refs(g, 'aria-labelledby') || txt(g.querySelector('legend')) || clean(g.getAttribute('aria-label')) : '';
  const isControl = e => e.matches(CONTROLS) || !!e.querySelector(CONTROLS);
  // Last resort: the nearest text just before the control, as long as no other control sits between them.
  const nearby = el => {
    for (let e = el, hop = 0; e && hop < 5 && !/^(?:FORM|BODY|MAIN|SECTION)$/.test(e.tagName); e = parentOf(e), hop++) {
      for (let p = e.previousElementSibling; p; p = p.previousElementSibling) { if (isControl(p)) return ''; const t = txt(p); if (t) return t.length <= 400 ? t : ''; }
    }
    return '';
  };
  const labelFor = el => direct(el) || nearby(el) || clean(el.getAttribute('title') || el.placeholder) || clean((el.name || '').replace(/[_\-[\].]+/g, ' '));
  // A "City" or "Phone" inside a past job, school or reference is not the applicant's own.
  const OTHER = /\b(?:employ\w*|experience|work history|education|school|references?|emergency contact|supervisor|referr\w*)\b/i;
  const context = el => {
    for (let e = parentOf(el), hop = 0; e && hop < 8 && e.tagName !== 'BODY'; e = parentOf(e), hop++) {
      if (e.tagName === 'FORM') break;
      const h = groupName(e.matches(GROUP) ? e : null) || (e.matches('section,div,fieldset') ? txt([...e.children].find(c => /^H[1-6]$/.test(c.tagName))) : '');
      if (h && h.length < 80 && !/\?/.test(h) && OTHER.test(h)) return h;
    }
    return '';
  };
  const starred = el => { const ls = [...(el.labels || []), ...(el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean).map(i => byId(el, i))]; return ls.some(l => l && /[*\u2731]|\(required\)/i.test(l.textContent)); };
  const needs = el => !!el.required || el.getAttribute('aria-required') === 'true' || starred(el);

  const fieldsIn = doc => {
    const controls = collect(doc), out = [], seen = new Set();
    for (const el of controls) {
      const kind = (el.type || '').toLowerCase(), role = el.getAttribute('role');
      if (seen.has(el) || el.disabled || el.getAttribute('aria-disabled') === 'true' || ['hidden', 'submit', 'button', 'image', 'reset', 'search', 'password'].includes(el.tagName === 'INPUT' ? kind : '')) continue;
      if (TRAP.test(`${el.name || ''} ${el.id} ${el.className && el.className.baseVal === undefined ? el.className : ''} ${labelFor(el)}`) || /captcha|turnstile/i.test(`${el.name || ''} ${el.id}`)) continue;
      const radio = kind === 'radio' || role === 'radio', check = kind === 'checkbox' || role === 'checkbox' || role === 'switch', file = kind === 'file';
      const face = [el, el.labels && el.labels[0], (radio || check) && el.closest('label,[role=radio],[role=checkbox]')].find(shown);
      if (!file && !face) continue; if (file && !shown(el) && !shown(el.labels && el.labels[0]) && !shown(el.parentElement)) continue;
      if (up(face || el, SKIP) && !(file || radio || check)) continue; if (up(el, '#onetrust-consent-sdk,header,nav,footer,[role=search]')) continue;
      // A box wrapped by a widget of the same kind counts once.
      const outer = parentOf(el) && up(parentOf(el), '[role=combobox]'); if (outer && controls.includes(outer)) { if (el.tagName === 'INPUT' && kind !== 'radio') { seen.add(outer); const i = out.findIndex(f => f.el === outer); if (i >= 0) out.splice(i, 1); } }

      if (radio || check) {
        const wrap = up(el, GROUP), sameName = o => o.name && o.name === el.name && o.getRootNode() === el.getRootNode() && o.type === el.type;
        const like = o => radio ? (o.type === 'radio' || o.getAttribute('role') === 'radio') : (o.type === 'checkbox' || o.getAttribute('role') === 'checkbox');
        let mates = el.name ? controls.filter(o => sameName(o)) : [el];
        // Checkboxes in one named group are one question, whatever their names.
        if (wrap && groupName(wrap) && (check || mates.length < 2)) mates = controls.filter(o => like(o) && up(o, GROUP) === wrap);
        if (wrap) for (const o of controls) if (like(o) && contains(wrap, o) && mates.some(m => contains(o, m) || contains(m, o)) && !mates.includes(o)) mates.push(o);
        for (const o of controls) if (like(o) && !mates.includes(o) && mates.some(m => contains(m, o) || contains(o, m))) mates.push(o);
        mates.forEach(m => seen.add(m));
        const tops = mates.filter(m => !mates.some(o => o !== m && contains(o, m))); // the outer of a widget and the box inside it
        const one = m => direct(m).replace(groupName(wrap) || '\u0000', '').trim() || txt(m) || direct(m.querySelector && m.querySelector('input') || m) || m.value || '';
        const required = mates.some(needs) || (!!wrap && (wrap.getAttribute('aria-required') === 'true' || /[*\u2731]/.test((wrap.querySelector('legend') || {}).textContent || '') || starred(wrap)));
        if (check && tops.length === 1) { const own = one(tops[0]) || labelFor(el), g = groupName(wrap); out.push({ key: null, type: 'checkbox', el: tops[0], required, label: g && g !== own && own.length < 25 ? `${g}: ${own}` : own }); continue; }
        const first = tops[0], q = groupName(wrap) || nearby(wrap && tops.every(t => contains(wrap, t)) ? wrap : (first.closest('label') || first));
        out.push({ key: null, type: radio ? 'radio' : 'checkboxes', el: wrap && tops.every(t => contains(wrap, t)) ? wrap : first.parentElement, required, label: q || clean((el.name || '').replace(/[_\-[\].]+/g, ' ')), options: tops.map(m => ({ el: m, label: one(m) })) }); continue;
      }
      seen.add(el);
      const list = role === 'combobox' || el.getAttribute('aria-haspopup') === 'listbox' || (el.getAttribute('aria-autocomplete') === 'list' && el.tagName === 'INPUT');
      if (el.readOnly && !list) continue;
      let label = labelFor(el); const where = context(el); if (where) label = `${where}: ${label}`;
      const type = file ? 'file' : el.tagName === 'SELECT' ? (el.multiple ? null : 'select') : el.tagName === 'TEXTAREA' || role === 'textbox' ? 'textarea' : list ? 'combobox' : kind === 'date' || kind === 'month' ? 'date' : 'text';
      if (!type || !label) continue;
      // "Resume Choose file" is the resume; a box that only reads a resume to prefill the form is not.
      const key = !file || /autofill|prefill|import|parse/i.test(label) ? null : /cover ?letter/i.test(label) ? 'cover_letter' : /^(?:upload |attach |add )?(?:your )?(?:r[e\u00e9]sum[e\u00e9]|cv|curriculum vitae)\b/i.test(label) ? 'resume' : null;
      out.push({ key, type, el, label, required: needs(el), ...(type === 'select' ? { options: [...el.options].filter(o => o.value).map(o => ({ label: o.text })) } : {}) });
    }
    return out;
  };

  CrewFill.register({
    name: 'generic',
    match: (loc, doc) => collect(doc).some(e => (e.type || '') !== 'hidden' && (e.type || '') !== 'search'),
    step: doc => { const h = [...doc.querySelectorAll('[aria-current=step], [aria-current=page][role=tab], h1')].find(shown); return (h && txt(h).slice(0, 60)) || 'single'; },
    fields: fieldsIn,
    // A widget around a real box: click the box, then trust only what the widget itself says (aria-checked).
    fill: async (f, value, u) => {
      const on = w => w.checked === true || w.getAttribute('aria-checked') === 'true', wraps = w => w.tagName !== 'INPUT' && w.querySelector('input[type=radio],input[type=checkbox]');
      const press = async (w, want) => { for (const t of [w.querySelector('input'), w, w.querySelector('label')]) { if (!t || on(w) === want) continue; u.click(t); await u.waitFor(() => on(w) === want, 500); } return on(w) === want; };
      if (f.type === 'checkbox' && wraps(f.el)) return press(f.el, !!value);
      if ((f.type !== 'radio' && f.type !== 'checkboxes') || !f.options.some(o => wraps(o.el))) return undefined;
      const picks = f.type === 'radio' ? [u.pick(f.options, value)] : [].concat(value).map(v => u.pick(f.options, v)); if (picks.some(p => !p)) return false;
      for (const p of picks) if (!on(p.el) && !await press(p.el, true)) return false; return true;
    },
    read: f => { // a list drawn as a button or box shows its choice, or a prompt
      if (f.type !== 'combobox' || 'value' in f.el && f.el.tagName === 'INPUT') return undefined;
      const t = clean(f.el.innerText || f.el.textContent); return /^(?:-+ ?)?(?:please )?(?:select|choose|pick)\b.{0,30}$/i.test(t) ? '' : t;
    },
    blockers: doc => {
      const list = collect(doc), out = [], pw = list.filter(e => e.type === 'password' && shown(e));
      if ([...doc.querySelectorAll('iframe')].some(i => /recaptcha\/(?:api2|enterprise)\/(?:bframe|anchor(?!.*size=invisible))|hcaptcha\.com|turnstile|captcha-delivery/.test(i.src) && shown(i) && i.getBoundingClientRect().height > 60)) out.push('captcha');
      if (list.some(e => shown(e) && (/one-time-code/.test(e.autocomplete || '') || (e.tagName === 'INPUT' && /\b(?:verification|security|one[- ]time|confirmation) (?:code|pin)\b/i.test(labelFor(e)))))) out.push('code');
      if (pw.length) out.push(pw.length > 1 || pw.some(e => e.autocomplete === 'new-password') ? 'create-account' : 'signin');
      return out;
    },
    errors: doc => {
      const out = collect(doc).filter(e => e.getAttribute('aria-invalid') === 'true' && shown(e)).map(e => ({ label: labelFor(e), message: refs(e, 'aria-errormessage') || refs(e, 'aria-describedby') || 'marked invalid' }));
      for (const e of doc.querySelectorAll('[role=alert]')) if (shown(e) && txt(e) && !out.some(x => x.message.includes(txt(e)))) out.push({ label: '', message: txt(e).slice(0, 200) });
      return out;
    },
  });
})();
