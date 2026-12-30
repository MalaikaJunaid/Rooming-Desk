# Phase 5 · An Arabic–Latin model beside the review queue

A coordinator can receive سعيد on the agency list and Said on the hotel confirmation. The weighted matcher has little direct character evidence across scripts. The research question is whether a learned spelling can surface useful candidates without creating new booking errors.

## Try it in one minute

1. Open **Model lab** on the home screen and choose **Run example**. The eight fictional agency rows are separate from any import. The weights and both matching systems run locally.
2. Choose **Differences** and inspect سعيد. The desk withheld the link. The GRU produced “said” and PG suggested H2. The score is a ranking signal. It cannot tell whether two people share a booking.
3. Choose **Withheld** and open مريم. Two hotel rows say “Mariam”. The model gives both the same score. Either could be the wrong guest. A row-order tiebreak would invent certainty. A gap of zero withholds the link. The displayed candidate is one example of the tie.
4. Choose **Multi-part** for فاطمة علي. The lab compares both tokens in order. The weaker token sets the total. This rule is experimental.
5. Mark **Unsure** and choose **Export evidence**. Reopen **Rated** to change your assessment. **Home** preserves the practice session. **Reset** closes it. The locked demo discards ratings on reset.

For a local study, use authorized noncommercial research data only. Compare two files in the usual workflow. After **Compare reservations**, choose **Model lab → Run comparison**. Make your independent operational decisions in the review queue before viewing model output to reduce anchoring. Comparing a fresh event, promoting a revision, loading a checkpoint or resetting clears the lab. Export first. The locked public configuration permits only fictional sources.

![The fictional example running in Chromium](../assets/model-lab.png)

In private mode, version 1.2 saves ratings by account, event and candidate. Run the comparison again to see them after reopening. Feedback stays separate from portable checkpoints.

## What shipped

| Component | Responsibility |
| --- | --- |
| rooming/pg/ | Uploaded GRU weights, alphabet, frozen policy, training record, study report, attribution and local parity result |
| rooming/pg_model.py | Pinned artifact verification, CPU inference and the Phase 4 scoring and assignment functions |
| rooming/shadow.py | Script detection, blocking, experiment policy, comparison, fallback, session ratings and minimized export |
| rooming/score.py and rooming/assign.py | Existing operational scoring and one-to-one assignment, unchanged |
| ui/views.py and ui/lab.js | Server-side event handling, filters, explanations and live review status |
| tests/test_shadow.py | Failure injection, invariance, input scope, feedback, export and collision tests |
| scripts/browser_shadow.py | Browser checks for the example, ratings, JSON download and a two-file CSV review |
| scripts/verify_pg.py | Optional full replay against the trusted original Phase 4 implementation |

## How it works

The lab runs only on request. It reads validated rows and uses a fresh assignment from the original weighted matrix as the desk baseline. This avoids crediting the algorithm for links a reviewer fixed later. The lab reads confirmations and rejections separately. It has no call to the approval, booking, correction, workbook or hotel connector paths.

1. **Scope.** Take normalized names, preserving word boundaries. Accept 1–4 tokens of 2–20 letters each in a single supported script. Pair Arabic with Latin in either direction at equal token counts. Exclude invalid rows, mixed scripts, initials and unequal counts. Apply the desk's property and shared-ID conflict blocks. Cross-script stays require matching arrival and duration unless the desk has a verified unique shared reference. Mask all blocked edges before assignment.
2. **Generation.** Verify the three source artifacts against SHA-256 values embedded in the program before reading the model. The loader reads only this exact float32 SafeTensors payload. The encoder processes Arabic letters and the end marker using 48-dimensional embeddings and a 128-unit gated recurrent unit. Its reset and update gates control how much previous spelling context carries forward. The decoder generates Latin letters greedily until the end marker or 20 characters. Duplicate Arabic tokens within a position share inference. All processing uses local NumPy, SciPy and RapidFuzz.
3. **Scoring.** P is similarity of simplified phonetic keys, G is normalized Levenshtein similarity between the generated and observed Latin strings, and L is shorter length divided by longer length after romanization. The frozen head computes sigmoid(15.20964 P + 9.87676 G + 5.92829 L − 23.50404). For سعيد and Said, P and G equal 1 and L equals 0.75, giving about 0.998. The displayed value is rounded. Decisions use full precision.
4. **Assignment.** Phase 4 withholds ties and solves minimum-cost one-to-one assignment with a private unmatched option for every row. A pair must strictly exceed 0.35. The desk extension adds a conservative check. Only a top candidate that wins in both directions by at least 0.05 can appear as a suggestion. The strongest competitor on either side defines the gap. This extra margin and the weakest-token rule are engineering choices without hotel validation. A candidate withheld by these checks stays withheld. There is no reassignment to a runner-up.
5. **Failures.** A failed neural load or inference discards that entire pass and triggers a labeled phonetic pass above 0.90. If the policy fails verification, the lab returns review only. No eligible pairs is a separate state. Restore the original model directory from a trusted archive and run again. Never change a hash simply to bypass a failing check.

## Reading the evidence

| Measure | Meaning |
| --- | --- |
| Rows scored | Agency rows with an eligible opposite-script candidate divided by all agency rows |
| Disagreement | Different proposed hotel indices, including one-sided abstentions, divided by comparable rows. Desk choices outside the lab's candidate scope are excluded. Both withholding counts as agreement. |
| Last comparison and p95 | Wall-clock milliseconds for comparison, including model loading, excluding browser and transport. Nearest-rank p95 across up to 50 recent runs on this list. A single run is insufficient for a latency claim. |
| Fallback rate | Phonetic runs divided by attempts, including review-only failures and excluding empty scopes |
| Feedback | Same stay, different stay or unsure for the displayed pair. Clear removes the rating. A rating survives a rerun only for the same candidate in the same event. |

The JSON download carries a random comparison ID, source type, version, model digest when PG ran, thresholds, execution timestamps, timing, rankings, numeric token features, current confirmations and rejections, and ratings. The fields i, candidate, desk, shadow, locked and rejected use zero-based positions among valid agency or hotel rows. The UI counts from one. A null shadow is an abstention. Names, generated spellings, hotel names, free-text notes, booking references and stay dates are omitted. Row positions and evidence can still be linked back to a source list. Protect this file. There is no background upload or automatic retraining. The application checkpoint omits lab data.

## Verification and limits

The original Phase 4 study used ANETAC person-name transliterations, with 20,000 training pairs, 1,600 stacking pairs, 1,200 validation pairs and 2,000 test pairs. The test procedure formed 100 batches, each containing 16 names per side and 12 true links. Of 1,600 agency queries, 400 had no counterpart.

| Frozen PG study | Result |
| --- | ---: |
| Correct links | 1,126 |
| False links | 9 |
| Missed links | 74 |
| Precision | 99.21% |
| Recall | 93.83% |
| F1 | 96.45% |
| Absent queries linked incorrectly | 5 / 400 |

All nine false links occurred in the similar-spellings half. See the [original report](../rooming/pg/report.json). These are single-token retrieval results. Hotel accuracy, multi-part matching accuracy and operational savings remain unknown.

The independent [CPU replay](../rooming/pg/parity.json) compared all 1,600 generated spellings, 25,600 score cells within 1e-12 tolerance and every proposal with the original PyTorch implementation. The reference replay checks the frozen PG path before the extra desk rules. This proves implementation agreement on this benchmark. It does not establish correctness on unseen guests.

The normal app needs neither PyTorch nor the research corpus. For a developer replay, use a separate research environment containing Phase 4 dependencies. Run the following from the new project root with the original trusted Phase4 directory and a cache containing the checksum-matched anetac.txt. Do not use Python optimization flags because the verification script uses assertions.

```powershell
python -m scripts.verify_pg "C:\research\Phase4" "C:\research\rd3_cache"
```

## Interview takeaway

**Why keep both systems?** The desk uses stay dates, room categories, references and alias rules. PG learned how names can be spelled across scripts. It can recover a missing spelling and still choose the wrong person. Shadow operation lets us measure disagreements while preserving the existing approval process. The trade-off is a second review surface and extra abstentions.

**What would justify promotion?** Secure rights to an appropriate dataset. Obtain independent, blinded labels from authorized reviewers including absences, duplicate names, conflicting IDs and model abstentions. Reconcile disagreements with a separate adjudicator. Separate identities and events across splits, freeze thresholds on validation, then measure both systems on the same unseen events. Report false links, misses, coverage, correction burden and latency by property and script. Model-visible feedback alone is biased and cannot establish accuracy. Keep human approval until the owner agrees on acceptable error costs.

**Research scope.** The uploaded [notice](../rooming/pg/NOTICE.txt) credits Hadj Ameur, Meziane and Guessoum (2019) and identifies [ANETAC](https://huggingface.co/datasets/moha/ANETAC) as CC BY-NC 4.0. This release keeps the model for noncommercial research. The corpus and unrelated candidate models are omitted. Obtain suitable rights or retrain with appropriately licensed data before commercial use.
