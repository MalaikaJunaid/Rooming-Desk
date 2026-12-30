# Product requirements · Group arrivals

A coordinator has a rooming list and one or more hotel returns. Before arrivals, they must identify missing stays, verify identities, isolate incorrect dates and charges, and tell the hotel exactly what needs attention. A supervisor checks remaining risks. Finance checks amounts within a currency. These roles come from a simulated engagement. [Discovery questions](customer-brief.md) remain open.

| Requirement | Acceptance check |
|---|---|
| Reconcile every submitted row | Map an agency list and up to three hotel returns. Preserve invalid rows. Every input appears once in the primary handover buckets. |
| Avoid duplicate claims | Give two identical names one hotel row. The solver withholds an ambiguous choice and the reviewer cannot confirm the hotel row twice. |
| Separate identity from correction | Confirm Maya’s identity in replay. Her missing night remains open. Request a correction, refresh and check the new category problem. |
| Support a shared review | Sign in from two sessions. Save one decision, then attempt a stale edit. Reopen the latest saved review. Finance cannot change it. |
| Protect private inputs | Pages accepts no uploads. Locked Streamlit blocks inputs and external providers. Private actions use server-side permissions. |
| Inspect reliability | Compare daily response times, failures and counts. Inspect model fallback and abstentions before interpreting disagreements. |

The scope is one lead guest per stay, at most 300 records per side and a single trusted team per installation. Automatic identity approval, production PMS access, payment processing, split-stay allocation and booking modifications are outside this release.

## What would show business value?

Agree on completion and error thresholds with the operator before a trial. Compare adjudicated identity errors, missed discrepancies, unnecessary flags and elapsed time on counterbalanced tasks. Report incomplete tasks and adverse outcomes. The [pilot protocol](pilot.md) and [reservation evaluation](evaluation.md) use different evidence. A faster demo cannot establish customer savings.
