# Rooming Desk · portfolio draft

**Group booking reconciliation for a simulated hospitality engagement**

A travel coordinator can receive a confirmation with the right name and a checkout one night too early. Rooming Desk compares a rooming list with hotel records, explains proposed links and flags differences that still need a decision. The next hotel return is checked against the earlier review.

## What to show

1. Start with the [Mews integration](integrations.md). Point to the property, arrival window, retrieved count and eligibility reasons. The adapter reads the official shared demo. The comparison spreadsheet is synthetic and local.
2. Show the [duplicate-name example](../assets/ambiguity.png). Two agency rows match one hotel row equally well. An operator must obtain an independent identifier.
3. Walk through the [checkout mismatch](../assets/discrepancy.png) and [revised booking](../assets/revision.png). Explain how the earlier error can disappear while a new room-type problem appears.
4. Open the [practice handover](../assets/synthetic-handover.xlsx) and compare the issue list with the timeline. Explain why a request recorded in the review is insufficient evidence of hotel action.

## Engineering contribution to discuss

Mapped the operator's decision sequence into import, identity review, discrepancy review and revision comparison. Combined multilingual name evidence with a constrained assignment solver. Used provider adapters to isolate date rules, paging, field names and authorization from the matching layer. Kept demo reads and operational files separate.

A live Mews gross-pricing test retrieved 217 demo records and admitted 14 overnight stays. A later refresh needed a retry. The UI preserved the working review during the wait and reopened the downloaded workbooks in automated checks. These are integration observations. Independent measurements of accuracy, time savings and adoption require a partner pilot.

[Architecture](engineering.md) · [Evaluation plan](evaluation.md) · [Release evidence](STATUS.md) · [Practice interview](viva.md)

Add public repository and deployment links after publication and signed-out verification. Before publishing a personal contribution statement, adapt it to work you have implemented or verified yourself, including your use of coding assistance.

## Engineering evidence

The [public replay](https://malaikajunaid.github.io/Rooming-Desk/) uses computed fictional examples. In the private app, I separated the identity decision from the correction request, persisted both in a versioned review and blocked stale edits. A supervisor can compare failure counts and correction resolution over time. The next field decision depends on independent labels and a timed pilot with an agreed error threshold.
