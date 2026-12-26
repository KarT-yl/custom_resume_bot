/* Rippling Recruiting (ats.rippling.com/<company>/jobs/<id>/apply). Class names are generated, so only data-testid, data-input and roles are used. See research/other-portals.md. */
(() => {
  'use strict';
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const shown = el => !!el && el.isConnected && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
  const clean = s => String(s || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim();
  const txt = el => el ? clean(el.innerText || el.textContent) : '';
  const FIELD = '[data-testid="field"]';
  const NAMES = { first_name: 'first_name', last_name: 'last_name', email: 'email', phone_number: 'phone', current_company: 'current_company', linkedin_link: 'linkedin', linkedin: 'linkedin', website: 'website', github: 'github' };
  const formOf = doc => all(doc, 'form').find(f => f.querySelector(FIELD));
  // A custom question has no label of its own: its text is in the block just before the field.
  const before = field => {
    for (let e = field; e && e.tagName !== 'FORM'; e = e.parentElement) {
      let p = e.previousElementSibling; while (p && !txt(p)) p = p.previousElementSibling;
      if (p) return p.matches(FIELD) || p.querySelector(FIELD) ? '' : p.querySelector('p') ? txt(p.querySelector('p')) : txt(p);
      if (e.parentElement && all(e.parentElement, FIELD).length > 1) break;
    }
    return '';
  };
  const labelFor = (field, el) => {
    const by = (el.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => txt(el.ownerDocument.getElementById(i))).filter(Boolean).join(' ');
    return by || txt(field.querySelector('[id^="field-"][id$="-label"]')) || before(field) || clean(el.getAttribute('aria-label') || el.placeholder);
  };
  const face = el => el.closest('[data-testid="select-controller"]') || el;
  const blank = t => !t || /^(?:select(?: one)?|search|please select)?[.\u2026]*$/i.test(t);

  const fieldsIn = doc => {
    const form = formOf(doc), out = []; if (!form) return out;
    for (const field of all(form, FIELD)) {
      if (field.parentElement.closest(FIELD)) { // the phone number holds its own country code list
        const code = field.querySelector('[role=combobox]'); if (code && shown(code)) out.push({ key: 'phone_country', type: 'combobox', el: code, label: 'Phone country code', required: false }); continue;
      }
      const mine = sel => all(field, sel).filter(e => e.closest(FIELD) === field), file = mine('input[type=file]')[0], group = mine('[role=radiogroup]')[0], starred = /\*/.test(field.textContent);
      if (file) { const id = (file.dataset.testid || '').replace('input-', ''); out.push({ key: ['resume', 'cover_letter'].includes(id) ? id : null, type: 'file', el: file, box: field, label: id === 'resume' ? 'Resume' : id === 'cover_letter' ? 'Cover letter' : before(field) || 'File', required: starred || file.getAttribute('aria-required') === 'true' }); continue; }
      if (group) {
        const options = all(group, '[role=radio]').map(r => ({ el: r.querySelector('input[type=radio]') || r, label: (r.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => txt(doc.getElementById(i))).filter(Boolean).join(' ') || txt(r) }));
        const label = (group.getAttribute('aria-labelledby') ? labelFor(field, group) : before(field)) || options.map(o => o.label).join(' / ');
        out.push({ key: null, type: 'radio', el: group, label, required: group.getAttribute('aria-required') === 'true' || starred, options }); continue;
      }
      const boxes = mine('input[type=checkbox]').filter(e => shown(e) || shown(e.parentElement));
      if (boxes.length) {
        const one = i => txt(i.labels && i.labels[0]) || (i.getAttribute('aria-labelledby') || '').split(/\s+/).map(x => txt(doc.getElementById(x))).join(' ').trim() || txt(i.parentElement);
        if (boxes.length === 1) out.push({ key: null, type: 'checkbox', el: boxes[0], label: one(boxes[0]) || before(field), required: boxes[0].required || boxes[0].getAttribute('aria-required') === 'true' });
        else out.push({ key: null, type: 'checkboxes', el: field, label: before(field) || labelFor(field, field), required: starred, options: boxes.map(i => ({ el: i, label: one(i) })) }); continue;
      }
      const el = mine('[role=combobox], textarea, select, input:not([type=hidden]):not([type=file])').find(shown); if (!el) continue;
      const list = el.getAttribute('role') === 'combobox', auto = !list && el.getAttribute('aria-autocomplete') === 'list', label = labelFor(field, el);
      out.push({ key: NAMES[el.dataset.input] || (/^location$/i.test(label) ? 'location' : null), type: list || auto || /^location$/i.test(label) ? 'combobox' : el.tagName === 'TEXTAREA' ? 'textarea' : el.tagName === 'SELECT' ? 'select' : 'text', el, label, required: el.required || el.getAttribute('aria-required') === 'true' });
    }
    return out;
  };

  // "Austin, Texas" and "Austin, TX, USA" are the same place. The city must match exactly and the rest must agree.
  const STATES = Object.fromEntries('al:alabama,ak:alaska,az:arizona,ar:arkansas,ca:california,co:colorado,ct:connecticut,de:delaware,dc:district of columbia,fl:florida,ga:georgia,hi:hawaii,id:idaho,il:illinois,in:indiana,ia:iowa,ks:kansas,ky:kentucky,la:louisiana,me:maine,md:maryland,ma:massachusetts,mi:michigan,mn:minnesota,ms:mississippi,mo:missouri,mt:montana,ne:nebraska,nv:nevada,nh:new hampshire,nj:new jersey,nm:new mexico,ny:new york,nc:north carolina,nd:north dakota,oh:ohio,ok:oklahoma,or:oregon,pa:pennsylvania,ri:rhode island,sc:south carolina,sd:south dakota,tn:tennessee,tx:texas,ut:utah,vt:vermont,va:virginia,wa:washington,wv:west virginia,wi:wisconsin,wy:wyoming,us:united states,usa:united states'.split(',').map(p => p.split(':')));
  const parts = s => String(s).split(',').map(p => clean(p).toLowerCase()).filter(Boolean).map((p, i) => i ? STATES[p] || p : p);
  const samePlace = (want, option) => { const a = parts(want), b = parts(option); let at = 0; return a.length > 1 && a[0] === b[0] && a.slice(1).every(p => { const i = b.indexOf(p, at + 1); if (i < 0) return false; at = i; return true; }); };
  const picked = new WeakMap();
  // The country code box shows "+1 US", its list may say "United States +1": compare both by country name.
  const land = t => { const s = clean(String(t).replace(/\(?\+\d[\d\s-]*\)?/g, ' ')); try { if (/^[A-Z]{2} - /.test(s)) return s.slice(5); return /^[A-Z]{2}$/.test(s) ? new Intl.DisplayNames(['en'], { type: 'region' }).of(s) : s; } catch (e) { return s; } };
  const options = doc => all(doc, '[data-testid="popper"] [role=option], [role=listbox] [role=option]').filter(o => shown(o) && o.getAttribute('aria-disabled') !== 'true').map(el => ({ el, label: txt(el.querySelector('[data-testid="menuListLabel"]') || el) }));

  CrewFill.register({
    name: 'rippling',
    match: (loc, doc) => !!formOf(doc) && (/(^|\.)rippling\.com$/.test(loc.hostname) || !!doc.querySelector(`${FIELD} [data-testid^="input-"]`)),
    step: () => 'single',
    fields: fieldsIn,
    fill: async (f, value, u) => {
      if (f.type !== 'combobox') return undefined;
      const doc = f.el.ownerDocument, input = f.el.tagName === 'INPUT', place = f.key === 'location', wants = [].concat(value === true ? 'Yes' : value === false ? 'No' : value).map(String).filter(Boolean);
      if (options(doc).length) { u.press(f.el, 'Escape'); await u.waitFor(() => !options(doc).length, 800); } // close the previous list
      const was = input ? f.el.value : '';
      const match = () => {
        const list = options(doc).map(o => f.key === 'phone_country' ? { ...o, label: land(o.label) } : o), hit = place ? list.find(o => wants.some(w => u.norm(w) === u.norm(o.label))) : u.pick(list, wants); if (hit) return [hit, null];
        if (place) for (const w of wants) { const same = list.filter(o => samePlace(w, o.label)); if (same.length === 1) return [same[0], w]; }
        return null;
      };
      u.click(f.el); await u.waitFor(() => options(doc).length, place ? 300 : 1200);
      let hit = match();
      const tries = [...new Set([...wants, ...(place ? wants.filter(w => w.includes(',')).map(w => w.split(',')[0]) : [])])];
      for (const q of input && !hit ? tries : []) { u.setValue(f.el, q, false); hit = await u.waitFor(match, 3500); if (hit) break; }
      if (!hit) { if (input && f.el.value !== was) u.setValue(f.el, was, false); u.press(f.el, 'Escape'); return false; }
      const name = hit[0].label; u.click(hit[0].el); await u.sleep(150);
      if (hit[1]) picked.set(f.el, { shown: name, wanted: hit[1] });
      return true;
    },
    read: f => {
      if (f.type === 'file') { const m = (f.box.innerText || '').split('\n').map(s => s.trim()).find(s => /^[^,/]{1,120}\.(?:pdf|docx?)$/i.test(s) && !/^\./.test(s)); return (f.el.files && f.el.files[0] && f.el.files[0].name) || m || ''; }
      if (f.type !== 'combobox') return undefined;
      const t = (f.el.tagName === 'INPUT' && f.el.value) || txt(face(f.el)); if (blank(t)) return ''; if (f.key === 'phone_country') return land(t);
      const p = picked.get(f.el); return p && t.startsWith(p.shown) ? p.wanted : t;
    },
    blockers: doc => all(doc, '#turnstile-container iframe, iframe[src*="turnstile"], iframe[src*="challenges.cloudflare"]').some(i => shown(i) && i.getBoundingClientRect().height > 30) ? ['captcha'] : [],
    errors: doc => { const form = formOf(doc); return form ? all(form, '[aria-invalid=true]').filter(shown).map(e => { const fd = e.closest(FIELD); return { label: fd ? labelFor(fd, e) : '', message: 'marked invalid' }; }) : []; },
  });
})();
