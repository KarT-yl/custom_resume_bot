// Loads a copy of the extension with invented data in Edge and presses its button on a mock Lever page. Offline.
import { createRequire } from 'module'; import fs from 'fs'; import path from 'path'; import os from 'os'; import { fileURLToPath } from 'url';
const require = createRequire(path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/x.js'));
const { chromium } = require('playwright');
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.join(here, '..'), tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'crewfill-'));
const ext = path.join(tmp, 'ext'); fs.mkdirSync(path.join(ext, 'data'), { recursive: true });
for (const f of ['manifest.json', 'background.js', 'panel.js']) fs.copyFileSync(path.join(root, 'extension', f), path.join(ext, f));
const names = fs.readdirSync(path.join(root, 'adapters')).filter(f => f.endsWith('.js')).sort((a, b) => (a === 'generic.js') - (b === 'generic.js') || a.localeCompare(b));
fs.writeFileSync(path.join(ext, 'fill-engine.js'), ['core.js', ...names.map(n => 'adapters/' + n)].map(f => fs.readFileSync(path.join(root, f), 'utf8')).join('\n'));
const prof = JSON.parse(fs.readFileSync(path.join(root, fs.existsSync(path.join(root, 'profile.json')) ? 'profile.json' : 'profile.example.json')));
fs.writeFileSync(path.join(ext, 'data/job.json'), JSON.stringify({ job: { id: 0, company: 'Example Co', title: 'Tester' }, rules: prof.rules, required_only: prof.required_only, answers: { first_name: 'Dana', last_name: 'Sample', full_name: 'Dana Sample', email: 'dana@example.com', phone: '2025550143', current_company: 'Acme' }, experience: [], education: [], files: { resume: { name: 'Dana_Sample.pdf', b64: Buffer.from('%PDF-1.4').toString('base64') } } }));
const ctx = await chromium.launchPersistentContext(path.join(tmp, 'profile'), { channel: 'msedge', headless: true, ignoreDefaultArgs: ['--disable-extensions'], args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
const html = fs.readFileSync(path.join(here, 'lever.html'), 'utf8').replace(/<script src="\.\.\/[^>]*><\/script>/g, '');
await ctx.route('**/*', r => r.request().url().startsWith('https://jobs.lever.co/') ? r.fulfill({ contentType: 'text/html', body: html }) : r.request().url().startsWith('chrome') ? r.continue() : r.abort());
let bad = 0; const check = (ok, what) => { if (!ok) bad++; console.log((ok ? 'ok   ' : 'FAIL ') + what); };
const p = await ctx.newPage(); await p.goto('https://jobs.lever.co/exampleco/1/apply');
const button = p.locator('#crew-fill-button');
const there = await button.waitFor({ timeout: 10000 }).then(() => true, () => false); check(there, 'panel appears');
if (there) {
  await p.evaluate(() => document.getElementById('crew-fill-button').click()); await p.waitForTimeout(500);
  check(await p.locator('#crew-fill-report').textContent() === '', 'the page itself cannot press the button');
  await button.click(); await p.waitForFunction(() => /READY|NEEDS|Stopped|pack is for/.test(document.getElementById('crew-fill-report').textContent), null, { timeout: 30000 });
  const report = await p.locator('#crew-fill-report').textContent(); console.log(report);
  check(/Filled [1-9]/.test(report), 'button fills the form'); check(/Dana_Sample\.pdf/.test(report), 'resume attached'); check(!/dana@example/.test(report), 'report shows no answers');
  check(await p.locator('input[name=email]').inputValue() === 'dana@example.com', 'email is on the page');
}
await ctx.close(); fs.rmSync(tmp, { recursive: true, force: true }); console.log(bad ? bad + ' FAILED' : 'all passed'); process.exit(bad ? 1 : 0);
