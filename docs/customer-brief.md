# Discovery brief · simulated engagement

## What the brief establishes

The original case is a fictional Dubai travel operations team coordinating a conference at one hotel. The revised scenario adds a 250-person event across three properties and separate finance review. The inputs are an agency rooming spreadsheet and a hotel confirmation export. A group coordinator reviews links. An operations supervisor checks exceptions before 4 pm. Hotel reservations staff need actionable corrections. The public replay uses fictional stays. The private desk supports read-only provider sandboxes and a separately gated event connector.

## Assumptions to validate

A coordinator may currently search Excel by guest name, compare dates and highlight exceptions manually. The proposed buyer is a travel operations or group reservations manager. A fee per event and a team subscription are hypotheses. There are no confirmed customer answers, interviews or commercial commitments.

| Discovery question | Engineering consequence |
|---|---|
| Which column travels between systems, and is it unique per stay? | Set shared-ID eligibility and duplicate handling. |
| Are leading zeros or punctuation significant? | Store as text and warn about Excel coercion. |
| How are repeat guests, lodging partners or split stays represented? | Test the one-to-one assumption before matching. |
| Which locale and timezone does each export use? | Confirm local date handling and ambiguous strings. |
| Which room categories and counts are equivalent? | Get the property dictionary and room-count policy signed off. |
| Who can approve links, accept differences or request a correction? | Agree on roles and evidence for resolution. |
| How long may records and audit history be kept? | Decide on approved storage and retention before using real data. |
| Which columns may the hotel receive? | Agree on a minimum correction export and redact internal notes. |
| How many exceptions are missed today and how long does review take? | Establish the pilot baseline. |

Acceptance for the demonstration requires one-click sample access, no repeated claim on a reservation, Sara's correction surviving confirmation and export, traceability of all 14 records, two isolated sessions and explicit handling of invalid data. The next step is the [controlled pilot](pilot.md).
