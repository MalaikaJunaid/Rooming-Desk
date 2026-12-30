# Release checks · 1.2

On Windows with Python 3.12.10, 115 application tests passed. Headless Edge exercised login, a second browser reopening the stored decision, logout, mapping, revisions, file downloads, locked replay and model feedback. Desktop and mobile checks cover the generated Pages demo. Run the [isolated suite](#run-checks-locally) to reproduce these flows. [Pages build history](https://github.com/MalaikaJunaid/Rooming-Desk/actions) covers static publishing. Application checks were run locally.

Earlier records below describe their original test environments.

# Phase 5 · Shadow evaluation

30 December 2026 · Local research build · AED 0 spent

- **Implemented.** The home page and current review expose an opt-in Model lab. Comparison, feedback, artifact integrity checks and fallback stay separate from decisions, PMS requests and handover files. The underlying 1.1 desk version remains unchanged.
- **Try it.** Start the app, open **Model lab → Run example**, compare سعيد with Said, then open **Withheld** to inspect the two Mariam candidates. Follow the [walkthrough](PHASE5.md) to interpret scores and export feedback.
- **Tested locally.** Python 3.12.16 on Linux passed 100 tests in each of the two environments described below. The suite includes 300 duplicate names per side, competition logic, missing or corrupt model components, feedback validation, review isolation and data minimization. Ruff check and format check passed. Chromium verified the example in private and locked modes at 1440, 1024 and 390 pixels, paired CSV import, live ratings, JSON download and the unchanged review queue. Existing browser review and offline integration workflows also passed.
- **Model replay.** On 100 reconstructed ANETAC batches, the NumPy and PyTorch CPU implementations produced identical transliterations and proposals. All 25,600 scores passed tolerance checks. The original PG evaluation had 1,126 correct links, 9 false links and 74 misses. These figures exclude the additional desk margin, stay filters and experimental multi-part policy.
- **Limitations.** No Windows binary execution, container build, new live hotel calls, public deployment or independent hotel validation in this phase. No identities or approvals are inferred from model scores. Research scope only. Promotion needs suitable data rights, blinded labels and business acceptance criteria.

From the extracted project root, use the Python 3.12 environment described in the README. The last two commands need optional Playwright tooling and the loopback servers described later in this file.

```powershell
& $python -m scripts.launch --check
& $python -m pytest -q
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m scripts.browser_suite
```

# Rooming Desk 1.1.0 · Local release record

28 December 2026 · Single-operator release candidate · AED 0 spent

## Integration release checks

- **Live Mews demo.** In Chromium against a local server, the official gross pricing demo returned 217 reservations for 30 December 2026. The observed breakdown was 148 other resources, 54 cancellations, one tentative booking and 14 eligible stays. These figures are a snapshot. The test downloaded a locally derived synthetic workbook, imported it through the spreadsheet mapper, compared 14 rows on each side, refreshed, opened the revised review and reopened both Excel exports. The second read can legitimately be unchanged. No writes to Mews. A separate request hit HTTP 429. A subsequent end-to-end refresh completed in about 58 seconds including one retry.
- **Local checks.** The 1.1 suite passed 79 tests in each of two Linux Python 3.12 environments described below. Coverage includes a daylight-saving boundary, stale review IDs, duplicate pages, malformed data, retry timing, credential handling, public route restrictions, checkpoint scope, and confirmed versus unconfirmed revisions. Public and private Chromium replay checks covered the preview and date changes, mapped Excel input in private mode, practice decisions, refresh, promotion and labelled exports. Browser captures and the bundled sample workbook contain only local fictional records.
- **External limits.** The net pricing option uses the same client and was not exercised live. Apaleo used injected HTTP responses because no authorized account was supplied. OPERA is a local fixture. No customer database, hotel partnership, measured accuracy, Windows execution, hosted deployment or real-world savings are implied.
- **One minute.** Follow the [offline exercise](integrations.md#a-repeatable-one-minute-exercise) and inspect the new room discrepancy before accepting a revision.

## Baseline checks for the 1.0 file workflow

- Incoming 0.4.0 suite passed 52 tests before the changes. Tests coupled to the former demonstration service and generated datasets were replaced with file, revision, policy, connector and evaluation contracts.
- Python 3.12.16 on Linux, fresh project-scoped environments. The pinned dependency set passed 63 tests. A second installation using the direct dependency versions identified in the uploaded Windows environment also passed 63 tests. Both passed pip check and the launcher dependency check. This is package compatibility evidence on Linux. No Windows binaries were executed.
- The second installation used FastAPI 0.168.5, HTTPX 0.29.0, NumPy 2.5.5, pandas 3.1.2, Pydantic 2.14.4 and Uvicorn 0.58.0. All other direct pins matched. The launcher preserves installed versions and reports missing packages.
- Chromium checked 1440, 1024 and 390 pixel layouts. Tested the guide, role changes, import, mapping preset round trip, strong batch preview and undo, keyboard navigation, unlink, reject, restore, correction request, export, a second isolated browser session, reset, checkpoint resume, revision comparison, revision workbook and opening the updated review. The locked configuration withheld file inputs. The local configuration also passed separate CSV and Excel imports with one and three returns.
- An isolated loopback HTTP test exercised health, list retrieval, individual booking verification, submission and receipt lookup. A fresh connector recognized the prior submission. Contract tests cover transient retries, duplicate suppression, stale record rejection, non-retried authorization failure, pagination and log minimization. No commercial endpoint, hotel account or guest data was involved.
- The offline evaluation and paired-study tools were exercised on unit inputs solely for software verification. No customer performance estimates are available. The screenshots and 90-second silent guide show the delivered interface without guest records.

## Run checks locally

From the root use the commands in README.md. Optional Playwright checks need the development requirements plus Playwright and Chromium. Use the same Python environment in each terminal. Keep all hotel environment variables unset for browser QA.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
```

Run the isolated suite from the repository root. It creates a temporary account and two servers on loopback ports 18501 and 18514. To use installed Edge instead of Playwright Chromium, set CHROME_PATH to the browser executable.

```powershell
.\.venv\Scripts\python.exe -m scripts.browser_suite
.\.venv\Scripts\python.exe -m scripts.build_pages
.\.venv\Scripts\python.exe -m scripts.check_pages
```

The CLI can export a draft or work from a trusted checkpoint. Use fresh output names. Headless suggestions need human verification. Use an approved saved mapping for repeatable jobs. The shared-ID flag requires actual shared references.

```powershell
.\.venv\Scripts\python.exe -m rooming.cli --agency private\agency.csv --hotel private\hotel.xlsx --out exports\review.xlsx
.\.venv\Scripts\python.exe -m rooming.cli --checkpoint private\rooming-checkpoint.json --hotel-v2 private\revision.csv --revision-out exports\revision.xlsx
```

For the optional API, set PUBLIC_DEMO=false locally and run the following command. Authenticate via [POST /session](team.md). Open [local API documentation](http://127.0.0.1:8000/docs). GET /health reports version and lock state. POST /reconcile accepts canonical agency and hotel arrays with options. POST /reconcile/export returns an internal workbook. POST /reconcile/revise adds hotel_v2, optional confirmed pairs containing agency_id, hotel_id and reason, and optional stable_local_ids. Use the source row IDs returned by the initial API comparison. Without prior confirmations, identity review is required.

```powershell
$env:PUBLIC_DEMO = "false"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

## External validation

Confirm endpoint compatibility and idempotency before enabling HTTP writes. The [pilot](pilot.md), independent hotel labels, operational savings and production approval remain open. Review the [deployment guide](deployment.md) for hosting limits.
