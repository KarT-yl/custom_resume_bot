// Usage: node tests/run.mjs [name ...]   Offline: mock pages, invented person, Edge headless.
import { createRequire } from 'module'; import fs from 'fs'; import path from 'path'; import { pathToFileURL, fileURLToPath } from 'url'; import os from 'os';
const require = createRequire(path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/x.js'));
const { chromium } = require('playwright');
const here = path.dirname(fileURLToPath(import.meta.url)), own = path.join(here, '../profile.json'), prof = JSON.parse(fs.readFileSync(fs.existsSync(own) ? own : path.join(here, '../profile.example.json')));
const decline = prof.answers.disability;
export const fake = { job: { company: '', questions: {}, answers: {} }, required_only: prof.required_only, rules: prof.rules,
  answers: { ...prof.answers, first_name: 'Dana', last_name: 'Sample', full_name: 'Dana Sample', preferred_name: 'Dee', email: 'dana@example.com', phone: '2025550143', address1: '1 Test Street', address2: 'Unit 2', postal_code: '77002', linkedin: 'https://linkedin.com/in/example', current_company: 'Acme', current_title: 'Analyst', salary: '90000', start_date_iso: '2027-01-15', race: decline, hispanic: decline, gender: decline, disability: decline },
  experience: [{ job_title: 'Analyst', company: 'Acme', job_location: 'Austin, Texas', start: '2025-01', end: '', current: true, description: 'Did work.' }, { job_title: 'Intern', company: 'Globex', job_location: 'Dallas, Texas', start: '2024-05', end: '2024-08', current: false, description: 'Helped.' }],
  education: prof.education, files: { resume: { name: 'Dana_Sample.pdf', b64: Buffer.from('%PDF-1.4 fake').toString('base64') } } };
let bad = 0; const check = (ok, what) => { if (!ok) bad++; console.log((ok ? 'ok   ' : 'FAIL ') + what); };
const b = await chromium.launch({ channel: 'msedge', headless: true });
const ctx = await b.newContext(); const only = process.argv.slice(2);
const open = async n => { const p = await ctx.newPage(); p.on('pageerror', e => console.log('page error', n, e.message)); await p.goto(pathToFileURL(path.join(here, n + '.html')).href); await p.waitForTimeout(300); return p; };
if (!only.length || only.includes('logic')) {
  const p = await open('basic');
  const ask = (label, type = 'text', required = true) => p.evaluate(([l, t, r, d]) => CrewFill._.answerFor({ label: l, type: t, required: r, key: null }, d), [label, type, required, fake]);
  const val = async (l, want) => { const a = await ask(l, 'radio'); check(JSON.stringify(a.value) === JSON.stringify(want), `${l} -> ${JSON.stringify(a.value)}`); };
  await val('Are you legally authorized to work in the United States?', true);
  await val('Are you authorized to work in the U.S. without sponsorship?', true);
  await val('Will you now or in the future require sponsorship for an employment visa (e.g. H-1B)?', false);
  await val('Do you now, or will you in the future, require sponsorship?', false);
  await val('Are you authorized to work in Canada?', undefined);
  await val('Are you a U.S. citizen or permanent resident?', undefined);
  await val('Are you 18 years of age or older?', true);
  await val('Current salary', undefined); await val('Desired salary', '90000');
  await val('Are you able to work without requiring sponsorship?', undefined);
  check((await ask('I agree to the terms', 'checkbox')).consent, 'consent is never answered by rule');
  check((await ask('Disability status', 'select', false)).value === undefined, 'optional disability question stays blank');
  const pk = (o, w) => p.evaluate(([o, w]) => (CrewFill._.pick(o.map(label => ({ label })), w) || {}).label ?? null, [o, w]);
  check(await pk(['Yes', 'No'], false) === 'No', 'pick exact'); check(await pk(['Social Media: Other', 'Other'], 'Other') === 'Other', 'pick exact over partial');
  check(await pk(['No, A', 'No, B'], 'No') === null, 'ambiguous pick is refused'); check(await pk(['Not sure', 'Yes'], 'No') === null, 'No is not Not sure');
  const wrong = await p.evaluate(d => CrewFill.run({ ...d, job: { company: 'Initech' } }), fake); check(/Initech/.test(wrong.error || ''), 'wrong employer: nothing filled');
  await p.close();
}
for (const n of fs.readdirSync(here).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5)).filter(n => !only.length || only.includes(n))) {
  const p = await open(n); await p.evaluate(() => { window.__sub = 0; document.addEventListener('submit', () => window.__sub++, true); });
  const r = await p.evaluate(d => CrewFill.run(d, { force: true }), fake);
  console.log(`\n== ${n}\n` + await p.evaluate(r => CrewFill.summary(r), r));
  check(!r.error && r.filled.length > 0, `${n}: filled ${r.filled?.length}`); check(!r.failed?.some(x => x.required), `${n}: no required field failed`); check(await p.evaluate(() => window.__sub) === 0, `${n}: nothing submitted`);
  if (r.files?.some(f => /resume/i.test(f.label))) check(r.files.some(f => /resume/i.test(f.label) && f.attached), `${n}: resume attached`);
  const files = fs.readdirSync(path.join(here, '../adapters')).filter(f => f.endsWith('.js') && f !== 'generic.js');
  const all = ['core.js', ...files.map(f => 'adapters/' + f)].map(f => fs.readFileSync(path.join(here, '..', f), 'utf8')).join('\n');
  const claims = await p.evaluate(js => { const mine = CrewFill; (0, eval)(js); const c = CrewFill.adapters.filter(a => { try { return a.match(location, document); } catch (e) { return false; } }).map(a => a.name); globalThis.CrewFill = mine; return c; }, all);
  check(claims.every(c => c === n), `${n}: no other portal claims this page (${claims})`);
  const again = await p.evaluate(d => CrewFill.run(d, { force: true }), fake); check(again.filled?.length === 0, `${n}: second run changes nothing (${again.filled})`);
  await p.close();
}
await b.close(); console.log(bad ? `\n${bad} FAILED` : '\nall passed'); process.exit(bad ? 1 : 0);
