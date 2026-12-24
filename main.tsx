import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Button,
  Form,
  Modal,
  Offcanvas,
  Table,
  Alert,
  Badge,
} from "react-bootstrap";
import "bootstrap/dist/css/bootstrap.min.css";

const actors = ["alice@east.test", "bob@west.test"];
const base = "/certificates";
type Cert = {
  id: number;
  learner_name: string;
  course_title: string;
  serial_number: string;
  status: string;
  local_issue_date: string;
  issued_at_local: string;
};
type Course = { id: number; title: string };
type Outcome = {
  learner_id: number;
  learner_name: string;
  outcome: string;
  reason?: string;
  serial_number?: string;
};
type Result = {
  operation_id: string;
  counts: Record<string, number>;
  results: Outcome[];
};
function App() {
  const [actor, set] = useState(actors[0]);
  return (
    <main className="container py-5">
      <header className="d-flex justify-content-between align-items-center flex-wrap mb-4">
        <div>
          <small className="text-primary fw-bold">TRAINING ADMIN</small>
          <h1>Certificates</h1>
        </div>
        <Form.Select
          aria-label="Actor"
          className="w-auto"
          value={actor}
          onChange={(e) => set(e.target.value)}
        >
          {actors.map((a) => (
            <option key={a}>{a}</option>
          ))}
        </Form.Select>
      </header>
      <Console key={actor} actor={actor} />
    </main>
  );
}
function Console({ actor }: { actor: string }) {
  const [input, search] = useState(""),
    [q, apply] = useState(""),
    [page, go] = useState(1);
  const [sort, order] = useState("issue_date"),
    [direction, dir] = useState("desc");
  const [version, refresh] = useState(0),
    [data, list] = useState<{ items: Cert[]; total: number }>();
  const [error, fail] = useState(""),
    [busy, lock] = useState(false),
    [detail, show] = useState<Cert>();
  const [courses, select] = useState<Course[]>(),
    [course, choose] = useState(0),
    [result, report] = useState<Result>();
  const [retry, key] = useState(""),
    [problem, warn] = useState("");
  const query = new URLSearchParams({ q, sort, direction }).toString();
  const alive = React.useRef(true);
  useEffect(
    () => () => {
      alive.current = false;
    },
    [],
  );
  async function api(path: string, post = false, token = "", csv = false) {
    const r = await fetch("/api" + path, {
      method: post ? "POST" : "GET",
      headers: {
        "X-Actor": actor,
        ...(token
          ? { "Content-Type": "application/json", "Idempotency-Key": token }
          : {}),
      },
      body: token ? JSON.stringify({ course_id: course }) : undefined,
    });
    if (!r.ok) throw Error((await r.json()).detail || r.statusText);
    return csv ? r.blob() : r.json();
  }
  useEffect(() => {
    let timer = setTimeout(() => {
      if (input.trim() !== q) {
        apply(input.trim());
        go(1);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [input, q]);
  useEffect(() => {
    let current = true;
    list(undefined);
    fail("");
    api(base + "?" + query + "&page=" + page)
      .then((d) => {
        if (current) list(d);
      })
      .catch((e) => {
        if (current) fail(e.message);
      });
    return () => {
      current = false;
    };
  }, [query, page, version]);
  async function run(fn: () => Promise<void>) {
    lock(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(String(e));
    } finally {
      lock(false);
    }
  }
  async function download() {
    const blob = await api(base + "/export.csv?" + query, false, "", true);
    if (!alive.current) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "certificates.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  }
  async function issue() {
    const token = retry || crypto.randomUUID();
    key(token);
    report(undefined);
    report(await api(base + "/bulk-issue", true, token));
    key("");
    refresh((v) => v + 1);
  }
  const alert = problem && (
    <Alert variant="danger" dismissible onClose={() => warn("")}>
      {problem}
    </Alert>
  );
  return (
    <>
      <div className="d-flex flex-wrap gap-2 mb-4">
        <Form.Control
          type="search"
          className="flex-grow-1 w-auto"
          placeholder="Search learner or serial"
          value={input}
          onChange={(e) => search(e.target.value)}
        />
        <Button
          variant="outline-primary"
          disabled={busy || !data}
          onClick={() => run(download)}
        >
          Export CSV
        </Button>
        <Button
          disabled={busy}
          onClick={() =>
            run(async () => {
              const items = (await api("/courses")).items;
              select(items);
              if (!retry) choose(items[0]?.id);
              report(undefined);
            })
          }
        >
          Bulk issue
        </Button>
      </div>
      {!detail && !courses && alert}
      {error ? (
        <Alert variant="danger">
          {error} <Button onClick={() => refresh((v) => v + 1)}>Retry</Button>
        </Alert>
      ) : !data ? (
        <p>Loading certificates…</p>
      ) : (
        <>
          <Table responsive hover className="align-middle">
            <thead className="table-light">
              <tr>
                {Object.entries({
                  learner: "Learner",
                  course: "Course",
                  serial: "Serial",
                  issue_date: "Issue date",
                  status: "Status",
                }).map(([k, title]) => (
                  <th key={k}>
                    <button
                      className="btn fw-semibold text-nowrap"
                      onClick={() => {
                        order(k);
                        dir(sort === k && direction === "asc" ? "desc" : "asc");
                        go(1);
                      }}
                    >
                      {title}
                      {sort === k ? (direction === "asc" ? " ↑" : " ↓") : ""}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.items.map((c) => (
                <tr key={c.id}>
                  <td>{c.learner_name}</td>
                  <td>{c.course_title}</td>
                  <td>
                    <Button
                      className="p-0 text-break text-start"
                      variant="link"
                      disabled={busy}
                      onClick={() =>
                        run(async () => show(await api(base + "/" + c.id)))
                      }
                    >
                      {c.serial_number}
                    </Button>
                  </td>
                  <td className="text-nowrap">{c.local_issue_date}</td>
                  <td>
                    <Badge bg={c.status === "ACTIVE" ? "success" : "secondary"}>
                      {c.status}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
          {!data.items.length && <p>No certificates found.</p>}
          <div className="d-flex align-items-center gap-2">
            <span className="me-auto">
              {data.total} certificates · Page {page}
            </span>
            <Button
              variant="outline-secondary"
              disabled={page === 1}
              onClick={() => go(page - 1)}
            >
              Previous
            </Button>
            <Button
              variant="outline-secondary"
              disabled={page * 20 >= data.total}
              onClick={() => go(page + 1)}
            >
              Next
            </Button>
          </div>
        </>
      )}
      <Offcanvas
        placement="end"
        show={!!detail}
        onHide={() => !busy && show(undefined)}
      >
        <Offcanvas.Header closeButton>
          <Offcanvas.Title>Certificate detail</Offcanvas.Title>
        </Offcanvas.Header>
        {detail && (
          <Offcanvas.Body>
            {alert}
            <h4>{detail.learner_name}</h4>
            <p>{detail.course_title}</p>
            <p className="text-break">{detail.serial_number}</p>
            <p>
              Issued {detail.issued_at_local.slice(0, 16).replace("T", " ")} (
              {actor === actors[0] ? "Sydney" : "Perth"})
            </p>
            <p>{detail.status}</p>
            {detail.status === "ACTIVE" && (
              <Button
                variant="danger"
                disabled={busy}
                onClick={() =>
                  confirm("Revoke this certificate?") &&
                  run(async () => {
                    show(await api(base + "/" + detail.id + "/revoke", true));
                    refresh((v) => v + 1);
                  })
                }
              >
                Revoke
              </Button>
            )}
          </Offcanvas.Body>
        )}
      </Offcanvas>
      <Modal
        show={!!courses}
        onHide={() => !busy && select(undefined)}
        scrollable
      >
        <Modal.Header closeButton>
          <Modal.Title>Bulk issue</Modal.Title>
        </Modal.Header>
        <Modal.Body>
          {alert}
          <Form.Label htmlFor="course">Course</Form.Label>
          <Form.Select
            id="course"
            disabled={busy || !!retry}
            value={course}
            onChange={(e) => {
              choose(+e.target.value);
              report(undefined);
            }}
          >
            {courses?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </Form.Select>
          {result && (
            <div className="mt-3">
              <strong>
                Completed ·{" "}
                {Object.entries(result.counts)
                  .map(([k, v]) => v + " " + k)
                  .join(" · ")}
              </strong>
              {result.results.map((r) => (
                <p className="text-break mt-2" key={r.learner_id}>
                  {r.learner_name} — {r.outcome} {r.reason || r.serial_number}
                </p>
              ))}
            </div>
          )}
        </Modal.Body>
        <Modal.Footer>
          <Button disabled={busy || !course} onClick={() => run(issue)}>
            {busy
              ? "Processing…"
              : retry
                ? "Retry operation"
                : "Issue certificates"}
          </Button>
        </Modal.Footer>
      </Modal>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
