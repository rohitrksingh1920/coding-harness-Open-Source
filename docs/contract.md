# Contract: what the tests expect

You can organise your code however you like. The tests never look inside it. They only start your
program, give it input, and check what it does. For that to work, your program has to follow the
rules on this page.

You don't need to learn this page by heart. Each phase guide tells you which rules apply to that
phase. Come back here when you need the exact details.

---

## 1. How the tests start your program

The file `harness.json` in the repository root contains the command that starts your program:

```json
{ "command": ["python", "harness/main.py"] }
```

The tests run this command inside a new, empty temporary folder, not inside the repository. That
folder is the **working directory**. Your program should treat the working directory as the
user's project. When the model gives a file path like `notes.txt`, it means a file inside the
working directory.

## 2. Settings (environment variables)

| Variable | What it is | Phase |
|---|---|---|
| `LLM_BASE_URL` | The start of the API address, for example `https://api.groq.com/openai/v1`. Send requests to this address followed by `/chat/completions`. | 0 |
| `LLM_API_KEY` | The API key. Send it in the header `Authorization: Bearer <key>`. | 0 |
| `LLM_MODEL` | The model name. Send it as `"model"` in the request body. | 0 |
| `LLM_COMMAND_TIMEOUT` | How many seconds `run_command` waits before it stops a command. Default: `30`. | 3 |
| `LLM_CONTEXT_LIMIT` | Roughly how many tokens the history may reach before it is compacted. Default: your choice, for example `100000`. | 5 |

If your program reads a `.env` file, a variable that is already set must keep its value. Only use
the value from `.env` when the variable is not set yet.

## 3. The two ways to run your program

**One-shot mode:** `<command> -p "some prompt"`

Your program treats the prompt as one user message, works on it until the model gives its final
answer, prints that answer to stdout, and exits with code 0.

**Chat mode:** `<command>` with no `-p`

Your program reads stdin one line at a time. Each line that is not empty is a user message or a
slash command. The conversation history is kept from one line to the next. The program exits with
code 0 on `/exit` or when the input ends (EOF).

**The `--yes` flag** works in both modes. It answers "yes" to every permission question
(Phase 3). Flags can come in any order.

A slash command given with `-p`, such as `-p "/greet Ada"`, works exactly as if it were typed in
chat mode.

## 4. Output and errors

- Print the model's final answer to stdout.
- Logs, tool traces, token counts and prompts can go to stdout or stderr. The tests only check
  that the answer appears somewhere in the output.
- When the API returns an error (status 400 or higher), or the server can't be reached, print a
  clear message, including the status code when there is one, and exit with a code other than 0.
- Your program must never crash with a stack trace. The tests fail if they see
  `Traceback (most recent call last)` (Python) or a Node.js stack trace.
- On status 429 you may wait and try again a few times, as long as the total wait is 5 seconds or
  less.

## 5. The messages you send

- Every request is a `POST` with a JSON body that contains at least `"model"` and `"messages"`.
- From Phase 2 on, the first message is a system message (`"role": "system"`) that is not empty.
- When the model asks for tools, the next request must contain, in this order:
  1. the assistant message, with its `role`, `content` and `tool_calls` exactly as you received
     them. Don't copy other fields from the response. The `arguments` value must still be a string.
  2. one tool message per tool call:
     `{"role": "tool", "tool_call_id": "<the call's id>", "content": "<result as a string>"}`

## 6. Tools

Send your tool definitions in the `"tools"` list of the request. Each one looks like this:

```json
{
  "type": "function",
  "function": {
    "name": "read_file",
    "description": "...",
    "parameters": { "type": "object", "properties": { ... }, "required": [ ... ] }
  }
}
```

The tests call your tools by these exact names, with these exact argument names:

| Tool | Arguments (all strings) | What it returns | Asks permission | Phase |
|---|---|---|---|---|
| `read_file` | `path` | The text of the file | No | 1 |
| `write_file` | `path`, `content` | A short confirmation. Creates missing folders and replaces existing files. | Yes | 3 |
| `run_command` | `command` | The exit code, stdout and stderr, cut to about 10,000 characters. A "timed out" message if the command runs too long. | Yes | 3 |
| `use_skill` | `name` | The skill's folder path and the text of its `SKILL.md` | No | 4 |
| `run_subagent` (optional) | `task` | The subagent's final answer | No | 5 |

Rules for all tools:

- If a tool fails (the file doesn't exist, an argument is missing, and so on), it returns a result
  that contains the word `Error` and the reason. It must not crash your program.
- If the model asks for a tool that doesn't exist, return an error result in the same way.
- Long results are cut to about 10,000 characters, with a note saying they were cut. The tests
  check this for `run_command`. It is a good idea for every tool, because a large file read with
  `read_file` fills the context window just as quickly.
- The agent loop stops after a fixed number of steps, around 20. The tests fail if your program
  sends more than 50 requests for one task.

You can add more tools, such as `list_files` or `edit_file`. The tests ignore them.

## 7. Permission questions (Phase 3)

Before `write_file` or `run_command` does anything, your program asks the user and reads one line
from stdin:

- If the answer is `y` or `yes` (in any letter case), run the tool.
- If the answer is anything else, or there is no more input (EOF), don't run the tool. Return a
  tool result that contains the word `denied`.
- If `--yes` was given, don't ask. Run the tool.

In chat mode, the answer to a permission question is simply the next line of stdin.

## 8. Slash commands (Phases 2 and 4)

| Input | What happens | Sent to the model? |
|---|---|---|
| `/exit` | The program exits with code 0 | No |
| `/clear` | The history is reset to only the system message | No |
| `/help` | Prints the commands (`/help`, `/clear`, `/exit`) and the available skills | No |
| `/<skill name> [arguments]` | Loads that skill and sends it as a user message (Phase 4) | Yes |
| Any other `/word` | Prints `Unknown command: /word` | No |

## 9. Skills (Phase 4)

- Skills are stored in `skills/<folder>/SKILL.md`, inside the working directory.
- A `SKILL.md` file starts with a header between two `---` lines, followed by the instructions:
  ```
  ---
  name: greet
  description: Greets a person warmly by name.
  ---
  Instructions for the model... $ARGUMENTS ...
  ```
- The system message lists the `name` and `description` of every skill, but not the instructions.
- When a skill is loaded (with `/name arguments` or with `use_skill`), the text sent to the model
  contains the skill's folder path (for example `skills/greet`) and the instructions, without the
  header.
- `$ARGUMENTS` in the instructions is replaced by the arguments. If the instructions don't contain
  `$ARGUMENTS` but the user gave arguments, add them at the end, for example `ARGUMENTS: ...`.

## 10. Stretch goals (Phase 5, optional)

- `run_subagent(task)` starts a new agent loop with a fresh history: a system message plus the
  task as the only user message. It returns that loop's final answer. The subagent is not given
  the `run_subagent` tool.
- If the working directory contains `AGENTS.md`, its text is added to the system message.
- Compaction: when the estimated size of the history goes over `LLM_CONTEXT_LIMIT` tokens, older
  messages are replaced by a summary. The newest user message is always kept.
