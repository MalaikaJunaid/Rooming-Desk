# Integration Hub · from reservations to a verified return

The operational question is whether each arrival has the stay the agency requested. Retrieving data answers only part of it. First verify identity, then verify dates and room details. A corrected return must belong to the same property and stay.

## Choose a route

| Source | What actually runs | First step |
|---|---|---|
| Mews | Read-only HTTPS requests to the official shared demo. Gross pricing exercised live. Net uses the same adapter with a separate token pair. | In private local mode open Integrations → Mews → Test connection. |
| Apaleo | OAuth client credentials, property discovery and reservation reads. Tested against injected responses. A sandbox account is required for a live run. | Configure only if authorized test access already exists at zero cost. |
| OPERA | Local contract simulator with five fictional bookings. The in-process fixture implements a subset for practice. No Oracle account, Oracle service call or certification. | Select OPERA → Open replay. |
| CSV and Excel | Local file mapping for an agency and one to three hotel returns. | Use Compare files for authorized operational data. |
| Compatible HTTP service | Separate, optional event-scoped integration. Defaults to reads. | Follow the [hotel HTTP contract](connector.md). Never point this at a public demo. |

The normal Windows launcher opens private loopback mode unless explicitly locked. Bare Streamlit and Docker default to replay only. Keep private mode on one trusted computer. Coordinator, Supervisor and Finance are views of a single session.

![Provider selection](../assets/integrations.png)

## First live Mews exercise

1. Open START.cmd from the extracted project. Choose **Coordinator**, then **Integrations**. Keep **Gross pricing** and click **Test connection**. This reads configuration. A successful connection shows the property's actual name and time zone. No credentials go into the browser.
2. Confirm the authorized test property. Start with one day. Mews defaults to two days after the property’s current date. Both dates are inclusive. Select **Retrieve reservations**. A busy demo can take a minute or more. The same button can be used to try another day.
3. Read the exclusion counts. Select **Eligible only**. A booking number identifies a record in the provider. An account name is a lead for an operator to verify. It can describe the booker instead of the arriving person.
4. Select **Download practice Excel**. The local generator changes the first eligible checkout by one night on the agency side. Open **Compare a test agency spreadsheet**, choose this file, confirm synthetic data and select **Map test spreadsheet**. Review the column and date mappings, preview, then compare. For a shorter demonstration, **Start practice review** creates the same agency rows in memory.
5. Inspect guest, property, date and room evidence. Open **Why this match?** on a proposed link. Confirm only with adequate evidence. Use **Correction requested** with a reason when appropriate. This records a local decision. No operation updates Mews.
6. Open **Integrations** in the review. Inspect **Sync history** and choose **Refresh and compare**. The server rechecks the property, reads the original arrival range, and compares the latest eligible set against the same agency input. A quiet sandbox can produce an unchanged return. A missing stay can reflect cancellation or a move outside the window. Investigate before acting.
7. Download the revision review before switching versions. Acknowledge the switch to open a fresh review. Export the handover workbook and inspect Executive Summary and Timeline. Pending or changed identities still need a human decision.

**Use fictional test material exclusively.** The [Mews environments guide](https://docs.mews.com/connector-api/guidelines/environments) describes a publicly shared test system. Never submit guest records, client identifiers or private files. The custom spreadsheet checkbox is a user declaration. The application cannot establish whether a name is fictional. No spreadsheet rows, correction notes or agency identifiers are posted to Mews.

## A repeatable one-minute exercise

From the public start screen choose **Explore replay**. In private mode open **Integrations → OPERA**. Open replay, keep 12 January 2027 and retrieve. One cancellation leaves four stays. Start practice review. Maya Noor's hotel checkout is 15 January, one night before the agency checkout of 16 January. Confirm her link and request a correction. Confirm Leila Abbas's original link as well. Refresh from Integrations. Maya's checkout now agrees and Leila's category changed from suite to standard. A 100% resolution rate for the original issue still leaves a new problem to inspect.

[Normalized replay](../assets/replay.png) · [Mapping](../assets/mapping.png) · [Stay comparison](../assets/discrepancy.png) · [Revision](../assets/revision.png) · [Sample practice export](../assets/synthetic-handover.xlsx)

## Operator troubleshooting

| Observation | Action |
|---|---|
| Only offline replay is available | The server is locked. Use START.cmd in a private terminal with PUBLIC_DEMO=false for local reads. Never unlock a public instance. |
| No authorized test property | Verify the pricing environment or the approved Apaleo IDs. Each Mews token pair selects a specific enterprise. |
| Network failure or access denied | Check network access to the documentation and the official demo. Check both token overrides as a pair. Never paste credentials into a ticket. |
| Provider busy | The client honors Retry-After. A typical throttle pauses once automatically. If still blocked, wait at least the displayed interval before another attempt. |
| Too many results | Narrow to one day. If a single day exceeds the 300-record cap, choose a different day. The desk refuses a truncated comparison. |
| No eligible stays | Inspect exclusion reasons and change the dates. No fallback silently replaces live data with the replay. |
| Refresh failed | Keep the current review, inspect the failed history entry, then retry. A refresh with zero eligible stays requires investigation and cannot replace an active review. |
| Missing zone information on Windows | Install the listed tzdata dependency in the project environment using the launcher. A network configured with a SOCKS proxy may also require the optional socksio package in that environment. |

## Configuration and trust boundaries

The server loads the published demo pair on demand from the official [environment markdown](https://docs.mews.com/connector-api/guidelines/environments.md). A change to that page can break the parser. For an override set both MEWS_DEMO_GROSS_CLIENT_TOKEN and MEWS_DEMO_GROSS_ACCESS_TOKEN in the server process, or the corresponding NET pair. Use only the published demo credentials. An incomplete override stops the request. No secrets are distributed. The template .env.example lists names only. The app does not read a .env file automatically.

For Apaleo provide APALEO_SANDBOX=true, APALEO_PROPERTY_IDS as a comma-separated list, APALEO_CLIENT_ID and APALEO_CLIENT_SECRET via the server process. Use a dedicated sandbox client with inventory and reservation read access. The authorization flag is an operator assertion. The shared API hostname cannot prove that the account is a test account. If unsure, keep it disabled. Review the [Apaleo developer portal](https://apaleo.dev/) and the [inventory](https://api.apaleo.com/swagger/inventory-v1/swagger.json) and [booking](https://api.apaleo.com/swagger/booking-v1/swagger.json) contracts.

## Design to defend

```mermaid
flowchart TD
    A["Select source"] --> B{"Private session?"}
    B -->|No| C["Offline replay"]
    B -->|Yes| D["Mews or Apaleo"]
    B -->|Yes| E["Files or event HTTP"]
    D --> F["Validate property and pages"]
    C --> G["Reservation snapshot"]
    F --> G
    G --> H["Eligible hotel table"]
    E --> I["Map and normalize"]
    H --> I
    I --> J["Score and assign"]
    J --> K["Verify links and issues"]
    K --> L["Export or refresh"]
    L -->|Full return| M["Compare revisions"]
    M -->|Accept| K
```

- **Adapter and dependency injection.** The registry chooses a provider with properties and fetch methods. Its client owns authentication and transport. The mapper translates each vendor response. Tests inject an HTTP transport and clock delay function. A new provider can reuse the matching engine without teaching it about authentication.
- **One boundary for matching.** Providers return a snapshot of immutable reservation records. Each contains local reference, hotel, account name, arrival, departure, category, status and optional number. The snapshot becomes a Table with one unit per eligible booking. Files and event HTTP enter at Table, preserving extra fields such as currency and agreed totals. All inputs converge on the same normalized Row and one-to-one solver. The demo adapters do not infer prices or roommate lists.
- **Mews reads.** POST under https://api.mews-demo.com/api/connector/v1/ is allowlisted to configuration/get, reservations/getAll/2023-06-06, resourceCategories/getAll and customers/getAll. [Reservations](https://docs.mews.com/connector-api/operations/reservations) use ScheduledStartUtc. Convert local midnight through midnight after the final day to UTC, then recheck local calendar dates. This handles 23- and 25-hour days.
- **Lookups.** Join requested categories by ID, then fetch individual customer accounts for candidate overnight bookings. Repeated or unexpected lookup keys abort. Confirmed, started and processed states can qualify. Exclude cancellations, optional stays, inquiries, unknown states, unsupported resources, absent category or person, and non-overnight stays. Each row has one primary exclusion reason. The requested category can differ from the physically assigned room.
- **Completeness.** Follow Mews cursors until a short page or no cursor. Stop on repeated cursors, duplicate reservation IDs, invalid fields or mismatched scope. Apaleo uses numbered pages. Arrival ranges span 1–7 days. Limits include 300 records, 4 MB per response and 36 HTTP attempts per action. Shared endpoints can change during pagination. There is no transaction spanning provider calls.
- **Failures.** The transport rejects redirects and sanitizes errors. It caps attempts at three per request, retries transient failures, and automatically waits through one rate-limit interval up to 35 seconds. Longer waits return control. The Mews client spaces operations within one process. Multi-worker deployments would require shared throttling.
- **History.** The last 40 sync entries in this session include UTC time, action, provider, outcome, elapsed time, calls and retries. Completed reads include the property, dates and counts. Reset clears them. Private checkpoints retain the review and sandbox scope, excluding transport credentials and session sync history. Treat local files as sensitive. The audit is editable and unsuitable as independent evidence of a hotel response.

## Test boundaries

Run the commands in [STATUS](STATUS.md). Browser checks use the local UI. Only the explicitly requested live test contacts Mews. Never schedule it in CI. Its practice file, revision and handover downloads use a temporary directory. The checked-in images of records and example workbook come from fictional local data. Use independent adjudicated lists for accuracy measurement. A practice list derived from a hotel response is useful for verifying plumbing and cannot estimate real-world matching quality.
