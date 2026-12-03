"""
All test cases, grouped by phase.

Each test:
  1. creates files in a fresh temporary project folder (ctx.files),
  2. runs your harness against a scripted fake LLM (ctx.run),
  3. checks the output, the files on disk and the JSON requests you sent.

Reading a failing test here is a great way to understand exactly what is expected.
The contract these tests rely on is described in docs/contract.md.
"""

import json
import os
import re
import sys

from framework import (CheckFailed, all_text, case, check_param, find_tool_schema,
                       system_text, text_of, tool_messages, tool_result_for)
from mock_server import error, text, tool_calls

PY = '"%s"' % sys.executable  # a Python interpreter path, quoted for the shell


def lower(s):
    return (s or "").lower()


# ===========================================================================
# PHASE 0 - Talk to the LLM
# ===========================================================================

@case(0, "sends a POST to <LLM_BASE_URL>/chat/completions")
def _(ctx):
    ctx.run(["-p", "Say hello"], [text("Hello from the mock! MOCK-REPLY-0")])
    ctx.check(len(ctx.requests) >= 1,
              "Your harness never sent a valid request to <LLM_BASE_URL>/chat/completions." + ctx._bad_request_hint())


@case(0, "sends the API key as 'Authorization: Bearer <key>'")
def _(ctx):
    ctx.run(["-p", "Say hello"], [text("MOCK-REPLY-0")])
    auth = ctx.request(0)["headers"].get("authorization")
    ctx.check(auth == "Bearer test-key-123",
              "Expected header Authorization: \"Bearer test-key-123\" (read the key from LLM_API_KEY). Got: %r" % auth)


@case(0, "sends the model name from LLM_MODEL")
def _(ctx):
    ctx.run(["-p", "Say hello"], [text("MOCK-REPLY-0")])
    model = ctx.request(0)["body"].get("model")
    ctx.check(model == "mock-model", "Expected \"model\": \"mock-model\" (read it from LLM_MODEL). Got: %r" % model)


@case(0, "sends the -p prompt as a user message")
def _(ctx):
    ctx.run(["-p", "What is 2+2? PROMPT-MARK-7"], [text("4")])
    msgs = ctx.messages(0)
    users = [m for m in msgs if m.get("role") == "user"]
    ctx.check(users, "No message with role \"user\" in the request.")
    ctx.check(any("PROMPT-MARK-7" in text_of(m.get("content")) for m in users),
              "The text given with -p should be sent as the content of a \"user\" message.")


@case(0, "prints the model's reply and exits with code 0")
def _(ctx):
    ctx.run(["-p", "Say hello"], [text("Hello from the mock! MOCK-REPLY-0")])
    ctx.finished()
    ctx.check("MOCK-REPLY-0" in ctx.stdout,
              "The model's reply (choices[0].message.content) should be printed to stdout.")


@case(0, "handles a 401 (bad API key) with a friendly error")
def _(ctx):
    ctx.run(["-p", "Say hello"], [error(401, "Invalid API Key")])
    ctx.finished(expect_success=False)
    ctx.check(ctx.returncode != 0, "When the API returns an error, exit with a non-zero exit code.")
    ctx.check("401" in ctx.output or "invalid api key" in lower(ctx.output),
              "Print an error that mentions the status code (401) or the server's error message.")


@case(0, "handles a 429 (rate limit): retry briefly or exit with a clear error")
def _(ctx):
    ctx.run(["-p", "Say hello"], [error(429, "Rate limit reached"), text("RECOVERED-OK")], timeout=30)
    ctx.finished(expect_success=False)
    recovered = "RECOVERED-OK" in ctx.stdout and ctx.returncode == 0
    reported = ctx.returncode != 0 and ("429" in ctx.output or "rate limit" in lower(ctx.output))
    ctx.check(recovered or reported,
              "On HTTP 429 either retry (and print the reply that follows) or exit non-zero "
              "with a message mentioning 429 / rate limit.")


@case(0, "handles an unreachable server without crashing")
def _(ctx):
    ctx.run(["-p", "Say hello"], [], base_url="http://127.0.0.1:9/v1", timeout=30)
    ctx.finished(expect_success=False)
    ctx.check(ctx.returncode != 0, "If the server cannot be reached, exit with a non-zero exit code.")


# ===========================================================================
# PHASE 1 - Tools: advertise and execute (read_file)
# ===========================================================================

@case(1, "advertises a read_file tool with a valid JSON Schema")
def _(ctx):
    ctx.run(["-p", "hi"], [text("ok")])
    fn = find_tool_schema(ctx, 0, "read_file")
    ctx.check((fn.get("description") or "").strip(),
              "Tool \"read_file\" needs a \"description\" - it is how the model knows when to use it.")
    check_param(fn, "path")


def _read_scenario(ctx):
    ctx.files({"notes.txt": "The secret word is PINEAPPLE-42.\n"})
    ctx.run(["-p", "What is the secret word in notes.txt?"], [
        tool_calls(("read_file", {"path": "notes.txt"}, "call_abc123")),
        text("FINAL: the secret word is PINEAPPLE-42"),
    ])


@case(1, "after a tool call, sends a second request to the model")
def _(ctx):
    _read_scenario(ctx)
    ctx.check(len(ctx.requests) >= 2,
              "The model asked to call read_file, but your harness did not send a second request "
              "with the tool's result. (Requests sent: %d)" % len(ctx.requests))


@case(1, "echoes the assistant's tool_calls message back in the history")
def _(ctx):
    _read_scenario(ctx)
    msgs = ctx.messages(1)
    assistants = [m for m in msgs if m.get("role") == "assistant" and m.get("tool_calls")]
    ctx.check(assistants,
              "Request #2 must include the assistant message that contained \"tool_calls\" "
              "(append the model's message to your history exactly as you received it).")
    ids = [tc.get("id") for tc in assistants[-1]["tool_calls"]]
    ctx.check("call_abc123" in ids, "The assistant tool_calls message should keep the original id \"call_abc123\". Found: %s" % ids)
    for tc in assistants[-1]["tool_calls"]:
        args = (tc.get("function") or {}).get("arguments")
        ctx.check(isinstance(args, str),
                  "tool_calls[].function.arguments must stay a JSON *string* when you send it back "
                  "(you sent %s). Keep the original message, or json.dumps / JSON.stringify it again." % type(args).__name__)


@case(1, "sends the file contents back as a 'tool' message with the matching tool_call_id")
def _(ctx):
    _read_scenario(ctx)
    result = tool_result_for(ctx, 1, "call_abc123")
    ctx.check("PINEAPPLE-42" in result,
              "The tool message should contain the contents of notes.txt. Got: %r" % result[:200])
    msgs = ctx.messages(1)
    roles = [m.get("role") for m in msgs]
    a = max(i for i, m in enumerate(msgs) if m.get("role") == "assistant" and m.get("tool_calls"))
    t = max(i for i, m in enumerate(msgs) if m.get("role") == "tool")
    ctx.check(a < t, "The tool message must come AFTER the assistant tool_calls message. Order was: %s" % roles)


@case(1, "prints the model's final answer")
def _(ctx):
    _read_scenario(ctx)
    ctx.finished()
    ctx.check("FINAL: the secret word is PINEAPPLE-42" in ctx.stdout,
              "After the tool round trip, print the model's final text answer to stdout.")


# ===========================================================================
# PHASE 2 - The agent loop, chat mode and slash commands
# ===========================================================================

@case(2, "loops through several tool calls in a row")
def _(ctx):
    ctx.files({"a.txt": "ALPHA-1\n", "b.txt": "BRAVO-2\n"})
    ctx.run(["-p", "Read a.txt, then b.txt"], [
        tool_calls(("read_file", {"path": "a.txt"}, "call_a")),
        tool_calls(("read_file", {"path": "b.txt"}, "call_b")),
        text("FINAL-CHAIN"),
    ])
    ctx.finished()
    ctx.check(len(ctx.requests) == 3,
              "Expected 3 requests (tool call -> tool call -> final answer), got %d. "
              "Keep looping while the model keeps asking for tools." % len(ctx.requests))
    ctx.check("ALPHA-1" in tool_result_for(ctx, 2, "call_a"), "Request #3 should still contain the first tool result.")
    ctx.check("BRAVO-2" in tool_result_for(ctx, 2, "call_b"), "Request #3 should contain the second tool result.")
    ctx.check("FINAL-CHAIN" in ctx.stdout, "Print the final answer.")


@case(2, "handles several tool calls in ONE response")
def _(ctx):
    ctx.files({"a.txt": "ALPHA-1\n", "b.txt": "BRAVO-2\n"})
    ctx.run(["-p", "Read both files"], [
        tool_calls(("read_file", {"path": "a.txt"}, "call_1"), ("read_file", {"path": "b.txt"}, "call_2")),
        text("FINAL-PARALLEL"),
    ])
    ctx.finished()
    ctx.check("ALPHA-1" in tool_result_for(ctx, 1, "call_1"), "Missing/incorrect result for call_1.")
    ctx.check("BRAVO-2" in tool_result_for(ctx, 1, "call_2"), "Missing/incorrect result for call_2.")
    msgs = ctx.messages(1)
    assistant_calls = [m for m in msgs if m.get("role") == "assistant" and m.get("tool_calls")]
    ctx.check(len(assistant_calls) == 1 and len(assistant_calls[0]["tool_calls"]) == 2,
              "Both tool calls should stay together in ONE assistant message, followed by one tool message per call.")


@case(2, "a failing tool sends an error back to the model instead of crashing")
def _(ctx):
    ctx.run(["-p", "Read missing.txt"], [
        tool_calls(("read_file", {"path": "missing.txt"}, "call_missing")),
        text("FINAL-RECOVERED"),
    ])
    ctx.finished()
    result = lower(tool_result_for(ctx, 1, "call_missing"))
    ctx.check(any(w in result for w in ("error", "not found", "no such", "does not exist", "doesn't exist", "enoent")),
              "When a tool fails, send an error message as the tool result (e.g. \"Error: file not found\"). Got: %r" % result[:200])
    ctx.check("FINAL-RECOVERED" in ctx.stdout, "After a tool error the loop should continue and print the final answer.")


@case(2, "an unknown tool name is reported back to the model")
def _(ctx):
    ctx.run(["-p", "Do it"], [
        tool_calls(("fly_to_the_moon", {"speed": 9000}, "call_moon")),
        text("FINAL-UNKNOWN-OK"),
    ])
    ctx.finished()
    result = lower(tool_result_for(ctx, 1, "call_moon"))
    ctx.check("unknown" in result or "error" in result or "not found" in result or "no such" in result,
              "If the model calls a tool you don't have, reply with an error tool result. Got: %r" % result[:200])


@case(2, "stops after a maximum number of steps (no infinite loops)")
def _(ctx):
    ctx.files({"notes.txt": "loop\n"})
    counter = {"n": 0}

    def forever(body, index):
        counter["n"] += 1
        return tool_calls(("read_file", {"path": "notes.txt"}, "call_loop_%d" % counter["n"]))

    ctx.run(["-p", "Loop forever"], [forever], repeat_last=True, timeout=40)
    ctx.finished(expect_success=False)
    ctx.check(len(ctx.requests) <= 50,
              "The model kept asking for tools and your harness sent %d requests. Add a MAX_STEPS limit (e.g. 20)." % len(ctx.requests))


@case(2, "sends a system prompt as the first message")
def _(ctx):
    ctx.run(["-p", "hi"], [text("ok")])
    msgs = ctx.messages(0)
    ctx.check(msgs and msgs[0].get("role") == "system" and text_of(msgs[0].get("content")).strip(),
              "The first message should be a non-empty \"system\" message describing who the assistant is and how to behave.")


@case(2, "chat mode: remembers earlier turns")
def _(ctx):
    ctx.run([], [text("Nice to meet you, Zoya! MEM-1"), text("Your name is Zoya. MEM-2")],
            stdin="My name is Zoya\nWhat is my name?\n/exit\n")
    ctx.finished()
    ctx.check(len(ctx.requests) == 2, "Expected 2 requests (one per user line), got %d." % len(ctx.requests))
    msgs = ctx.messages(1)
    flat = [(m.get("role"), text_of(m.get("content"))) for m in msgs]
    roles_texts = " | ".join("%s:%s" % (r, t[:30]) for r, t in flat)
    idx_user1 = next((i for i, (r, t) in enumerate(flat) if r == "user" and "My name is Zoya" in t), None)
    idx_asst1 = next((i for i, (r, t) in enumerate(flat) if r == "assistant" and "MEM-1" in t), None)
    idx_user2 = next((i for i, (r, t) in enumerate(flat) if r == "user" and "What is my name?" in t), None)
    ctx.check(None not in (idx_user1, idx_asst1, idx_user2) and idx_user1 < idx_asst1 < idx_user2,
              "Request #2 must contain the whole conversation in order: user (turn 1), assistant reply, user (turn 2). "
              "Got: %s" % roles_texts)
    ctx.check("MEM-2" in ctx.stdout, "Print each reply.")


@case(2, "chat mode: tools work inside chat too")
def _(ctx):
    ctx.files({"notes.txt": "CHAT-TOOL-SECRET\n"})
    ctx.run([], [
        tool_calls(("read_file", {"path": "notes.txt"}, "call_chat")),
        text("FINAL-CHAT-TOOL"),
    ], stdin="what is in notes.txt?\n/exit\n")
    ctx.finished()
    ctx.check("CHAT-TOOL-SECRET" in tool_result_for(ctx, 1, "call_chat"), "Tool result missing in chat mode.")
    ctx.check("FINAL-CHAT-TOOL" in ctx.stdout, "Print the final answer in chat mode.")


@case(2, "chat mode: /exit quits without calling the model")
def _(ctx):
    ctx.run([], [text("should not be used")], stdin="/exit\nHello?\n", timeout=15)
    ctx.finished()
    ctx.check(len(ctx.requests) == 0, "/exit should quit immediately - no request to the model.")


@case(2, "chat mode: exits cleanly at end of input (EOF)")
def _(ctx):
    ctx.run([], [text("hi there")], stdin="hello\n", timeout=15)
    ctx.finished()
    ctx.check(len(ctx.requests) == 1,
              "Expected exactly 1 request. When input ends (EOF / Ctrl+D) your loop should stop, not repeat. Got %d." % len(ctx.requests))


@case(2, "chat mode: /clear forgets the conversation")
def _(ctx):
    ctx.run([], [text("Got it."), text("I don't know.")],
            stdin="Remember the word BANANA-77\n/clear\nWhat word did I say?\n/exit\n")
    ctx.finished()
    ctx.check(len(ctx.requests) == 2, "Expected 2 requests (/clear itself must not call the model), got %d." % len(ctx.requests))
    ctx.check("BANANA-77" not in all_text(ctx, 1), "After /clear, the old messages must not be sent again.")
    msgs = ctx.messages(1)
    ctx.check(msgs[0].get("role") == "system", "After /clear, keep the system prompt.")


@case(2, "chat mode: /help lists the commands without calling the model")
def _(ctx):
    ctx.run([], [text("should not be used")], stdin="/help\n/exit\n", timeout=15)
    ctx.finished()
    ctx.check(len(ctx.requests) == 0, "/help should not call the model.")
    ctx.check("/clear" in ctx.stdout and "/exit" in ctx.stdout, "/help should print the available commands (/help, /clear, /exit).")


# ===========================================================================
# PHASE 3 - write_file + run_command, with permissions
# ===========================================================================

@case(3, "advertises write_file(path, content) and run_command(command)")
def _(ctx):
    ctx.run(["--yes", "-p", "hi"], [text("ok")])
    check_param(find_tool_schema(ctx, 0, "write_file"), "path")
    check_param(find_tool_schema(ctx, 0, "write_file"), "content")
    check_param(find_tool_schema(ctx, 0, "run_command"), "command")
    find_tool_schema(ctx, 0, "read_file")


@case(3, "write_file creates the file (and missing folders) with --yes")
def _(ctx):
    content = "Hello, harness!\nLine 2\n"
    ctx.run(["--yes", "-p", "Write a file"], [
        tool_calls(("write_file", {"path": "out/sub/hello.txt", "content": content}, "call_w")),
        text("FINAL-WRITE"),
    ])
    ctx.finished()
    p = ctx.path("out/sub/hello.txt")
    ctx.check(os.path.exists(p), "out/sub/hello.txt was not created (create parent folders if they are missing).")
    with open(p, encoding="utf-8") as f:
        got = f.read()
    ctx.check(got == content, "File content should be exactly %r, got %r" % (content, got))
    ctx.check(tool_result_for(ctx, 1, "call_w").strip(), "Send a short confirmation as the tool result (e.g. \"Wrote 23 bytes\").")


@case(3, "write_file overwrites an existing file")
def _(ctx):
    ctx.files({"app.txt": "OLD\n"})
    ctx.run(["--yes", "-p", "Rewrite"], [
        tool_calls(("write_file", {"path": "app.txt", "content": "NEW\n"}, "call_w")),
        text("done"),
    ])
    ctx.finished()
    with open(ctx.path("app.txt"), encoding="utf-8") as f:
        ctx.check(f.read() == "NEW\n", "write_file should replace the whole file content.")


@case(3, "run_command runs a shell command and returns its output")
def _(ctx):
    ctx.run(["--yes", "-p", "Run echo"], [
        tool_calls(("run_command", {"command": "echo HARNESS-ECHO-77"}, "call_r")),
        text("FINAL-RUN"),
    ])
    ctx.finished()
    ctx.check("HARNESS-ECHO-77" in tool_result_for(ctx, 1, "call_r"), "The command's stdout should be in the tool result.")
    ctx.check("FINAL-RUN" in ctx.stdout, "Print the final answer.")


@case(3, "run_command runs inside the project folder (current directory)")
def _(ctx):
    ctx.files({"marker-file-xyz.txt": "x"})
    cmd = PY + " -c \"import os; print(sorted(os.listdir('.')))\""
    ctx.run(["--yes", "-p", "List"], [tool_calls(("run_command", {"command": cmd}, "call_ls")), text("done")])
    ctx.finished()
    ctx.check("marker-file-xyz.txt" in tool_result_for(ctx, 1, "call_ls"),
              "Commands should run in the folder where the harness was started.")


@case(3, "run_command includes stderr and the exit code")
def _(ctx):
    cmd = PY + " -c \"import sys; sys.stderr.write('STDERR-MARK-5'); sys.exit(3)\""
    ctx.run(["--yes", "-p", "Run"], [tool_calls(("run_command", {"command": cmd}, "call_e")), text("done")])
    ctx.finished()
    result = tool_result_for(ctx, 1, "call_e")
    ctx.check("STDERR-MARK-5" in result, "Include stderr in the tool result (errors are what the model needs most!). Got: %r" % result[:300])
    ctx.check(re.search(r"\b3\b", result), "Include the exit code (3) in the tool result. Got: %r" % result[:300])


@case(3, "run_command times out long-running commands")
def _(ctx):
    cmd = PY + " -c \"import time; time.sleep(30)\""
    ctx.run(["--yes", "-p", "Run slow"], [tool_calls(("run_command", {"command": cmd}, "call_slow")), text("FINAL-AFTER-TIMEOUT")],
            env={"LLM_COMMAND_TIMEOUT": "2"}, timeout=20)
    ctx.finished()
    result = lower(tool_result_for(ctx, 1, "call_slow"))
    ctx.check("timed out" in result or "timeout" in result,
              "Kill commands that run longer than LLM_COMMAND_TIMEOUT seconds and say so in the result. Got: %r" % result[:200])
    ctx.check(ctx.elapsed < 15, "The command should have been stopped after ~2 seconds (took %.1fs)." % ctx.elapsed)


@case(3, "run_command truncates huge output")
def _(ctx):
    cmd = PY + " -c \"print('x' * 200000)\""
    ctx.run(["--yes", "-p", "Run big"], [tool_calls(("run_command", {"command": cmd}, "call_big")), text("done")])
    ctx.finished()
    result = tool_result_for(ctx, 1, "call_big")
    ctx.check(len(result) <= 20000,
              "A tool result of %d characters is too big - it wastes the context window. Truncate to ~10,000 characters "
              "and add a note like \"[output truncated]\"." % len(result))


@case(3, "asks permission before write_file - answering 'n' denies it")
def _(ctx):
    ctx.run(["-p", "Write secret"], [
        tool_calls(("write_file", {"path": "secret.txt", "content": "x"}, "call_deny")),
        text("FINAL-DENIED"),
    ], stdin="n\n")
    ctx.finished()
    ctx.check(not os.path.exists(ctx.path("secret.txt")), "The user answered 'n' but the file was written anyway!")
    ctx.check("denied" in lower(tool_result_for(ctx, 1, "call_deny")),
              "Tell the model the user denied it: the tool result should contain the word \"denied\".")
    ctx.check("FINAL-DENIED" in ctx.stdout, "The loop should continue after a denial and print the final answer.")


@case(3, "asks permission before write_file - answering 'y' allows it")
def _(ctx):
    ctx.run(["-p", "Write ok"], [
        tool_calls(("write_file", {"path": "allowed.txt", "content": "yes\n"}, "call_ok")),
        text("done"),
    ], stdin="y\n")
    ctx.finished()
    ctx.check(os.path.exists(ctx.path("allowed.txt")), "The user answered 'y' but the file was not written.")


@case(3, "asks permission before run_command - answering 'n' denies it")
def _(ctx):
    ctx.run(["-p", "Run it"], [
        tool_calls(("run_command", {"command": "echo hi > pwned.txt"}, "call_rd")),
        text("done"),
    ], stdin="n\n")
    ctx.finished()
    ctx.check(not os.path.exists(ctx.path("pwned.txt")), "The user answered 'n' but the command ran anyway!")
    ctx.check("denied" in lower(tool_result_for(ctx, 1, "call_rd")), "The tool result should contain the word \"denied\".")


@case(3, "no answer at all (end of input) counts as 'no'")
def _(ctx):
    ctx.run(["-p", "Write"], [
        tool_calls(("write_file", {"path": "eof.txt", "content": "x"}, "call_eof")),
        text("done"),
    ], stdin="", timeout=15)
    ctx.finished()
    ctx.check(not os.path.exists(ctx.path("eof.txt")), "With no input available the action must be denied, not approved.")


@case(3, "read_file does NOT ask for permission")
def _(ctx):
    ctx.files({"notes.txt": "READ-FREELY\n"})
    ctx.run(["-p", "Read"], [tool_calls(("read_file", {"path": "notes.txt"}, "call_rf")), text("done")], stdin="")
    ctx.finished()
    ctx.check("READ-FREELY" in tool_result_for(ctx, 1, "call_rf"), "Reading files is safe - it should not need approval.")


@case(3, "permission prompts work in chat mode too")
def _(ctx):
    ctx.run([], [
        tool_calls(("write_file", {"path": "chat.txt", "content": "x"}, "call_c")),
        text("done"),
    ], stdin="please write chat.txt\nn\n/exit\n")
    ctx.finished()
    ctx.check(not os.path.exists(ctx.path("chat.txt")), "In chat mode the 'n' answer was ignored.")
    ctx.check("denied" in lower(tool_result_for(ctx, 1, "call_c")), "The tool result should contain the word \"denied\".")


# ===========================================================================
# PHASE 4 - Skills
# ===========================================================================

SKILLS = {
    "skills/greet/SKILL.md": (
        "---\n"
        "name: greet\n"
        "description: Greets a person warmly by name. GREET-DESC-MARK\n"
        "---\n"
        "# Greeting skill\n"
        "SKILL-BODY-GREET: Write a warm, two-line greeting for $ARGUMENTS.\n"
    ),
    "skills/shout/SKILL.md": (
        "---\n"
        "name: shout\n"
        "description: Repeats the user's text in UPPERCASE. SHOUT-DESC-MARK\n"
        "---\n"
        "SKILL-BODY-SHOUT: Repeat the text after this skill in uppercase letters.\n"
    ),
    "skills/hello-script/SKILL.md": (
        "---\n"
        "name: hello-script\n"
        "description: Runs a bundled hello script. HELLO-DESC-MARK\n"
        "---\n"
        "SKILL-BODY-HELLO: run `python scripts/hello.py` from this skill's folder and report its output.\n"
    ),
    "skills/hello-script/scripts/hello.py": "print('HELLO-FROM-SCRIPT-9')\n",
}


@case(4, "advertises skill names + descriptions in the system prompt (not the full body)")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "hi"], [text("ok")])
    sys_txt = system_text(ctx, 0)
    for mark in ("greet", "GREET-DESC-MARK", "shout", "SHOUT-DESC-MARK", "hello-script", "HELLO-DESC-MARK"):
        ctx.check(mark in sys_txt, "The system prompt should list every skill's name and description. Missing: %r" % mark)
    ctx.check("SKILL-BODY-GREET" not in all_text(ctx, 0),
              "Only names + descriptions should be sent up front. The full SKILL.md body is loaded later, when the skill is used.")


@case(4, "works normally when there is no skills/ folder")
def _(ctx):
    ctx.run(["-p", "hi"], [text("NO-SKILLS-OK")])
    ctx.finished()
    ctx.check("NO-SKILLS-OK" in ctx.stdout, "The harness must still work when there are no skills.")


@case(4, "/skill-name loads the skill's instructions into the conversation")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "/greet"], [text("FINAL-GREET")])
    ctx.finished()
    msgs = ctx.messages(0)
    users = " ".join(text_of(m.get("content")) for m in msgs if m.get("role") == "user")
    ctx.check("SKILL-BODY-GREET" in users,
              "Typing /greet should send the body of skills/greet/SKILL.md to the model as a user message.")
    ctx.check("name: greet" not in users, "Strip the --- frontmatter --- block; send only the body.")
    ctx.check("FINAL-GREET" in ctx.stdout, "Print the model's answer.")


@case(4, "/skill-name arguments replace $ARGUMENTS")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "/greet Ada Lovelace"], [text("done")])
    users = " ".join(text_of(m.get("content")) for m in ctx.messages(0) if m.get("role") == "user")
    ctx.check("greeting for Ada Lovelace" in users, "\"$ARGUMENTS\" in the skill body should be replaced by \"Ada Lovelace\".")
    ctx.check("$ARGUMENTS" not in users, "The literal text $ARGUMENTS should not reach the model.")


@case(4, "/skill-name arguments are appended when there is no $ARGUMENTS")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "/shout hello there friend"], [text("done")])
    users = " ".join(text_of(m.get("content")) for m in ctx.messages(0) if m.get("role") == "user")
    ctx.check("SKILL-BODY-SHOUT" in users and "hello there friend" in users,
              "If the body has no $ARGUMENTS, append the arguments after the body (e.g. \"ARGUMENTS: hello there friend\").")


@case(4, "an unknown /command prints an error and does not call the model")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "/nosuchskill"], [text("should not be used")], timeout=15)
    ctx.finished(expect_success=False)
    ctx.check(len(ctx.requests) == 0, "Unknown slash commands should not be sent to the model.")
    ctx.check("unknown" in lower(ctx.output) or "not found" in lower(ctx.output),
              "Print a message like \"Unknown command: /nosuchskill\".")


@case(4, "/help also lists the available skills")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run([], [], stdin="/help\n/exit\n", timeout=15)
    ctx.finished()
    ctx.check("greet" in ctx.stdout and "shout" in ctx.stdout, "/help should list skills too (e.g. \"/greet - Greets a person...\").")


@case(4, "skills work in chat mode and keep the conversation")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run([], [text("Hello Bob! CHAT-SKILL-1"), text("CHAT-SKILL-2")], stdin="/greet Bob\nthanks\n/exit\n")
    ctx.finished()
    ctx.check(len(ctx.requests) == 2, "Expected 2 requests, got %d." % len(ctx.requests))
    ctx.check("SKILL-BODY-GREET" in all_text(ctx, 1), "The skill's instructions should stay in the history for the next turn.")


@case(4, "advertises a use_skill(name) tool")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "hi"], [text("ok")])
    check_param(find_tool_schema(ctx, 0, "use_skill"), "name")


@case(4, "the model can load a skill itself with use_skill")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "Please greet Grace"], [
        tool_calls(("use_skill", {"name": "greet"}, "call_skill")),
        text("FINAL-USE-SKILL"),
    ])
    ctx.finished()
    result = tool_result_for(ctx, 1, "call_skill")
    ctx.check("SKILL-BODY-GREET" in result, "use_skill should return the skill's instructions (the SKILL.md body).")
    ctx.check("FINAL-USE-SKILL" in ctx.stdout, "Print the final answer.")


@case(4, "use_skill tells the model where the skill's folder is")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "hello"], [tool_calls(("use_skill", {"name": "hello-script"}, "call_hs")), text("done")])
    result = tool_result_for(ctx, 1, "call_hs").replace("\\\\", "/").replace("\\", "/")
    ctx.check("skills/hello-script" in result,
              "Include the skill folder path (e.g. \"Skill folder: skills/hello-script\") so the model can run bundled scripts.")


@case(4, "use_skill with an unknown name returns an error")
def _(ctx):
    ctx.files(SKILLS)
    ctx.run(["-p", "x"], [tool_calls(("use_skill", {"name": "nope"}, "call_nope")), text("FINAL-NOPE")])
    ctx.finished()
    result = lower(tool_result_for(ctx, 1, "call_nope"))
    ctx.check("unknown" in result or "not found" in result or "error" in result or "no skill" in result,
              "Tell the model the skill does not exist (and ideally list the ones that do). Got: %r" % result[:200])


@case(4, "end-to-end: load a skill, then run its bundled script")
def _(ctx):
    ctx.files(SKILLS)
    cmd = PY + " skills/hello-script/scripts/hello.py"
    ctx.run(["--yes", "-p", "Use the hello-script skill"], [
        tool_calls(("use_skill", {"name": "hello-script"}, "call_1")),
        tool_calls(("run_command", {"command": cmd}, "call_2")),
        text("FINAL-E2E"),
    ])
    ctx.finished()
    ctx.check("HELLO-FROM-SCRIPT-9" in tool_result_for(ctx, 2, "call_2"), "The bundled script's output should come back as a tool result.")
    ctx.check("FINAL-E2E" in ctx.stdout, "Print the final answer.")


# ===========================================================================
# PHASE 5 - Stretch goals (optional)
# ===========================================================================

@case(5, "[subagent] advertises run_subagent(task)")
def _(ctx):
    ctx.run(["-p", "hi"], [text("ok")])
    check_param(find_tool_schema(ctx, 0, "run_subagent"), "task")


@case(5, "[subagent] runs the task in a FRESH conversation and returns only its final answer")
def _(ctx):
    ctx.run(["-p", "Parent task PARENT-MARK-1"], [
        tool_calls(("run_subagent", {"task": "Count the files SUB-MARK-2"}, "call_sub")),
        text("CHILD-RESULT-99"),   # answered to the subagent's own request
        text("FINAL-PARENT"),      # answered to the parent's next request
    ])
    ctx.finished()
    ctx.check(len(ctx.requests) == 3, "Expected 3 requests (parent, subagent, parent), got %d." % len(ctx.requests))
    child = all_text(ctx, 1)
    ctx.check("SUB-MARK-2" in child, "The subagent's first request should contain the task it was given.")
    ctx.check("PARENT-MARK-1" not in child, "The subagent must start with a fresh history - it should not see the parent's conversation.")
    ctx.check("CHILD-RESULT-99" in tool_result_for(ctx, 2, "call_sub"), "The subagent's final answer should be the tool result for run_subagent.")
    ctx.check("FINAL-PARENT" in ctx.stdout, "Print the parent's final answer.")


@case(5, "[subagent] the subagent cannot spawn more subagents")
def _(ctx):
    ctx.run(["-p", "Parent"], [
        tool_calls(("run_subagent", {"task": "sub task"}, "call_sub")),
        text("child done"),
        text("parent done"),
    ])
    tools = ctx.request(1)["body"].get("tools") or []
    names = [(t.get("function") or {}).get("name") for t in tools]
    ctx.check("run_subagent" not in names, "Don't give run_subagent to the subagent itself (avoids endless nesting).")


@case(5, "[AGENTS.md] project instructions are added to the system prompt")
def _(ctx):
    ctx.files({"AGENTS.md": "Always use 4 spaces for indentation. AGENTS-MD-MARK\n"})
    ctx.run(["-p", "hi"], [text("ok")])
    ctx.check("AGENTS-MD-MARK" in system_text(ctx, 0), "Read AGENTS.md from the project folder and include it in the system prompt.")


@case(5, "[compaction] long chats are compacted to stay under LLM_CONTEXT_LIMIT")
def _(ctx):
    lines = []
    for i in range(1, 9):
        lines.append(("MSG%d-START " % i) + ("lorem ipsum dolor " * 70) + ("MSG%d-END" % i))
    stdin = "\n".join(lines) + "\n/exit\n"
    ctx.run([], [], stdin=stdin, env={"LLM_CONTEXT_LIMIT": "1500"}, timeout=40)
    ctx.finished()
    ctx.check(len(ctx.requests) >= 8, "Every user line should still get a reply (got %d requests)." % len(ctx.requests))
    with_last = [i for i in range(len(ctx.requests)) if "MSG8-START" in all_text(ctx, i)]
    ctx.check(with_last, "The newest user message must always be sent to the model.")
    ctx.check(any("MSG1-START" not in all_text(ctx, i) for i in with_last),
              "With LLM_CONTEXT_LIMIT=1500 tokens, the oldest messages should have been summarised/removed "
              "by the time the 8th message is sent.")
