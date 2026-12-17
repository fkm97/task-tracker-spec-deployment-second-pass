"""Minimal local HTTP adapter for backend/lambda_function.py (stdlib only)."""

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from lambda_function import lambda_handler  # noqa: E402


class LambdaHTTPHandler(BaseHTTPRequestHandler):
    def _dispatch(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(length).decode("utf-8") if length > 0 else None
        event = {
            "requestContext": {"http": {"method": self.command}},
            "rawPath": urlsplit(self.path).path,
            "body": body,
        }
        result = lambda_handler(event, None)
        payload = (result.get("body") or "").encode("utf-8")

        self.send_response(result.get("statusCode", 500))
        for key, value in (result.get("headers") or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    do_GET = _dispatch
    do_POST = _dispatch
    do_PUT = _dispatch
    do_DELETE = _dispatch
    do_OPTIONS = _dispatch


def create_server(host="127.0.0.1", port=None):
    bind_port = int(os.environ.get("PORT", 8000)) if port is None else int(port)
    return ThreadingHTTPServer((host, bind_port), LambdaHTTPHandler)


if __name__ == "__main__":
    server = create_server()
    host, port = server.server_address
    print(f"Task Tracker local backend listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
