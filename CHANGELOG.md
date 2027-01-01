# Changelog

## 1 January 2027
- Generic agent rules: a referral check before every submit, and skip-and-continue when an application needs the user.

## 31 December 2026
- Job-type priorities: rank matches by tier (push hardest, push, fine, backup, fewer), rule out unwanted role types, optionally keep SAP/ERP roles only when about SAP AI, and keep solutions engineering to entry level above a pay floor.
- `cli.py pipeline`: unsent matches, best first, with who to message before applying. Sends nothing.
- Form filler: Ashby Yes/No buttons and radios are no longer switched off by a second click, and unanswered required Ashby questions are caught.

## 29 December 2026, Brave and answer-by-question steps

- `play.py` runs in Brave.
- New steps: `{"do": "q"}` answers a question found by its wording; `{"do": "wait"}` lets a page finish reading the resume.
- Dropdown answers are never matched by bare substring ("No" is inside "not currently").
- `not_arbitration` holds one exact phrase, read by hand, that is not an agreement.

## 29 December 2026, Playwright

**New**
- `agent/tools/formfill/play.py`: fills a form with Playwright and Crew Fill in Edge, submits on request, or hands the filled window to a person. It refuses when a required field is empty, a CAPTCHA shows or arbitration terms are found.

**Changed**
- A single tick box is ticked only for a yes answer.

## 28 December 2026, resume bullets

**New**
- Writing rules for hand-written bullets (`bullet_rules.py`). `prepare --custom` refuses a bullet already used for another job, a number that is not in the master or the fact file, fewer than 3 bullets for an employer, or fewer than 4 bullets showing AI work in the current job.
- Fact file: a Markdown file with a `## Numbers` section. Set its path with `CREW_FACTS`; the default is `Documents/Job Agent/EXPERIENCE_BANK.md`.
- Extra bullets: add `"extra": {"12": ["..."], "15": ["..."]}` to the edits to place more bullets after paragraph 12, 15, 18 or 21. Each copies the format of the bullet above it.

**Changed**
- The first bullet now uses the same text size as the others.

## 28 December 2026

**New**
- Job boards: Workable, Recruitee, Personio and Pinpoint, from search settings or a pasted posting link. Discovery, tailoring and tracking only. The app does not inspect or submit their forms.
- Deep search also reads Hugging Face, Spotify and Bosch Group.

## 25 December 2026

**New**
- Crew Fill (`agent/tools/formfill`): fills application forms from saved answers with plain JavaScript, through a small browser extension. Covers Greenhouse, Workday, Ashby, Lever, SmartRecruiters, Oracle, Eightfold, Rippling, iCIMS and SuccessFactors, plus a general fallback.
- It never submits, signs in, ticks agreements or guesses. It reports what is left for a person.
- Tested offline on practice pages; only Greenhouse has been tried on a live form.

## 23 December 2026

**New**
- Connections: import LinkedIn's Connections.csv, see who you know at each job's company, and record referral requests and replies. Nothing is sent for you.
- Jobs where you know someone rank higher. A connection never makes an unqualified job count as a match.
- New commands: `who`, `network`, `people-import`, `referral`.

## 22 December 2026

**New**
- Shared agent folder: Claude Code and Codex follow one set of rules, saved answers, notes and log.
- Handoff files so a new session or the other agent can continue a run safely.
- Helper scripts that screen employers' public job boards and list each form's required questions.
- `--skip-input` option: an app-driven run stops at a personal step without waiting for input.
- Renamed from Astra Apply to Crew Apply.

**Fixed**
- Ashby: resume uploads to Ashby's signed storage are recognised, and a form that re-renders is still matched to the inspected one.
- Required-field detection reads the question's own heading, including markers added by CSS.
- Workday: waits for the real first step and stops if Workday returns to the posting.
- Submission confirmation matching is stricter.
- Safety filter, eligibility, search and engineer-title fixes, with regression tests.

**Rules**
- Fit comes before volume, with a 50 percent threshold for stretch roles.
- Target roles moved toward solutions consulting, product and go-to-market.
- One agent applies at a time.

## 21 December 2026

**Fixed**
- Work-authorization answers: only complete US questions are answered automatically. Unclear ones go to the owner.
- Real bans on AI-written applications are held. Postings that only mention AI are not.
- Search runs several titles across scans, retries failures and reads Workday and country-wide locations correctly.
- The skills line fills up with the master's skills instead of stopping at about ten, including for implementation roles.

**Learned**
- Browser form filling confirmed far more reliably than automatic submit, so it became the default.
- Never send a batch before checking the first result.

## 20 December 2026

- Reconstructed baseline: dashboard, job and resume agents, browser engine, tests and tour sources.
