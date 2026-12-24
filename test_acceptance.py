import csv
import io
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import httpx
import pytest

import repository as repo
from generate import generate

E = "alice@east.test"
W = "bob@west.test"
C = "/api/certificates"
CSV = C + "/export.csv"
COURSES = "/api/courses"
HEADER = ["learner_name", "course_title", "serial_number", "local_issue_date"]


@contextmanager
def server():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ]
    )
    try:
        with httpx.Client(
            base_url=url, headers={"X-Actor": E}, trust_env=False, timeout=65
        ) as client:
            for _ in range(200):
                assert proc.poll() is None
                try:
                    client.get(COURSES).raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.05)
            else:
                pytest.fail("Server not ready")
            yield client
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


@pytest.fixture
def api(tmp_path, monkeypatch, request):
    db = tmp_path / "scenario.db"
    monkeypatch.setenv("CERT_DB", str(db))
    if request.node.name == "test_A6":
        generate(db)
    with server() as client:
        yield client


def issue(api, key="once", course=1, actor=E, **extra):
    return api.post(
        C + "/bulk-issue",
        headers={"X-Actor": actor, "Idempotency-Key": key},
        json=dict(course_id=course, **extra),
    )


def read(sql, args=()):
    with repo.database() as db:
        return [tuple(row) for row in db.execute(sql, args)]


def counts():
    return read(
        "select (select count(*) from certificates),(select count(*) from audit_events),(select count(*) from idempotency_records)"
    )[0]


def rows(response):
    response.raise_for_status()
    return list(csv.reader(io.StringIO(response.text)))


def test_A1(api):
    before = counts()
    west = {"X-Actor": W}
    assert api.get(COURSES, headers=west).json()["items"] == [
        {"id": 2, "title": "Safety 101"}
    ]
    result = api.get(C, headers=west).json()
    assert result["total"] == 1 and result["items"][0]["serial_number"] == "West-ALEX"
    assert api.get(C + "?q=East", headers=west).json()["total"] == 0
    assert rows(api.get(CSV, headers=west)) == [
        HEADER,
        ["Alex Lee", "Safety 101", "West-ALEX", "2026-01-10"],
    ]
    for path in [C, CSV, COURSES]:
        assert api.get(path + "?tenant_id=1", headers=west).status_code == 422
        assert api.get(path, headers={"X-Actor": "nobody"}).status_code == 401
    for cid in [1, 999]:
        for r in [
            api.get(f"{C}/{cid}", headers=west),
            api.post(f"{C}/{cid}/revoke", headers=west),
            issue(api, course=cid, actor=W),
        ]:
            assert r.status_code == 404 and r.json() == {"detail": "NOT_FOUND"}
    assert api.get(C, headers={"X-Actor": ""}).status_code == 401
    assert api.get(C + "?sort=learner%20desc").status_code == 422
    assert api.get(CSV + "?direction=sideways").status_code == 422
    assert api.get(CSV + "?page=2").status_code == 422
    assert api.get(C + "?page=0").status_code == 422
    assert api.get(C + "?q=%25").json()["total"] == 0
    assert rows(api.get(CSV + "?q=_")) == [HEADER]
    assert api.get(C + "?q=%20eAsT-a%20").json()["total"] == 1
    assert counts() == before
    assert issue(api).status_code == issue(api, course=2, actor=W).status_code == 200


def race(url, keys):
    gate = threading.Barrier(len(keys), timeout=10)

    def send(key):
        with httpx.Client(base_url=url, trust_env=False, timeout=15) as other:
            gate.wait()
            response = issue(other, key)
            assert response.status_code == 200
            return response.json()

    with ThreadPoolExecutor(len(keys)) as pool:
        return list(pool.map(send, keys))


def test_A2(api):
    results = race(api.base_url, ["race"] * 6)
    replay = issue(api, "race").raise_for_status().json()
    assert replay["operation_id"] and replay["counts"]["issued"] == 1
    assert results == [replay] * 6
    assert counts() == (3, 3, 1)
    assert (
        read(
            """select c.learner_id,count(*) from certificates c join audit_events a
        on c.id=a.certificate_id and c.tenant_id=a.tenant_id where c.tenant_id=1 and a.event_type='ISSUED'
        group by c.learner_id order by c.learner_id"""
        )
        == [(10, 1), (12, 1)]
    )
    cid = replay["results"][2]["certificate_id"]
    api.post(f"{C}/{cid}/revoke").raise_for_status()
    runs = race(api.base_url, ["first", "second"])
    assert sorted(r["counts"]["issued"] for r in runs) == [0, 1]
    assert read(
        "select count(*) from certificates where learner_id=12 and status='ACTIVE'"
    ) == [(1,)]
    assert counts() == (4, 5, 3)


def test_A3(api):
    original = issue(api).raise_for_status().json()
    before = counts()
    assert issue(api, course=3).status_code == 409
    assert issue(api, ignored=True).status_code == 409
    assert issue(api, "fresh", ignored=True).status_code == 422
    assert issue(api, "").status_code == 422
    assert api.post(C + "/bulk-issue", json={"course_id": 1}).status_code == 422
    headers = {"Content-Type": "application/json", "Idempotency-Key": "once"}
    for malformed in ["{", '{"course_id":NaN}']:
        assert (
            api.post(C + "/bulk-issue", content=malformed, headers=headers).status_code
            == 422
        )
    assert (
        api.post(
            C + "/bulk-issue", content='{ "course_id" : 1 }', headers=headers
        ).json()
        == original
    )
    assert issue(api).json() == original and counts() == before


def block_audit(event):
    with repo.database(True) as db:
        assert event in ("ISSUED", "REVOKED")
        db.execute(
            f"""create trigger fail before insert on audit_events when new.event_type='{event}'
          begin select raise(abort,'test'); end"""
        )


def test_A4(api):
    block_audit("ISSUED")
    failed = issue(api, "fault").raise_for_status().json()
    assert failed["counts"] == dict(issued=0, failed=1, skipped=2)
    assert failed["results"][2]["reason"] == "ISSUANCE_FAILED"
    assert counts() == (2, 2, 1)
    with repo.database(True) as db:
        db.execute("drop trigger fail")
    first = issue(api).raise_for_status().json()
    assert first["counts"] == dict(issued=1, skipped=2, failed=0)
    alex, sam, jo = first["results"]
    assert (
        alex["reason"] == "ALREADY_CERTIFIED" and sam["reason"] == "COURSE_INCOMPLETE"
    )
    assert jo["outcome"] == "issued" and jo["learner_name"] == "Jo Hill"
    assert issue(api, "again").json()["counts"]["skipped"] == 3
    path = f"{C}/{jo['certificate_id']}/revoke"
    old = api.post(path).raise_for_status().json()
    assert issue(api).json() == first
    assert counts() == (3, 4, 3)
    new = issue(api, "new").json()["results"][2]
    assert new["serial_number"] != jo["serial_number"]
    assert api.post(path).json() == old
    assert read(
        "select serial_number,status from certificates where learner_id=12 order by id"
    ) == [(jo["serial_number"], "REVOKED"), (new["serial_number"], "ACTIVE")]
    assert counts() == (4, 5, 4)


def test_A5(api):
    for actor, cid, expected in [
        (E, 1, "2026-01-11T00:30:00+11:00"),
        (W, 2, "2026-01-10T21:30:00+08:00"),
    ]:
        headers = {"X-Actor": actor}
        detail = api.get(f"{C}/{cid}", headers=headers).json()
        assert detail["issued_at"] == "2026-01-10T13:30:00Z"
        assert detail["issued_at_local"] == expected
        assert api.get(C, headers=headers).json()["items"][0] == detail
        assert rows(api.get(CSV, headers=headers))[1][-1] == expected[:10]
    with repo.database(True) as db:
        for learner, serial, stamp in [
            (12, "Later", "2026-01-10T13:10:00Z"),
            (11, "Before", "2026-01-10T12:55:00Z"),
        ]:
            db.execute(
                "update enrollments set completed=1 where learner_id=?", (learner,)
            )
            cid = repo.insert(db, 1, 1, learner, serial, stamp, "Australia/Sydney")
            repo.audit(db, 1, cid, 1, "ISSUED", stamp)
    for direction, expected in [
        ("asc", ["Before", "Later", "East-ALEX"]),
        ("desc", ["Later", "East-ALEX", "Before"]),
    ]:
        params = dict(sort="issue_date", direction=direction)
        items = api.get(C, params=params).json()["items"]
        assert [r["serial_number"] for r in items] == expected
        assert [r[2:] for r in rows(api.get(CSV, params=params))[1:]] == [
            [s, "2026-01-10" if s == "Before" else "2026-01-11"] for s in expected
        ]


def test_A6(api):
    params = dict(q="bAtCh", sort="learner", direction="asc")
    assert read("select count(*) from certificates where tenant_id=1") == [(100001,)]
    previous = None
    for run in (1, 2):
        with httpx.Client(
            base_url=api.base_url, headers={"X-Actor": E}, trust_env=False, timeout=60
        ) as other:
            start = time.perf_counter()
            with api.stream("GET", CSV, params=params) as r:
                r.raise_for_status()
                assert "text/csv" in r.headers["content-type"]
                stream = r.iter_bytes()
                first = next(stream)
                if run == 1:
                    listing = other.get(C, params=params).raise_for_status().json()
                    assert listing["total"] == 100000 and len(listing["items"]) == 20
                    assert not r.is_closed
                    print(f"list returned at {time.perf_counter()-start:.3f}s")
                rest = b"".join(stream)
                elapsed = time.perf_counter() - start
            print(f"export {run}: {elapsed:.3f}s, {len(first)+len(rest)} bytes")
            assert elapsed < 60 and rest
            data = first + rest
            if previous:
                assert data == previous
            previous = data
            reader = csv.reader(io.StringIO(data.decode()))
            assert next(reader) == HEADER
            for group in range(100):
                for i in range(100000 if group == 0 else 99900 + group, 0, -100):
                    assert next(reader) == [
                        f'Batch, "Group {group:02}"',
                        "Safety 101",
                        f"LOAD-{i:06}",
                        "2026-01-11",
                    ]
            assert next(reader, None) is None


def test_A7(api):
    path = C + "/1/revoke"
    block_audit("REVOKED")
    assert api.post(path).status_code == 500
    assert api.get(C + "/1").json()["status"] == "ACTIVE"
    with repo.database(True) as db:
        db.execute("drop trigger fail")
    first = api.post(path).raise_for_status().json()
    assert first["status"] == "REVOKED" and first["revoked_at"]
    assert api.post(path).raise_for_status().json() == first
    assert read(
        "select tenant_id,actor_id,certificate_id,created_at from audit_events where event_type='REVOKED'"
    ) == [(1, 1, 1, first["revoked_at"])]
