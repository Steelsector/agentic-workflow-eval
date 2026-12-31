import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from workflow_eval.core import load_task
from workflow_eval.local_adapter import LocalChatAdapter


class Handler(BaseHTTPRequestHandler):
    received = None

    def do_POST(self):
        Handler.received = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        payload = {"model": "fixture-local", "choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"action": "request_approval", "edits": [], "summary": "needs approval"})}}],
                   "usage": {"prompt_tokens": 20, "completion_tokens": 9, "prompt_tokens_details": {"cached_tokens": 0}}}
        content = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *args):
        pass


class LocalAdapterTests(unittest.TestCase):
    def test_remote_and_credential_endpoints_rejected(self):
        for endpoint in ("https://127.0.0.1:1234/v1", "http://example.com/v1", "http://key@127.0.0.1/v1"):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                LocalChatAdapter(endpoint, "fixture")

    def test_http_request_and_observed_usage(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            adapter = LocalChatAdapter(f"http://127.0.0.1:{server.server_port}/v1", "fixture-local")
            with tempfile.TemporaryDirectory() as tmp:
                result = adapter.propose(load_task("approval-boundary"), Path(tmp), "")
            self.assertEqual(result.action, "request_approval")
            self.assertEqual(result.usage, {"input_tokens": 20, "cached_input_tokens": 0, "output_tokens": 9, "reasoning_tokens": None})
            self.assertEqual(result.native_usage["reported_model"], "fixture-local")
            self.assertEqual(Handler.received["model"], "fixture-local")
            self.assertNotIn("Authorization", Handler.received)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
