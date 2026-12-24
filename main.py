import csv, io, sqlite3
from fastapi import FastAPI, Request, Depends, Body
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from typing import Any
import repository as repo
import service as svc

app = FastAPI(on_startup=[repo.initialize])
base = "/api/certificates"
errors = {
    401: "UNKNOWN_ACTOR",
    404: "NOT_FOUND",
    409: "IDEMPOTENCY_CONFLICT",
    422: "INVALID_REQUEST",
    503: "DATABASE_BUSY",
    500: "INTERNAL_ERROR",
}


@app.exception_handler(Exception)
@app.exception_handler(sqlite3.Error)
@app.exception_handler(RequestValidationError)
@app.exception_handler(svc.Problem)
async def error(request, e):
    code = 500
    if isinstance(e, svc.Problem):
        code = e.args[0]
    if isinstance(e, RequestValidationError):
        code = 422
    if isinstance(e, sqlite3.OperationalError) and "locked" in str(e):
        code = 503
    return JSONResponse({"detail": errors[code]}, status_code=code)


def context(request: Request):
    with repo.database() as db:
        actor = repo.actor(db, request.headers.get("X-Actor"))
        if not actor:
            raise svc.Problem(401)
    allowed = set()
    if request.url.path in (base, base + "/export.csv"):
        allowed = {"q", "sort", "direction"}
        if request.url.path == base:
            allowed.add("page")
    p = request.query_params
    if set(p) - allowed or len(p.multi_items()) != len(p):
        raise svc.Problem(422)
    return tuple(actor)


def params(q: str = "", sort: str = "issue_date", direction: str = "desc"):
    if sort not in repo.sorts or direction not in ("asc", "desc"):
        raise svc.Problem(422)
    return q.strip(), sort, direction


@app.get("/api/courses")
def courses(actor=Depends(context)):
    with repo.database() as db:
        return dict(items=repo.courses(db, actor[1]))


@app.get(base)
def certificates(page: int = 1, actor=Depends(context), filters=Depends(params)):
    if not 1 <= page <= 2**58:
        raise svc.Problem(422)
    with repo.database() as db:
        total, rows = repo.search(db, actor[1], *filters, page)
        return dict(
            items=[svc.present(r, actor[2]) for r in rows],
            total=total,
            page=page,
            page_size=20,
        )


def chunks(t, filters):
    with repo.database() as db:
        cursor = repo.search(db, t, *filters)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            ["learner_name", "course_title", "serial_number", "local_issue_date"]
        )
        while True:
            rows = cursor.fetchmany(1000)
            writer.writerows(rows)
            yield out.getvalue()
            if not rows:
                break
            out.seek(0)
            out.truncate()


@app.get(base + "/export.csv")
def export(actor=Depends(context), filters=Depends(params)):
    return StreamingResponse(
        chunks(actor[1], filters),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="certificates.csv"'},
    )


@app.post(base + "/bulk-issue")
def bulk(request: Request, actor=Depends(context), body: Any = Body(None)):
    key = request.headers.get("Idempotency-Key", "")
    if not key.strip() or not request.headers.get("content-type", "").startswith(
        "application/json"
    ):
        raise svc.Problem(422)
    return svc.issue(actor, key, body)


@app.get(base + "/{cid}")
def detail(cid: int, actor=Depends(context)):
    if not 0 < cid < 2**63:
        raise svc.Problem(404)
    with repo.database() as db:
        return svc.present(repo.detail(db, actor[1], cid), actor[2])


@app.post(base + "/{cid}/revoke")
def revoke(cid: int, actor=Depends(context)):
    if not 0 < cid < 2**63:
        raise svc.Problem(404)
    return svc.revoke(actor, cid)


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
