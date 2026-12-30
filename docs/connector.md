# Hotel HTTP contract

File comparison works independently. Enable this connector only with an authorized endpoint that implements the contract below. A vendor adapter may be needed. Confirm fees, group scope, authentication, write permissions and server-side idempotency with the provider before activation. Leave it disabled if any cost or scope is unclear.

## Configuration

Set process environment variables in the same terminal that starts the desk. The .env.example file is a reference. It is never read automatically. Use a trusted secret store to inject PMS_TOKEN. Keep credentials out of source, screenshots, chat and URLs.

| Variable | Purpose |
|---|---|
| PMS_URL | Trusted HTTPS base including any API prefix. HTTP allowed only for localhost or loopback. No embedded credentials, query or fragment. |
| PMS_TOKEN | Optional bearer token sent to the configured service only. No redirect following. |
| PMS_EVENT | Authorized group code for list retrieval. The server must enforce the event filter. |
| PMS_FIELDS | Optional JSON object mapping canonical reservation keys to flat remote keys. local_ref defaults to id. Other keys use their canonical names. |
| PMS_HEALTH_PATH, PMS_RESERVATIONS_PATH, PMS_CORRECTIONS_PATH | Relative path overrides for health, reservations, correction-requests |
| PMS_ALLOW_SEND | Default off. Only the literal true permits submitting a request. |
| PMS_JOURNAL | Optional protected path for a private SQLite journal. Default under the user's home directory in .rooming-desk/receipts.db. |

Start with read-only credentials. Under **Compare files** select the agency list and **Use agency file + hotel connection**. The retrieved hotel columns enter the normal mapping and preview process. For an existing file review use Hotel connection to test the service and retrieve an updated list.

## Required JSON shapes

| Method and relative path | Request and response |
|---|---|
| GET /health | Object with status equal to ok, healthy or up |
| GET /reservations | Query parameters event, page starting at 1 and page_size of 50. Return an items array and next_page equal to the next integer or null. |
| GET /reservations/{id} | Return a single flat reservation using the same field mapping. The ID must identify one stay across the endpoint. |
| POST /correction-requests | Bearer if configured, Idempotency-Key and JSON with reservation_id, hotel and requested. Return a receipt. |
| GET /correction-requests/{id} | Return the receipt with current status for that request and reservation. |

A reservation must provide a stable string id, guest_name, hotel, arrival and departure or nights. Use ISO dates and the remaining canonical fields from the operator guide. IDs start with a letter, digit, underscore or hyphen and use only these plus dots, up to 100 characters. Do not use a placeholder dash. Responses are limited to 2 MB per page. The list accepts at most 300 stays. Incomplete pagination, missing fields and duplicate IDs stop import.

The submitted requested object contains only changed arrival, departure, rooms, room_type and room_number when supplied. Room type uses the mapped category label. It excludes guest names, internal notes, charges and identity changes. Review the literal JSON in the interface. Handle financial and unsupported corrections in the file workflow. The connector requests review by the hotel. It has no direct booking-edit endpoint.

Receipts must contain string id, matching reservation_id and status from pending, open, submitted, in_progress, accepted, rejected, completed or resolved. A receipt never closes a local discrepancy automatically. Verify the hotel return.

## Delivery and recovery

1. Confirm a link and request a correction. Select up to 20 requests. Check property, hotel ID and every changed field. Check the authorization box and submit once.
2. Before a new POST, the connector retrieves the individual booking. It verifies the property, local ID, normalized hotel guest, available shared ID and current stay details. A stale record requires a revision. The service still needs its own concurrency check for changes between GET and POST.
3. HTTP attempts have a four-second connect and eight-second operation timeout. Temporary network errors, 408, 429, 500, 502, 503 and 504 get up to two retries with 0.3 and 0.6 second delays. Other failures require operator action. Check the service before retrying ambiguous failures.
4. A stable request fingerprint covers the destination, hotel booking and requested values. Every retry reuses it. A local transaction prevents two local submissions from recording the same change. Only fingerprint, receipt ID and UTC are stored in SQLite. Protect this journal. Server-side idempotency is essential after a timeout or a crash between remote acceptance and local commit.
5. Check selected receipts from the same workstation. Review partial failures individually and retry only affected items. An identical completed request stays deduplicated. If a previously corrected stay regresses to the exact same request, coordinate a new request with the hotel using the file workflow. Never delete the journal to force a retry.

Operational logs use generated run identifiers, routes, stage timings and counts. Avoid enabling HTTP debug or proxy logging that might capture request URLs or authorization. Use the local workstation only. There is no managed authentication or background sync.
