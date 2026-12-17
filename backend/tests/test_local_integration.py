import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import lambda_function  # noqa: E402
from local_server import create_server  # noqa: E402


def http_request(base_url, method, path, body=None):
    data = None
    headers = {}
    if body is not None:
        data = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        return err.code, (json.loads(raw) if raw else None)


@unittest.skipUnless(
    os.environ.get("RUN_INTEGRATION_TESTS") == "1",
    "Set RUN_INTEGRATION_TESTS=1 with PG_* env vars to run live PostgreSQL integration tests",
)
class TestLocalIntegration(unittest.TestCase):
    def setUp(self):
        lambda_function._TABLE_READY = False

    def _start_server(self):
        server = create_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, thread, f"http://127.0.0.1:{port}"

    def _stop_server(self, server, thread):
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    def test_crud_validation_persistence_and_connection_cleanup(self):
        server, thread, base_url = self._start_server()
        created_id = None
        try:
            # Create task
            status, body = http_request(
                base_url,
                "POST",
                "/tasks",
                {"title": "Integration test task", "description": "verify pg", "priority": "high"},
            )
            self.assertEqual(status, 201)
            created_id = body["task"]["id"]
            self.assertEqual(body["task"]["status"], "todo")

            # Partial update (status only)
            status, body = http_request(
                base_url, "PUT", f"/tasks/{created_id}", {"status": "in-progress"}
            )
            self.assertEqual(status, 200)

            # Invalid input (400) & missing / nested route (404)
            status, _ = http_request(base_url, "POST", "/tasks", {"title": ""})
            self.assertEqual(status, 400)
            status, _ = http_request(
                base_url, "PUT", f"/tasks/{created_id}", {"status": "invalid-status"}
            )
            self.assertEqual(status, 400)
            status, _ = http_request(base_url, "DELETE", "/tasks/999999")
            self.assertEqual(status, 404)
            status, _ = http_request(base_url, "DELETE", f"/tasks/nested/{created_id}")
            self.assertEqual(status, 404)
        finally:
            self._stop_server(server, thread)

        # Restart adapter and verify persistence in PostgreSQL
        server, thread, base_url = self._start_server()
        try:
            status, body = http_request(base_url, "GET", "/tasks")
            self.assertEqual(status, 200)
            matched = [t for t in body["tasks"] if t["id"] == created_id]
            self.assertEqual(len(matched), 1)
            self.assertEqual(matched[0]["title"], "Integration test task")
            self.assertEqual(matched[0]["status"], "in-progress")

            # Delete created task
            status, _ = http_request(base_url, "DELETE", f"/tasks/{created_id}")
            self.assertEqual(status, 200)

            # Verify no idle leaked connections remain (only this probe connection should exist)
            conn = lambda_function.get_connection()
            try:
                rows = conn.run(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"
                )
                self.assertEqual(rows[0][0], 0)
            finally:
                conn.close()
        finally:
            self._stop_server(server, thread)


if __name__ == "__main__":
    unittest.main()
