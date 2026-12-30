# Operator guide

Sign in and expand **Saved events and activity** to reopen a review. Each comparison and decision is saved automatically. See [account permissions](team.md).

For the official Mews demo, optional Apaleo sandbox and offline practice, use the [Integration Hub guide](integrations.md). Keep authorized operational files in the separate private flow described below.

## 1. Prepare a complete event

Use one row per lead guest reservation for one continuous stay. Split stays, group blocks, multiple roommates on one row and one-to-many allocations need separate review. Export values, remove calculations and retain originals in approved storage. Exclude identity documents, contact details and payment information before selecting files. Ignored columns still enter the local import session.

| Input | Contract |
|---|---|
| Agency | One UTF-8 CSV or XLSX, up to 300 nonblank data rows |
| Hotel | One to three CSV or XLSX returns with up to 300 combined data rows |
| Limits | 2,000,000 bytes each, 40 columns, 512 characters per cell, 5 sheets, 120 ZIP entries and 12 MB expanded |
| Required | guest_name, arrival and either departure or nights |
| Supported dates | ISO YYYY-MM-DD, Excel dates, written English month names and selected DMY or MDY numeric dates |
| Optional | shared_ref, local_ref, room_type, rooms, hotel, room_number, currency, total and extras |

The first nonempty row supplies column headers. Use **Blank CSV template** on the import screen for canonical order. Remove optional columns you do not need or mark them Ignore. Treat identifiers as text when exporting from Excel. Lost leading zeroes cannot be recovered reliably.

## 2. Check mapping

Choose the sheet and date convention on every tab. Compare the first two values with the proposed field. An uncertain header needs explicit acknowledgement. Correct collisions manually. Assign the same property label to both lists or map both property columns. For multiple returns the agency hotel column is mandatory.

Select **Both sides use the same external booking IDs** only after confirming the ID convention. Keep a PMS-specific reservation number in Local reference. A booking name or agency invoice number is insufficient for HTTP requests.

Use totals inclusive of extras. A blank room count becomes one only with the explicit option. The missing currency policy applies only to empty cells. It never converts a currency. Use AED, USD, EUR, GBP, SAR, PKR or QAR. A default is appropriate only after checking every involved file uses that currency.

Save a profile with **Save preset**. It excludes guests, hotel labels and event name. Current UI profiles include a digest of each ordered header list to catch reordered files. Legacy profiles and the two starter profiles match by position. Check each field after loading. The starter profiles match two unmodified blank-template header layouts. DMY-AED uses 95 and individual approval. MDY-USD uses 92 and permits batch review. They leave shared IDs off. Save a fresh profile for each organization.

Preview, repair rejected rows in the source, or explicitly retain them in Invalid. Preview again after any setting changes. Reapplying a mapping creates a new review and clears previous decisions after confirmation. Download a checkpoint first.

## 3. Review

- Search by name, reference, room or row ID. Use J and K or the arrow keys to move, slash to search and U to undo.
- Inspect **Why this match?** and alternatives. Confirm when the two rows identify the same stay. Use a reason for an override or flagged choice. Rejecting a pair allows each record to participate elsewhere. Restore a rejected candidate with a reason. Unlink a confirmed stay before reassigning it.
- Preview the entire strong batch before confirming. The batch includes qualifying suggestions across filters. One Undo reverses the batch. Deferred rows stay out of that batch. Booking differences still need a separate decision.
- Mark **Request hotel correction** with a note. This prepares a request in your review. Prepare a workbook for that property, or use the separately enabled HTTP submission. Undo changes local decisions only. It cannot recall an external request.
- Document an accepted difference or verified resolution. Outstanding requests require resolution with evidence. Private reviews use the signed-in username. Imported checkpoint entries can contain unverified reviewer labels.

## 4. Handover

**Critical discrepancies outstanding** means at least one open invalid record, missing confirmation, date, duration, room count, room overlap or shared-ID conflict. Check these first. **Review required** covers every remaining open discrepancy, unconfirmed link or unmatched row. **Ready for handover** requires at least one record, all links confirmed and no open issues. These rules cover supplied fields only. Confirming an identity never approves a charge.

The internal workbook begins with Executive Summary. Timeline covers processing and Audit covers review actions. The five primary buckets preserve each source row once. Negative room-night differences mean fewer confirmed hotel room-nights. Charges are hotel minus agency in the same currency. Extras are included in totals. A dash indicates unavailable evidence. Share only the reviewed property-specific correction workbook with an authorized recipient. It omits internal notes and the full audit.

## 5. Revise and resume

Save the current checkpoint, review workbook and revision comparison before switching versions. Choose **Revision review**, provide a full replacement return in one file or retrieve it from HTTP, map all columns and check changes. Combine all properties into the replacement. A missing property produces unmatched stays. Never submit a partial update as a complete event.

A prior confirmation can carry over after explicit promotion only for unchanged clean rows with a unique verified ID within the property. Mark stable local IDs only if the same hotel uses them between versions. Unverified names, duplicates, changed details, removed fields and new rows require rechecking. Revised reviews require individual decisions. Old audit entries keep their run IDs. Undo starts fresh. The earlier mapped review remains in Saved events. Keep original files separately and export intermediate reports before switching.

Checkpoint JSON stores mapped values, notes, settings, reviewed pairs and audit events in plaintext. Resume recomputes scores, checks pair consistency and restores the active list. It does not restore the original file picker, undo stack or a pending revision preview. A checkpoint is editable and unsigned. Open only trusted files. Protect it like a guest list, apply your own retention policy and delete copies when no longer needed. Reset clears the active session. Saved events, downloads and the HTTP receipt journal remain.
