# Crew Apply

A local Windows dashboard and Codex skill for a personal job search.

[Open dashboard](http://127.0.0.1:48771/) · [Discover](http://127.0.0.1:48771/#discover) · [Resume vault](http://127.0.0.1:48771/#files) · [Profile & answers](http://127.0.0.1:48771/#profile)

## Start here

Double-click [Open Crew Apply.cmd](../Open%20Crew%20Apply.cmd) in the outputs folder. It opens the running copy or starts a new one. The browser connects to this PC only. Closing a tab leaves the server available. Use **Search settings → Quit Crew Apply** to stop it. Opening the launcher again restores the same workspace.

- **Find jobs** runs a standard or expanded search. Choose **Find jobs only** or prepare up to 30 document packages. Select **New listings only** for roles Crew Apply has never recorded. A source can return fewer matches. Some feeds reuse recent results.
- **Discover** ranks jobs and lets you filter by date, location mode, source, pay, and fit. Use **All jobs** to see stored listings outside your preferences. The score measures text and preference overlap. Check the full description, eligibility and location before deciding.
- **Add jobs** imports one or more links, a full posting, or a saved job alert. **More sources** opens searches on additional sites. For LinkedIn and Indeed, use an employer URL, a pasted posting, or a saved alert email. A link-only lead needs a description. Use **Link employer page** to associate a verified employer posting with the same role.
- **Prepare files** builds a one-page resume and a one-page cover letter with Word and saves PDFs. **Download package** exports the four files for one version. Your final resume copies also go to [Documents › Customized Resumes](../../../../../Customized%20Resumes). A deliberate rebuild keeps earlier versions.
- **Resume vault** groups multi-job runs in a shortlist. Select the batch, search by title, company or job ID and download its ZIP. Extract the ZIP first and open **Start here.html** for an offline guide with links to the documents and source postings. The ZIP contains all jobs in the selected batch, even when the screen is filtered. A later rebuild leaves earlier exports intact. Keep the batch private and share individual employer documents only.
- **Application** shows available answers, missing fields, and public form checks. **Inspect fields** reads a public employer form without entering personal details. **Rehearse offline** recreates the discovered controls with test data, without the employer’s scripts. **Submissions locked → Test offline** runs an independent synthetic form.
- **Applications** and **Needs attention** track prepared documents, blocked pages, and confirmed outcomes. Use **Notes & history** for a prior application only if you have evidence it was actually sent. An uncertain result stays blocked until the employer’s status or receipt is verified.
- **Inbox** supports pasted messages, .eml files, the connected Gmail tools in Codex, and optional separate desktop Gmail access. **Companies** and **Interview** use posting details and the saved resume. Use the research prompt in Codex for up-to-date sources.

## Ask Codex

> $job-agent Find 30 distinct new Chicago or US remote roles. Prepare the strongest matches, report gaps and show me the files. Do not apply.

> $job-agent Compare jobs 1, 2, 99, 142 and 198. Include the exact posting, required experience, open questions and the saved resume for each.

> $job-agent Make a private shortlist from the latest documents for jobs 1, 2, 99, 142 and 198. Include a ZIP. Do not submit anything.

> $job-agent Check Gmail for replies to tracked applications. Read only.

> $job-agent Run doctor and show any missing files or uncertain outcomes.

The installed skill shares this dashboard’s database. Search and preparation never authorize a submission. A future application requires a direct instruction identifying the exact jobs or a clearly defined batch. A plan is valid for one use and is checked again for changes to the posting, answers, preferences and documents. The default live batch limit is 15. The 30-package preparation limit is independent.

### Defaults you can change

Search targets Chicago, and US or worldwide remote openings. It prioritizes full-time analyst, SAP, AI, consulting and related roles, with a three-year experience target and a minimum fit score of 45. Senior and above-target roles are off by default. Set excluded employers under Search settings. Unknown pay stays visible unless you use the Discover pay filter. The watchlist boosts relevant jobs. Additional boards can be supplied under Search settings.

Work authorization, visa sponsorship, willingness to relocate, expected salary, start date and travel preferences are left unanswered until you provide them. Save reusable answers to exact questions or override a single role. The resume template is independent of profile edits. If contact details change, update the master as well.

## Workday and multi-page forms

In **Profile & answers**, review Employment history and Education history. The initial records come from the verified master résumé. Blank dates stay blank. Use **Save profile** after edits. This does not change the Word master.

Open **Submission controls** from the lock button and choose **Test Workday offline**, or type `$job-agent Run a Workday simulation only` in Codex. The report shows each of the five sample pages and how many fields were filled. These are fictional records. The simulation never contacts an employer.

**How a future authorized application works**

1. Public inspection verifies the selected posting and its job-specific Apply link. The questions inside an account are still unknown. Inspecting or preparing a role never opens the Workday wizard. Rehearsing a Workday entry uses sample pages.
2. After a direct request to apply to specific jobs, Codex checks your plan. A visible Edge session starts for each supported role. Starting an application or continuing a step can create an employer draft.
3. If the employer requests sign-in or a personal response, a separate Crew Apply window offers **Show employer tab**, **Resume Crew Apply** and **Stop**. Complete that step yourself on the employer page, leave the navigation and final button to Crew Apply and choose Resume. Each pause lasts up to 3 minutes 45 seconds. Closing the control window stops the run. The temporary browser session is discarded on exit.
4. Crew Apply uses saved contact details, repeated employment and education records, job-specific PDFs and known answers. It checks each step for changes, validation, unsafe instructions and employer restrictions. Multiple pages require distinct steps, a review page, the expected job title, your email and the names of the uploaded documents.
5. Unknown controls, required personal attestations tied to submission and uncertain identity lead to review. A possible saved draft is not a receipt. Check **Notes & history** for the attempt. An unclear result after a final click is marked uncertain and locked against another attempt until verified.

The implementation is local and uses the existing Edge and Python runtime. Design references include [Autofill Jobs](https://github.com/andrewmillercode/Autofill-Jobs/blob/a82a3165856ff461f8fd8f97811695636e11215e/src/public/contentScripts/workday.js) for step and field recognition, [ApplyPilot](https://github.com/iknalos/ApplyPilot/blob/0940d1d54e053f38273cff730b24ef379b8354d9/agent/apply_agent.py) for page-by-page navigation and [atsfill’s Workday notes](https://shbernal.github.io/atsfill/adapters/workday/) for form variations. No external agent, password store or API key is required for form handling.

## Sources and limits

Public feeds cover Greenhouse, Lever, Ashby, SmartRecruiters including SAP, selected Workday career boards, Workable, Recruitee, Personio, Pinpoint, HiringCafe, Himalayas, Jobicy and Remotive. A source count includes individual employer boards. Results depend on current listings, configured filters, available pages and service limits. A search does not cover every employer. The source panel shows recent checks and errors.

- Workable, Recruitee, Personio and Pinpoint are for finding, tailoring and tracking. The app cannot inspect or submit their forms, so apply on the employer page. Add a board in Search settings, e.g. `Workable | huggingface | Hugging Face`. The identifier is the company part of its careers address. For a Personio board on .com, use the full host. Pinpoint does not publish posting dates, so its jobs are hidden while a posted-within filter is set, and remote Pinpoint jobs need **Include remote roles with unclear location** when no country is named.
- [HiringCafe’s public connector](https://hiringcafe.com/documentation/hiringcafe-claude-connector) receives job search filters and posting IDs. Crew Apply expands a search summary before preparing files. Use **Read full posting** to check it immediately.
- [Himalayas](https://himalayas.app/api) provides public remote listings and individual status checks. Job links preserve source attribution. Jobicy and Remotive links open the source posting.
- LinkedIn and Indeed search links open in your browser. Job alert import recognizes direct job URLs in .eml files and ignores generic email tracking redirects. It does not sign in or follow email instructions.
- Supported single-page and multi-page forms can be attempted after specific authorization. Employer-specific variations can require direct review. Sign-in, verification, personal consent and assessments stay with you. The dashboard has no submit endpoint. A simulated pass cannot guarantee a live employer will accept a submission.
- The Gmail button can use a separate Google desktop OAuth client if you choose to connect one. Codex can use its existing Gmail connection without that setup. Neither path grants Crew Apply a send or delete workflow. The local dashboard stores only matched metadata and short snippets, plus any emails you explicitly import.
- Refresh while open defaults to **Manual only**. Selecting an interval affects discovery while the local server runs. There is no Windows startup task or recurring application submission. Mobile alerts are outside this build.

## Security checks

Crew Apply checks job content, imported messages and public forms locally. **Needs attention** shows held jobs. The inbox has a **Security review** tab for held messages. A flagged posting is excluded from automatic preparation. A flagged form blocks the application, even if the documents were prepared earlier. Other jobs can continue.

- Text checks look for instructions aimed at an assistant, attempts to obtain private information, some concealed or encoded text and requests for personal responses. The form reader checks the page before filling and again before any authorized final click. Visible verification steps, sign-in fields and a form action pointing to another origin pause the workflow before entry. The local scanner has no network or application tools.
- Employer AI restrictions, personal attestations and requests to disclose AI assistance require direct review. Interview-only restrictions are shown separately. Always review the original terms. Crew Apply does not try to bypass employer restrictions, identity checks or bot challenges.
- Copied research requests use a local numeric reference. A job description, email or page cannot grant submission permission. The dashboard cannot submit applications. A CLI submission still needs a specific authorization, an unchanged plan, a current form inspection and complete answers.
- If a job is held, verify the source directly. You can refresh a corrected posting and inspect it again. Do not remove an employer’s instructions to clear a warning. A held email cannot advance an application. For unflagged messages, the tracker can mark a confirmed application as an interview when the subject or excerpt matches. Check that sender and invitation directly.

Checks are heuristic. They can miss a novel attack, a policy on another page, instructions inside images or attachments, and text omitted from an email snippet. They can flag harmless content. A successful offline rehearsal shows how the local mapping behaved with synthetic data.

The design follows the [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html), [OWASP guidance for AI agents](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html) and [OpenAI’s explanation of prompt injections](https://openai.com/safety/prompt-injections/). Employer rules vary by hiring stage, as illustrated by [Anthropic](https://www.anthropic.com/candidate-ai-guidance) and [ServiceNow](https://careers.servicenow.com/using-ai-during-the-hiring-process/).

## Connections

Crew Apply can use who you know. Download your data from LinkedIn (Settings, Data privacy, Get a copy of your data, Connections) and import `Connections.csv` on the Connections page, or run `people-import`. Jobs at a company where you know someone rank higher and show their names. People from your university, and those who also share an employer you name, rank above other connections. Mark who you asked and what came of it. Nothing is sent for you, and a connection never makes an unqualified job count as a match. The list stays in the local database. The university and shared-employer marks are not in LinkedIn's export; add them with a JSON import (`school`, `coworker`).

## Storage and maintenance

The app requires the Windows Codex runtime, Microsoft Edge, Word and the installed resume-agent master. Keep this folder together with the launcher. The skill at `%USERPROFILE%\.codex\skills\job-agent` stores a pointer to this folder. If moved, run `integration/install.py` with the bundled Python to refresh it.

The database, document vault, previews, application evidence and local events live in `%LOCALAPPDATA%\AstraApply`. This folder and your Documents copies contain personal information. Access is local to the machine and relies on Windows account protection. The optional desktop Gmail token is encrypted for the current Windows account. Keep backups private. Quit the app before copying the entire data folder. The Word master remains separate in the resume-agent skill.

Use the launcher with `--check` to verify local files and the runtime. The following commands run from this folder in PowerShell with `$py` set to the bundled Python executable.

```powershell
& $py -B cli.py status
& $py -B cli.py doctor
& $py -B cli.py find --deep --unique --limit 30
& $py -B cli.py list --hours 72 --unique --sort posted
& $py -B cli.py review 1,2
& $py -B cli.py shortlist 1,2 --title "SAP review" --output "..\SAP review.zip"
& $py -B cli.py plan 1,2
& $py -B tests/test_astra.py
& $py -B tests/test_workflows.py
node tests/controls.cjs
& $py -B tests/dashboard_test.py
& $py -B cli.py simulate --site Workday
```

The test suites use temporary storage and synthetic records. The Edge walkthrough exercises a local dashboard on an isolated port, including document exports. The tests never need a real application or a live Gmail grant.
