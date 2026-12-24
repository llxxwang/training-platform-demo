# Certificate Admin Console

## Start locally

Use a POSIX shell, Python 3.10–3.12 with venv and pip, Node 16.15+ with npm 8+ and registry access for initial installation. Tested on macOS with Python 3.10.8 and Node 16.15.1. Run from the repository root.

```sh
./start.sh
```

Open http://127.0.0.1:8000 and leave the terminal running. Stop with Ctrl+C. The script prefers python3.10, falls back to python3, prepares .env-local, installs requirements, uses npm ci for missing or stale dependencies, type-checks and builds the React app, then starts Uvicorn. React-Bootstrap may emit harmless ignored "use client" warnings during Vite builds.

FastAPI serves the static build and /api. main.py handles HTTP validation and actor resolution, service.py owns mutation transactions, and repository.py contains scoped raw sqlite3 queries. The first startup creates demo.db from schema.sql in WAL mode and seeds both tenants. Later launches preserve data. CERT_DB selects another file and PORT overrides 8000. For a fresh walkthrough without affecting demo.db use a new filename, for example `CERT_DB=walkthrough.db PORT=8001 ./start.sh`.

Each request supplies X-Actor. Alice (alice@east.test) administers East in Australia/Sydney. Bob (bob@west.test) administers West in Australia/Perth. On fresh data their Safety 101 course IDs and Alex Lee certificate IDs are 1 and 2 respectively. Alice also has First Aid (3) with no enrollments. The selector is demo identity only. Keep the server on loopback.

## API examples

Run these against a fresh instance. The POST examples change the selected database.

```sh
root=http://127.0.0.1:8000/api
c=$root/certificates
alice='X-Actor: alice@east.test'
bob='X-Actor: bob@west.test'
curl -s -H "$alice" "$root/courses"
curl -s -H "$alice" "$c?q=alex&sort=issue_date&direction=asc&page=1"
curl -s -H "$alice" "$c/1"
curl -s -H "$bob" "$c/export.csv?q=alex&sort=learner&direction=desc"
curl -i -H "$bob" "$c/1"
issue() {
  curl -i -H "$alice" -H "Idempotency-Key: $1" -H 'Content-Type: application/json' \
    -d "$2" "$c/bulk-issue"
}
issue trial '{"course_id":1}'
issue trial '{"course_id":1}'
issue trial '{"course_id":3}'
curl -i -X POST -H "$alice" "$c/1/revoke"
```

Search trims whitespace and matches literal case-insensitive substrings of name or serial. Sort fields are learner, course, serial, issue_date and status. Directions are asc and desc with ID descending for ties. Default order is local date descending. Pages contain 20 items. Export takes the same filters without page. See Design.md for response shapes.

## Automated verification and reproduction

```sh
./verify.sh
.env-local/bin/python scripts/check_restart.py
```

The suite uses new temporary file-backed databases and separate Uvicorn processes on free ports. Run the entire suite, as the coverage guard fails if any scenario is missing. The second command launches ./start.sh twice on a separate database and checks the same issued serial survives. Run that check outside a UI walkthrough as it rebuilds dist.

| Case | How to reproduce on fresh fixtures and expected result | Latest ./verify.sh |
| --- | --- | --- |
| A1 | Use Bob for courses, list and CSV. Only West appears. Request certificate 1, revoke 1 or issue course 1 as Bob. Each returns 404 with unchanged counts. Unknown actors get 401. | Pass 0.512 s |
| A2 | Repeat the first issue call with key trial. Compare the complete result. test_A2 also synchronizes six clients on one new key, checks one issuance and audit, then races two different keys after revoke. | Pass 0.544 s |
| A3 | Reuse trial with course 3 or an extra field. Expect 409. Repeat the original request and compare the operation ID and body. | Pass 0.461 s |
| A4 | Issue Safety 101 as Alice. Jo Hill receives a certificate, Sam King is incomplete and Alex Lee already holds one. Revoke Jo, replay the original key, then issue with a fresh key. Expect preserved history and one new active serial. test_A4 injects an issuance audit failure and checks rollback. | Pass 0.383 s |
| A5 | Open each Alex certificate issued at 2026-01-10T13:30:00Z. Expect East Jan 11 00:30 and West Jan 10 21:30. Compare CSV dates. test_A5 inserts tied local dates and verifies both sort directions. | Pass 0.395 s |
| A6 | Use the large fixture below or run the suite. Compare two filtered CSV files and query the list during the first download. test_A6 compares every field and tie against an independent expectation. | Pass 1.986 s |
| A7 | POST revoke twice on Alice's certificate 1. Expect identical revoked_at. test_A7 checks exactly one REVOKED audit event and verifies a failed audit leaves the certificate active. | Pass 0.445 s |

All seven passed in 4.81 s including setup and teardown. A6 downloaded 5,700,058 bytes twice in 0.316 s and 0.232 s. The separate list request returned at 0.174 s during the first stream. Restart check observed East totals 1 then 2 and matched the new serial.

## Large fixture

After setup, choose an unused .db filename. The generator refuses existing files and demo.db. It adds 100,000 matching East certificates to the seed records, keeping one East nonmatch and one West control.

```sh
.env-local/bin/python generate.py large.db
CERT_DB=large.db PORT=8002 ./start.sh
```

Open http://127.0.0.1:8002 as Alice. Search Batch, sort Learner ascending and export twice. Expect 100,000 data rows with 100 tied groups and descending IDs within each. The first serial is LOAD-100000. Compare the files with cmp. Use ./verify.sh for timed requests and database assertions.

## Manual UI checklist

Candidate results pending. Use fresh data for the first four checks.

- [ ] Switch Alice and Bob. Open East-ALEX and West-ALEX by serial link. Check the A5 local times and that details clear on switching.
- [ ] Search lex and part of a serial. Try a nonexistent value, clear it and sort both ways. On the separate large fixture, page forward and back and compare all-page CSV order to the table.
- [ ] Issue Safety 101. Observe processing and disabled submission under throttling. Check Jo, Sam and Alex against A4. Submit again and expect three skips.
- [ ] Open Jo's certificate. Cancel revoke, confirm it on the next attempt, refresh, then issue again. Check for both the old revoked serial and a new active serial.
- [ ] Throttle browser networking to observe loading. Go offline, search, restore connectivity and retry. Check the bulk retry action after a network failure.

## AI evidence

Run the following on the original Mac after the final response is logged, before packaging. Requires Git history, python3 and the two original Codex rollouts and pasted attachment. The script never stages or sends files.

```sh
./scripts/export_ai_evidence.sh
cat ai/session-index.csv
git diff -- ai
```

Both rows should have ended_at in UTC. If ACTIVE appears, wait for the log to flush and rerun. Review all new content for credentials and private third-party data. Apply narrow reasoned redactions if needed. Once reviewed, run the following.

```sh
git add ai/session-index.csv ai/sessions ai/decision-log.md ai/completeness-declaration.md
git commit -m "Finalize reviewed AI interaction evidence"
git rev-parse HEAD
```

## Limitations

SQLite serializes writes with a 10-second busy timeout. Bulk issue is synchronous and retains the full result. Literal search scans matching tenant records. The server streams CSV in batches while the browser buffers the download as a Blob. Retry state lasts only while the same actor view stays mounted. No production identity verification or migrations. The manual walkthrough, post-conversation export and candidate declaration remain pending.
