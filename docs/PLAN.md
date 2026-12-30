> Historical design notes for the earlier prototype. Use the [operator guide](operations.md) and [team guide](team.md) for current controls.

# Delivery plan and change record

## Product decision

The operator needs to know which stays require a call before arrival and which corrections have actually returned. A spreadsheet-only workflow must work without an account or network service. The hotel connector is optional. The business benefit to validate is a reduction in time and missed errors at the same or better level of identity accuracy.

The source archive contains Rooming Desk 0.4.0, an existing Python 3.12 Windows environment, a Streamlit interface, CLI, FastAPI routes, a demonstration service, earlier comparison reports and a local Git directory. The 0.4.0 baseline passed 52 tests on the separate build machine. Inspection found all direct requirements in the Windows package inventory, with some version differences. No Windows virtual environment is redistributed. The new source tree is separate so the original repository, history and environment remain intact.

## Feasibility and milestones

A two-day build and one release day is plausible for a single-operator local release because the original mapping, matching, review and export engine exists. External validation depends on partner access, labelled data and reviewers. No budget is assigned to hosting, APIs or paid tools.

| Window | Work | Exit condition |
|---|---|---|
| Day 1, hours 1–2 | Inventory and reproduce the incoming build. Identify unsupported assumptions. | Baseline recorded, source preserved. |
| Day 1, hours 3–5 | Separate file intake from demonstration data. Add policy and Arabic support. | Invalid rows retained, property boundaries and manual approval tested. |
| Day 1, hours 6–8 | Reconcile full replacement lists and track changes. | No automatic approval by name alone, individual checks after promotion. |
| Day 1, hours 9–10 | Implement read-only HTTP pull, pagination and defensive response parsing. | Malformed or truncated returns cannot replace the review. |
| Day 2, hours 1–3 | Add reviewed correction payloads, retry, persistent receipts and status. | Duplicate request suppressed and stale data rejected. |
| Day 2, hours 4–6 | Improve role views, guide, readiness, executive summary and diagnostics. | Export reopens with references and unresolved work intact. |
| Day 2, hours 7–10 | Add pilot collection, model comparison, regression and browser checks. | Tools are executable without invented operational results. |
| Day 3, hours 1–3 | Reproduce dependency sets and inspect archive. | Windows package versions tested on Linux, local install instructions verified. |
| Day 3, hours 4–6 | Review responsive screens, CI recipe and container readiness. | Desktop, tablet and phone interactions checked. External release gates documented. |
| Day 3, hours 7–9 | Prepare handoff and agree pilot criteria. | Evidence, limits and outstanding authorizations clearly separated. |

## Upgrade traceability

| Review priority | Shipped | Remaining evidence |
|---|---|---|
| 01. Correction cycle | Revision mapping, property-aware text identifiers, issue-level changes, export and next review | Confirm the hotel’s stable ID and full return conventions |
| 02. Integration | Excel, CSV and a configurable HTTP client with five operations, status, retries and receipts | Approved endpoint and vendor acceptance |
| 03. Pilot | Timed collector, paired outcome report and feedback protocol | Recruit participants, obtain consent, observe work, implement and retest feedback |
| 04. Release | Source, CI, container recipe, current screenshots and orientation | Windows desktop run, Docker build, remote CI, licensing, publication decision |
| 05. Supervised linkage | Three trainable offline models, calibration and same-event comparisons | Adjudicated train, validation and test sets |
| 06. Arabic and English | Unicode normalization, configurable aliases, independent evidence, review flags | Local language review and measured coverage |
| 07. Evaluation | Eleven scenario tags, six ablations, immutable versioned result filenames | Real event matrix and version comparison |
| 08. Operational health | Timings, invalid and abstention rates, overrides, API failures, decision counts and structured logs | Deployment-specific monitoring, access rules and retention |
| 09. Profiles | Date handling, room codes, ID policy, currency defaults, approval controls and thresholds | Operator-approved organization policies |

The private file intake starts blank. The public default blocks guest intake and exposes only a clearly labelled fictional replay. A customer case study and measured commercial value require permission and field evidence.

## Integration milestone for 1.1

1. Establish the normalized reservation and property contracts. Verify dates, timezone conversion, eligibility and rejection conditions independently of the vendor.
2. Connect to the official Mews demo. Read configuration, page through arrivals, join categories and individual accounts and compare a local synthetic spreadsheet. Validate scope before promoting a revision.
3. Add a configured Apaleo client and offline contract replay. Keep network providers and uploads disabled in public mode. Verify prior reviews survive a failed retrieval.
4. Rehearse the exercise in a browser, inspect both workbooks, test the extracted archive and deliver Windows instructions. Keep live vendor acceptance and an authorized partner pilot outside the three-day promise.

The [integration guide](integrations.md) covers the adapters, provider-specific risks and extension points. The [release record](STATUS.md) lists actual results.

## Main risks

- Incorrect identity inheritance can hide a missing reservation. Compare stable text IDs by property, reject ambiguity and review changed reservations individually.
- A submission can succeed even when the response times out. Persist the receipt, reuse the fingerprint and require server-side idempotency. Keep an independent resolution step.
- Numeric references, swapped date conventions and missing amounts can create false confidence. Inspect headers, preserve original row positions, quarantine invalid stays and never combine currencies.
- A compromised shared workstation defeats local privacy. Use authorized devices and protected storage. A public or multi-user version requires a separate access-control and data-retention design.
