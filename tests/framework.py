"""
Test framework internals: the test registry, the Ctx object handed to every
test, and small helpers for checking requests. You don't need to read this to
do the project, but you're welcome to.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mock_server import MockLLM  # noqa: E402

REQUIRED_PHASES = [0, 1, 2, 3, 4]
PHASE_TITLES = {
    0: "Phase 0 - Talk to the LLM",
    1: "Phase 1 - Tools: advertise and execute",
    2: "Phase 2 - The agent loop, chat mode and slash commands",
    3: "Phase 3 - Write + command tools, with permissions",
    4: "Phase 4 - Skills",
    5: "Phase 5 - Stretch goals (optional)",
}

TEST_API_KEY = "test-key-123"
TEST_MODEL = "mock-model"


# ---------------------------------------------------------------------------
# Test registry
# ---------------------------------------------------------------------------

CASES = []


def case(phase, name):
    def deco(fn):
        CASES.append({"phase": phase, "name": name, "fn": fn})
        return fn
    return deco


class CheckFailed(Exception):
    pass


# ---------------------------------------------------------------------------
# Context object handed to every test
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, command, verbose):
        self.command = command
        self.verbose = verbose
        self.workdir = tempfile.mkdtemp(prefix="harness-test-")
        self.mock = None
        self.stdout = ""
        self.stderr = ""
        self.returncode = None
        self.timed_out = False
        self.elapsed = 0.0
        self.last_args = None
        self.last_stdin = None

    # -- setup -------------------------------------------------------------
    def files(self, mapping):
        """Create files inside the temporary project folder."""
        for rel, content in mapping.items():
            path = os.path.join(self.workdir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)

    def path(self, rel):
        return os.path.join(self.workdir, rel)

    # -- running the student's harness ------------------------------------
    def run(self, args, script=None, stdin="", env=None, timeout=25, repeat_last=False, base_url=None):
        if self.mock:
            self.mock.stop()
        self.mock = MockLLM(script, repeat_last=repeat_last).start()

        full_env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        full_env.update({
            "LLM_BASE_URL": base_url or self.mock.base_url,
            "LLM_API_KEY": TEST_API_KEY,
            "LLM_MODEL": TEST_MODEL,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "NO_COLOR": "1",
            "HARNESS_TEST": "1",
        })
        full_env.update(env or {})

        cmd = list(self.command) + list(args)
        self.last_args = args
        self.last_stdin = stdin
        start = time.time()
        try:
            proc = subprocess.run(
                cmd, cwd=self.workdir, env=full_env, input=stdin.encode("utf-8"),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
            )
            self.stdout = proc.stdout.decode("utf-8", errors="replace")
            self.stderr = proc.stderr.decode("utf-8", errors="replace")
            self.returncode = proc.returncode
            self.timed_out = False
        except subprocess.TimeoutExpired as e:
            self.stdout = (e.stdout or b"").decode("utf-8", errors="replace")
            self.stderr = (e.stderr or b"").decode("utf-8", errors="replace")
            self.returncode = None
            self.timed_out = True
        except FileNotFoundError as e:
            raise CheckFailed(
                "Could not start your harness: %s\n"
                "      Check the \"command\" in harness.json (is the program name right? Try \"python3\" on macOS/Linux or \"py\" on Windows)." % e)
        self.elapsed = time.time() - start
        return self

    # -- accessors ---------------------------------------------------------
    @property
    def output(self):
        return self.stdout + "\n" + self.stderr

    @property
    def requests(self):
        return self.mock.requests if self.mock else []

    def request(self, i):
        if i >= len(self.requests):
            raise CheckFailed(
                "Expected your harness to send at least %d request(s) to the LLM, but it sent %d."
                % (i + 1, len(self.requests)) + self._bad_request_hint())
        return self.requests[i]

    def messages(self, i):
        body = self.request(i)["body"]
        msgs = body.get("messages")
        if not isinstance(msgs, list):
            raise CheckFailed("Request #%d has no \"messages\" list in its JSON body." % (i + 1))
        return msgs

    def _bad_request_hint(self):
        if self.mock and self.mock.bad_requests:
            b = self.mock.bad_requests[0]
            return ("\n      Note: the mock server received a request it did not understand: %s %s %s"
                    % (b.get("method"), b.get("path"), b.get("error", "")))
        return ""

    # -- check helpers -----------------------------------------------------
    def check(self, condition, message):
        if not condition:
            raise CheckFailed(message)

    def finished(self, expect_success=True):
        """The harness must exit on its own (no hang) and without a crash."""
        if self.timed_out:
            raise CheckFailed(
                "Your harness did not exit within the time limit. Common causes: an endless loop, "
                "waiting for input that never comes (stdin is closed = EOF), or no exit after -p.")
        if has_crash_trace(self.output):
            raise CheckFailed("Your harness crashed (a stack trace / Traceback was printed). "
                              "Catch errors and print a friendly message instead.")
        if expect_success and self.returncode != 0:
            raise CheckFailed("Your harness exited with code %s (expected 0)." % self.returncode)

    def cleanup(self):
        if self.mock:
            self.mock.stop()
        shutil.rmtree(self.workdir, ignore_errors=True)

    def debug_dump(self):
        lines = []
        lines.append("      --- command: %s" % " ".join(self.command + list(self.last_args or [])))
        if self.last_stdin:
            lines.append("      --- stdin: %r" % self.last_stdin[:300])
        lines.append("      --- exit code: %s%s  (%.1fs)" % (self.returncode, " (TIMED OUT)" if self.timed_out else "", self.elapsed))
        lines.append("      --- stdout (last 1500 chars):")
        lines.extend("        | " + l for l in self.stdout[-1500:].splitlines())
        lines.append("      --- stderr (last 1500 chars):")
        lines.extend("        | " + l for l in self.stderr[-1500:].splitlines())
        lines.append("      --- requests received by the mock LLM: %d" % len(self.requests))
        for i, r in enumerate(self.requests[:6]):
            body = json.dumps(r["body"], ensure_ascii=False)
            lines.append("        #%d %s" % (i + 1, body[:700] + ("..." if len(body) > 700 else "")))
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Generic helpers used by test cases
# ---------------------------------------------------------------------------

def has_crash_trace(out):
    if "Traceback (most recent call last)" in out:
        return True
    # Node.js stack frames look like "    at foo (/path/file.js:10:5)"
    if re.search(r"^\s+at .*[\\/].*:\d+:\d+\)?\s*$", out, re.M):
        return True
    return False


def text_of(content):
    """Message content can be a string or a list of parts. Return plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, dict):
                parts.append(str(p.get("text", "")))
            else:
                parts.append(str(p))
        return "\n".join(parts)
    return str(content)


def tool_messages(msgs):
    return [m for m in msgs if isinstance(m, dict) and m.get("role") == "tool"]


def tool_result_for(ctx, req_index, call_id):
    msgs = ctx.messages(req_index)
    for m in tool_messages(msgs):
        if m.get("tool_call_id") == call_id:
            return text_of(m.get("content"))
    found = [m.get("tool_call_id") for m in tool_messages(msgs)]
    raise CheckFailed(
        "Request #%d should contain a message with role \"tool\" and tool_call_id \"%s\" "
        "(the result of the tool the model asked for). Tool messages found: %s"
        % (req_index + 1, call_id, found or "none"))


def find_tool_schema(ctx, req_index, name):
    body = ctx.request(req_index)["body"]
    tools = body.get("tools")
    if not tools:
        raise CheckFailed("Request #%d has no \"tools\" list, so the model does not know any tools exist." % (req_index + 1))
    names = []
    for t in tools:
        fn = (t or {}).get("function") or {}
        names.append(fn.get("name"))
        if fn.get("name") == name:
            if t.get("type") != "function":
                raise CheckFailed("Tool \"%s\" must have \"type\": \"function\"." % name)
            return fn
    raise CheckFailed("No tool named \"%s\" in the \"tools\" list. Tools found: %s" % (name, names))


def check_param(fn, param):
    params = fn.get("parameters") or {}
    if params.get("type") != "object":
        raise CheckFailed("Tool \"%s\": \"parameters\" must be a JSON Schema with \"type\": \"object\"." % fn.get("name"))
    props = params.get("properties") or {}
    if param not in props:
        raise CheckFailed("Tool \"%s\": parameters.properties must include \"%s\". Found: %s"
                          % (fn.get("name"), param, list(props)))
    if param not in (params.get("required") or []):
        raise CheckFailed("Tool \"%s\": \"%s\" should be listed in parameters.required." % (fn.get("name"), param))


def system_text(ctx, req_index):
    msgs = ctx.messages(req_index)
    return "\n".join(text_of(m.get("content")) for m in msgs if m.get("role") == "system")


def all_text(ctx, req_index):
    return json.dumps(ctx.messages(req_index), ensure_ascii=False)


# ---------------------------------------------------------------------------
# Loading harness.json
# ---------------------------------------------------------------------------

def load_command():
    cfg_path = os.path.join(ROOT, "harness.json")
    if not os.path.exists(cfg_path):
        print("ERROR: harness.json not found in the repository root.\n"
              "Copy harness.example.json to harness.json and set \"command\" to how your harness starts, e.g.\n"
              '  {"command": ["python", "harness/main.py"]}\n'
              '  {"command": ["node", "harness/index.js"]}')
        sys.exit(2)
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    except ValueError as e:
        print("ERROR: harness.json is not valid JSON: %s" % e)
        sys.exit(2)
    cmd = cfg.get("command")
    if isinstance(cmd, str):
        cmd = shlex.split(cmd, posix=(os.name != "nt"))
    if not cmd or not isinstance(cmd, list):
        print("ERROR: harness.json must contain a \"command\" list, e.g. {\"command\": [\"python\", \"harness/main.py\"]}")
        sys.exit(2)
    # Make file paths absolute, because your harness runs inside a temporary folder.
    resolved = []
    for part in cmd:
        candidate = os.path.join(ROOT, part)
        resolved.append(os.path.abspath(candidate) if os.path.exists(candidate) else part)
    return resolved


