# Architecture and decision guide

## Boundaries

```mermaid
flowchart TD
    X["Test PMS or replay"] --> B["Read-only reservation snapshot"]
    B -->|Eligible stays| D
    A[Agency CSV or Excel] --> D[Read and map]
    H[Hotel returns] --> D
    P[Optional hotel HTTP API] -->|Group export| D
    D --> V{Valid stay?}
    V -->|No| I[Invalid rows]
    V -->|Yes| S[Score same-property candidates]
    S --> M[One-to-one assignment]
    M --> R[Human review]
    R --> E[Internal handover]
    I --> E
    R --> K[Local checkpoint]
    K -->|Recompute| R
    R --> Q[Correction list]
    Q -->|Approved private event connector only| P
    H -->|Updated full list| T[Revision comparison]
    R --> T
    T -->|Operator accepts new version| R
```

Streamlit owns a browser session. The JavaScript component renders state and submits actions. The Python layer checks the run ID and audit length, calculates all totals, and owns the locks. In private mode, ui/team.py checks permissions before dispatch and rooming/store.py saves mapped rows and decisions with an atomic version check. Reopening reconstructs scores. Browser uploads, undo stacks and revision previews remain transient. The UI runs independently of FastAPI. API calculations and CLI exports reuse the engine. See [storage and authorization](team.md).

| Directory or file | Responsibility |
|---|---|
| START.cmd, scripts/launch.py, app.py | Environment discovery, checks and loopback UI |
| ui/views.py | Python action handlers, component boundary and session projections |
| integrations/base.py, canonical.py, registry.py, hub.py | Provider protocol, bounded transport, normalized stays, session synchronization and preview |
| integrations/mews, apaleo, opera_mock | Vendor-specific clients and mapping, local contract replay. See [adapter design](integrations.md) |
| ui/desk.js, mapping.js, review.js, hub.js, events.js, style.css | Navigation, operator controls, evidence, responsive design and keyboard interaction |
| rooming/config.py, models.py | Constants, file limits, options and row types |
| rooming/ingest.py, mapping.py, events.py | Archive checks, header inference and building one event from multiple sources |
| rooming/normalize.py, language.py, hospitality.py | Names, dates, Arabic variants, currencies and room conflicts |
| rooming/score.py, assign.py, service.py | Pair evidence, matching and per-run state |
| rooming/review.py, reconcile.py, revisions.py | Reviewed identities, issue decisions and comparison across versions |
| rooming/operations.py, export.py, presets.py | Readiness, diagnostics, XLSX, policies and checkpoint validation |
| rooming/pms.py, cli.py, api/main.py | Hotel HTTP client, headless comparisons and local API |
| profiles, tests, scripts | Configuration templates, regression suite, browser checks, evaluation and pilot tools |
| docs, assets | Operating instructions, design evidence and data-free orientation |
| requirements*.txt, pyproject.toml, .streamlit, automation, Dockerfile | Dependencies, tooling, UI defaults, CI and container recipe |

## From source rows to proposed links

1. **Validate before parsing.** Inspect workbook container, worksheet dimensions, macro indicators and expansion size. Read values only and reject selected formula cells. For CSV, decode UTF-8 with optional BOM. Preserve file side, sheet and row position. Missing key data is quarantined.
2. **Suggest headers.** Compare normalized headers with canonical names and aliases using TF-IDF over character n-grams of length 2–4 within words. Cosine similarity rewards shared rare fragments. Sampled dates or counts add 0.06 to plausible fields. A best score at most 0.23 becomes Ignore. Unrecognized, duplicated or near-tied headers require confirmation. A preset carries column positions, date conventions, room codes and policy.
3. **Normalize while retaining raw values.** Unicode decomposition, case folding, combining-mark removal, punctuation cleanup and title removal reduce irrelevant variation. Preserve initials, raw spelling and leading zeroes in text identifiers. Derive nights or departure, reject contradictions and invalid dates. Compare money in integer hundredths and convert to a decimal only for presentation.
4. **Generate multilingual evidence.** A small Arabic and Latin token dictionary covers common variants and compounds. Extend by pointing ROOMING_ALIASES at a local UTF-8 JSON object of spelling to canonical token. Restart after changes. This is dictionary-based candidate generation with incomplete coverage. Variant token similarity of at least 0.82 can improve name evidence after a 0.94 discount. Any boosted alias or cross-script candidate carries a review flag. A cross-script proposal requires matching arrival and stay length or a verified unique shared reference.
5. **Score all valid pairs.** Name evidence is 0.45 token-sort ratio + 0.25 direct ratio + 0.30 character cosine. Ratios are divided by 100. Direct comparison respects order. Token sorting handles reordered names. Cosine supports spelling variants. Arrival and duration contribute 1 for equal values, 0.5 for a one-unit difference and 0 otherwise. Known equivalent categories contribute 1. Base score is a weighted mean with weights 0.70, 0.15, 0.10 and 0.05 respectively. Omit missing room evidence and renormalize. An eligible unique shared ID gives 0.65 + 0.35 × base. Property mismatches are blocked even for manual choices. Conflicting verified shared IDs block automatic proposals. A manual choice within the property needs a reason.
6. **Assign globally.** Each agency row has a private unmatched column. Real pair cost is 1 minus score, unmatched costs 0.28 and blocked edges cost 2. Only scores strictly above 0.72 can win. Exact contested maxima are withheld before SciPy solves the linear sum assignment. Confirmed rows and rejected edges are removed on subsequent passes. The gap to the best remaining alternative or the unmatched boundary must be at least 0.08 on both sides for a strong suggestion. A profile can raise the 0.92 minimum. A high score alone cannot clear a warning.
7. **Reconcile.** Link identity and issue disposition are independent. Check dates, room category, count, unit, money and overlapping allocations. Group stays by property and unit, sort by arrival and discard stays that have already ended. Same-day turnover is valid. Room-night delta equals hotel rooms times nights minus agency rooms times nights. Only comparable confirmed stays contribute to the confirmed aggregate.
8. **Conserve and hand over.** Every original row must occur exactly once in Confirmed, Pending, Agency Only, Hotel Only or Invalid. Export stops if the counter differs. Spreadsheet strings are explicitly stored as text, including formula-like values. The Issues sheet may reference the same stay several times.
9. **Compare versions.** Build a second run from the original agency list and replacement returns. Match prior hotel rows by unique property and verified shared text ID, or an explicitly verified stable local ID when a shared ID is unavailable. Unverified identities cannot earn a resolution. Compare field-level issue categories so a still-wrong checkout stays outstanding even if the size of its error changed. Count original issue instances, tracked removals, remaining original issues and additions separately. Resolution percent is removed original issues divided by all original issues, undefined for zero. Counts describe evidence changes. Manual review and changed-confirmation counts may overlap. Confirmation of an unchanged clean row is carried only when the operator opens the new review.

### Why the global step matters

A mathematical test case from test_engine uses the following costs.

| Row | Hotel 1 | Hotel 2 | Unmatched |
|---|---:|---:|---:|
| A | 0.04 | 0.06 | 0.28 |
| B | 0.05 | 2.00 | 0.28 |

Taking Hotel 1 for A leaves B unmatched and costs 0.32. Assigning A to Hotel 2 and B to Hotel 1 costs 0.11. The latter covers both without consuming a hotel row twice. A still needs review because its selected candidate was second best.

### Scaling and failure modes

A capped 300 by 300 event has at most 90,000 pair scores. Dense evidence arrays scale with the product of the input sizes. A dense assignment can approach cubic time at similar sizes. Repeated human changes rerun assignment over the remaining eligible graph. At 50,000 rows, partition by property, form candidate blocks using corroborating identifiers and overlapping arrival windows, measure candidate recall, and solve disconnected components separately. Preserve a manual cross-block search. Do not raise the cap blindly.

A wrong shared reference can dominate weak name evidence. The UI exposes weak names, repeated references, inconsistent initials, close alternatives, unsupported room codes, numeric IDs and duplicate stays. A missing optional field can still hide a discrepancy. A conflict-free workbook does not establish the accuracy of the underlying exports.
