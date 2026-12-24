"""Create a separate file with 100,000 matching East certificates plus seed controls."""
import os
import sys
from pathlib import Path
import repository as repo


def generate(path):
    path = Path(path).resolve()
    if path == Path("demo.db").resolve() or path.suffix != ".db":
        raise ValueError("Choose a new .db path other than demo.db")
    path.touch(exist_ok=False)
    os.environ["CERT_DB"] = str(path)
    repo.initialize()
    with repo.database(True) as db:
        stamp = "2026-01-10T13:30:00Z"
        day = repo.local(stamp, "Australia/Sydney")[:10]
        ids = range(1, 100001)
        db.executemany(
            "insert into learners values(?,1,?)",
            ((100 + i, f'Batch, "Group {i%100:02}"') for i in ids),
        )
        db.executemany(
            "insert into enrollments values(NULL,1,1,?,1)", ((100 + i,) for i in ids)
        )
        db.executemany(
            """insert into certificates values(?,1,1,?,?,'ACTIVE',?,?,NULL)""",
            ((100 + i, 100 + i, f"LOAD-{i:06}", stamp, day) for i in ids),
        )
        db.executemany(
            "insert into audit_events values(NULL,1,?,1,'ISSUED',?)",
            ((100 + i, stamp) for i in ids),
        )


if __name__ == "__main__":
    generate(sys.argv[1])
