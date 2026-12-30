# Private team workspace

## Accounts and recovery

Run **START.cmd** on a trusted Windows computer. The first administrator is created in the local terminal. In the browser, expand **Saved events and activity** to open an event, view recent activity or sign out. Administrators can create additional accounts. Use a separate browser profile for each reviewer.

| Permission | Administrator | Supervisor | Coordinator | Finance |
|---|:---:|:---:|:---:|:---:|
| Open any saved review and download internal workbooks | Yes | Yes | Yes | Yes |
| Compare files, review links, rate candidates and promote revisions | Yes | Yes | Yes | — |
| Submit an explicitly approved correction through the enabled event connector | Yes | Yes | — | — |
| Inspect daily metrics | Yes | Yes | — | — |
| Import external checkpoints, create accounts and view team-wide activity | Yes | — | — | — |

Finance can see guest details. Only grant access to people authorized for **every event** in the database. Administrator view switching changes the presentation. The server resolves permissions from the account and ignores client-supplied reviewer names. Imported checkpoints can carry unauthenticated historical labels. Only import trusted files.

The computer owner can provision a user or reset an existing password with its current role. Reset revokes the account’s existing sessions. The console asks for a password twice.

```powershell
.\.venv\Scripts\python.exe -m scripts.accounts noor Coordinator
.\.venv\Scripts\python.exe -m scripts.accounts noor Coordinator --reset
```

Passwords use a per-account random salt and scrypt with N = 131072, r = 8 and p = 1. Five consecutive failures block that account for one minute. Session secrets are random, stored as digests in SQLite and expire after eight hours. Sign out to revoke immediately. After a browser reload, sign in again and reopen the event. Close downloaded files before leaving the workstation.

## What is saved

The default database is `private/desk.sqlite3`. Set `DESK_DB` to an absolute path before starting any process to change it. Use the same path for the API, UI and account commands. Restrict file access to the service owner and use encrypted storage. Database contents, workbooks, logs and backups may be sensitive. The default database has no application-level encryption, tenant separation, automatic retention policy or immutable audit log. Anyone with access to the files, CLI or interpreter is inside the trust boundary.

- Comparing files saves mapped fields, settings, timeline, decisions and an audit trail. A decision updates the event only if the version still matches. A conflicting editor must reopen the event and reconsider their change. An accepted revision starts a new event and retains the previous one.
- The database stores the latest checkpoint per event. Review history comes from the audit entries. Undo, pending uploads and unapproved revision previews are session-local. Export intermediate revision reports before switching. **Reset** closes the current work without deleting saved records.
- Model ratings use the event, account and candidate indices. Rerun the comparison after reopening. Clearing a rating removes the current choice. A portable checkpoint omits ratings. Ratings are unverified feedback.
- The activity panel shows the latest 100 entries for the signed-in account or the team for administrators. A checkpoint import creates a separate event. Historical labels inside a file are distinguishable from the database’s record of who imported it.

Stop both servers before backing up or replacing the database. Copy the database and any SQLite sidecar files together into restricted storage. Test migrations on a backup. Startup uses a write transaction and SQLite user_version to apply pending schema changes in order. An unknown newer schema stops startup. Restore the previous code and its matching backup together. Set a retention deadline before collecting any real data. Protect and retire exports, receipt journals and backups separately.

## Daily metrics

Open **Daily operational metrics** or use authenticated `GET /metrics`. Dates use UTC. Measurement rows contain category, source, timings and counters. No source rows, credentials or free-text reasons are included. Mean and maximum times are milliseconds. Success percentage is meaningful for observed API requests and integrations. No samples means unknown availability.

| Category | Interpretation |
|---|---|
| API | Request duration through response creation, including validation and permission checks. HTTP 400 and above count as failures. |
| Integration | Provider operation success and retry count. Event HTTP records individual attempts, including retries. Replay is synthetic. |
| Invalid rows | Invalid rows divided by input rows across saved comparisons, imports and promotions. Timing covers the corresponding action. |
| Override | Manual links replacing a proposed choice divided by confirmed links, including batch confirmations. Undo does not erase history. |
| Resolution | Removed original discrepancies divided by original discrepancies across revision comparisons. A repeat preview is another observation. |
| Disagreement | Different proposals divided by comparable rows. Both systems abstaining counts as agreement. |
| Fallback | Phonetic runs divided by eligible attempts. Review-only failure is counted separately. |

Rates pool denominators across each day and source. A zero denominator yields a blank rate. An integration success rate cannot measure downtime between requests.

## Local API

Start the service on loopback after creating an account. The default locked mode blocks private requests. Use the generated [OpenAPI reference](http://127.0.0.1:8000/docs) for payload schemas. Keep the server and development console private.

```powershell
$env:PUBLIC_DEMO = "false"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window, use a coordinator, supervisor or administrator account.

```powershell
$base = "http://127.0.0.1:8000"
$cred = Get-Credential -Message "Rooming Desk account"
$body = @{ username = $cred.UserName; password = $cred.GetNetworkCredential().Password } | ConvertTo-Json
$session = Invoke-RestMethod "$base/session" -Method Post -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Bearer " + $session.token }
try {
    $stay = @{ guest_name = "Demo Guest"; arrival = "2027-01-12"; nights = 3 }
    $batch = @{ agency = @($stay); hotel = @($stay) } | ConvertTo-Json -Depth 4
    Invoke-RestMethod "$base/reconcile" -Method Post -Headers $headers -ContentType "application/json" -Body $batch
} finally {
    Invoke-RestMethod "$base/session" -Method Delete -Headers $headers
    Remove-Variable cred, body, session, headers
}
```

`GET /health` returns version and lock status. `POST /reconcile/export` returns an XLSX draft. `POST /reconcile/revise` accepts a complete second return and optional confirmed pairs. These calculation endpoints do not create shared workspace events. Use Streamlit for persistent review. A missing or expired bearer token returns 401, denied access returns 403, size violations return 413 and invalid records at the schema boundary return 422.
