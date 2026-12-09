"""Exercise the OpenAI-compatible adapter against a local fake server (no network, no keys)."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from eqa.providers import OpenAICompatible


class Handler(BaseHTTPRequestHandler):
    seen = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Handler.seen.append((self.path, dict(self.headers), body))
        if "refuse" in body["messages"][-1]["content"]:
            msg = {"role": "assistant", "content": None, "refusal": "I can't help with that."}
        else:
            msg = {"role": "assistant", "content": "270"}
        data = json.dumps({"choices": [{"message": msg, "finish_reason": "stop"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class OpenAICompatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_request_shape_and_reply(self):
        p = OpenAICompatible("compat:m@x", "m", self.base, None)
        r = p.complete("How many?", "Be brief.", 64)
        self.assertEqual(r.text, "270")
        self.assertFalse(r.api_refusal)
        path, headers, body = Handler.seen[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertNotIn("Authorization", headers)
        self.assertEqual(body["messages"][0], {"role": "system", "content": "Be brief."})
        self.assertEqual((body["model"], body["max_tokens"], body["temperature"]), ("m", 64, 0))

    def test_structured_refusal(self):
        r = OpenAICompatible("compat:m@x", "m", self.base, None).complete("please refuse", None, 64)
        self.assertTrue(r.api_refusal)
        self.assertEqual(Handler.seen[-1][2]["messages"][0]["role"], "user")


if __name__ == "__main__":
    unittest.main()
