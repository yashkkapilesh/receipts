# Receipts: PRD: Smart Reminders

**Evidence Score: 38% backed (8/21 claims) · weighted 42% · 8 unsupported** · 2 number mismatches

![Evidence Score: 38% backed](https://img.shields.io/badge/Evidence%20Score-38%25%20backed-orange)

| Evidence | Assumption | Opinion | Unsupported |
|---|---|---|---|
| 8 | 3 | 2 | 8 |

Document: `prd-smart-reminders.md` · Evidence folder: `research` (7 files)

## Flags: 8 unsupported claims

| # | Line | Importance | Claim | Why |
|---|---|---|---|---|
| C1 | 7 | high | Overdue work is the top reason small teams stop using Taskline. | Factual-sounding claim with no citation or matching evidence. |
| C7 | 17 | high | D30 retention for teams that never set a reminder is 18% (source: metrics.csv). | number not found in source metrics.csv:3: 18% (source says 22%) |
| C9 | 19 | high | Email reminders have a 41% open rate, so email is clearly not the channel. | number not found in source metrics.csv:5: 41% (source says 23%) |
| C10 | 20 | high | Everyone on the team agrees users hate the current notification settings. | Factual-sounding claim with no citation or matching evidence. |
| C12 | 22 | high | Competitors like Asana and Monday already ship smart reminders, so this is table stakes. | Factual-sounding claim with no citation or matching evidence. |
| C13 | 23 | high | The market for task tools is growing faster than ever. | Factual-sounding claim with no citation or matching evidence. |
| C17 | 30 | high | Enterprise admins asked for reminder escalation rules (SUP-9999). | cited source not found in evidence folder: SUP-9999 |
| C19 | 36 | medium | Marco, a freelance designer, said "reminders are the only reason I would pay for Pro". | quote not found verbatim in evidence: “reminders are the only reason I would pay for Pro” |

## All claims

| # | Line | Label | Claim | Source | Rule |
|---|---|---|---|---|---|
| C1 | 7 | Unsupported | Overdue work is the top reason small teams stop using Taskline. |  | no-source |
| C2 | 9 | Assumption | Smart Reminders will increase D30 retention by 20%. | look in metrics.csv:4 | unsourced-prediction |
| C3 | 13 | Evidence | Overdue tasks grew 35% year over year across active workspaces. | metrics.csv:2 | auto-matched-verified |
| C4 | 14 | Evidence | Support receives about 140 tickets a month about missed due dates (SUP-1042). | support-tickets.csv:2 | explicit-citation-verified |
| C5 | 15 | Evidence | In interviews, 7 of 12 customers said they forget to follow up on overdue tasks. | interviews/synthesis.md:7 | explicit-citation-verified |
| C6 | 16 | Evidence | One agency owner told us "I only remember a task exists when the client emails me about it" in interview #3. | interviews/interview-03-dana.md:11 | explicit-citation-verified |
| C7 | 17 | Unsupported | D30 retention for teams that never set a reminder is 18% (source: metrics.csv). | metrics.csv:3 | number-not-in-source |
| C8 | 18 | Evidence | Most users never open the reminder settings page. | interviews/interview-03-dana.md:16 | auto-matched |
| C9 | 19 | Unsupported | Email reminders have a 41% open rate, so email is clearly not the channel. | metrics.csv:5 | number-not-in-source |
| C10 | 20 | Unsupported | Everyone on the team agrees users hate the current notification settings. |  | no-source |
| C11 | 21 | Opinion | The current reminder UI is clunky and outdated. |  | evaluative-language |
| C12 | 22 | Unsupported | Competitors like Asana and Monday already ship smart reminders, so this is table stakes. |  | no-source |
| C13 | 23 | Unsupported | The market for task tools is growing faster than ever. |  | no-source |
| C14 | 27 | Evidence | Reminders were the most requested feature in the Q3 NPS survey, mentioned by 212 respondents. | nps-q3-2026.json:5 | auto-matched-verified |
| C15 | 28 | Evidence | Customers on the October 14 call said the morning digest is the only email they read every day. | call-2026-10-14.vtt:5 | auto-matched |
| C16 | 29 | Evidence | Push notifications get 3x higher engagement than email on mobile (benchmark report). | https://www.example.com/push-benchmark-2026 | explicit-citation-external |
| C17 | 30 | Unsupported | Enterprise admins asked for reminder escalation rules (SUP-9999). |  | citation-not-found |
| C18 | 31 | Assumption | Weekly digest emails will reduce support tickets about missed deadlines by half. |  | unsourced-prediction |
| C19 | 36 | Unsupported | Marco, a freelance designer, said "reminders are the only reason I would pay for Pro". | look in interviews/interview-07-marco.md:1 | quote-not-verbatim |
| C20 | 41 | Opinion | I think this is the most elegant way to fix retention. |  | first-person-stance |
| C21 | 51 | Assumption | We believe one nudge per task will feel helpful rather than spammy. |  | hedged-language |

## Rewrite suggestions

- **C1** (line 7, Unsupported): Add a source (quote, metric or ticket) or rephrase as an assumption: 'We believe overdue work is the top reason small teams stop using Taskline.'
- **C2** (line 9, Assumption): Make it testable: 'We expect Smart Reminders will increase D30 retention by 20%; we will validate this with <metric> by <date>.' Possible source: metrics.csv:4.
- **C3** (line 13, Evidence): Backed by metrics.csv:2; add an explicit citation so readers can check it.
- **C7** (line 17, Unsupported): Update the number to match the source, or cite the source that contains it. Checked: metrics.csv:3.
- **C8** (line 18, Evidence): Backed by interviews/interview-03-dana.md:16; add an explicit citation so readers can check it.
- **C9** (line 19, Unsupported): Update the number to match the source, or cite the source that contains it. Checked: metrics.csv:5.
- **C10** (line 20, Unsupported): Add a source (quote, metric or ticket) or rephrase as an assumption: 'We believe everyone on the team agrees users hate the current notification settings.' Replace absolute words (everyone/never) with a measured share, e.g. 'N of M interviewees'.
- **C11** (line 21, Opinion): Label it as opinion ('In my view, …') or back it with user evidence.
- **C12** (line 22, Unsupported): Add a source (quote, metric or ticket) or rephrase as an assumption: 'We believe competitors like Asana and Monday already ship smart reminders, so this is table stakes.'
- **C13** (line 23, Unsupported): Add a source (quote, metric or ticket) or rephrase as an assumption: 'We believe the market for task tools is growing faster than ever.'
- **C14** (line 27, Evidence): Backed by nps-q3-2026.json:5; add an explicit citation so readers can check it.
- **C15** (line 28, Evidence): Backed by call-2026-10-14.vtt:5; add an explicit citation so readers can check it.
- **C16** (line 29, Evidence): Cited externally; copy the key excerpt into your research folder so it can be verified offline.
- **C17** (line 30, Unsupported): Add the cited ticket/file to the evidence folder or fix the reference.
- **C18** (line 31, Assumption): Make it testable: 'We expect weekly digest emails will reduce support tickets about missed deadlines by half; we will validate this with <metric> by <date>.'
- **C19** (line 36, Unsupported): Paste the exact quote from the transcript/notes and cite the interview id.
- **C20** (line 41, Opinion): Label it as opinion ('In my view, …') or back it with user evidence.
- **C21** (line 51, Assumption): Fine as an assumption; list it in Risks & Assumptions with a test.

<sub>Generated by receipts (deterministic rules; same input, same score).</sub>
