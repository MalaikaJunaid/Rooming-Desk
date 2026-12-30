# Interview and portfolio wording

Use only claims you can demonstrate. The scenario is a simulated hospitality engagement. The read-only Mews demonstration API is real. The agency exercises are synthetic.

## Repository

Rooming Desk compares group rooming lists with hotel returns, explains uncertain links and checks corrections against a refreshed reservation list.

Suggested topics include Python, Streamlit, FastAPI, entity resolution, hospitality, reconciliation, Excel and API integration.

## LinkedIn project draft

Rooming Desk explores how travel teams can catch missing stays and room discrepancies before check-in. It combines a local spreadsheet workflow with read-only testing on the official Mews demo. The review queue exposes competing matches and keeps a booking's identity separate from decisions about incorrect dates or charges. A second comparison checks what actually changed.

## Résumé drafts

- Developed a Python reconciliation workflow for a simulated hospitality engagement using multilingual name comparison, constrained one-to-one assignment, operator decisions and Excel handover.
- Integrated the Mews demo with a common reservation model and verified an end-to-end run from 217 retrieved demo records through 14 eligible stays, a synthetic spreadsheet comparison, refresh and export.

## Thirty-second pitch

For a group arrival, one missing night can mean a guest has nowhere to stay. Rooming Desk lets the coordinator compare the agency list with hotel confirmations, identify conflicts and check the revised return. The operator sees why two rows might match and decides which differences still need action. I can demonstrate it locally and with the Mews test environment.

## Two-minute walkthrough

**0–30 seconds.** Open Integrations. Select Mews and explain how test credentials, property scope and the property’s clock affect which reservations appear. Use the labelled offline replay for a predictable presentation if the shared system is busy.

**30–60 seconds.** Open Maya’s comparison in replay. Her dates differ by a night. Show the 95-point score, verify the link, request the correction and explain why the outstanding issue survives confirmation.

**60–90 seconds.** Open the duplicate-name screenshot. Two identical agency rows compete for one hotel record. Explain why a one-to-one constraint alone can still pick an arbitrary winner and why the desk withholds that proposal.

**90–120 seconds.** Refresh the replay. Show the revised checkout alongside the changed category, open the audit and inspect the workbook. Mention the observed retry during a real sandbox refresh. Close with the pilot design and which figures still need independent measurement.

## Public demo in one minute

Open the [demo](https://malaikajunaid.github.io/Rooming-Desk/). Point out Maya’s early checkout. Request a correction, check the next return and show Leila’s new room category. Switch to Model lab, open an ambiguous case and explain why two equal spellings need another identifier. Close by distinguishing the fictional exercise from an independent hotel pilot.

**Résumé option** · Implemented authenticated review workflows with SQLite, SQLAlchemy, four access roles, stale-edit protection and daily monitoring. Published an interactive fictional replay on GitHub Pages.

**LinkedIn option** · I built Rooming Desk to explore a question in group travel operations. Can a coordinator find a missing hotel night even when the guest name matches perfectly? The public demo walks through the correction and a revised return. The private Python app saves decisions, checks reviewer permissions and runs an Arabic–Latin research model alongside the review queue. My next validation step is a paired trial with independent reviewers.
