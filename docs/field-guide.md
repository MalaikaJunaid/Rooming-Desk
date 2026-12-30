> Historical design notes for the earlier prototype. Use the [operator guide](operations.md) and [team guide](team.md) for current controls.

# Three hotels, one conference

## Walk through the larger engagement

The fictional Dubai Travel Forum has 250 agency reservations for one lead guest each. Three hotels return 247 rows using different column names and file formats. This scenario exercises the product end to end. The [held-out benchmark](evaluation.md) is a separate experiment. Its 250-row result does not describe the accuracy of this event.

1. Select **Finance**, then **Try sample event**. Open **Higher totals** to inspect 12 stays with AED 1,500 in increases. The initial net amount is AED −830 because four shorter stays account for AED 2,330 in reductions. A negative net amount does not establish a saving.
2. In **Charge summary**, inspect the hotel breakdown. Select a property to filter outstanding work. The initial 254 queue items consist of 243 pending links, seven agency-only rows and four hotel-only rows. There are 497 source records. The number of open issues counts individual exceptions. A single reservation can have several.
3. Switch to **Supervisor**. Check room issues. Room 306 at Creekside and a duplicated hotel record in the sample illustrate overlapping stays. Filter by guest, room or reference. Same-day turnover is valid.
4. Select **Coordinator**, choose the date filter and inspect Sara Khan. Confirm the identity if supported. Enter a note and mark a correction request. The signed difference stays visible. Pending and confirmed amounts move between groups as links are confirmed or undone.
5. Choose **Export workbook**. Download the internal review and the separate correction list for the selected property. The two requested and returned dates remain easily distinguishable. Inspect the file before using an approved external handoff process. The app never sends messages.
6. Check Activity, switch roles and verify the decision remains. Reset asks for confirmation. Returning to the start screen discards the in-memory review.

Roles are switchable views in one session. The reviewer label in Activity is user-entered. This prototype has no authenticated permissions, account management or collaboration across visitors. An anonymous demo and privileged real-user accounts would require different trust models.

## Import your own fictional event

Use START.cmd --uploads. Under Compare files select one agency source and select the hotel exports together. Test with [the sample files](../samples/forum). The accompanying workbook is [forum-review.xlsx](../samples/forum-review.xlsx).

| File | Required property mapping |
|---|---|
| agency.csv | Map Property to Hotel name |
| creekside.xlsx | Enter Creekside Hotel |
| palm.csv | Enter Palm Court |
| marina.xlsx | Enter Marina House |

Each source has independent header choices and a date convention. Hotel files can also have their own Hotel name column. Match the same property label across both sides. Names are compared case-insensitively after trimming edges. The property block prevents cross-hotel claims, including overrides. An unmatched property label leaves reservations unpaired and requires a mapping check. Multi-file IDs include the hotel file index, sheet and original row. The workbook Mapping tab preserves file order and headers. The demo supports one agency and up to three hotel sources, 300 nonblank rows per side in total.

Check shared ID semantics and the one-room assumption for the supplied fixture. Select **Preview comparison**, acknowledge invalid records if present, then **Compare reservations**. A fresh comparison replaces earlier decisions only after acknowledgement. Download a preset if desired. The preset excludes guest rows, filenames, notes and example values.

## Financial and allocation rules

- **Inclusive total** is the stay price for all rooms with extras already included. The comparison uses the two explicit totals. Do not map a nightly rate to this column. **Extras** is a breakdown, never added again. An unexpected increase is flagged even if another line item offsets it.
- Enter nonnegative decimal values without group separators, up to two decimal places. Enter AED, USD, EUR, GBP, SAR, PKR or QAR. The engine converts decimal strings to integer minor units before subtraction. Missing prices stay unknown. Mismatched or unsupported currencies require manual review. No currency conversion, tax calculation, pricing policy or inferred revenue is included.
- The dashboard separates confirmed from pending pairs, grouping by currency. The three drill-down buttons cover all comparable proposed and confirmed pairs within a currency. A positive hotel-minus-agency amount means the hotel shows a higher total. The Charges worksheet keeps each pair's link status. Raw values are preserved in primary sheets. Never combine totals across currencies.
- **Room number** identifies one assigned unit at a property. Group by property and unit, sort by arrival and compare each interval with stays that have not checked out. Mark all overlapping records. The interval excludes the checkout day. A warning prompts verification since shared rooms or complex blocks require manual handling. There is no physical inventory feed or availability guarantee.
- The hotel correction list contains the agency's requested details for confirmed links marked Correction requested. Accepted differences, resolved requests, private notes, internal history and unrelated hotels are excluded. It is a proposed correction sheet. The original hotel spreadsheet is never overwritten.

## Engineering discussion

| Capability in the extended brief | Implementation and trade-off |
|---|---|
| Multi-file ingestion | Independent per-file mapping, one combined run and source-indexed IDs. No live PMS connector. |
| Schema inference | Editable aliases, character n-gram TF-IDF and sample type hints. No pretrained sentence embeddings. Uncertain columns require confirmation. |
| Normalization | Original and comparison fields retained separately. Unicode normalization and date parsing are deterministic. |
| Entity resolution | RapidFuzz token-sort and direct normalized similarities plus cosine. The panel also shows the true Levenshtein edit count for explanation. It is separate from the scoring ratios. |
| Optimization | SciPy linear sum assignment with private unmatched columns and excluded cross-property edges. This solves the assignment problem commonly taught through the Hungarian algorithm. Code uses the library solver. |
| Exceptions | Date, duration, room category, count, unit overlap, duplicated records and price mismatches are independently visible. |
| Review | Decisions, reasons, undo, property-specific requests and UTC audit. Disposition applies to the whole pair. |
| Reporting | Interactive property overview, charge drill-downs, original records, allocation and finance sheets. No claimed customer savings. |

The product uses an offline JavaScript interface inside Streamlit's v2 component. CSS, SVG, copy and interaction handlers ship in the repository. It needs no Node build step, React server, remote fonts, API key or hosted API. Python retains authoritative validation, assignment, action checks and workbook generation. The browser only proposes actions. An event ID and revision protect decisions from an old review screen. Sample mode rejects uploads on the Python side as well.

The independent numeric assignment solver and matching building blocks can transfer to other domains. Hotel-specific fields, comparison rules and review terminology still require a new adapter for a second industry. A pretrained embedding approach would need permission for model distribution and a measured holdout gain before adding download and memory costs.

## Further interview questions

- **Why block by property even when IDs match?** Two properties can reuse IDs, and a wrong-hotel link can hide an arrival risk. Verify the mapping before considering any reassignment.
- **Why is the net amount misleading?** A smaller total can conceal both overcharges and missing nights. Inspect positive and negative components separately.
- **Why show an edit count alongside a lexical score?** Edit distance explains the spelling difference in human terms. It cannot establish identity.
- **Which parts are reusable?** Numeric costs, assignment, score evaluation patterns and provenance handling transfer well. Hotel stay arithmetic and room conflicts belong to the hospitality adapter.
- **What would deployment for a real customer require?** Agree a pilot and data contract, establish approved storage, authenticated authorization, audit retention, monitoring and rollback. Validate against representative property exports before relying on suggestions.
