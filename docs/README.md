# Rooming Desk documentation

Start with the [interactive demo](https://malaikajunaid.github.io/Rooming-Desk/) or [install the local app](../README.md#start-on-windows). These guides cover version 1.2.

| Question | Guide |
|---|---|
| Who needs this and how do we judge success? | [Product requirements](product.md) · [Customer discovery](customer-brief.md) · [Paired pilot](pilot.md) |
| How do I run a review? | [Operator manual](operations.md) · [Column mapping](mapping.md) · [Team access and recovery](team.md) |
| Where does each calculation happen? | [Architecture and file map](engineering.md) · [Matching math](matching.md) · [Decision records](decisions.md) |
| What was trained and evaluated? | [Experiment sequence, data preparation and training](../research/phase4/README.md) · [Model lab and error analysis](PHASE5.md) · [Independent reservation protocol](evaluation.md) |
| How do integrations work? | [Private API](team.md#local-api) · [PMS adapters](integrations.md) · [Correction contract](connector.md) |
| How do we operate it? | [Privacy and monitoring](team.md) · [Test record](STATUS.md) · [Deployment and sync](deployment.md) |
| How do I present it? | [FDE case study](portfolio.md) · [Interview Q&A](viva.md) · [Demo script, résumé and LinkedIn](career.md) |

## Additional source map

The [engine guide](engineering.md) covers ingestion through handover. The following files support the local team and public demo.

| File | What to inspect |
|---|---|
| `rooming/store.py` | SQLite migrations, scrypt verification, expiring session digests, conditional writes and daily metrics |
| `ui/team.py` | Sign-in form, role checks, saved reviews, ratings and instrumentation |
| `scripts/accounts.py` | Owner-only console provisioning and password reset |
| `rooming/pg_model.py`, `rooming/shadow.py`, `ui/lab.js` | Validated NumPy inference, comparison rules and evidence display |
| `scripts/evaluate.py`, `scripts/pilot.py` | Independent event evaluation and paired usability measurements |
| `scripts/verify_pg.py` | Optional comparison against an original research bundle |
| `scripts/browser_suite.py`, `browser_login.py`, `browser_check.py`, `check_hub.py`, `browser_shadow.py` | Disposable servers, account, file workflow, integrations and shadow regression checks |
| `scripts/build_pages.py`, `docs/index.html`, `docs/demo.js`, `docs/theme.css`, `ui/illustration.js`, `scripts/check_pages.py` | Generate fictional snapshots, render the browser demo, share the skyline and verify interactions |
| `tests/test_team.py`, `test_api.py`, `test_release.py` | Migration, permissions, sessions, recovery, stale edits, private endpoints and regression cases |

Historical plans describe earlier releases. Use the guides above for the current sign-in and storage behavior.
