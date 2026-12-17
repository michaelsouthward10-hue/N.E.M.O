"""Loopback-only, deterministic Ollama API fixture used by integration tests."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

MODEL = "nemo-integration-test"
ANSWER = "Asterion guards the silver gates [S1]."


class OllamaStub:
    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()
        self.endpoint = ""

    def record(self, method, path, payload=None):
        with self.lock:
            self.requests.append((method, path, payload))

    def snapshot(self):
        with self.lock:
            return list(self.requests)


@contextmanager
def ollama_stub():
    stub = OllamaStub()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_bytes(self, status, body, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()

        def do_GET(self):
            stub.record("GET", self.path)
            if self.path == "/api/tags":
                self.send_bytes(200, json.dumps({"models": [{"name": MODEL}]}).encode())
            else:
                self.send_bytes(404, b'{"error":"not found"}')

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            stub.record("POST", self.path, payload)
            if self.path != "/api/generate" or payload.get("model") != MODEL:
                self.send_bytes(404, b'{"error":"unknown model or endpoint"}')
                return
            if payload.get("format") == "json":
                question = payload["prompt"].rsplit("Question:", 1)[-1].strip()
                answer = json.dumps({"resolved_question": question, "search_terms": [], "clarification": ""})
            else:
                answer = ANSWER
            midpoint = max(1, len(answer) // 2)
            chunks = [
                {"response": answer[:midpoint], "done": False},
                {"response": answer[midpoint:], "done": False},
                {"response": "", "done": True},
            ]
            body = "".join(json.dumps(chunk) + "\n" for chunk in chunks).encode()
            self.send_bytes(200, body, "application/x-ndjson")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    stub.endpoint = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield stub
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
