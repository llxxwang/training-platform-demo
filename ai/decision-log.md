# Decision log

Initial sandbox npm and pip downloads failed DNS resolution. Retried with network permission.

## Implementation runs
- Git index lock was sandbox blocked. Retried local commits with permission. 6721b95 added schema and repository. Python 3.9 pip attempted a native build, so setup uses 3.10 when available with pinned Pydantic 1.10.21. An isolated seed read showed East 00:30 +11. 21c7820 added API, UI and startup. ./start.sh built successfully and started on port 8000 (Vite ignored React-Bootstrap use client directives).
- First ./verify.sh run took 7.58 s. Six passed. A3 failed before the server received a space-only header because HTTPX rejected it as illegal. Switched that case to an empty value and kept the missing-header test. A6 list 0.384 s, downloads 0.800 and 0.638 s.
- Corrected ./verify.sh passed 7/7 in 8.65 s. Scenario totals in seconds including setup were 1.002, 0.672, 0.839, 0.631, 0.610, 4.073 and 0.657. A6 returned the list at 0.401 s and 5,700,058 bytes twice at 0.865 and 0.808 s. .env-local/bin/python scripts/check_restart.py started ./start.sh twice and confirmed East totals 1 then 2 with the same new serial.
