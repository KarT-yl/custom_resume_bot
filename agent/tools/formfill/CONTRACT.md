# Crew Fill contract

One plain-JavaScript filler, run inside an application page. No AI reads or types the fields.
`core.js` holds everything shared. `adapters/<platform>.js` holds only what differs per platform.
Plain browser JS (no imports, build step, network calls, storage or eval). Must work injected after page load.

## Adapter
```js
CrewFill.register({
  name: 'greenhouse',
  match: (loc, doc) => boolean,          // real host names, AND company-embedded versions by DOM marker
  step: (doc) => 'My Information',        // current wizard step, or 'single' for one-page forms
  fields: (doc) => [Field],               // every visible question on this step
  // optional, only when core's default handling fails on this platform:
  fill: async (field, value, util) => true | false | undefined,   // undefined = let core handle it
  read: (field) => string | string[] | boolean | undefined,       // value as the page now shows it
  addRow: async (section, util) => boolean,   // 'experience' | 'education' | ... repeatable sections
  rows: (section, doc) => [Element],          // containers of existing rows, in order
  blockers: (doc) => ['captcha' | 'signin' | 'create-account' | 'code'],  // visible human checks: stop
  errors: (doc) => [{label, message}],        // validation errors on screen
});
```
## Field
`{ key, label, type, required, el, options?, section?, row?, help? }`
- `key`: canonical key when the platform itself identifies the field (stable id/name/data-automation-id), else null. Core then matches by label.
- `type`: text | textarea | select | combobox | radio | checkbox | checkboxes | date | file
- `el`: the input, or the group container for radio/checkboxes. `options`: [{label, el?}] when readable without opening a menu.

Canonical keys: first_name last_name full_name preferred_name email phone phone_country phone_type address1 address2 city state postal_code country location linkedin website github resume cover_letter source work_authorized sponsorship current_company current_title salary start_date over_18 relocate gender race hispanic veteran disability pronouns;
in rows: job_title company job_location start end current description, school degree field_of_study gpa.

## util (from core)
`sleep(ms)`, `waitFor(fn, ms)`, `visible(el)`, `labelOf(el)`, `norm(text)`, `setValue(el, text)` (native setter + input/change/blur, React safe), `press(el, key)`, `click(el)` (pointer+mouse+click), `pick(optionEls, wanted)` (exact match first, then unique prefix; null when ambiguous, never a guess).

## Hard rules
- Never click Submit, Next, Save, Create Account or Sign In. Never tick a consent/terms box unless its answer was supplied.
- Never touch passwords, codes or CAPTCHAs: report them as blockers.
- Never guess. No supplied answer, or no exact option: leave it blank and report it.
- Read each value back after filling; success means the page shows it.
- Core attaches the resume and letter from the pack, first, because portals rebuild the form afterwards. Any other file is reported.
- `boxId` (optional): a stable id for the question when its input has none.
- Exact match only for school, company, job title and field of study.
