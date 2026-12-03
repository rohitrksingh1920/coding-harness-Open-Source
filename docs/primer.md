# Primer

This page explains the basic ideas the project depends on. Read the sections you don't know yet
and skip the rest. The phase guides link back to this page when a topic comes up.

1. [HTTP](#1-http)
2. [JSON](#2-json)
3. [JSON Schema](#3-json-schema)
4. [Environment variables](#4-environment-variables)
5. [Command-line arguments](#5-command-line-arguments)
6. [stdin, stdout, stderr and exit codes](#6-stdin-stdout-stderr-and-exit-codes)
7. [Running other programs](#7-running-other-programs)
8. [async and await in JavaScript](#8-async-and-await-in-javascript)

---

## 1. HTTP

HTTP is the set of rules that programs use to talk to each other over the internet. Your browser
uses it to load web pages, and your harness will use it to talk to the model.

It always works the same way: your program sends a **request**, and the server sends back a
**response**.

A request has four parts:

| Part | Example | What it is |
|---|---|---|
| Method | `POST` | The kind of request. `GET` asks for something. `POST` sends data for the server to work on. |
| URL | `https://api.groq.com/openai/v1/chat/completions` | Where the request goes. The last part of the path (`/chat/completions`) is called the **endpoint**. |
| Headers | `Content-Type: application/json`<br>`Authorization: Bearer gsk_abc...` | Extra details about the request, such as the format of the data and who is sending it. |
| Body | `{"model": "...", "messages": [...]}` | The data you are sending. |

A response has three parts:

| Part | Example | What it is |
|---|---|---|
| Status code | `200` | A number that says whether the request worked. |
| Headers | `Content-Type: application/json` | Extra details about the response. |
| Body | `{"choices": [...]}` | The data that comes back. |

These are the status codes you will see in this project:

| Code | Meaning | What to do |
|---|---|---|
| `200` | Success | Nothing. It worked. |
| `400` | Bad request: something in your JSON is wrong | Print the response body. It explains the problem. |
| `401` | Unauthorized: the API key is wrong or missing | Check `LLM_API_KEY`. |
| `404` | Not found: wrong URL or wrong model name | Check `LLM_BASE_URL` and `LLM_MODEL`. |
| `429` | Too many requests: you hit the rate limit | Wait a few seconds, then try again. |
| `500` to `599` | A problem on the server's side | Try again later, or switch to your backup provider. |

An **API** (Application Programming Interface) is a service that programs use, rather than people.
In practice, it is a set of URLs that accept requests and return data.

An **API key** is a secret that tells the API who you are. You send it in the `Authorization`
header, written as `Bearer` followed by a space and the key.

---

## 2. JSON

JSON is a way of writing structured data as plain text. Almost every web API sends and receives
JSON.

```json
{
  "model": "openai/gpt-oss-120b",
  "temperature": 0.2,
  "stream": false,
  "messages": [
    { "role": "user", "content": "Hello" }
  ]
}
```

- `{ }` is an **object**: a set of keys and values. In Python this is a `dict`; in JavaScript it
  is an object. Keys are always written as strings in double quotes.
- `[ ]` is an **array**: an ordered list of values. In Python this is a `list`.
- A value can be a string (`"Hello"`), a number (`0.2`), `true` or `false`, `null`, an object or an array.

Your program has to convert between JSON text and the data types of your language:

| | Python | JavaScript |
|---|---|---|
| Data to JSON text | `json.dumps(obj)` | `JSON.stringify(obj)` |
| JSON text to data | `json.loads(text)` | `JSON.parse(text)` |

One thing will catch you in Phase 1. Sometimes a JSON value is a string that itself contains
JSON:

```json
{ "arguments": "{\"path\": \"notes.txt\"}" }
```

Here `arguments` is a string, not an object. The backslashes show that the inner quotes are part
of the string. To get the object `{"path": "notes.txt"}`, you have to parse that string a second
time with `json.loads` or `JSON.parse`.

---

## 3. JSON Schema

A JSON Schema is a piece of JSON that describes what other JSON should look like. In Phase 1 you
will use one to tell the model which arguments a tool takes:

```json
{
  "type": "object",
  "properties": {
    "path": { "type": "string", "description": "Path of the file to read" }
  },
  "required": ["path"]
}
```

This schema says: "an object with a field called `path`. The field holds a string, and it must
always be there."

The `description` fields are important. The model reads them to understand what each argument is
for.

---

## 4. Environment variables

An environment variable is a named setting that exists outside your program. When you start a
program, it receives all the environment variables of the terminal it was started from.

We use environment variables for settings such as the model name and the API key. This keeps the
key out of your code, so you can't share it by accident when you share your code.

Setting one in the terminal:

```bash
# macOS / Linux
export LLM_MODEL=openai/gpt-oss-120b

# Windows PowerShell
$env:LLM_MODEL = "openai/gpt-oss-120b"

# Windows Command Prompt
set LLM_MODEL=openai/gpt-oss-120b
```

Reading one in your code:

| Python | JavaScript |
|---|---|
| `os.environ.get("LLM_MODEL", "default")` | `process.env.LLM_MODEL \|\| "default"` |

Typing `export` every time you open a terminal gets tiring. A **`.env` file** solves this. It is a
text file with one `KEY=value` per line, and your program reads it when it starts. The starter
code already includes a small `.env` reader.

---

## 5. Command-line arguments

When you run

```bash
python main.py -p "hello world" --yes
```

your program receives the words that follow the program name as a list:

| Python | JavaScript |
|---|---|
| `sys.argv` is `["main.py", "-p", "hello world", "--yes"]` | `process.argv` is `["/usr/bin/node", "/path/index.js", "-p", "hello world", "--yes"]` |

Words inside quotes count as one argument, so `"hello world"` arrives as a single item.

An argument that starts with `-` is called a **flag**. Some flags are on/off switches, like
`--yes`. Others take a value that comes right after them, like `-p "hello world"`.

You can use a library to read arguments (`argparse` in Python, `util.parseArgs` in Node.js), or
search the list yourself. For this project, searching the list is enough.

---

## 6. stdin, stdout, stderr and exit codes

Every program has three standard streams. A stream is a flow of text going into or out of the
program.

| Stream | Direction | What it is used for |
|---|---|---|
| stdin (standard input) | Into the program | What the user types, or text sent in by another program |
| stdout (standard output) | Out of the program | The program's main output. For us: the model's answers. |
| stderr (standard error) | Out of the program | Errors, logs and progress messages. For us: tool traces and token counts. |

In a terminal, stdin is normally your keyboard, and both stdout and stderr appear on the screen.
But stdin can also come from another program. In this command, the text `hello` goes into
`main.py` as if you had typed it:

```bash
echo "hello" | python main.py
```

The test runner works like this. It sends your harness a few lines of input and then closes
stdin.

When there is no more input, the program reaches **EOF** (end of file). This happens when the
input text runs out, or when the user presses `Ctrl+D` (macOS/Linux) or `Ctrl+Z` then `Enter`
(Windows). Your chat loop must stop when it reaches EOF.

| | Python | JavaScript |
|---|---|---|
| Read one line | `input("> ")` | With the `readline` module (see Phase 2) |
| What EOF looks like | `input()` raises an `EOFError` | The line reader reports that it is `done` |

The **exit code** is a number that a program returns when it finishes. `0` means it succeeded;
any other number means something went wrong. Set it in Python with `sys.exit(1)`, and in
JavaScript with `process.exitCode = 1`.

---

## 7. Running other programs

In Phase 3 your harness will run commands such as `python test_calc.py` or `ls`. A running
program is called a **process**. When your harness starts another program, that program is a
**child process**. Your harness waits for it to finish, then collects its stdout, its stderr
and its exit code.

| | Python | JavaScript |
|---|---|---|
| Run a command | `subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)` | `child_process.exec(cmd, { timeout: 30000 }, callback)` |

`shell=True` (or `shell: true`) means the command is run by the system **shell**: the program that
reads the commands you type in a terminal. On macOS and Linux this is usually `sh` or `bash`; on
Windows it is `cmd.exe`. Using the shell is what makes commands like `ls | grep py` or
`echo hi > file.txt` work.

---

## 8. async and await in JavaScript

This section is for JavaScript students only.

Network requests and child processes take time to finish. JavaScript does not wait for them on
its own. Instead, it gives you a **Promise**: an object that will hold the result once it is
ready. To wait for the result, put `await` in front of the call. You can only use `await` inside a
function marked `async`.

```js
async function main() {
  const response = await fetch(url, options);   // wait for the server to answer
  const data = await response.json();           // wait for the body to be read
}
```

If you forget `await`, you get `Promise { <pending> }` instead of the data you expected.

Python runs each line in order and waits automatically, so Python students can skip this.
