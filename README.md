# Rooming Desk · Group booking reconciliation

Before check-in, compare what an agency requested with what each hotel confirmed. Find missing stays, changed dates, room conflicts and disputed charges. Decide which rows represent the same booking, then request corrections and verify the next return.

**[Try the interactive demo](https://malaikajunaid.github.io/Rooming-Desk/)** · [Documentation](docs/README.md) · [Run locally](#start-on-windows) · [Verification](docs/STATUS.md)

In the fictional demo, request Maya’s missing night, open the revised return and find Leila’s changed room category. The public site uses precomputed examples. For uploads, authenticated reviews, persistent history and integrations, run the Python application locally.

## Version 1.2 · Team reviews

Each private comparison and review decision is saved in SQLite. Reopen a review from **Saved events and activity**. A stale editor must reload before making a change. Supervisors can inspect daily API latency, failures, retries, overrides, model disagreement and revision outcomes. [Permissions, data handling and API](docs/team.md) · [Deployment and sync](docs/deployment.md)

![Rooming Desk local workspace](assets/welcome.png)

[90-second orientation](assets/orientation.mp4) · [Operator guide](docs/operations.md) · [Hotel connection](docs/connector.md) · [Architecture and decisions](docs/engineering.md) · [Verification](docs/STATUS.md)

## Model lab · Shadow evaluation

Choose **Model lab → Run example** on the home screen. After local sign-in, the example runs without a file, GPU or hotel connection. For a loaded research event, open **Model lab → Run comparison** after mapping and comparing your files. Review the evidence and mark uncertain cases. Download the separate feedback JSON before resetting or switching lists.

The frozen PG model runs locally in shadow mode. Only the existing desk and operator decisions control the handover. The ANETAC-derived study is for **noncommercial research only**. The study measures single-token transliteration on constructed lists. Hotel accuracy is unknown.

[One-minute walkthrough, algorithm, evidence and limitations](docs/PHASE5.md) · [Verification record](docs/STATUS.md)

![Model lab with fictional data](assets/model-lab.png)

## Integrations

Start the local app, select **Integrations → Mews → Test connection**, then retrieve one day of demo arrivals. Filter to eligible stays. Use **Start practice review** or download the practice Excel file and compare it through the mapper. Open **Integrations → Refresh and compare** to review the next return. Mews is read-only. Use synthetic data only. The app obtains official public demo credentials on the server.

For a predictable offline exercise select **OPERA → Open replay**, retrieve the preselected date and start practice. Correcting one discrepancy can coincide with a new one. The locked public configuration allows the fictional replay and the isolated fictional Model lab example. The private file workflow starts empty.

[Provider setup and walkthrough](docs/integrations.md) · [Example handover from offline replay](assets/synthetic-handover.xlsx) · [Portfolio evidence](docs/portfolio.md)

![Integration Hub](assets/integrations.png)

## Start on Windows

1. Install Python 3.12 with the Windows launcher. Clone this repository or extract the GitHub ZIP into a new directory.
2. Double-click **START.cmd**. It prepares a virtual environment, asks before installing missing dependencies and runs tests. On first private launch, choose an administrator username and a unique password of at least 12 characters at the terminal.
3. Sign in at [the local desk](http://127.0.0.1:8501). Try **Integrations → OPERA → Open replay**, or compare two authorized files. Use **Saved events and activity** for accounts, recovery and logout. Press Ctrl+C in the terminal to stop.

If a previous terminal set PUBLIC_DEMO to true, use a fresh terminal or set it to false for private loopback use. The launcher honors an explicit lock. Bare Streamlit and Docker default to locked mode. No subscription, remote database, model download or hotel credentials are needed for file comparison. Initial Python dependency installation needs internet access.

## Workspaces

| View | First task |
|---|---|
| Administrator | Create accounts, import trusted checkpoints and manage reviews. |
| Coordinator | Review proposed links and decide on exceptions. |
| Supervisor | Check critical arrivals and open a property’s outstanding items. |
| Finance | Compare signed differences per currency and investigate extras. |

One installation is for a single trusted team. All signed-in accounts can read saved events and export internal workbooks. Finance has read-only access. Keep the app on loopback. The database and downloads contain plaintext guest information. Use access-controlled storage and review [the trust boundaries](docs/team.md).

## Run the source directly

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt
& $python -m pip check
& $python -m pytest -q
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m scripts.accounts admin Administrator  # first use only
$env:PUBLIC_DEMO = "false"
& $python -m streamlit run app.py --server.address 127.0.0.1
```

On Linux use Python 3.12, a project virtual environment and its bin/python interpreter. Install requirements.txt for the UI alone. The development file adds the optional API, test and lint tools. Never commit exports, checkpoints, operational data or secrets.

## Further reading

- [Pilot and customer discovery](docs/pilot.md) covers how to measure reviewer time and mistakes.
- [Offline evaluation](docs/evaluation.md) describes the label format, baselines, learning experiments and limitations.
- [Training and evaluation](research/phase4/README.md) covers the experiment, benchmark and reproducibility limits.
- [Interview guide](docs/viva.md) explains how to defend the engineering decisions.
- [Local release checklist](docs/STATUS.md) separates executed checks from pending external validation.

## How matching works

Supply guest_name, arrival and departure or nights. Map one row per lead booking. See [schema and limits](docs/operations.md) and [architecture, solver and scaling](docs/engineering.md). Limit each side to 300 rows. A property mismatch blocks a proposal. The default score weights name 70%, arrival 15%, stay length 10% and category 5%, renormalizing absent room evidence. In the replay, equal name, arrival and category with one night missing gives 0.70 + 0.15 + 0.05 + 0.05 = 0.95. Even at that score, Maya needs a checkout correction.

```mermaid
flowchart TD
    A["Mews or Apaleo"] --> B["Provider adapter"]
    C["Offline replay"] --> B
    B --> D["Validate hotel rows"]
    E["Files or event HTTP"] --> D
    F["Agency list"] --> G["Score and assign"]
    D --> G
    G --> H["Review identity and issues"]
    H --> I["Export and audit"]
    H --> J["Compare next return"]
    J -->|Approved| H
```

## Local API exercise

[Sign in and submit a fictional comparison](docs/team.md#local-api). The API uses the same accounts as the private desk. It computes reports on demand.

## Evidence and release limits

| Check | Observed locally |
|---|---|
| Mews gross pricing demo, 30 December 2026 arrivals | 217 returned, 14 eligible, practice Excel round trip and refresh completed |
| Offline replay | 5 records, 4 eligible. One original checkout discrepancy corrected, a category changes in the revised return |
| File workflow | Local comparison, duplicate-name handling, review decisions, checkpoint, revision and Excel export |

These are workflow checks. Matching accuracy and operational savings need independently labelled data. See [pilot design](docs/pilot.md) and [integration troubleshooting](docs/integrations.md). The 90-second video covers the file workflow. The screenshots and workbook show the newer hub. The public walkthrough uses fictional cases. No commercial hotel access is claimed.

Project owner · Malaika Junaid. Licensing terms pending owner approval. Keep credentials, checkpoints and operational exports outside version control.
