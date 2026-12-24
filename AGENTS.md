# Certificate Admin Console

The official sitting began Dec 23, 2026 at 20:48:11 Pacific (UTC−08). Changing chats does not restart it. Check the clock immediately. Target handoff by 21:33 Pacific for independent writing and packaging. Hard stop at 21:48:11 Pacific (05:48:11 UTC Dec 24). Stop implementation at the limit and report gaps honestly.

Read Design.md and Task.md first. Assessment.pdf governs acceptance. Section 6 is exclusively the candidate's work. If written-answers.md is missing, Codex may create an empty file only. Never read, overwrite, edit or review its contents or assist with any answer. Leave confirmation of independent completion to the candidate.

Build locally with FastAPI, Python sqlite3, SQLite WAL, React, TypeScript, Vite, React-Bootstrap and Bootstrap 5. Use native fetch and hooks. No Docker, ORM, production login, cloud, notifications, extra filters or dashboard. Prioritize A1–A7 over polish.

- Keep HTTP validation, service transactions and parameterized repository SQL distinct. Allowlist dynamic SQL identifiers and directions. Derive tenant from actor on every request.
- Use real file-backed databases for concurrency checks. Never run destructive test setup against the quick-start database.
- Codex must implement and run ./verify.sh for A1–A7 including the full export benchmark. The candidate will test the UI separately. Provide the manual checklist in README and leave its results for the candidate to record.
- Commit working increments and keep these instructions tracked. Record commands, failures, corrections, measured results and commit references as you go. Never invent evidence or claim unrun tests.
- Preserve every session, including this planning session. Follow Task.md for export and redaction. Never commit secrets, private third-party data, local databases, dependency caches or build products. Do not send the submission externally.
