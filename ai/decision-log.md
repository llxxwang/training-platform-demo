# Decision log

Initial sandbox npm and pip downloads failed DNS resolution. Retried with network permission.

## Implementation runs
- Git index lock was sandbox blocked. Retried local commits with permission. 6721b95 added schema and repository. Python 3.9 pip attempted a native build, so setup uses 3.10 when available with pinned Pydantic 1.10.21. An isolated seed read showed East 00:30 +11. 21c7820 added API, UI and startup. ./start.sh built successfully and started on port 8000 (Vite ignored React-Bootstrap use client directives).
- First ./verify.sh run took 7.58 s. Six passed. A3 failed before the server received a space-only header because HTTPX rejected it as illegal. Switched that case to an empty value and kept the missing-header test. A6 list 0.384 s, downloads 0.800 and 0.638 s.
- Corrected ./verify.sh passed 7/7 in 8.65 s. Scenario totals in seconds including setup were 1.002, 0.672, 0.839, 0.631, 0.610, 4.073 and 0.657. A6 returned the list at 0.401 s and 5,700,058 bytes twice at 0.865 and 0.808 s. .env-local/bin/python scripts/check_restart.py started ./start.sh twice and confirmed East totals 1 then 2 with the same new serial.

## Decision trace

Planning session 01a2a660-cb14-7d91-85d2-8b5925378c67 established these choices. Implementation session 01a2a684-aa32-76d0-8037-ba491ee67383 implemented and tested them. Test references below are in e872a13.

| Decision | Rationale and commits | Verification |
| --- | --- | --- |
| Accepted synchronous bulk issue | The planning discussion accepted immediate per-learner results without a worker. 9e6d281 specified the contract and 21c7820 saved the response inside the write transaction. | A2 returned one identical result across six callers and replay. A3 rejected a changed body. |
| Corrected the recommendation to block reissue | The candidate required reissuance with at most one active certificate. b6439b9 defined the partial unique index, 6721b95 installed it and 21c7820 retained revoked history. | A4 checked a new serial after revoke and preserved the old row. A7 checked a single revocation event. |
| Chose raw SQLite | Local setup and explicit constraints outweighed concurrent writer throughput. b4fa9c8 and 6721b95 documented and implemented the design. | A2 raced independent connections. A6 completed a list request while exporting. |
| Fixed page size at 20 and omitted extra filters | Planning limited UI scope to required search and sorting in b4fa9c8 and 9e6d281. 21c7820 wired list and export to shared ordering. | A6 compared a 20-item page with a filtered 100,000-row export. Manual navigation remains for the candidate. |

## Final checks

Multi-file Black failed due to the local uvloop event loop. Single-file formatting succeeded. Used Prettier for the frontend. TypeScript and Vite rebuilt successfully to a temporary output directory. Added checks for wildcard literals, invalid sort and pagination, missing identity, malformed JSON and whitespace-equivalent replay. ./verify.sh passed all seven in 4.81 seconds. README records individual timings. The exporter initially flagged a localhost template, random ciphertext and a Prettier version. Reviewed those matches and refined the checks before rerunning.
