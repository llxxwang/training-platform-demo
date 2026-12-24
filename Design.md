# Certificate Admin Console design

## Runtime and storage

One ./start.sh creates or reuses a virtual environment, installs declared dependencies, builds the frontend from a lockfile, initializes schema and demo data once, then starts FastAPI on localhost:8000 serving /api and built static assets. Document Python and Node prerequisites. Preserve changes across restarts. Use zoneinfo with tzdata available.

Keep schema.sql and explicit SQL. Enable WAL at initialization, foreign keys and a bounded busy timeout on each connection. Use connection-per-operation and synchronous FastAPI handlers. SQLite serializes writes. Keep exports on independent read connections.

## Data model

Use this SQLite definition for schema.sql. Apply it once when creating the database. Enable PRAGMA foreign_keys = ON on every connection before starting a transaction. SQLite assigns integer primary keys when inserts omit id. Composite references require all related records to belong to the same tenant.

```sql
CREATE TABLE tenants (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    timezone TEXT NOT NULL
);

CREATE TABLE admins (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    email TEXT NOT NULL UNIQUE,
    UNIQUE (tenant_id, id)
);

CREATE TABLE courses (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    title TEXT NOT NULL,
    UNIQUE (tenant_id, id)
);

CREATE TABLE learners (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    name TEXT NOT NULL,
    UNIQUE (tenant_id, id)
);

CREATE TABLE enrollments (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    course_id INTEGER NOT NULL,
    learner_id INTEGER NOT NULL,
    completed INTEGER NOT NULL CHECK (completed IN (0, 1)),
    UNIQUE (tenant_id, course_id, learner_id),
    FOREIGN KEY (tenant_id, course_id) REFERENCES courses(tenant_id, id),
    FOREIGN KEY (tenant_id, learner_id) REFERENCES learners(tenant_id, id)
);

CREATE TABLE certificates (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    course_id INTEGER NOT NULL,
    learner_id INTEGER NOT NULL,
    serial_number TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    issued_at TEXT NOT NULL,
    local_issue_date TEXT NOT NULL,
    revoked_at TEXT,
    CHECK ((status = 'ACTIVE' AND revoked_at IS NULL)
        OR (status = 'REVOKED' AND revoked_at IS NOT NULL)),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, course_id, learner_id)
        REFERENCES enrollments(tenant_id, course_id, learner_id)
);

CREATE UNIQUE INDEX one_active_certificate
    ON certificates(tenant_id, course_id, learner_id) WHERE status = 'ACTIVE';
CREATE INDEX certificates_by_date
    ON certificates(tenant_id, local_issue_date DESC, id DESC);
CREATE INDEX certificates_by_course
    ON certificates(tenant_id, course_id, learner_id);

CREATE TABLE audit_events (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    certificate_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('ISSUED', 'REVOKED')),
    created_at TEXT NOT NULL,
    UNIQUE (tenant_id, certificate_id, event_type),
    FOREIGN KEY (tenant_id, certificate_id) REFERENCES certificates(tenant_id, id),
    FOREIGN KEY (tenant_id, actor_id) REFERENCES admins(tenant_id, id)
);

CREATE TABLE idempotency_records (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    actor_id INTEGER NOT NULL,
    idempotency_key TEXT NOT NULL CHECK (length(trim(idempotency_key)) > 0),
    request_payload TEXT NOT NULL,
    response_payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (tenant_id, actor_id, idempotency_key),
    FOREIGN KEY (tenant_id, actor_id) REFERENCES admins(tenant_id, id)
);
```

The service validates IANA timezone names, generates globally unique non-sequential serial numbers and writes UTC timestamps as ISO 8601 text ending in Z. Store local_issue_date as YYYY-MM-DD. Serialize request_payload as canonical JSON and response_payload as the full JSON result including operation ID. Keep completed as 0 or 1.

The enrollment key permits multiple historical certificates. The partial index limits active certificates to one per enrollment. The service checks completion and preserves revoked records. Audit uniqueness prevents duplicates. The service must also insert each required event in the same transaction as its certificate change.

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
