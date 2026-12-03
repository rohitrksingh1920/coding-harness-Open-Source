# Phase 1: Tools

Time: about 1 hour. Tests: `python tests/run.py 1`

## What you will build

Your program will let the model read files:

```bash
$ echo "The secret word is PINEAPPLE." > notes.txt
$ python harness/main.py -p "What is the secret word in notes.txt?"
  -> read_file({"path": "notes.txt"})
The secret word is PINEAPPLE.
```

The model cannot read files. It answers correctly anyway, because your program reads the file for
it and gives it the contents.

## What you will learn

- **Tool calling** (also called function calling): how a model asks your program to do something
- How to describe a tool so the model knows how to use it
- The exact messages for a tool call and its result
- The most important idea of this phase: the model only asks. Your program does the work.

---

## How it works

### The model asks, your program acts

With each request, you can send a list of **tools**. A tool is a description of a function that
your program is willing to run for the model. The model reads this list like a menu. When it
decides that a tool would help, it doesn't answer with text. Instead, it replies with a **tool
call**, which means: "please run `read_file` with `path` set to `notes.txt`".

Your program then does three things:

1. It runs the real function.
2. It adds the result to the conversation.
3. It sends the conversation to the model again. Now the model can use the result in its answer.

```
 your program                                  LLM API
    │  request 1: messages + tools                 │
    │ ───────────────────────────────────────────► │
    │                                              │  (model decides it needs the file)
    │  response: tool call read_file(notes.txt)    │
    │ ◄─────────────────────────────────────────── │
    │                                              │
    │  (your program reads notes.txt)              │
    │                                              │
    │  request 2: messages + the tool call         │
    │             + the tool result + tools        │
    │ ───────────────────────────────────────────► │
    │  response: "The secret word is PINEAPPLE."   │
    │ ◄─────────────────────────────────────────── │
```

You will do this in three steps: describe the tool, recognise a tool call, and send back the
result.

### Step 1: Describe the tool

Add a `tools` list to the request body. Each tool has a name, a description, and a JSON Schema
that describes its arguments. JSON Schema is explained in section 3 of the
[Primer](primer.md#3-json-schema).

```json
{
  "model": "openai/gpt-oss-120b",
  "messages": [ { "role": "user", "content": "What is the secret word in notes.txt?" } ],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "read_file",
        "description": "Read a text file from the project and return its contents.",
        "parameters": {
          "type": "object",
          "properties": {
            "path": { "type": "string", "description": "Path to the file, relative to the project folder" }
          },
          "required": ["path"]
        }
      }
    }
  ]
}
```

Write the descriptions carefully. The model only has the name and the descriptions to decide
whether to use the tool and what to pass to it. If the description is vague, the model will use
the tool badly or not at all.

### Step 2: Recognise a tool call

When the model wants to use a tool, the response looks like this:

```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": null,
      "tool_calls": [
        {
          "id": "call_abc123",
          "type": "function",
          "function": {
            "name": "read_file",
            "arguments": "{\"path\": \"notes.txt\"}"
          }
        }
      ]
    },
    "finish_reason": "tool_calls"
  }]
}
```

Look at these details:

- `content` is usually `null`. Some models add a short note such as "Let me check the file."
- `tool_calls` is a list. The model can ask for several tools at once. You will handle that in Phase 2.
- Every tool call has an `id`. You need it when you send back the result.
- `arguments` is a string that contains JSON, not an object. You have to parse it with
  `json.loads` or `JSON.parse` before you can read `path`.

### Step 3: Send the result back

Run the tool. Then send a second request. Its `messages` list contains the whole conversation so far:

```json
"messages": [
  { "role": "user", "content": "What is the secret word in notes.txt?" },

  { "role": "assistant", "content": null, "tool_calls": [
      { "id": "call_abc123", "type": "function",
        "function": { "name": "read_file", "arguments": "{\"path\": \"notes.txt\"}" } } ] },

  { "role": "tool", "tool_call_id": "call_abc123", "content": "The secret word is PINEAPPLE.\n" }
]
```

Follow these three rules. If you break any of them, the API answers with a `400` error.

1. Include the assistant message that contains the tool call. Copy its `role`, `content` and
   `tool_calls` exactly as you received them. Don't add other fields from the response.
2. After it, add one `tool` message for each tool call. Its `tool_call_id` must be the same as
   the `id` of the call it answers.
3. The `content` of a tool message is always a string.

Send the `tools` list again in the second request, because the model may want to use another tool.

From this conversation the model can see that it asked for the file and what the file contains.
Now it answers with normal text.

---

## Your tasks

### Task 1: Describe `read_file` to the model

Add the `tools` list to every request. Then, using a real model, ask "What is in notes.txt?" and
print the whole response. Instead of an answer, you should see `tool_calls` in the JSON. Look at it
closely before you continue. This is the moment the model asks your program to act.

### Task 2: Write the `read_file` function

This is an ordinary function: it takes a path and returns the text of that file. If the file
doesn't exist, it must **return** an error message such as `"Error: file not found: notes.txt"`,
not crash. The model reads the error and can react to it, for example by trying another path.

### Task 3: Handle the tool call

When the response message contains `tool_calls`:

1. Add the assistant message to `messages`.
2. For each tool call: parse `arguments`, run the tool, and add a `tool` message with the result.
3. Call the API again and print the answer.

When there are no `tool_calls`, print `content` like before.

### Pseudocode

```
TOOLS = [ the read_file description from Step 1 ]

function read_file(path):
    try:
        return the text of the file at path
    if that fails:
        return "Error: " + what went wrong

function execute_tool(name, arguments_json):
    args = parse arguments_json as JSON
    if name is "read_file":
        return read_file(args["path"])
    return "Error: unknown tool " + name

main:
    messages = [ {role: "user", content: prompt} ]
    message  = call_llm(messages, TOOLS).choices[0].message
    if message has tool_calls:
        add {role, content, tool_calls} of message to messages
        for each call in message.tool_calls:
            result = execute_tool(call.function.name, call.function.arguments)
            add {role: "tool", tool_call_id: call.id, content: result} to messages
        message = call_llm(messages, TOOLS).choices[0].message
    print message.content
```

Change `call_llm` so that it takes the list of tools and puts it in the body as `"tools"`.

Every time a tool runs, print a short line to stderr, for example
`  -> read_file({"path": "notes.txt"})`. Seeing which tools ran makes debugging much easier in
the next phases.

### Language notes

**Python**

- Keep your tools in a dictionary, such as `TOOL_FUNCTIONS = {"read_file": read_file}`. Then
  `TOOL_FUNCTIONS[name](**args)` calls the right function with the parsed arguments.
- Open files with `open(path, encoding="utf-8")`. Catch `OSError`. It covers a missing file, a
  folder instead of a file, and a file you are not allowed to read.

**JavaScript**

- `fs.readFileSync(path, "utf8")` throws an error if the file doesn't exist. Catch it and return
  `"Error: " + e.message`.
- An object works well for the tools: `const TOOL_FUNCTIONS = { read_file: ({ path }) => ... }`.

---

## Check your work

### Run the tests

```bash
python tests/run.py 1
```

| Test | What it checks |
|---|---|
| advertises a read_file tool with a valid JSON Schema | Task 1 |
| after a tool call, sends a second request to the model | Task 3 |
| echoes the assistant's tool_calls message back in the history | Rule 1, and that `arguments` is still a string |
| sends the file contents back as a 'tool' message with the matching tool_call_id | Rules 2 and 3 |
| prints the model's final answer | The whole round trip |

### Try it with a real model

```bash
echo "Meeting moved to Friday 3pm. Bring snacks." > notes.txt
python harness/main.py -p "When is the meeting? Check notes.txt"
python harness/main.py -p "What is in README.md?"
python harness/main.py -p "What is 2+2?"
```

The last question should be answered directly, without a tool call. You didn't write any code
that decides when to use a tool. The model decided, based on your tool description and the
question.

## Common problems

| What you see | What is probably wrong |
|---|---|
| `400` with a message about `tool_call_id` | The assistant message is missing before the tool message, or the ids don't match. |
| `400` saying `arguments` must be a string | You changed the assistant message before adding it to the history, and `arguments` became an object. Keep it exactly as you received it. |
| `400` about an unknown or unsupported field | You copied extra fields from the response into the history (for example `reasoning`). Keep only `role`, `content` and `tool_calls`. |
| Python: `TypeError: string indices must be integers`<br>JavaScript: `Cannot read properties of undefined (reading 'path')` | You didn't parse the `arguments` string with `json.loads` or `JSON.parse`. |
| The model says it cannot read files | Print the request body and check that `tools` is really there. Make the description clearer, or try a different model. |

## Be ready to explain

1. Does the model read the file? Who actually opens it, and how do the contents reach the model?
2. What is in a tool definition? Why does the description matter so much?
3. Walk through both requests. What is in `messages` the first time, and what is in it the second time?
4. What is `tool_call_id` for? What would go wrong without it?
5. Why does a failing tool return an error message instead of crashing the program?
6. When you ask "What is 2+2?", no tool is called. Who made that decision, and how?

Next: [Phase 2: The agent loop](phase-2.md)
