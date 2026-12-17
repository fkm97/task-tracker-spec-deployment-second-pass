import importlib
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import lambda_function  # noqa: E402


def make_event(method, path, body=None):
    return {
        "requestContext": {"http": {"method": method}},
        "rawPath": path,
        "body": body if isinstance(body, str) else (json.dumps(body) if body is not None else None),
    }


class TestLambdaFunction(unittest.TestCase):
    def setUp(self):
        lambda_function._TABLE_READY = False
        self.mock_conn = MagicMock()
        self.patcher = patch.object(lambda_function, "get_connection", return_value=self.mock_conn)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()

    def test_import_succeeds_without_pg_env_vars(self):
        env_without_pg = {k: v for k, v in os.environ.items() if not k.startswith("PG_")}
        with patch.dict(os.environ, env_without_pg, clear=True):
            reloaded = importlib.reload(lambda_function)
            self.assertTrue(callable(reloaded.lambda_handler))

    def test_options_cors_preflight_does_not_open_db(self):
        res = lambda_function.lambda_handler(make_event("OPTIONS", "/tasks"), None)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(res["headers"]["Access-Control-Allow-Origin"], "*")
        self.mock_conn.close.assert_not_called()

    def test_get_tasks_and_closes_connection(self):
        ts = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.mock_conn.run.side_effect = [
            None,  # CREATE TABLE
            [(1, "Write tests", "desc", "high", "todo", ts)],
        ]
        res = lambda_function.lambda_handler(make_event("GET", "/tasks"), None)
        self.assertEqual(res["statusCode"], 200)
        data = json.loads(res["body"])
        self.assertEqual(len(data["tasks"]), 1)
        self.assertEqual(data["tasks"][0]["id"], "1")
        self.assertEqual(data["tasks"][0]["title"], "Write tests")
        self.mock_conn.close.assert_called_once()

    def test_create_task_success(self):
        ts = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.mock_conn.run.side_effect = [
            None,
            [(2, "Deploy locally", "", "medium", "todo", ts)],
        ]
        res = lambda_function.lambda_handler(
            make_event("POST", "/tasks", {"title": "  Deploy locally  "}), None
        )
        self.assertEqual(res["statusCode"], 201)
        data = json.loads(res["body"])
        self.assertEqual(data["task"]["id"], "2")
        self.assertEqual(data["task"]["title"], "Deploy locally")
        self.mock_conn.close.assert_called_once()

    def test_create_task_validation_errors(self):
        for payload in [
            "{bad-json",
            "[]",
            {"title": ""},
            {"title": None},
            {"title": 123},
            {"title": "Valid", "description": 42},
            {"title": "Valid", "priority": "urgent"},
        ]:
            self.mock_conn.reset_mock()
            lambda_function._TABLE_READY = True
            res = lambda_function.lambda_handler(make_event("POST", "/tasks", payload), None)
            self.assertEqual(res["statusCode"], 400, f"Expected 400 for {payload!r}")
            self.mock_conn.close.assert_called_once()

    def test_partial_update_task_success(self):
        lambda_function._TABLE_READY = True
        self.mock_conn.run.return_value = [(1,)]
        res = lambda_function.lambda_handler(
            make_event("PUT", "/tasks/1", {"status": "in-progress"}), None
        )
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(json.loads(res["body"]), {"updated": "1"})
        sql, kwargs = self.mock_conn.run.call_args[0][0], self.mock_conn.run.call_args[1]
        self.assertIn("status = :status", sql)
        self.assertNotIn("title = :title", sql)
        self.assertEqual(kwargs, {"id": 1, "status": "in-progress"})
        self.mock_conn.close.assert_called_once()

    def test_update_task_validation_and_not_found(self):
        lambda_function._TABLE_READY = True
        for payload in [
            "{bad-json",
            {},
            {"unknown": "x"},
            {"title": "   "},
            {"title": None},
            {"priority": "critical"},
            {"status": "archived"},
        ]:
            self.mock_conn.reset_mock()
            res = lambda_function.lambda_handler(make_event("PUT", "/tasks/1", payload), None)
            self.assertEqual(res["statusCode"], 400, f"Expected 400 for {payload!r}")
            self.mock_conn.close.assert_called_once()

        self.mock_conn.reset_mock()
        res_bad_id = lambda_function.lambda_handler(
            make_event("PUT", "/tasks/not-an-int", {"status": "done"}), None
        )
        self.assertEqual(res_bad_id["statusCode"], 404)

        self.mock_conn.reset_mock()
        self.mock_conn.run.return_value = []
        res_missing = lambda_function.lambda_handler(
            make_event("PUT", "/tasks/999", {"status": "done"}), None
        )
        self.assertEqual(res_missing["statusCode"], 404)

    def test_delete_task_and_strict_routing(self):
        lambda_function._TABLE_READY = True
        self.mock_conn.run.return_value = [(1,)]
        res = lambda_function.lambda_handler(make_event("DELETE", "/tasks/1"), None)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(json.loads(res["body"]), {"deleted": "1"})
        self.mock_conn.close.assert_called_once()

        for method, path in [
            ("GET", "/unknown"),
            ("PUT", "/tasks/foo/123"),
            ("DELETE", "/tasks/foo/123"),
            ("DELETE", "/tasks/"),
        ]:
            self.mock_conn.reset_mock()
            res = lambda_function.lambda_handler(make_event(method, path, {"status": "done"}), None)
            self.assertEqual(res["statusCode"], 404, f"Expected 404 for {method} {path}")
            self.mock_conn.close.assert_called_once()

    def test_internal_error_is_sanitized_and_closes_connection(self):
        lambda_function._TABLE_READY = True
        self.mock_conn.run.side_effect = RuntimeError("secret-db-host-details")
        res = lambda_function.lambda_handler(make_event("GET", "/tasks"), None)
        self.assertEqual(res["statusCode"], 500)
        body = json.loads(res["body"])
        self.assertEqual(body, {"error": "Internal server error"})
        self.assertNotIn("secret-db-host-details", res["body"])
        self.mock_conn.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
