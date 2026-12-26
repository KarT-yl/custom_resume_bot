# Crew Fill

Fills job application forms from your saved answers with plain JavaScript. No AI picks or types anything. It never presses Next, Save, Create Account or Submit, never ticks an agreement, and never touches passwords or codes. Anything it cannot answer exactly is left blank and reported.

1. Copy `profile.example.json` to `profile.json` and put in your own answers. Read every rule: each is an answer given in your name.
2. Prepare a job in Crew Apply so it has a finished resume. Set `CREW_APPLY` to the app folder.
3. `python -B pack.py JOB_ID` builds the pack and loads the browser extension with it.
4. In Chrome, `chrome://extensions` > Developer mode > Load unpacked > the `extension` folder (after step 3, which creates the engine file).
5. Open the form, press **Fill this page**, read the report, check every field, and submit it yourself.

Portals: Greenhouse, Workday, Ashby, Lever, SmartRecruiters, Oracle Recruiting, Eightfold, Rippling, iCIMS and SuccessFactors, plus a general fallback. All are tested on practice pages. Only Greenhouse has been tried on a live form, so check every value on the first real form elsewhere. Ashby receives answers as they are filled, before you submit.

Tests: `bash tests/all.sh` (offline; needs Node with Playwright and Microsoft Edge). Design: `CONTRACT.md`.
`profile.json`, `jobs/`, `out/` and `extension/data/` are private and ignored by git.
