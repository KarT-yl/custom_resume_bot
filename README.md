# Astra Apply

This is a reconstructed December 20, 2026 baseline for two Windows Codex skills. No original Git snapshot was available. The public copy uses fictional examples and excludes the candidate profile, Word master, application history and credentials.

## Install locally

1. Use Windows with Codex's bundled Python and Node runtimes, Microsoft Edge and desktop Word. Keep this checkout in a stable location.
2. Copy the contents of resume-agent into %USERPROFILE%\.codex\skills\resume-agent. Preserve any existing private assets. If CODEX_HOME is set, use its skills folder instead.
3. Run "outputs/Astra Apply/integration/install.py" with bundled Python to install job-agent. It updates the job-agent skill and points it at this checkout. Reinstall after moving the checkout.
4. In the installed resume-agent/assets folder, supply base.docx and copy [candidate.example.json](outputs/Astra%20Apply/candidate.example.json) to candidate.local.json. Replace every sample fact with verified information. Use the lowercase SHA-256 of base.docx for master_sha256. Keep both files outside Git.
5. Open "outputs/Open Astra Apply.cmd", configure the profile, search preferences and saved answers, then review the first document package before authorizing any submissions. The default database lives under %LOCALAPPDATA%\AstraApply. ASTRA_DATA selects a test workspace and disables private document generation.

## Template requirements

This version expects a specific Word layout. Run the installed scripts/tailor.py without arguments to inspect paragraph and text indices privately. Check the mappings before using a new template. Paragraph 0 contains the name, paragraph 3 the education record, and runs 4.4 through 4.8 the skills. The master_role must match a single text node in paragraph 6. Map the 12 evidence entries to bullets 7-12, 14-15, 17-18 and 20-21 in employer order. Each entry contains the employer, keywords, full bullet and short bullet. Review the letter rules in tailoring.py for consistency with your evidence.

## Offline checks

From outputs/Astra Apply, run each suite in a separate bundled Python process.

    python -m unittest discover -s tests -p test_astra.py
    python -m unittest discover -s tests -p test_reader.py
    python -m unittest discover -s tests -p test_workflows.py

The private Word export test is skipped in the public sandbox. See the [application guide](outputs/Astra%20Apply/README.md) for dashboard and workflow details. The optional work scripts assume the application directory as their working directory.

## Source map

| Component | Location |
| --- | --- |
| Dashboard, fonts and artwork | [web](outputs/Astra%20Apply/web) |
| Job agent and installer | [integration](outputs/Astra%20Apply/integration) |
| Browser automation | [engine](outputs/Astra%20Apply/engine) |
| Resume skill | [resume-agent](resume-agent) |
| Discovery and preparation helpers | [work](work) |
| Demo capture, slides, narration script and timing | [tour source](work/tour) |
| Offline test suites | [tests](outputs/Astra%20Apply/tests) |

Tour sources are archival. Rendering requires locally generated screenshots and audio. Personal application packages and recordings are excluded.
