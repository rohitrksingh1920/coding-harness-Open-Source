# Phase 5: Stretch goals (optional)

Tests: `python tests/run.py 5`. Each test name starts with the goal it belongs to: `[subagent]`,
`[AGENTS.md]` or `[compaction]`.

You now have a working coding assistant. The goals on this page bring it closer to real tools
such as Claude Code. They are optional, and you can do them in any order. If you only have time
for one, do subagents.

All three goals deal with the same problem: keeping the context window under control. Every
message stays in the history and is sent again with every request, so the history only ever
grows. Real coding assistants spend a lot of effort on keeping it small and useful.

---

## Goal A: Subagents (recommended)

### The idea

Some tasks need a lot of reading but produce a short answer. "Find where the password is checked
in this project" may take 15 `read_file` calls, but the answer is one line. If the main agent does
this work itself, the contents of all 15 files stay in its history for the rest of the session.
They cost tokens on every later request, and they can distract the model.

A **subagent** is a second agent with its own, empty history. The main agent gives it a task. The
subagent does the work with its own tool calls, and only its final answer comes back to the main
agent. Everything the subagent read along the way is thrown away.

```
main agent history:                         subagent history (temporary):
  system                                      system
  user: "fix the login bug"                   user: "find where passwords are checked"
  assistant: run_subagent(task=...)  ───►     assistant: read_file(auth.py)
                                              tool: ...500 lines...
                                              assistant: read_file(db.py)
                                              tool: ...800 lines...
  tool: "Passwords are checked in    ◄───     assistant: "Passwords are checked in
         auth.py:check_login, line 42"                    auth.py:check_login, line 42"
  ...continues with a small history           (thrown away)
```

You already have the hard part: the `agent_loop(messages)` function from Phase 2. A subagent is
that same function, called with a new `messages` list.

### Tasks

1. Add a tool called `run_subagent` with one argument, `task`: a complete description of what the
   subagent should do.
2. When the tool is called, create a new `messages` list containing a system message and the task
   as the only user message. Run `agent_loop` on that list, and return its final answer as the
   tool result.
3. Give the subagent every tool except `run_subagent`, so a subagent can't start more subagents.
   You will probably need to change `agent_loop` so that it takes the list of tools as an argument.
4. In the main system prompt, tell the model when a subagent is a good idea, for example for big
   searches or for parts of a task that can be done separately.
5. Optional: let `use_skill` take an extra argument, `in_subagent`. When it is `true`, the skill's
   instructions are run by a subagent instead of the main agent.

```
tool run_subagent(task):
    sub_messages = [
        {role: "system", content: system_prompt + "\nYou are a subagent. Do the task, then reply with a short summary of the result."},
        {role: "user", content: task}
    ]
    return agent_loop(sub_messages, tools = every tool except run_subagent)
```

### Be ready to explain

- Why does a subagent save tokens for the main agent?
- What does the main agent see of the subagent's work?
- What would happen if a subagent could start its own subagents?

---

## Goal B: Project instructions in `AGENTS.md`

### The idea

Every project has its own rules: "we use pytest", "run the tests with `npm test`", "never edit the
files in `generated/`". Many coding assistants read a file with such rules from the project folder
and add it to the system prompt automatically. Claude Code reads `CLAUDE.md`. Many other tools read
`AGENTS.md`.

### Tasks

1. When your program starts, check whether `AGENTS.md` exists in the working directory. If it
   does, add its text to the end of the system prompt, under a heading such as
   `Project instructions (from AGENTS.md):`.
2. Optional: add an `/init` command. It asks the model to look through the project and write an
   `AGENTS.md` file for it.

### Be ready to explain

- How is `AGENTS.md` different from a skill? (`AGENTS.md` is always loaded. A skill is loaded only
  when it is needed.) When would you use each one?

---

## Goal C: Compaction

### The idea

Every turn sends the whole history again (Phase 2). In a long session, requests become slower and
use more tokens, and at some point the history no longer fits in the model's context window. On a
free plan with a small per-minute token limit, this happens quickly.

**Compaction** solves this. When the history gets too long, ask the model to write a summary of
the older messages, and replace those messages with the summary:

```
before:  [system, user 1, assistant 1, tool ..., user 2, assistant 2, ..., user 8]   about 9,000 tokens: too many
after:   [system, user: "Summary of the earlier conversation: ...", assistant: "Understood.", user 8]
```

### Tasks

1. Estimate the number of tokens in the history. Turn all the messages into JSON text and divide
   its length by 4. This rough estimate is good enough.
2. Read the limit from `LLM_CONTEXT_LIMIT`. If it isn't set, use something like 100,000.
3. Each time the user sends a new message, check the estimate before you call the model. If it is
   over the limit:
   - Send a separate request to the model, asking it to summarise every message between the system
     message and the newest user message. For example: "Summarise this conversation. Keep the
     important facts, decisions and file names." Put the old messages into that request as plain
     text (for example as JSON inside one user message), and send it without `tools`, so the model
     answers with text instead of calling a tool.
   - Rebuild the history as shown above: the system message, the summary, a short assistant reply,
     and the newest user message.
4. Never separate an assistant message with `tool_calls` from the tool messages that answer it.
   If you only ever cut the history just before a user message, this cannot happen.
5. Optional: add a `/tokens` command that shows the current estimate, and a `/compact` command
   that compacts the history straight away. Add any new commands to the `/help` list too.
6. Optional: the check above only runs when the user sends a message. During one long task, the
   agent loop can make the history grow far past the limit. For a stronger version, also check the
   estimate inside the agent loop, after each round of tool results.

### Be ready to explain

- Why does the history keep growing, and what happens when it gets too big?
- What information is lost when you compact? How do you decide what to keep?
- Why must a tool call and its result always stay together?

---

## More ideas

If you still have time, any of these will improve your assistant:

- **`edit_file(path, old_text, new_text)`**: replaces one exact piece of text in a file, and fails
  if `old_text` is not found exactly once. Real coding assistants change files this way instead of
  rewriting them completely.
- **`list_files` and `search` tools**: let the model look around a project without using
  `run_command`.
- **Streaming**: add `"stream": true` to the request and print the answer while it arrives,
  instead of all at once at the end. The response then comes as many small lines that start with
  `data: `. The fake test server supports this.
- **A to-do list tool**: lets the model keep a checklist for long tasks and show its progress.
- **Safe commands**: run harmless commands such as `ls`, `cat` or `git status` without asking.
- **Show changes**: before asking permission for `write_file`, show what will change in the file.
- **Save and resume**: save `messages` to a JSON file, and load it again with a `--resume` flag.
- **Automatic backup provider**: when the main provider returns 429, switch to your backup.
- **Usage summary**: add up the `usage` numbers for the whole session and show them in `/tokens`.
