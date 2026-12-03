"""
A tiny fake LLM server that speaks the OpenAI-compatible Chat Completions API.

The test runner starts one of these for every test. Your harness talks to it
instead of a real provider (because the runner sets LLM_BASE_URL to point here).

The mock does two jobs:
  1. It replies with SCRIPTED responses (plain text, tool calls, or HTTP errors),
     so every test run behaves exactly the same and costs nothing.
  2. It RECORDS every request your harness sends, so tests can check that you
     sent the right JSON (history, tool results, system prompt, ...).

Only the Python standard library is used.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_REPLY = "MOCK-DEFAULT-REPLY"


# ---------------------------------------------------------------------------
# Helpers that build scripted steps
# ---------------------------------------------------------------------------

def text(content):
    """The model answers with plain text (no tool calls)."""
    return {"kind": "text", "content": content}


def tool_calls(*calls, content=None):
    """
    The model asks the harness to run one or more tools.
    Each call is (name, arguments_dict) or (name, arguments_dict, call_id).
    """
    out = []
    for i, call in enumerate(calls):
        name, args = call[0], call[1]
        call_id = call[2] if len(call) > 2 else "call_%d_%d" % (int(time.time() * 1000) % 100000, i)
        out.append({"id": call_id, "name": name, "arguments": args})
    return {"kind": "tool_calls", "calls": out, "content": content}


def error(status, message="Mock error"):
    """The server responds with an HTTP error status (401, 429, 500, ...)."""
    return {"kind": "error", "status": status, "message": message}


# ---------------------------------------------------------------------------
# The server
# ---------------------------------------------------------------------------

class MockLLM:
    """
    script: a list of steps. Each step is either a dict made by text()/tool_calls()/error(),
            or a function(request_body, request_index) -> step (for dynamic replies).
    repeat_last: if True, the last step is reused forever once the script runs out.
    """

    def __init__(self, script=None, repeat_last=False):
        self.script = list(script or [])
        self.repeat_last = repeat_last
        self.requests = []          # every request to /chat/completions, in order
        self.bad_requests = []      # requests to wrong paths / invalid JSON
        self._lock = threading.Lock()
        self._server = None
        self._thread = None

    # -- lifecycle ---------------------------------------------------------
    def start(self):
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # keep test output quiet
                pass

            def do_GET(self):
                if self.path.rstrip("/").endswith("/models"):
                    self._send_json(200, {"object": "list", "data": [{"id": "mock-model", "object": "model"}]})
                else:
                    mock.bad_requests.append({"method": "GET", "path": self.path})
                    self._send_json(404, {"error": {"message": "Not found: GET " + self.path}})

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                if not self.path.rstrip("/").endswith("/chat/completions"):
                    mock.bad_requests.append({"method": "POST", "path": self.path, "raw": raw[:2000]})
                    self._send_json(404, {"error": {"message": "Not found: POST %s (expected .../chat/completions)" % self.path}})
                    return
                try:
                    body = json.loads(raw.decode("utf-8"))
                except Exception as e:
                    mock.bad_requests.append({"method": "POST", "path": self.path, "raw": raw[:2000], "error": str(e)})
                    self._send_json(400, {"error": {"message": "Request body is not valid JSON: %s" % e}})
                    return

                with mock._lock:
                    index = len(mock.requests)
                    mock.requests.append({
                        "path": self.path,
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "body": body,
                    })
                    step = mock._next_step(body, index)

                if step["kind"] == "error":
                    self._send_json(step["status"], {"error": {"message": step["message"], "type": "mock_error", "code": step["status"]}})
                    return
                message, finish = _to_message(step)
                if body.get("stream"):
                    self._send_stream(message, finish, body.get("model", "mock-model"))
                else:
                    self._send_json(200, {
                        "id": "chatcmpl-mock-%d" % index,
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": body.get("model", "mock-model"),
                        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                    })

            # -- response writers ------------------------------------------
            def _send_json(self, status, obj):
                data = json.dumps(obj).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _send_stream(self, message, finish, model):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()

                def chunk(delta, finish_reason=None):
                    obj = {
                        "id": "chatcmpl-mock-stream",
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": model,
                        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
                    }
                    self.wfile.write(("data: " + json.dumps(obj) + "\n\n").encode("utf-8"))

                chunk({"role": "assistant", "content": ""})
                content = message.get("content") or ""
                for i in range(0, len(content), 8):
                    chunk({"content": content[i:i + 8]})
                for i, tc in enumerate(message.get("tool_calls") or []):
                    chunk({"tool_calls": [{"index": i, "id": tc["id"], "type": "function",
                                           "function": {"name": tc["function"]["name"], "arguments": ""}}]})
                    args = tc["function"]["arguments"]
                    for j in range(0, len(args), 10):
                        chunk({"tool_calls": [{"index": i, "function": {"arguments": args[j:j + 10]}}]})
                chunk({}, finish)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    @property
    def base_url(self):
        host, port = self._server.server_address
        return "http://127.0.0.1:%d/v1" % port

    # -- scripting ---------------------------------------------------------
    def _next_step(self, body, index):
        if index < len(self.script):
            step = self.script[index]
        elif self.repeat_last and self.script:
            step = self.script[-1]
        else:
            step = text(DEFAULT_REPLY)
        if callable(step):
            step = step(body, index)
        return step


def _to_message(step):
    if step["kind"] == "text":
        return {"role": "assistant", "content": step["content"]}, "stop"
    calls = []
    for c in step["calls"]:
        calls.append({
            "id": c["id"],
            "type": "function",
            "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])},
        })
    return {"role": "assistant", "content": step.get("content"), "tool_calls": calls}, "tool_calls"


if __name__ == "__main__":
    # Handy for manual poking:  python tests/mock_server.py
    m = MockLLM([text("Hello from the mock server!")], repeat_last=True).start()
    print("Mock LLM running. Use:  LLM_BASE_URL=%s  LLM_MODEL=mock-model  LLM_API_KEY=anything" % m.base_url, flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        m.stop()
