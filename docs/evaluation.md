# Evaluation and learning protocol

No adjudicated hotel events were supplied. The active product uses deterministic matching. The offline experiment trains in memory only. It never installs a learned model in the live workflow. Unit tests establish behavior on controlled inputs and cannot establish accuracy, time saved or adoption.

## Input and execution

Run from the project directory in a private terminal.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate private\labels.json --out evaluation
```

Supply a UTF-8 JSON array of independently adjudicated event objects. Use authorized, minimized exports. The label file contains sensitive data even with coded identity keys. Keep it outside source control.

| Event field | Meaning |
|---|---|
| event | Globally stable event code. Keep revisions together. |
| split | train, validation or test. All three are required. |
| scenario | One of the exact labels below. Use separate entries for separately adjudicated scenarios. |
| shared | Boolean confirming whether both systems use comparable references. |
| agency, hotel | Each contains 1–300 objects. Each object requires person, booking and fields. |
| person | Stable private identity code across all events. Repeated stays can have the same person. |
| booking | Unique stay code per side. Equal across sides only for adjudicated true pairs. Assign distinct codes to unmatched stays. |
| fields | Object of canonical reservation values from the operator guide, using ISO dates. Never place labels in these fields. |

Require distinct events and identities across splits. Use globally scoped codes, including booking codes. The loader rejects cross-split reuse and inconsistent identities within a true pair. The loader cannot detect the same person given different codes. A second reviewer should validate the split and disputed links. Remove unresolved labels from scoring and document the exclusions. Train and validation both need positive and negative candidates. Similar names belonging to different people should be represented.

| Scenario label | What to verify |
|---|---|
| clean | Routine agreement |
| mixed | Ordinary differences across real booking fields |
| stress | Difficult cases and near-capacity events |
| no_ids | No reliable shared identifiers, shared flag false |
| duplicates | Namesakes or repeated guest rows |
| arabic | Arabic and Latin spellings of the same and different guests |
| missing | Incomplete fields and invalid rows |
| bad_ids | Incorrect or reused booking references |
| revision | Links in revised exports. Separately verify revision statuses against an adjudicated change log. |
| multi | Several properties, including reused identifiers across hotels |
| imbalance | Large differences in list sizes |

## What is compared

All methods receive the same test events. Exact uses unique normalized name plus arrival within property. Fuzzy uses token-sort similarity. Full uses operational scoring and assignment. Six ablations isolate TF-IDF, shared IDs, temporal score terms, global assignment, abstention and the initial-mismatch warning respectively. The date ablation retains the independent cross-script safety gate. Removing the initial warning affects strong eligibility only. The independent-best ablation can reuse a hotel row. The forced assignment ablation retains blocked edges.

The learning experiment uses ten features. These are name, last-token and token similarity, first initial agreement, absolute arrival and departure differences, known category agreement, reliable shared ID agreement, absolute nights difference and a missing-field count. The final token is a proxy and may be a poor surname indicator. Training keeps true pairs and the twelve closest name candidates per valid agency row within property, including difficult negatives. The classifiers are standardized logistic regression, random forest and histogram gradient boosting. Validation fits a second logistic regression on each classifier’s probabilities. Report raw and recalibrated Brier loss over same-property candidate pairs. Lower is better. Small validation sets may overfit. The test split remains separate.

Metrics include counts, precision, recall, F1, false links, coverage, unmatched valid agency rows, invalid rows, reused hotel rows, strong precision and remaining agency rows outside the strong group. Undefined rates are null. Truth includes adjudicated invalid stays, so exclusions lower end-to-end recall. Inference time includes constructing per-event evidence and assignment, excluding training, ingestion, export and human review. Per-event timings are single observations. For comparisons, repeat on identical hardware, discard warm-up and publish median and range. Each result has a version and unique timestamp, uses exclusive creation and explicitly lists missing scenarios. Never tune against the final test set.

## Historical evidence boundaries

The supplied Linux report describes version 0.2.0. The review refers to Windows 0.3.0, but the supplied status file labels the Windows run 0.4.0. Both used generated fixtures, and the historical stress run recorded a false proposal involving inconsistent initials. None of those measurements are presented as evidence of this release’s performance on real records. No old result is overwritten. Prioritize false links, recovery of missed issues and human review time before selecting a different model.
