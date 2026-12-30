# Engineering decisions

| Choice | Reason | Cost and reconsideration trigger |
|---|---|---|
| Streamlit and a shared Python package | Delivers a functional UI and independent API in one language | Reruns complicate state and fine layout. Revisit if sustained multi-operator editing is required. |
| Standard CSV reader and openpyxl | Preserve row numbers, duplicate headers, typed dates and text IDs | More explicit conversion code. pandas remains a compatible runtime dependency, with no automatic dtype inference in the import path. |
| Lexical evidence and deterministic constraints | No model downloads or inference fees. Each score is inspectable. | Short and cross-script names are difficult. Benchmark independent transliteration evidence before adding it. |
| Full pair matrix | 300² is manageable. No blocking step drops true candidates. | Quadratic memory. Retrieve and partition candidates for larger properties. |
| Private unmatched columns | Avoid forced and duplicate links | A contested maximum may suppress a legitimate lower choice. Manual search stays available. |
| Two decision dimensions | Confirmation cannot hide a short stay | Current disposition is per linked pair. Independent resolution of multiple issues would require per-issue states. |
| SQLite and SQLAlchemy for private work | Atomic event changes and reviewer history on one machine | One writer at a time. Move to a managed server database before distributed deployment. |
| Versioned checkpoints | Recompute evidence and reject an outdated save in a single transaction | Reload after conflict. Undo is session-local. |
| Separate Pages build | Publish fictional examples with no credential or upload path | Calculations happen during the build. New inputs require the Python application. |
| Sample-only by default | Public visitors cannot submit arbitrary source spreadsheets through the UI | Local operator needs explicit upload mode. Always use fabricated records. |
| Local FastAPI | Tests an integration boundary while keeping hosted UI independent | No live hotel write-back. A future adapter needs authentication, idempotency and approval policy. |

GitHub Pages hosts the fictional walkthrough. The architecture avoids a second hosted service. Docker is an optional reproducibility aid. The budget is AED 0.

## Revised interface and operational checks

Keep the backend independent and use a Streamlit v2 component in place of a separate React deployment. The UI uses the provided Ivory #F2EBDD, Sage #78947F, Emerald #185844, Forest #102F27 and Antique Gold #B08A4F palette, with darker text and labeled exceptions. Inline vector artwork and system fonts keep the application independent of asset servers. Filters stay local. The server binds actions to an account. Python owns authoritative state changes and charges. See the [team guide](team.md) for the latest scope and limits.
