# Phase 3: Write, run, stay safe

Time: about 1 hour. Tests: `python tests/run.py 3`

## What you will build

Your agent will be able to change things: create files, change files and run commands. This is
what turns a chatbot into a coding assistant. Because it can now change things on your computer,
it will ask you before it does.

```
$ python harness/main.py -p "Create calc.py with an add function, plus a test file, then run the tests"
  -> write_file({"path": "calc.py", ...})
Allow write_file to calc.py (54 characters)? [y/N] y
  -> write_file({"path": "test_calc.py", ...})
Allow write_file to test_calc.py (180 characters)? [y/N] y
  -> run_command({"command": "python -m unittest test_calc.py"})
Allow run_command: python -m unittest test_calc.py ? [y/N] y
I created calc.py and test_calc.py. All 3 tests pass.
```

## What you will learn

- How to build two new tools: `write_file` and `run_command`
- How to shape a tool's output so the model can use it: errors, exit codes, length limits, time limits
- How to ask the user for permission before a risky action

---

## How it works

### Two new tools

| Tool | Arguments | What it does | What it returns |
|---|---|---|---|
| `write_file` | `path`, `content` | Creates the file, or replaces it if it exists, with exactly `content`. Creates missing folders. | A short confirmation, such as `Wrote 54 characters to calc.py` |
| `run_command` | `command` | Runs the command in a shell, inside the project folder | The exit code and the output |

With `read_file`, `write_file` and `run_command`, the model can work the way a developer does in a
terminal. It writes code, runs it, reads the error, fixes the code, and runs it again. Most of the
useful work a coding assistant does comes from repeating this cycle.

### What `run_command` should return

The model only knows what you put in the tool result. This is a useful result:

```
exit code: 1
Traceback (most recent call last):
  File "test_calc.py", line 5, in test_add
    self.assertEqual(add(2, 2), 5)
AssertionError: 4 != 5
```

- **Include stderr.** Error messages are usually written to stderr, and they are exactly what the
  model needs to fix a problem.
- **Include the exit code.** It tells the model whether the command worked (0) or failed (any
  other number).
- **Limit the length.** If the output is longer than about 10,000 characters, cut it and add a
  note such as `[output truncated]`. The tool result is sent to the model with every later
  request, so a command that prints millions of characters would fill the context window and use
  up your token limit.
- **Limit the time.** Some commands never end on their own, for example `python server.py`. Stop
  the command after `LLM_COMMAND_TIMEOUT` seconds (30 if the variable isn't set) and return
  `Error: command timed out after 30 seconds`.

### Asking for permission

Your program is about to run commands that an AI wrote, on your own laptop. Models make mistakes.
One might delete the wrong folder or overwrite your work. That is why every real coding assistant
asks before risky actions. Your version will be simple:

| Tool | Risk | Rule |
|---|---|---|
| `read_file` | Cannot change anything | Always allowed |
| `write_file` | Can overwrite your files | Ask first |
| `run_command` | Can do anything a command can do | Ask first |

To ask, print what is about to happen, read one line from stdin, and go ahead only if the answer
is `y` or `yes`. Any other answer means no. EOF also means no: if there is no one to answer, the
safe choice is to refuse.

When the user says no, the agent keeps going. The tool returns a result such as
`Denied: the user did not allow this command.` The model reads it and can change its plan, for
example by showing you the code instead of running it.

The `--yes` flag skips all the questions and allows everything. The tests need it, and real
coding assistants have a similar option. Only use it in a practice folder.

```
     the model asks for write_file or run_command
                    │
            was --yes given? ──yes──► run the tool
                    │ no
          ask "Allow ...? [y/N]"
                    │
          answer is y or yes? ──yes──► run the tool ──► result
                    │ no, or EOF
                    ▼
     result = "Denied: the user did not allow this"
                    │
                    ▼
       either way, the result is sent back to the model
```

---

## Your tasks

### Task 1: `write_file`

Add the tool description and write the function. Create any missing folders in the path. Return
a short confirmation.

### Task 2: `run_command`

Run the command in a shell, in the current folder. Capture both stdout and stderr, and return
them together with the exit code. Cut the result to about 10,000 characters. Stop the command
after the number of seconds in `LLM_COMMAND_TIMEOUT`.

### Task 3: Permission questions

Write an `ask_permission(question)` function and call it at the start of `write_file` and
`run_command`. If `--yes` was given, it returns yes without asking. At EOF it returns no. When
permission is refused, the tool's result must contain the word `denied`.

### Task 4: Update the system prompt

Tell the model about the new tools and how you want it to use them. For example:

```
- To change a file, write its complete new content with write_file.
- After you write code, run it or its tests with run_command to check that it works.
- Commands run in <working directory> on <operating system>. Use commands that work there.
```

### Pseudocode

```
function ask_permission(question):
    if --yes was given:
        return true
    print question + " [y/N] "
    answer = read one line from stdin
    if there is no more input (EOF):
        return false
    return true if answer, trimmed and in lowercase, is "y" or "yes"

function write_file(path, content):
    if not ask_permission("Allow write_file to " + path + "?"):
        return "Denied: the user did not allow this write."
    create the folders in path if they don't exist
    write content to the file at path
    return "Wrote " + length of content + " characters to " + path

function run_command(command):
    if not ask_permission("Allow run_command: " + command + " ?"):
        return "Denied: the user did not allow this command."
    run command in a shell, in the current folder, capturing stdout and stderr
    wait at most TIMEOUT seconds
    if it is still running:
        stop it
        return "Error: command timed out after " + TIMEOUT + " seconds"
    output = "exit code: " + exit code + "\n" + stdout + stderr
    return truncate(output, 10000)

function truncate(text, limit):
    if length of text <= limit:
        return text
    return the first limit characters of text + "\n[output truncated: N more characters]"
```

### Language notes

**Python**

- Folders: `os.makedirs(os.path.dirname(path), exist_ok=True)`. Skip this when
  `os.path.dirname(path)` is empty, which happens when the file is in the current folder.
- Commands:
  `subprocess.run(command, shell=True, capture_output=True, text=True, timeout=TIMEOUT)`. The
  result has `.returncode`, `.stdout` and `.stderr`. If the time limit is reached, it raises
  `subprocess.TimeoutExpired`.
- Permission questions: use `input()`, just like in chat mode. Treat `EOFError` as "no".
- A rare problem on macOS and Linux: if a command starts other programs of its own, the time limit
  may not stop them, and your program keeps waiting. If the timeout test hangs, start the command
  with `subprocess.Popen(..., start_new_session=True)` and stop it with
  `os.killpg(proc.pid, signal.SIGKILL)`. Use the simple `subprocess.run` first.

**JavaScript**

- Folders: `fs.mkdirSync(path.dirname(p), { recursive: true })`.
- Commands: `child_process.exec(command, { timeout: ms, maxBuffer: 10 * 1024 * 1024 }, (err, stdout, stderr) => { ... })`.
  Wrap it in a `Promise` so you can `await` it. When the command fails, `err.code` is usually the
  exit code; when it was stopped by the timeout, `err.killed` is `true`. Be careful: `err.code` can
  also be `null` (the command was stopped) or a text code such as `ERR_CHILD_PROCESS_STDIO_MAXBUFFER`
  (the output was too long), so don't assume it is always a number.
- `exec` is fine for the tests, but it has two weak points. On a timeout it stops only the shell,
  so programs started by the command can keep running in the background. And it leaves the
  command's input open, so a command that waits for input hangs until the timeout. A sturdier
  version uses `spawn(command, { shell: true, detached: true, stdio: ["ignore", "pipe", "pipe"] })`,
  collects the `data` events of `child.stdout` and `child.stderr` yourself, and on timeout stops the
  whole group with `process.kill(-child.pid, "SIGKILL")` (macOS and Linux; on Windows use
  `child.kill()`). Start with `exec`, and improve it if you have time.
- Permission questions: use the same `readLine()` function as in chat mode (Phase 2). A second
  `readline` interface will lose lines.

---

## Check your work

### Run the tests

```bash
python tests/run.py 3
python tests/run.py all     # all phases so far
```

| Test | What it checks |
|---|---|
| advertises write_file(path, content) and run_command(command) | The tool descriptions |
| write_file creates the file (and missing folders), and overwrites an existing file | Task 1 |
| run_command returns output, runs in the project folder, includes stderr and the exit code | Task 2 |
| run_command times out long-running commands, and truncates huge output | Task 2 limits |
| answering 'n' denies, 'y' allows, end of input counts as 'no' | Task 3 |
| read_file does NOT ask for permission | The rules table |
| permission prompts work in chat mode too | The answer is read from the next line of stdin |

### Try it with a real model

Always use a separate practice folder for this:

```bash
mkdir ~/agent-test
cd ~/agent-test
python <path-to-this-repo>/harness/main.py
```

Then try:

```
> Create a Python file calc.py with add, subtract, multiply and divide, plus unit tests. Then run the tests.
> Now make divide raise a clear error for division by zero, add a test for it, and run all the tests again.
```

Watch the model write code, run it, read the result and fix problems. Also try answering `n` to
one of the questions, and see how the model reacts.

Then give it the practice project, which has a few bugs:

```bash
cp -r examples/playground ~/playground
cd ~/playground
python <path-to-this-repo>/harness/main.py -p "Run the tests, find the bugs, fix them, and run the tests again."
```

## Common problems

| What you see | What is probably wrong |
|---|---|
| The permission question doesn't appear | The question is printed without a newline, so it waits in a buffer. Python: `print(question, end="", flush=True)`. JavaScript: `process.stdout.write(question)`. |
| The model uses Linux commands such as `ls` on Windows | The system prompt doesn't say which operating system it is. |
| The model writes the same file again and again | `write_file` returns nothing useful. Return a confirmation. |
| The model loses code when it changes a file | `write_file` replaces the whole file, and the model forgot part of it. An optional improvement: an `edit_file(path, old_text, new_text)` tool that replaces one exact piece of text, and fails if `old_text` is not found exactly once. Real coding assistants edit files this way. |

## Be ready to explain

1. Why does `run_command` return stderr and the exit code, and not only stdout?
2. Why do you cut long output? What would happen to your later requests if a command printed a million lines?
3. Which tools ask for permission, and which don't? Why?
4. When the user answers "no", why do you send "denied" back to the model instead of stopping?
5. What could go wrong if your program had no permission questions at all? Give a real example.
6. Why is there a time limit on commands? Name a command that would never finish without it.

Next: [Phase 4: Skills](phase-4.md)
