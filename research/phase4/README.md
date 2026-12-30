# Name matching experiments

## From baseline to shadow evaluation

1. Exact matching and the weighted desk establish a reservation baseline. The [engine guide](../../docs/engineering.md) gives the formulas and a global assignment counterexample.
2. The offline event evaluator compares learned alternatives including logistic regression, random forest and histogram gradient boosting. It needs independently adjudicated train, validation and test events. [Reservation labels](../../docs/evaluation.md) remain outstanding.
3. The transliteration experiment isolates Arabic and Latin spelling variation. The original training split is reconstructed by fingerprint. Related names may still overlap linguistically.
4. The study trains a character GRU, fits feature combinations, selects thresholds on validation and benchmarks the frozen candidate on constructed one-token lists.
5. The [Model lab](../../docs/PHASE5.md) runs the verified phonetic and GRU combination in shadow mode. Stay filters, multi-token minimum scores and an extra margin change coverage. Reviewer ratings never train the live desk.

## Data and training

[ANETAC attribution and terms](../../rooming/pg/NOTICE.txt) apply. Noncommercial research only. The dataset contains transliterations, without booking identity evidence. The corpus is excluded from Git. The loader verifies its hash, selects PERSON rows, normalizes both scripts, removes duplicates and ambiguous mappings, and filters single tokens of 2–20 letters. It excludes preview spellings and samples with a fixed seed. Earlier experimental partitions are excluded from fresh stacking, validation and test data.

| File | Role |
|---|---|
| corpus.py | Pinned source downloads, split fingerprints and constructed batches with absent queries |
| neural.py, train_gru.py | Encoder and decoder, 48-dimensional embeddings, 128 hidden units, teacher forcing, masked character cross-entropy, AdamW, gradient clipping and ten study epochs |
| matcher.py, fit.py | Phonetics, character TF-IDF, GRU and other features, logistic heads, validation cutoffs and tie-aware assignment |
| study.py, worker.py | Separate processes for cold starts, repeated batch measurements, CPU and optional CUDA comparisons |
| infer.py, test_phase4.py | Standalone prediction and offline checks against a complete study output |

The [frozen study](../../rooming/pg/report.json) used 20,000 training pairs, 1,600 stacking pairs, 1,200 validation pairs and 2,000 test pairs. Selection penalizes a false link five times as heavily as a miss. The 100 test batches contained 1,200 true links and 400 absent queries. PG returned 1,126 correct links, 9 false links and 74 misses. Precision was 99.21%, recall 93.83% and F1 96.45%. All nine false links occurred in the similar-spelling subset. Reported batch p95 was 15.49 ms on CPU and 12.56 ms on CUDA. Timings depend on the hardware and exclude operator time.

## Reproduce a separate study

Use a separate Python environment with the packages in this directory. The [report](../../rooming/pg/report.json) records the exact historical versions. The example downloads ANETAC and MiniLM research inputs and creates a new output folder. Run from this directory after reviewing data terms. Use a new folder for each attempt.

```powershell
python -m pip install -r requirements.txt
python study.py --cache cache --out output-study --profile study --device cpu
$env:RD4_MODEL = "$PWD\output-study\model"
python -m unittest test_phase4
```

The repository includes only the deployed PG artifacts under `rooming/pg`. Full training outputs, alternative models and notebooks stay outside the application. CPU retraining, package changes and different devices can change results. The separate [parity record](../../rooming/pg/parity.json) refers to the original frozen run. Never replace the app’s pinned hashes just to load a newly trained file.
