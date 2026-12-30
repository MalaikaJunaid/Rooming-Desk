# Customer discovery and paired pilot

## Scope and questions

The working assumption is that agency coordinators compare returns in Excel, a supervisor owns arrival readiness, and finance validates charges. Confirm who actually performs, approves and pays for this work. No customer interview, participant feedback, production deployment or purchasing commitment has been recorded.

Ask three to five authorized operations staff how lists arrive, whether IDs remain stable, how leading zeroes are stored, which locales and codes are used, how often revisions arrive, which errors cause the most harm and how long current review takes. Ask who can request changes, what evidence supports closure, how long exports may be retained, what the hotel needs to receive, what stops adoption and whether a per-event or team fee is acceptable. Capture direct feedback only with consent. Do not collect guest records in interview notes.

## Timed study

Recruit independent reviewers with consent. Have a separate reviewer prepare equivalent authorized tasks with known links and discrepancies. Balance difficulty, property count, missing records, changes and duplicates. Alternate tool order and use different equivalent lists to limit learning. Use the same completion rule and stopping limit. Check outputs against adjudication before entering counts.

```powershell
.\.venv\Scripts\python.exe -m scripts.pilot private\observations.jsonl --record
.\.venv\Scripts\python.exe -m scripts.pilot private\observations.jsonl
```

One operator runs the timer in a terminal. Start at first access to the task and stop when the reviewer hands over the result or reaches the limit. Enter one unique participant code, completion as 1 or 0, incorrect confirmations, missed discrepancies, unnecessary flags and corrections for both tools. Store only approved nonidentifying feedback. The next participant starts with the alternate tool. Use one writer at a time. Keep this file private.

The report gives count totals and completion percentages by tool. For each completed pair, percentage saved is 100 × (Excel seconds − Desk seconds) / Excel seconds. Negative values indicate slower performance. Incomplete attempts remain visible in completion counts. Report the median across completed pairs, raw times and error counts. Never extrapolate a small convenience study to all hotels.

## Decision after observation

Record each observed problem, evidence, chosen change, implementation reference, repeat-test outcome and remaining limitation. Start with the highest-risk mistake. Repeat on equivalent unseen tasks. A faster review that increases unsafe confirmations fails the gate. Agree target rates with the operator before running. Actual observations are required before writing a customer case study.
