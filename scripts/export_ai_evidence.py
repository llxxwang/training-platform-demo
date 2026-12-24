"""Snapshot exactly the two native rollouts. Never stage or publish them."""
import csv
import json
import re
import subprocess
from pathlib import Path

home = Path.home() / ".codex"
folder = home / "sessions/2026/12/23"
out = Path("ai/sessions")
out.mkdir(exist_ok=True, parents=True)
sessions = [
    (
        "01a2a660-cb14-7d91-85d2-8b5925378c67",
        "20-48-11",
        "Planning and design",
        "828cdf0..9e6d281",
    ),
    (
        "01a2a684-aa32-76d0-8037-ba491ee67383",
        "21-27-21",
        "Implementation, verification and documentation",
        "9e6d281..HEAD",
    ),
]
secret = re.compile(
    r"(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|AKIA|Bearer )[A-Za-z0-9_-]{18,}|https?://[^\s/:@]+:[A-Za-z0-9._%~-]+@|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)
email = re.compile(r"[\w.+-]+@([\w.-]+\.[\w-]+)")
known = {
    "east.test",
    "west.test",
    "Linxuans-MacBook-Pro-2.local",
    "app.get",
    "app.post",
    "app.exception_handler",
    "pytest.fixture",
    "3.4.2",  # Prettier npm version
}


def review(text):
    # Keep native serialization and timestamps, replacing only field values.
    text = re.sub(
        r'("creator_(?:user|account)_id":\s*")[^"]+(")',
        r"\1[REDACTED: private account identifier]\2",
        text,
    )
    text = re.sub(
        r"(?i)(Token: )gh[pousr]_\*+", r"\1[REDACTED: masked credential]", text
    )
    for i, line in enumerate(text.splitlines(), 1):
        visible = re.sub(r'"encrypted_content":\s*"[^"]+"', "", line)
        if secret.search(visible) or set(email.findall(visible)) - known:
            raise SystemExit(
                f"Review potential sensitive value on source line {i} before exporting. No files staged."
            )
    return text


files = {}
index = []
for sid, time, purpose, commits in sessions:
    source = folder / f"rollout-2026-12-23T{time}-{sid}.jsonl"
    raw = source.read_text()
    records = [json.loads(line) for line in raw.splitlines()]
    meta = records[0]["payload"]
    if meta["id"] != sid:
        raise SystemExit("Session identity mismatch")
    models = sorted(
        {r["payload"]["model"] for r in records if r["type"] == "turn_context"}
    )
    turns = [
        r
        for r in records
        if r["type"] == "event_msg"
        and r["payload"].get("type") in ("task_started", "task_complete")
    ]
    ended = (
        turns[-1]["timestamp"]
        if turns and turns[-1]["payload"]["type"] == "task_complete"
        else ""
    )
    refs = subprocess.check_output(
        ["git", "log", "--reverse", "--format=%h", commits], text=True
    ).split()
    target = out / source.name
    files[target] = review(raw)
    index.append(
        [
            sid,
            "Codex",
            " ".join(models),
            meta["timestamp"],
            ended,
            str(target),
            purpose,
            " ".join(refs),
        ]
    )
    print(
        sid,
        len(records),
        "records through",
        records[-1]["timestamp"],
        "completed" if ended else "ACTIVE — rerun after final response",
    )
attachment = home / "attachments/44002ec0-d787-4d60-b5cd-049e245af457/Pasted text.txt"
files[out / "implementation-prompt.txt"] = review(attachment.read_text())
for path, text in files.items():
    path.write_text(text)
with open("ai/session-index.csv", "w", newline="") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(
        "session_id,tool,model,started_at,ended_at,export_file,purpose,related_commits".split(
            ","
        )
    )
    writer.writerows(index)
print(
    "Inspect the diff before committing. Review newly added material for private third-party data."
)
