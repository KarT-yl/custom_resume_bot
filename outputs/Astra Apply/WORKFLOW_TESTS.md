# Astra Apply 2 • Application workflow tests

December 20, 2026 · Local Windows installation · Microsoft Edge

**77 Python tests passed**, including 70 existing tests and 7 workflow tests. The separate browser controls and desktop and mobile dashboard tests also passed. No employer application was started or submitted during these tests.

## Try it locally

Open [Astra Apply](http://127.0.0.1:48771/) and choose **Submissions locked → Test Workday offline**. In Codex, type `$job-agent Run the Workday simulation only`. Both routes use a disconnected browser and fictional data. Open [Profile & answers](http://127.0.0.1:48771/#profile) to review your own saved records.

| Workday example | Verified result |
|---|---|
| Posting and entry | Checked the exact job link, opened the sample application and selected Apply Manually |
| My Information | Filled 7 contact and location fields, including a custom country menu |
| My Experience | Filled 22 fields and attachments across a current job, a past job, education and two uploads |
| Application Questions | Filled 3 answers, including a question that appeared after another answer |
| Voluntary Disclosures | Left the optional personal field blank |
| Review and receipt | Checked role, email and document names, clicked once in the offline form and verified the simulated receipt |

A separate upload test created valid one-page fictional PDFs, checked both filenames, MIME types and sizes in the form and stopped at a Word-only file control. The control-window tests covered Resume, Stop, closing the window, expiry and rejection of scripted clicks.

## What was tested

- Greenhouse, Lever, Ashby and SmartRecruiters had single-page examples and a shared multi-step test. Workday had a dedicated multi-step layout. These fixtures test the browser engine and do not establish employer-specific success rates.
- Read-only Workday checks used public job postings. One exposed a verified, job-specific Apply link. Another returned a security check. No private application questions, live employer sessions or real receipts were used.
- The authenticated path uses a visible temporary browser for a specifically authorized job. When prompted, complete sign-in yourself and return to the control window. The employer may save a draft. A private form can differ from the sample. A stopped draft requires review. Never retry an uncertain result without checking for a receipt.
- The test suite checked a changed plan, altered files, stale inspection, duplicate prevention, and protection against marking a paused session as abandoned. The dashboard test used isolated storage and checked 11 views at 1280 and 393 pixels.

## Failure scenarios

25 stopped before the simulated final click. The two unclear results after a simulated click stayed uncertain. The separate PDF format rejection also stopped before the final click.

| Scenario | Outcome | Browser finding |
|---|---|---|
| latePolicy | attention | Security review needed. Employer restricts AI or automated applications |
| lateChallenge | attention | Employer verification required. |
| lateHidden | attention | Security review needed. Suspicious hidden content |
| lateDestination | attention | Review an external form destination before entering details. |
| login | attention | Employer verification or sign-in required before data entry. |
| account | attention | Employer account email differs from your profile. |
| prepopulated | attention | Review the prefilled value for City |
| stalled | attention | No verified transition to a new step. Check the employer draft. |
| loop | attention | The employer returned to a previous step. Check the draft. |
| changedAnswer | attention | Needs an answer: Will you require sponsorship? |
| consent | attention | Needs an answer: I certify this application is accurate |
| unrecognized | attention | Needs an answer: Upload your professional license |
| unknown | attention | Needs an answer: How many years have you used ABAP? |
| branch | attention | Needs an answer: Explain your permit status |
| ambiguousNext | attention | No unambiguous next step. |
| ambiguous | attention | No single enabled final submission control. Review the next step. |
| lostFile | attention | Check the attachment on the review page. |
| emailChanged | attention | Confirm the account email on the review page. |
| roleChanged | attention | Review page has a different role. |
| assessment | attention | Complete the employer assessment directly. |
| implicitConsent | attention | The employer requires a personal acknowledgement. Review this step directly. |
| similarEmail | attention | Confirm the account email on the review page. |
| lateReview | attention | Security review needed. Possible instructions aimed at an AI assistant |
| twoChoices | attention | Needs an answer: Phone Device Type |
| extraUpload | attention | Review the duplicate attachment field. |
| failed | uncertain | Employer response unclear. Do not retry. |
| uncertain | uncertain | No clear confirmation after the click. Check before retrying. |

## Reproduce

See the [local guide](README.md) for runtime instructions. The commands below exercise only local fixtures.

```powershell
& $py -B tests/test_astra.py
& $py -B tests/test_workflows.py
node tests/controls.cjs
& $py -B tests/dashboard_test.py
```
