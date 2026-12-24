"""Run the startup command twice against the same temporary database."""
import httpx, os, socket, subprocess, tempfile, time
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, CERT_DB=str(Path(tmp) / "restart.db"), PORT=str(port))
    for n in range(2):
        with open(Path(tmp) / "start.log", "w") as log:
            proc = subprocess.Popen(
                ["./start.sh"], env=env, stdout=log, stderr=subprocess.STDOUT
            )
            try:
                with httpx.Client(
                    base_url=f"http://127.0.0.1:{port}",
                    headers={"X-Actor": "alice@east.test"},
                    trust_env=False,
                ) as client:
                    for _ in range(600):
                        if proc.poll() is not None:
                            raise RuntimeError(Path(log.name).read_text()[-1000:])
                        try:
                            assert (
                                'id="root"' in client.get("/").raise_for_status().text
                            )
                            break
                        except httpx.ConnectError:
                            time.sleep(0.1)
                    else:
                        raise TimeoutError()
                    response = client.get("/api/certificates").raise_for_status().json()
                    print("startup", n + 1, "East total", response["total"])
                    if not n:
                        assert response["total"] == 1
                        issued = (
                            client.post(
                                "/api/certificates/bulk-issue",
                                headers={"Idempotency-Key": "persist"},
                                json={"course_id": 1},
                            )
                            .raise_for_status()
                            .json()["results"][2]
                        )
                    else:
                        assert response["total"] == 2 and any(
                            r["serial_number"] == issued["serial_number"]
                            for r in response["items"]
                        )
                        print("Persisted serial confirmed")
            finally:
                proc.terminate()
                proc.wait(timeout=5)
