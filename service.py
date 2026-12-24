import json, sqlite3
from uuid import uuid4
from datetime import datetime, timezone
import repository as repo


class Problem(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def present(row, zone):
    if row is None:
        raise Problem(404)
    return dict(row, issued_at_local=repo.local(row["issued_at"], zone))


def revoke(actor, c):
    a, t, zone = actor
    with repo.database(True) as db:
        stamp = now()
        if repo.revoke(db, t, c, stamp) == 1:
            repo.audit(db, t, c, a, "REVOKED", stamp)
        return present(repo.detail(db, t, c), zone)


def issue(actor, key, body):
    a, t, zone = actor
    try:
        payload = json.dumps(body, sort_keys=True, allow_nan=False)
    except ValueError:
        raise Problem(422) from None
    with repo.database(True) as db:
        old = repo.previous(db, t, a, key)
        if old:
            if old[0] != payload:
                raise Problem(409)
            return json.loads(old[1])
        if not isinstance(body, dict) or set(body) != {"course_id"}:
            raise Problem(422)
        k = body["course_id"]
        if type(k) != int or k < 1:
            raise Problem(422)
        if k not in [r["id"] for r in repo.courses(db, t)]:
            raise Problem(404)
        results = []
        counts = dict(issued=0, skipped=0, failed=0)
        stamp = now()
        for learner, name, complete, active in repo.enrolled(db, t, k):
            row = dict(learner_id=learner, learner_name=name)
            if not complete or active:
                row.update(
                    outcome="skipped",
                    reason="ALREADY_CERTIFIED" if complete else "COURSE_INCOMPLETE",
                )
            else:
                db.execute("savepoint learner")
                try:
                    serial = "CERT-" + uuid4().hex.upper()
                    c = repo.insert(db, t, k, learner, serial, stamp, zone)
                    repo.audit(db, t, c, a, "ISSUED", stamp)
                    row.update(outcome="issued", certificate_id=c, serial_number=serial)
                except sqlite3.IntegrityError:
                    db.execute("rollback to learner")
                    row.update(outcome="failed", reason="ISSUANCE_FAILED")
                db.execute("release learner")
            counts[row["outcome"]] += 1
            results.append(row)
        result = dict(operation_id=str(uuid4()), counts=counts, results=results)
        repo.remember(db, t, a, key, payload, json.dumps(result), stamp)
        return result
