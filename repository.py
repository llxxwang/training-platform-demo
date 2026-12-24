import os, sqlite3
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path


@contextmanager
def database(write=False, init=False):
    db = sqlite3.connect(
        os.getenv("CERT_DB", "demo.db"),
        timeout=10,
        isolation_level=None,
        check_same_thread=False,
    )
    db.row_factory = sqlite3.Row
    try:
        db.execute("pragma foreign_keys=on")
        if init:
            db.execute("pragma journal_mode=wal")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()


def local(stamp, zone):
    return (
        datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        .astimezone(ZoneInfo(zone))
        .isoformat()
    )


def audit(db, t, c, a, event, stamp):
    db.execute(
        "insert into audit_events values(NULL,?,?,?,?,?)", (t, c, a, event, stamp)
    )


def insert(db, t, course, learner, serial, stamp, zone):
    return db.execute(
        "insert into certificates values(NULL,?,?,?,?,'ACTIVE',?,?,NULL)",
        (t, course, learner, serial, stamp, local(stamp, zone)[:10]),
    ).lastrowid


def initialize():
    with database(True, True) as db:
        if db.execute("pragma user_version").fetchone()[0]:
            return
        for statement in Path("schema.sql").read_text().split(";"):
            if statement.strip():
                db.execute(statement)
        stamp = "2026-01-10T13:30:00Z"
        for t, name, zone, email in [
            (1, "East", "Australia/Sydney", "alice@east.test"),
            (2, "West", "Australia/Perth", "bob@west.test"),
        ]:
            db.execute("insert into tenants values(?,?,?)", (t, name, zone))
            db.execute("insert into admins values(?,?,?)", (t, t, email))
            db.execute("insert into courses values(?,?,'Safety 101')", (t, t))
            for i, n in enumerate(["Alex Lee", "Sam King", "Jo Hill"]):
                l = t * 10 + i
                db.execute("insert into learners values(?,?,?)", (l, t, n))
                db.execute(
                    "insert into enrollments values(NULL,?,?,?,?)", (t, t, l, i != 1)
                )
                if not i:
                    audit(
                        db,
                        t,
                        insert(db, t, t, l, name + "-ALEX", stamp, zone),
                        t,
                        "ISSUED",
                        stamp,
                    )
        db.execute("insert into courses values(3,1,'First Aid')")
        db.execute("pragma user_version=1")


def actor(db, email):
    return db.execute(
        "select a.id,a.tenant_id,t.timezone from admins a join tenants t on t.id=a.tenant_id where email=?",
        (email,),
    ).fetchone()


def courses(db, t):
    return [
        dict(r)
        for r in db.execute(
            "select id,title from courses where tenant_id=? order by id", (t,)
        )
    ]


fields = "select c.id,c.course_id,c.learner_id,c.serial_number,c.status,c.issued_at,c.local_issue_date,c.revoked_at,l.name learner_name,k.title course_title "
joins = """from certificates c join learners l on l.id=c.learner_id and l.tenant_id=c.tenant_id
join courses k on k.id=c.course_id and k.tenant_id=c.tenant_id where c.tenant_id=? """
sorts = dict(
    learner="l.name",
    course="k.title",
    serial="c.serial_number",
    issue_date="c.local_issue_date",
    status="c.status",
)


def search(db, t, q, sort, direction, page=None):
    order = sorts[sort] + " " + {"asc": "ASC", "desc": "DESC"}[direction] + ",c.id DESC"
    sql = joins
    args = [t]
    if q:
        db.create_function("fold", 1, str.casefold)
        sql += " and (instr(fold(l.name),?) or instr(fold(c.serial_number),?))"
        args.extend([q.casefold()] * 2)
    if page is None:
        return db.execute(
            "select l.name,k.title,c.serial_number,c.local_issue_date "
            + sql
            + " order by "
            + order,
            args,
        )
    total = db.execute("select count(*) " + sql, args).fetchone()[0]
    return total, db.execute(
        fields + sql + " order by " + order + " limit 20 offset ?",
        args + [(page - 1) * 20],
    )


def detail(db, t, c):
    return db.execute(fields + joins + " and c.id=?", (t, c)).fetchone()


def revoke(db, t, c, stamp):
    return db.execute(
        "update certificates set status='REVOKED',revoked_at=? where tenant_id=? and id=? and status='ACTIVE'",
        (stamp, t, c),
    ).rowcount


def enrolled(db, t, k):
    return db.execute(
        """select e.learner_id,l.name,e.completed,c.id from enrollments e
    join learners l on l.tenant_id=e.tenant_id and l.id=e.learner_id
    left join certificates c on c.tenant_id=e.tenant_id and c.course_id=e.course_id and c.learner_id=e.learner_id and c.status='ACTIVE'
    where e.tenant_id=? and e.course_id=? order by e.id""",
        (t, k),
    ).fetchall()


def previous(db, t, a, key):
    return db.execute(
        "select request_payload,response_payload from idempotency_records where tenant_id=? and actor_id=? and idempotency_key=?",
        (t, a, key),
    ).fetchone()


def remember(db, *args):
    db.execute("insert into idempotency_records values(NULL,?,?,?,?,?,?)", args)
