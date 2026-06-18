from __future__ import annotations

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from edgepower_cli.cli import main, parse_key_values
from edgepower_cli.client import EdgePowerClient


class EdgePowerCliTests(unittest.TestCase):
    def test_parse_key_values_uses_json_when_possible(self) -> None:
        parsed = parse_key_values(["cpus=4", "active=true", "label=node-a"])

        self.assertEqual(parsed, {"cpus": 4, "active": True, "label": "node-a"})

    def test_client_create_job_round_trip(self) -> None:
        server = FakeCoordinatorServer()
        try:
            client = EdgePowerClient(server.url)
            health = client.health()
            job = client.create_job("sha256", {"data": "hello"})
            fetched = client.get_job(job["job_id"])
            events = client.events(limit=5)
        finally:
            server.close()

        self.assertEqual(health["status"], "ok")
        self.assertEqual(job["kind"], "sha256")
        self.assertEqual(fetched["status"], "pending")
        self.assertEqual(events["events"][0]["event_type"], "job_created")

    def test_wait_returns_completed_job(self) -> None:
        server = FakeCoordinatorServer()
        try:
            client = EdgePowerClient(server.url)
            job = client.create_job("echo", {"message": "hi"})
            server.jobs[job["job_id"]]["status"] = "succeeded"
            waited = client.get_job(job["job_id"])
        finally:
            server.close()

        self.assertEqual(waited["status"], "succeeded")

    def test_main_requires_url(self) -> None:
        self.assertEqual(main(["health"]), 2)


class FakeCoordinatorServer:
    def __init__(self) -> None:
        self.httpd = HTTPServer(("127.0.0.1", 0), FakeCoordinatorHandler)
        self.httpd.jobs = {}
        self.httpd.events = []
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.httpd.server_address
        self.url = f"http://{host}:{port}"

    @property
    def jobs(self) -> dict[str, dict[str, object]]:
        return self.httpd.jobs

    def close(self) -> None:
        self.httpd.shutdown()
        self.thread.join(timeout=5)
        self.httpd.server_close()


class FakeCoordinatorHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json({"status": "ok"})
            return
        if self.path.startswith("/events"):
            self._send_json({"events": self.server.events})
            return
        if self.path.startswith("/jobs/"):
            job_id = self.path.rsplit("/", 1)[-1]
            job = self.server.jobs.get(job_id)
            if not job:
                self.send_error(404)
                return
            self._send_json(job)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        if self.path == "/jobs":
            job_id = f"job-{len(self.server.jobs) + 1}"
            job = {
                "job_id": job_id,
                "kind": payload["kind"],
                "payload": payload["payload"],
                "status": "pending",
            }
            self.server.jobs[job_id] = job
            self.server.events.insert(0, {"event_type": "job_created", "resource_id": job_id})
            self._send_json(job)
            return
        if self.path == "/nodes":
            self._send_json({"node": payload, "created": True})
            return
        self.send_error(404)

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, payload: dict[str, object]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    unittest.main()
