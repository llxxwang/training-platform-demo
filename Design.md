# Certificate Admin Console design

## Runtime and storage

One ./start.sh creates or reuses a virtual environment, installs declared dependencies, builds the frontend from a lockfile, initializes schema and demo data once, then starts FastAPI on localhost:8000 serving /api and built static assets. Document Python and Node prerequisites. Preserve changes across restarts. Use zoneinfo with tzdata available.

Keep schema.sql and explicit SQL. Enable WAL at initialization, foreign keys and a bounded busy timeout on each connection. Use connection-per-operation and synchronous FastAPI handlers. SQLite serializes writes. Keep exports on independent read connections.

## Data model

Use integer IDs. Include tenant_id on all tenant-owned records. Use composite foreign keys against unique (tenant_id, id) pairs to prevent cross-tenant references.

| Table | Essential fields and constraints |
|---|---|
| tenants | name, IANA timezone |
| admins | unique email, tenant |
| courses | title |
| learners | name |
| enrollments | course, learner, completed flag, unique tenant/course/learner |
| certificates | enrollment tuple, globally unique serial, issued_at UTC, local_issue_date ISO date, ACTIVE or REVOKED, revoked_at UTC |
| audit_events | certificate, actor, ISSUED or REVOKED, UTC timestamp, unique tenant/certificate/event type |
| idempotency_records | tenant, actor, key as unique tuple, canonical payload, stored result JSON including operation ID |

Reference the enrollment tuple from certificates. Index tenant/local_issue_date/id and tenant/course lookups. Enforce one active certificate per learner per course even under different keys.

```sql
CREATE UNIQUE INDEX one_active_certificate
ON certificates(tenant_id, course_id, learner_id) WHERE status = 'ACTIVE';
```

Compute local_issue_date from UTC and tenant zone at issuance, including seed and generator. Display local time to minutes in detail. Sort issue dates by local calendar date, then ID, never UTC time within the date.

## HTTP contract

Seed actor options in the UI. Send X-Actor with the admin email. Unknown or missing actor returns 401. Derive tenant exclusively from the admin record. Reject tenant overrides. Scope reads, joins, writes and exports. Return 404 for foreign or missing resources without side effects.

| Method and path | Behavior |
|---|---|
| GET /api/courses | Actor's course IDs and titles |
| GET /api/certificates | q, sort, direction, page (one-based). Return items, total, page and page_size 20 |
| GET /api/certificates/export.csv | Same search and order, all pages, CSV attachment |
| GET /api/certificates/{id} | Serial, learner, course, local issue datetime, status |
| POST /api/certificates/{id}/revoke | Return current revoked record, including on repeat |
| POST /api/certificates/bulk-issue | Idempotency-Key header and JSON {"course_id":1}. Return operation ID, counts and per-learner ID, name, outcome, reason or serial |

Register static paths before ID routes. Share list/export filtering and ordering. Trim q and match a literal case-insensitive substring of learner name OR serial, escaping SQL wildcards. Allow sort by learner, course, serial, issue_date or status, asc or desc. Default issue_date desc. Always append certificate ID desc. Validate page and ordering. Include both statuses. Stream UTF-8 CSV with proper quoting, batching fetchmany and closing the cursor on disconnect. Columns in order are learner name, course title, serial number and local issue date YYYY-MM-DD.

## Transaction rules

Bulk issuance is synchronous. Require a nonempty key. Start BEGIN IMMEDIATE before lookup. Compare the complete canonical JSON payload for an existing actor/key before discarding or validating extra fields. Same payload returns the original result even after revocation. Changed payload returns 409 without overwriting anything. For new keys validate course-only input and tenant ownership before writes.

Process enrollments in stable ID order. Skip incomplete learners (COURSE_INCOMPLETE), then active holders (ALREADY_CERTIFIED). A completed learner with only revoked history gets a new serial and timestamp. Leave revoked records unchanged. Insert certificate and ISSUED event together. Use per-learner savepoints for recoverable row failures, roll back both inserts and report failed with a safe reason. Roll back the entire transaction on infrastructure failure. Store the full outcome before commit. Return only after commit. On lock timeout return retryable 503.

Revocation uses one write transaction. Check ownership, conditionally update ACTIVE to REVOKED and insert one REVOKED event only on transition. Preserve the original revocation time on retries.

## UI

Single Bootstrap screen with actor dropdown, search (300 ms debounce), sortable table, fixed 20-row pagination, Export CSV and Bulk Issue. Reset page on search/sort. Clear all actor-specific data and dismiss panels on actor switch. Cancel or ignore stale responses. Show loading, empty and error states. Fetch CSV with actor header and applied list parameters.

Open detail in an offcanvas with explicit revoke confirmation. Refresh list and detail after mutation. Show bulk course selector, disable duplicate submission while processing, show counts and per-learner outcomes. Generate a UUID per new submission, retain key and payload for ambiguous retries. A fresh operation can reissue a revoked certificate automatically.
