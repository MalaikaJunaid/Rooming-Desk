# Mapping guide

| Field | Agency example | Hotel example | Check |
|---|---|---|---|
| guest_name | Lead Guest | Name on booking | One lead guest. Preserve spelling. |
| shared_ref | Agency Ref | Client booking no | Confirm identical semantics and keep as text. |
| local_ref | Internal number | PMS ID | Informational only. |
| arrival | Check-in | Arrival | Local calendar date required. |
| departure | Check-out | Until | Required unless nights is valid. |
| nights | Nights | Duration | Positive integer. Must agree with dates. |
| room_type | Room | Category | DLX = Deluxe, STD = Standard, STE = Suite. |
| rooms | Units | Room count | Positive count or explicitly agreed default. |

Download the examples from Start. Use the hotel tab to inspect the six rows. Each header shows two examples, a proposed destination and alternative suggestions. The engine compares cleaned aliases with character n-grams and adds a small numeric or date type hint. Choose Ignore for unrelated columns. Confirm uncertain columns explicitly. Duplicated destinations block the run. Additional aliases use one source label per line, for example Traveler = guest_name.

Pick a sheet per workbook. Use DMY for 01/02/2027 meaning 1 February. Use MDY for 2 January. With ISO-only selected, ambiguous slash dates go to quarantine. Native Excel dates, ISO dates and dates like 12 Jan 2027 also work. For mixed conventions, standardize the source on a separate copy and reimport. Blank lines do not renumber source rows. Avoid opening CSV identifiers as numbers before import.

The sample already verifies references and one room. Both settings are off initially for local uploads. Correct missing fields before comparing. An unknown room code stays reviewable. Check that each alias maps to one category. Never put guest data in a dictionary or preset. The JSON preset stores positional field choices, conventions and room codes. Reimport is deferred. Returning to the queue without re-comparing cancels edits. Comparing again replaces the prior run after acknowledgement.

For hotel, room number, currency, inclusive booking totals and extras, use the [multi-property mapping instructions](field-guide.md). These additional fields are optional for a single hotel. Each file can have its own field order, sheet and date convention. The room dictionary is shared across the event. Reconcile conflicting property code definitions before use.
