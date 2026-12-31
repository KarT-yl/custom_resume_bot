"""Fill an application form with Playwright and Crew Fill, in the installed Brave browser.

  python play.py JOB_ID URL [--letter]            fill only, save a screenshot, send nothing
  python play.py JOB_ID URL [--letter] --submit   fill, then press Submit once
  python play.py JOB_ID URL [--letter] --hand-over  fill, leave the window open for the person to
                                                    press Submit and pass any CAPTCHA or emailed code

What Crew Fill leaves over goes in jobs/JOB_ID.json:
  {"questions": {"The exact question": "answer"},
   ("not_arbitration" holds one exact phrase, read by hand, that uses the word outside an agreement)
   (a step {"do": "q", "at": "part of the question", "value": "answer"} finds the control itself)
   "steps": [{"at": "<Playwright selector>", "do": "click|fill|check|choose|select", "value": "..."}]}
"choose" types into a search dropdown and clicks the first matching option.

It never solves a CAPTCHA, never hides that the browser is automated, and will not submit while a
required field is empty, a step failed, a human check shows or the page mentions arbitration.
"""
import contextlib, io, json, os, pathlib, re, sys, time
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
BRAVE = next((str(b) for b in (pathlib.Path(os.environ.get(v, '')) / 'BraveSoftware/Brave-Browser/Application/brave.exe'
                               for v in ('PROGRAMFILES', 'LOCALAPPDATA', 'PROGRAMFILES(X86)')) if b.is_file()), None)
sys.path.insert(0, str(HERE))
import pack  # noqa: E402  (also puts Crew Apply on the path)

DONE = re.compile(r"application (?:was |has been )?(?:successfully )?(?:submitted|received|sent)|successfully submitted"
                  r"|thank(?:s| you) for (?:applying|your application)|we(?:'|\u2019)ve received your application", re.I)
# Required inputs that still show nothing, as the browser itself sees them.
EMPTY = r"""() => {
  const shown = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const name = e => ((e.labels && e.labels[0] && e.labels[0].innerText) || e.getAttribute('aria-label') || e.name || e.id || e.type || e.tagName).trim().slice(0, 90);
  const out = [];
  for (const e of document.querySelectorAll('input[required],textarea[required],select[required],[aria-required="true"]')) {
    if (!/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) || e.type === 'hidden' || e.type === 'file' || e.getAttribute('aria-hidden') === 'true' || e.tabIndex < 0) continue;
    if (e.type === 'radio' || e.type === 'checkbox') {
      const group = e.name ? [...document.getElementsByName(e.name)] : [e];
      if (!group.some(x => x.checked)) out.push(name(e));
      continue;
    }
    const combo = e.closest('.select__container, .select__control');
    if (combo) { if (!combo.querySelector('.select__single-value,.select__multi-value')) out.push(name(e)); continue; }
    if (shown(e) && !e.value) out.push(name(e));
  }
  // Ashby marks a required question on its label; its Yes/No buttons and radios carry no required attribute.
  for (const f of document.querySelectorAll('[data-field-path]')) {
    const label = f.querySelector('label');
    if (!label || !/required/i.test(label.className)) continue;
    const yesno = f.querySelector('.ashby-application-form-input-yesno'), picks = [...f.querySelectorAll('input[type=radio],input[type=checkbox]')];
    if (yesno ? !yesno.querySelector('[aria-pressed="true"]') : picks.length && !picks.some(x => x.checked)) out.push(label.innerText.trim().slice(0, 90));
  }
  return [...new Set(out)];
}"""
# A challenge a person has to solve: a large, visible CAPTCHA frame, not the small corner badge.
CODE = re.compile(r'verification code was sent|enter the \d+-character code|security code', re.I)
CAPTCHA = r"""() => [...document.querySelectorAll('iframe[src*="recaptcha"],iframe[src*="hcaptcha"],iframe[src*="turnstile"]')].some(i => {
  const r = i.getBoundingClientRect(), s = getComputedStyle(i);
  return !i.closest('.grecaptcha-badge') && r.width > 100 && r.height > 60 && r.bottom > 0 && s.visibility !== 'hidden';
})"""


def pick(page, combo, value):
    """Type into a search dropdown and click the option that reads exactly as wanted."""
    combo.click(); combo.press_sequentially(value[:30], delay=30); page.wait_for_timeout(1800)
    options = page.get_by_role('option')
    exact = options.filter(has_text=re.compile(r'^\s*' + re.escape(value) + r'\s*$'))
    # Never a bare substring: "No" is inside "previously ... not currently".
    starts = options.filter(has_text=re.compile(r'^\s*' + re.escape(value) + r'(?!\w)', re.I))
    anywhere = options.filter(has_text=re.compile(r'(?<!\w)' + re.escape(value) + r'(?!\w)', re.I))
    (exact if exact.count() else starts if starts.count() else anywhere).first.click()


def answer(page, question, value):
    """Answer a question found by its wording: text box, Yes/No buttons, radio, checkbox or dropdown."""
    named = page.get_by_role('combobox', name=re.compile(re.escape(question).replace('/', r'\/'), re.I))
    if named.count():
        pick(page, named.first, value); return
    box = page.locator('[data-field-path], li.application-question, .application-question, .field-wrapper, fieldset').filter(has_text=question).last
    if box.locator('textarea').count():
        box.locator('textarea').first.fill(value); return
    if box.locator('select').count():
        box.locator('select').first.select_option(label=value); return
    combo = box.locator('input[role=combobox]')
    if combo.count():
        pick(page, combo.first, value); return
    button = box.get_by_role('button', name=value, exact=True)
    if button.count():
        if button.first.get_attribute('aria-pressed') != 'true':  # Ashby's Yes/No toggles off on a second click
            button.first.click()
        return
    if box.locator('input[type=radio], input[type=checkbox]').count():
        choice = box.locator('label').filter(has_text=re.compile(r'^\s*' + re.escape(value) + r'\s*$'))
        if not choice.count():
            choice = box.locator('label').filter(has_text=value)
        if choice.count():
            # Ashby's radios switch off on a second click, so leave one that is already chosen.
            if not choice.first.evaluate('l => !!(l.control && l.control.checked)'):
                choice.first.click()
        else:
            box.get_by_label(value).first.check()
        return
    box.locator('input:not([type=hidden]):not([type=file])').first.fill(value)


def step(page, s):
    if s['do'] == 'wait':  # let a page finish re-reading the uploaded resume before answering
        page.wait_for_timeout(int(s['value'])); return
    if s['do'] == 'q':
        answer(page, s['at'], s['value']); page.wait_for_timeout(300); return
    at, do, value = page.locator(s['at']).first, s['do'], s.get('value', '')
    if do == 'click': at.click()
    elif do == 'fill': at.fill(value)
    elif do == 'check': at.check()
    elif do == 'select': at.select_option(label=value)
    elif do == 'choose':
        at.click(); at.press_sequentially(value, delay=40); page.wait_for_timeout(1500)
        page.get_by_role('option').filter(has_text=s.get('option', value)).first.click()
    else: raise ValueError('unknown step ' + do)
    page.wait_for_timeout(300)


def linked_arbitration(page, context):
    """Terms are often behind a link: read each linked terms page and report any that bind to arbitration."""
    links = page.evaluate("""() => [...document.querySelectorAll('a[href]')].filter(a => /terms|agreement|arbitrat/i.test(a.innerText + ' ' + a.href) && !/\\.pdf($|\\?)/i.test(a.href)).map(a => a.href)""")
    bad = []
    for link in [x for x in dict.fromkeys(links) if x.startswith('http') and 'ashbyhq.com/terms' not in x][:4]:
        other = context.new_page()
        try:
            other.goto(link, wait_until='domcontentloaded', timeout=20000); other.wait_for_timeout(3000)
            if re.search('arbitrat', other.locator('body').inner_text(), re.I):
                bad.append(link)
        except Exception:
            bad.append('could not read ' + link)
        finally:
            other.close()
    return bad


def held_by_other():
    mark = HERE.parent.parent / 'APPLYING.txt'
    return mark.exists() and 'Codex' in mark.read_text('utf-8', errors='replace')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 2 or not args[0].isdigit():
        raise SystemExit(__doc__)
    idx, url, submit = int(args[0]), args[1], '--submit' in sys.argv
    with pack.conn() as db:
        stage = db.execute('select stage from jobs where id=?', (idx,)).fetchone()[0]
    if stage in ('applied', 'uncertain'):
        raise SystemExit(f'Job {idx} is already {stage}. Not sending it again.')
    if submit and held_by_other():
        raise SystemExit('APPLYING.txt is held by Codex.')
    with contextlib.redirect_stdout(io.StringIO()) as said:
        pack.build(idx, '--letter' in sys.argv)
    packed = json.loads(said.getvalue().strip().splitlines()[-1])
    out = HERE / 'out' / str(idx)
    spec = HERE / 'jobs' / f'{idx}.json'
    spec = json.loads(spec.read_text('utf-8')) if spec.exists() else {}
    result = {'job': idx, 'company': packed['company'], 'title': packed['title'], 'salary': packed['salary']}

    if not BRAVE:
        raise SystemExit('Brave is not installed. Install it, or change BRAVE to another Chromium browser.')
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=BRAVE, headless=False)
        context = browser.new_context(viewport={'width': 1280, 'height': 900})
        page = context.new_page()
        page.set_default_timeout(15000)
        page.goto(url, wait_until='domcontentloaded')
        page.locator('input[type=file]').first.wait_for(state='attached', timeout=30000)
        page.wait_for_timeout(2000)
        # Injected over the debugging protocol, so a page's script policy does not get in the way.
        context.new_cdp_session(page).send('Runtime.evaluate', {'expression': (out / 'fill.js').read_text('utf-8')})
        report = page.evaluate('async () => await CrewFill.run(CrewFill.data)')
        page.wait_for_timeout(1500)
        failed = []
        for n, s in enumerate(spec.get('steps', [])):
            try: step(page, s)
            except Exception as e: failed.append(f"step {n + 1} {s['do']} {s['at']}: {str(e).splitlines()[0][:120]}")
        page.wait_for_timeout(1500)
        text = page.locator('body').inner_text()
        result.update(
            filled=len(report.get('filled', [])), error=report.get('error'),
            needs=[x['label'][:100] + (' [' + ' | '.join(x['options'][:8]) + ']' if x.get('options') else '') for x in report.get('needAnswer', [])],
            could_not=[f"{x['label'][:100]}: {x['why']}" for x in report.get('failed', [])],
            agreements=[('required: ' if x['required'] else 'optional: ') + x['text'][:200] for x in report.get('agreements', [])],
            files=[f"{x['label'][:40]}: {x['attached'] or 'none'}" for x in report.get('files', [])],
            steps_failed=failed, still_empty=page.evaluate(EMPTY), captcha=page.evaluate(CAPTCHA),
            arbitration=bool(re.search('arbitrat', text.replace(spec.get('not_arbitration') or '\0', ''), re.I)) or linked_arbitration(page, context), warnings=report.get('warnings', []))
        page.screenshot(path=str(out / 'filled.png'), full_page=True)

        if submit:
            stop = [k for k in ('error', 'steps_failed', 'still_empty', 'captcha', 'arbitration') if result[k]]
            if not any(f.endswith('.pdf') for f in result['files']):
                stop.append('no resume attached')
            if stop:
                result['sent'] = 'no: ' + ', '.join(stop)
            else:
                button = page.get_by_role('button', name=re.compile(r'^\s*submit( (your )?application)?\s*$', re.I)).last
                before = bool(DONE.search(text))
                button.click()
                result['sent'] = 'unclear'
                for _ in range(45):
                    time.sleep(1)
                    try:
                        now = page.locator('body').inner_text()
                        hit = None if before else DONE.search(now)
                        if hit or re.search(r'/(thanks|confirmation)\b', page.url):
                            result['sent'] = 'confirmed'
                            result['wording'] = (now[hit.start():hit.start() + 160] if hit else page.url).replace('\n', ' ')
                            break
                        if CODE.search(now):
                            result['sent'] = 'no: the site emailed a code to confirm a person is applying'
                            break
                        if page.evaluate(CAPTCHA):
                            result['sent'] = 'no: a human check appeared'
                            break
                    except Exception:
                        pass  # the page is moving to its confirmation
                page.wait_for_timeout(1000)
                page.screenshot(path=str(out / 'sent.png'), full_page=False)
        if '--hand-over' in sys.argv:
            result['sent'] = 'waiting for the person to press Submit'
            (out / 'play.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), 'utf-8')
            print(json.dumps(result, ensure_ascii=True), flush=True)
            page.bring_to_front()
            before = bool(DONE.search(text))
            for _ in range(5400):  # up to three hours
                time.sleep(2)
                if page.is_closed() or not browser.is_connected():
                    result['sent'] = 'window closed without a confirmation'
                    break
                try:
                    now = page.locator('body').inner_text(timeout=5000)
                    hit = None if before else DONE.search(now)
                    if hit or re.search(r'/(thanks|confirmation)\b', page.url):
                        result['sent'] = 'confirmed'
                        result['wording'] = (now[hit.start():hit.start() + 160] if hit else page.url).replace('\n', ' ')
                        page.screenshot(path=str(out / 'sent.png'))
                        break
                except Exception:
                    pass
        browser.close()

    (out / 'play.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), 'utf-8')
    print(json.dumps(result, ensure_ascii=True, indent=1))


if __name__ == '__main__':
    main()
