# Implementation checklist

Dec 23, 2026 Pacific. Check time now. Aim to hand back by 21:33. Absolute cutoff 21:48:11 including packaging. Use the remaining time, never a fresh hour. Commit each working increment. Update checks only with actual evidence.

## Build

- [ ] Read AGENTS.md and Design.md. Check runtimes and session logging. Start README and evidence log immediately. Ignore generated dependencies, databases and build output.
- [ ] Create schema, connection setup, actor resolution and repeatable seed. East uses Australia/Sydney and alice@east.test. West uses Australia/Perth and bob@west.test. Both have Safety 101 and Alex Lee with distinct IDs, completed uncertified, incomplete and active holders. Include a second East course for key misuse and the A5 timestamp in both tenants.
- [ ] Implement list, detail, course lookup and shared streaming export. Add deterministic 100,000-row generator targeting a separate database copy with configurable app DB path. Include matching names, tied sort values and nonmatches. Preserve default data.
- [ ] Implement transactional bulk issue, replay, reissue and revoke. Test with independent connections.
- [ ] Wire the React screen to all endpoints. Finish ./start.sh and verify clean startup and restart persistence. Exercise actor changes, errors, empty state, pagination, double-click prevention and revoke cancellation.
- [ ] Provide ./verify.sh with pytest and HTTPX using temporary SQLite files. Run the following checks. Record observed results, failures and fixes. Document reproducible commands, IDs or discovery steps and expected outcomes for every scenario in README.

## Automated acceptance checks

- [ ] Make ./verify.sh executable and runnable from the project root with documented prerequisites. Prepare dependencies, create fresh temporary databases, seed fixtures and start a dedicated local test server on a free port. Wait for readiness. Clean up test processes and scratch data on exit. Allow the candidate to use ./start.sh concurrently without changing their data.
- [ ] Run all seven scenarios by default, including the full A6 benchmark. Use pytest and HTTPX with explicit assertions on responses and database state. Isolate scenarios so mutations cannot affect later tests. Report each A1–A7 result, elapsed times and useful failure details. Exit nonzero on failure, missing coverage or skipped scenarios. Run the suite, fix defects within the deadline and report any incomplete checks honestly.

- [ ] A1 Bob sees West only in list, courses and CSV. East detail and revoke return 404. East bulk rejected. Verify unchanged certificate and audit counts. Test unknown actor.
- [ ] A2 Issue concurrently with a fresh shared key, then replay sequentially. Compare full results and count one certificate and one issuance event per eligible learner. Also race different keys and verify one active record.
- [ ] A3 Reuse key for another course and changed body. Expect 409, original replay intact, no added records.
- [ ] A4 Mixed enrollments yield issued and reasoned skips. Verify no orphan certificate on audit failure. Revoke, replay original key, then use fresh key and verify historical revoked row plus one new active row.
- [ ] A5 Seed 2026-01-10T13:30:00Z. Verify East 2026-01-11 00:30 and West 2026-01-10 21:30. Compare list order and CSV dates including same-local-day ties.
- [ ] A6 Generate 100,000 East certificates. Run two real HTTP exports with search and tied sort keys. Each must complete within 60 seconds. Compare exact matching rows and order against independent expectations. While first stream is open, ensure list returns before export ends. Record timings.
- [ ] A7 Revoke twice. Verify unchanged second result and exactly one revocation event.

## Candidate UI walkthrough

Copy this checklist into README with seeded names and expected results. Keep manual results separate from automated results. The script covers concurrency, audit counts and key replay even when these cannot be observed in the UI.

- [ ] Start with ./start.sh. Switch Alice and Bob, verify each tenant's distinct serials and the A5 local times in detail. Switch back and check stale details are cleared.
- [ ] Search by partial learner name and serial, try a no-match query, clear it, sort both ways and page through results. Provide a fixture or documented separate dataset with more than 20 rows. Verify CSV includes all pages in the displayed order.
- [ ] Issue a mixed course. Check processing feedback, disabled duplicate submission, outcomes and reasons. Run again and verify active holders are skipped.
- [ ] Cancel a revocation, then confirm it. Refresh to verify persistence. Issue again and verify a new active serial alongside the old revoked one.
- [ ] Check loading and recoverable errors using browser network throttling and offline mode. Restore connectivity and retry.

## Evidence and handoff

- [ ] Preserve complete native exports under ai/sessions/ including failed runs, activity and edits. Planning session ID is 01a2a660-cb14-7d91-85d2-8b5925378c67. Native source is ~/.codex/sessions/2026/12/23/rollout-2026-12-23T20-48-11-01a2a660-cb14-7d91-85d2-8b5925378c67.jsonl. Capture the implementation session too. Review before staging. Use narrow [REDACTED: reason] substitutions for credentials and private third-party data. Supplement missing tool activity with original chronological logs. Finalize active exports after the last interaction.
- [ ] ai/session-index.csv needs session_id,tool,model,started_at,ended_at,export_file,purpose,related_commits in consistent UTC. Use recorded metadata. Disclose missing fields.
- [ ] ai/decision-log.md links each decision to session, verification and commit. Candidates include accepted synchronous issuance, candidate rejection of permanent revocation blocking reissue, and SQLite simplicity versus serialized writes. Document actual evidence only.
- [ ] ai/completeness-declaration.md lists tools, export limitations and autocomplete. Supply full chronological transcript where native export unavailable. Candidate alone confirms independent work.
- [ ] README includes startup, actor headers, generator, checks, known defects and unfinished work. Review git status and history. Candidate completes Section 6 independently, finalizes evidence, commits packaging and submits repository URL and final SHA per brief.
