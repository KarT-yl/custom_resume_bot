# Crew Apply

A personal job-search agent that runs on a Windows PC. It finds roles, checks whether they fit, rewrites a resume and cover letter for each one, fills in employer application forms when the owner asks, and keeps one record of what was sent. Claude Code and Codex both drive it from the same shared folder and database.

This public copy holds the code and generic documentation. Every candidate detail in it is a sample

## How it works

1. **Ask.** "Find roles", "prepare these", or "apply to 10". Only an apply request allows sending, up to the number asked for.
2. **Find.** The app searches public job feeds. The agent also reads employers' public Ashby, Greenhouse and Lever boards.
3. **Screen.** Each posting is compared with the resume and rated strong, stretch or weak. Pay floor, location and required answers are checked before any work is done.
4. **Tailor.** All experience bullets are rewritten for the role from verified facts only, rendered through Word into a one-page resume and letter, then looked over.
5. **Send.** The agent fills the employer's form in a browser, checks every field and submits once.
6. **Record.** A job counts as applied only when a confirmation page appears. Unclear results are never resent.
7. **Hand over.** Notes, a log and a handoff file let the other agent, or a new session, carry on without repeating work.

The rules the agent follows are in [agent/AGENT.md](agent/AGENT.md).

## Features

**Finding and ranking**
- Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio, Pinpoint, selected Workday boards, HiringCafe, Himalayas, Jobicy and Remotive
- Imports from links, pasted postings and saved job-alert emails
- Fit score and filters for date, location, pay and source
- Board screening script that drops senior roles, high experience minimums, low pay and citizenship requirements

**Documents**
- Evidence-based resume tailoring against a Word master, with a skills line that leads with the posting's skills
- Matching cover letter, PDF previews, versioned document vault and batch ZIP with an offline guide

**Applying**
- Browser-based form filling, the method the agent uses by default
- App-driven submit for supported forms, locked behind an exact, one-use authorization
- Multi-page Workday support with offline simulation
- Pauses for sign-in, CAPTCHA, emailed codes and personal questions

**Tracking**
- One SQLite database shared by the dashboard, command line and both agents
- Gmail reply tracking, read only
- A marker file so two agents never apply at once

**Safety**
- Postings, pages and emails are treated as untrusted data and cannot give instructions
- Employer bans on AI-written applications are held, not worked around
- No invented skills, results or answers

## Repository map

| Part | Location |
| --- | --- |
| Agent rules, skill, lessons and helper scripts | [agent](agent) |
| Dashboard and app | [outputs/Astra Apply](outputs/Astra%20Apply) |
| Browser automation | [engine](outputs/Astra%20Apply/engine) |
| Job agent installer | [integration](outputs/Astra%20Apply/integration) |
| Resume skill | [resume-agent](resume-agent) |
| Discovery and preparation helpers | [work](work) |
| Demo tour source | [work/tour](work/tour) |
| Offline tests | [tests](outputs/Astra%20Apply/tests) |

What changed and when is in [CHANGELOG.md](CHANGELOG.md).

The app was first called Astra Apply. Folder names keep the old name so existing installs keep working.

## Install locally

1. Use Windows with Codex's bundled Python and Node runtimes, Microsoft Edge and desktop Word. Keep this checkout in a stable location.
2. Copy the contents of resume-agent into %USERPROFILE%\.codex\skills\resume-agent. Preserve any existing private assets. If CODEX_HOME is set, use its skills folder instead.
3. Run "outputs/Astra Apply/integration/install.py" with bundled Python to install job-agent. It updates the job-agent skill and points it at this checkout. Reinstall after moving the checkout.
4. In the installed resume-agent/assets folder, supply base.docx and copy [candidate.example.json](outputs/Astra%20Apply/candidate.example.json) to candidate.local.json. Replace every sample fact with verified information. Use the lowercase SHA-256 of base.docx for master_sha256. Keep both files outside Git.
5. Open "outputs/Open Crew Apply.cmd", configure the profile, search preferences and saved answers, then review the first document package before authorizing any submissions. The default database lives under %LOCALAPPDATA%\AstraApply. ASTRA_DATA selects a test workspace and disables private document generation.

## Template requirements

This version expects a specific Word layout. Run the installed scripts/tailor.py without arguments to inspect paragraph and text indices privately. Check the mappings before using a new template. Paragraph 0 contains the name, paragraph 3 the education record, and runs 4.4 through 4.8 the skills. The master_role must match a single text node in paragraph 6. Map the 12 evidence entries to bullets 7-12, 14-15, 17-18 and 20-21 in employer order. Each entry contains the employer, keywords, full bullet and short bullet. Review the letter rules in tailoring.py for consistency with your evidence.

## Offline checks

From outputs/Astra Apply, run each suite in a separate bundled Python process.

    python -m unittest discover -s tests -p test_astra.py
    python -m unittest discover -s tests -p test_reader.py
    python -m unittest discover -s tests -p test_workflows.py

The private Word export test is skipped in the public sandbox. See the [application guide](outputs/Astra%20Apply/README.md) for dashboard and workflow details. The optional work scripts assume the application directory as their working directory.

## Privacy

This repository never holds the candidate profile, resume master, saved answers, application history, database or credentials. Those stay on the owner's PC and in a private backup.
