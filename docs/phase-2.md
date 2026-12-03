# Phase 2: The agent loop, chat mode and slash commands

Time: about 1.5 hours. Tests: `python tests/run.py 2`

## What you will build

Your program becomes an **agent**: it keeps using tools for as long as the model needs them. You
will also be able to chat with it, and it will remember what you said earlier.

```
$ python harness/main.py
> Read a.txt and b.txt and tell me which is longer
  -> read_file({"path": "a.txt"})
  -> read_file({"path": "b.txt"})
b.txt is longer (42 lines vs 17).
> And what was the first line of the shorter one?
The first line of a.txt is "# Shopping list".
> /exit
```

## What you will learn

- The **agent loop**, the core of every coding assistant
- How a chat "remembers": it is a list that your program keeps and sends again each time
- What a system prompt is
- How to keep the loop safe with a step limit and error handling

---

## How it works

### From one tool call to a loop

In Phase 1, your program handled one tool call and then printed the answer. Real tasks need many
steps. To fix a bug, the model may need to read one file, then another, then run the tests, then
read the error. It should be able to keep asking for tools until it has finished.

To make this possible, put the code from Phase 1 inside a loop:

```
                 ┌──────────────────────────────┐
                 │  call the LLM with messages  │ ◄──────────────┐
                 └──────────────┬───────────────┘                │
                                │                                │
                  does the reply have tool_calls?                │
                     │                     │                     │
                    no                    yes                    │
                     │                     │                     │
                     ▼                     ▼                     │
             return the text      add the assistant message,     │
             (the task is done)   run each tool, add each    ────┘
                                  result as a tool message
```

The loop ends when the model answers with text instead of a tool call. So the model decides when
the task is finished, and which steps to take on the way. That is the difference between an agent
and a program that follows fixed steps.

### A limit on the number of steps

Sometimes a model gets confused and keeps calling tools without end. Protect your program with a
step limit, `MAX_STEPS`, for example 20 rounds of the loop. When the limit is reached, stop and
print a message. Without a limit, one bug could use up your whole daily free quota in a few
minutes.

### Memory is the messages list

In Phase 0 you learned that the API remembers nothing. To make a chat that remembers, your program
keeps one `messages` list for the whole session and adds every new message to it. Each request
sends the complete list:

```
turn 1:  [system, user 1]                                          -> assistant 1
turn 2:  [system, user 1, assistant 1, user 2]                     -> assistant 2
turn 3:  [system, user 1, assistant 1, user 2, assistant 2, user 3] -> assistant 3
```

Tool calls and tool results are part of the list too. This list is the only memory there is.

Because the full list is sent every time, each turn uses more tokens than the turn before. Phase 5
shows one way to deal with that.

### The system prompt

The first message in the list has the role `system`. It holds your instructions to the model, and
it affects every answer. A first version could be:

```
You are a coding assistant running in the user's terminal.
The current working directory is /home/zoya/projects/calc. The operating system is Linux.
You can use tools to read files. Use them instead of guessing.
Keep your answers short.
```

The working directory and the operating system help the model write correct file paths and, in
Phase 3, correct commands. You will add to this prompt in later phases.

### Chat mode

So far your program runs one prompt given with `-p` and then exits. Without `-p`, it should run in
**chat mode**: read a line, run the agent on it, print the answer, and repeat. This kind of
program is often called a **REPL** (read, evaluate, print, loop).

That gives you two loops, one inside the other:

```
chat loop:   read a line -> slash command, or run the agent loop -> print the answer -> repeat
agent loop:  call the LLM -> run tools -> call the LLM -> ... -> final answer
```

Chat mode must stop cleanly when the input ends (EOF). The tests send your program a few lines
and then close its input. If your program doesn't handle EOF, it will crash or loop forever. EOF
is explained in section 6 of the [Primer](primer.md#6-stdin-stdout-stderr-and-exit-codes).

### Slash commands

A line that starts with `/` is a **slash command**. Your program handles it by itself and doesn't
send it to the model:

| Command | What it does |
|---|---|
| `/help` | Prints the list of commands |
| `/clear` | Forgets the conversation: `messages` goes back to only the system message |
| `/exit` | Exits the program |

---

## Your tasks

### Task 1: The agent loop

Turn your Phase 1 code into a function, `agent_loop(messages)`, that loops as shown above and
returns the final answer. Handle every tool call in a response, because there can be more than
one. Add the `MAX_STEPS` limit.

### Task 2: Tools must never crash the loop

Any error inside `execute_tool` must become a result string that starts with `Error:`. That
includes broken JSON in `arguments`, a missing argument, a missing file and an unknown tool name.
Models are good at recovering from an error when they can read it.

### Task 3: The system prompt

Start every conversation with a system message. Include the working directory and the operating
system.

### Task 4: Chat mode

When there is no `-p`: read lines in a loop, use one `messages` list for the whole session, and
print each answer. Skip empty lines. Stop on `/exit` or at EOF.

### Task 5: Slash commands

Handle `/help`, `/clear` and `/exit` before anything is sent to the model. Any other line that
starts with `/` prints `Unknown command: ` followed by the command.

### Pseudocode

```
MAX_STEPS = 20

function agent_loop(messages):
    repeat MAX_STEPS times:
        message = call_llm(messages, TOOLS)
        print the token counts of this request to stderr (from Phase 0)
        add {role, content, tool_calls} of message to messages
        if message has no tool_calls:
            return message.content
        for each call in message.tool_calls:
            print "  -> " + call name + "(" + call arguments + ")" to stderr
            result = execute_tool(call.function.name, call.function.arguments)
            add {role: "tool", tool_call_id: call.id, content: result} to messages
    return "Stopped: reached the step limit."

function execute_tool(name, arguments_json):
    try:
        args = parse arguments_json as JSON
        if name is not a known tool:
            return "Error: unknown tool " + name
        return run the tool called name with args
    if anything fails:
        return "Error: " + what went wrong

function handle_input(line, messages):
    if line starts with "/":
        if line is "/exit":  return QUIT
        if line is "/clear": remove every message except the first; print "Conversation cleared."; return
        if line is "/help":  print the list of commands; return
        print "Unknown command: " + line; return
    add {role: "user", content: line} to messages
    print agent_loop(messages)

main:
    messages = [ {role: "system", content: build_system_prompt()} ]
    if "-p" was given:
        handle_input(prompt, messages)
        exit with code 0
    repeat:
        line = read one line from stdin, showing "> " first
        if there is no more input (EOF): exit with code 0
        if line is empty: skip it
        if handle_input(line, messages) is QUIT: exit with code 0
```

`-p` mode and chat mode both use `handle_input`. One-shot mode is simply chat mode with a single
line. Because of this, anything you add to `handle_input` later (such as skills in Phase 4) works
in both modes automatically.

### Language notes

**Python**

- `input("> ")` shows `> `, reads one line, and raises `EOFError` when the input has ended:
  ```python
  try:
      line = input("> ")
  except EOFError:
      break
  ```
- `del messages[1:]` removes every message except the first, and it changes the same list object,
  so other parts of your code see the change too.

**JavaScript**

Reading lines from stdin is the hardest part of this project in Node.js, because the tests send
all the input at once. Create one line reader for the whole program. You will use the same reader
for permission questions in Phase 3.

```js
const readline = require("readline");
const rl = readline.createInterface({ input: process.stdin, terminal: false });
const lines = rl[Symbol.asyncIterator]();

// Returns the next line, or null when the input has ended.
async function readLine(promptText) {
  process.stdout.write(promptText);
  const { value, done } = await lines.next();
  return done ? null : value;
}
```

- Call `rl.close()` before your program exits. Otherwise Node.js may keep waiting for input.
- Don't create a new `readline` interface for each question. Lines that arrived before you created
  it would be lost.
- `messages.length = 1` removes every message except the first.

---

## Check your work

### Run the tests

```bash
python tests/run.py 2
python tests/run.py 0 1 2      # check that the earlier phases still pass
```

| Test | What it checks |
|---|---|
| loops through several tool calls in a row | Task 1 |
| handles several tool calls in ONE response | Every call gets a result: one assistant message, then one tool message per call |
| a failing tool sends an error back to the model instead of crashing | Task 2 |
| an unknown tool name is reported back to the model | Task 2 |
| stops after a maximum number of steps | `MAX_STEPS` |
| sends a system prompt as the first message | Task 3 |
| chat mode: remembers earlier turns, tools work inside chat too | Task 4 |
| chat mode: /exit, end of input, /clear, /help | Tasks 4 and 5 |

### Try it with a real model

The repository includes a small practice project. Copy it to a separate folder and start your
harness inside that folder:

```bash
cp -r examples/playground ~/playground
cd ~/playground
python <path-to-this-repo>/harness/main.py
```

Then try:

```
> What does this project do? Look at the files before you answer.
> Which function looks wrong to you?
> /clear
> Which function did I ask about?
```

After `/clear`, the model should no longer know what you talked about.

Watch the tool trace lines on the screen. The model calls `read_file` several times on its own.
For now, it can only read files whose names it can guess or that you mention. If you want, add a
`list_files` tool so it can see which files exist.

## Common problems

| What you see | What is probably wrong |
|---|---|
| The second message forgets the first | You create a new `messages` list for every line. Create it once, before the chat loop. |
| `400` errors after a few turns | A tool message no longer has its assistant message before it. Check `/clear` and any code that removes messages. |
| The tests say your program didn't exit | You don't handle EOF. In JavaScript, you may have forgotten `rl.close()`. |
| An endless loop in the tests (Python) | You catch `EOFError` and then continue the loop. After EOF, `input()` fails again every time. Stop the loop instead. |
| `None` or `null` is printed | You printed the `content` of a tool call message. Print only the final answer that `agent_loop` returns. |

## Be ready to explain

1. Draw the agent loop. When does it stop, and who decides that it stops?
2. How does your chat remember what I said three turns ago? What exactly is sent on turn 3?
3. Why do you need `MAX_STEPS`? What could happen without it?
4. What happens when the model calls a tool that doesn't exist, or asks for a file that doesn't exist? Why is that better than crashing?
5. What is in your system prompt, and why does it include the working directory?
6. Why are slash commands not sent to the model?

Next: [Phase 3: Write, run, stay safe](phase-3.md)
