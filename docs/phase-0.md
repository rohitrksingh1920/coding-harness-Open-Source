# Phase 0: Talk to the LLM

Time: about 45 minutes. Tests: `python tests/run.py 0`

## What you will build

A program that sends one question to the model and prints the answer:

```bash
$ python harness/main.py -p "What is the capital of France?"
The capital of France is Paris.
```

If something goes wrong, such as a wrong API key, a rate limit or no internet, the program prints
a clear error message instead of crashing.

## What you will learn

- What a request to an LLM looks like, and what comes back
- What messages and roles are
- What tokens are
- That the API remembers nothing between requests. This is the most important idea for the rest
  of the day.

---

## How it works

### Calling a model is an ordinary web request

To "call an LLM", your program sends an HTTP `POST` request with some JSON in the body, and gets
JSON back. Nothing more is involved. If HTTP or JSON is new to you, read sections 1 and 2 of the
[Primer](primer.md) first.

This is a complete request:

```
POST https://api.groq.com/openai/v1/chat/completions
Content-Type: application/json
Authorization: Bearer gsk_your_key

{
  "model": "openai/gpt-oss-120b",
  "messages": [
    { "role": "user", "content": "What is the capital of France?" }
  ]
}
```

And this is the response:

```json
{
  "id": "chatcmpl-123",
  "model": "openai/gpt-oss-120b",
  "choices": [
    {
      "index": 0,
      "message": { "role": "assistant", "content": "The capital of France is Paris." },
      "finish_reason": "stop"
    }
  ],
  "usage": { "prompt_tokens": 15, "completion_tokens": 8, "total_tokens": 23 }
}
```

The model's answer is in `choices[0].message.content`.

This request and response format is called the **Chat Completions API**. OpenAI created it, and
most other providers (Groq, Gemini, OpenRouter, Ollama and others) accept the same format. That is
why the same code works with all of them.

### Messages and roles

The `messages` list is the conversation so far. Every message has a `role`, which says who wrote
it:

| Role | Written by | Example |
|---|---|---|
| `system` | You, the developer. It gives the model its instructions. | "You are a helpful coding assistant. Keep answers short." |
| `user` | The person using your program | "What is the capital of France?" |
| `assistant` | The model, in its earlier replies | "The capital of France is Paris." |
| `tool` | Your program, reporting the result of a tool | You will use this in Phase 1. |

### Tokens

Models don't read text letter by letter or word by word. They read **tokens**: small pieces of
text, usually 3 to 4 characters long. For example, the word `harness` might be split into `har`
and `ness`.

Tokens matter for two reasons:

- Free plans limit how many tokens you can use per minute and per day.
- Every model has a maximum number of tokens it can read in one request. This maximum is called
  the **context window**.

The `usage` part of the response tells you how many tokens a request used. `prompt_tokens` counts
what you sent, and `completion_tokens` counts what the model wrote.

### The API remembers nothing

The server forgets everything as soon as it has answered a request. Each new request starts from
nothing. If you send "My name is Zoya" in one request and "What is my name?" in the next, the
model cannot know your name.

We say the API is **stateless**.

So how does a chat app remember what you said earlier? The app keeps the whole conversation and
sends all of it again with every new request. In this project, that app is your harness. You will
build this in Phase 2. For now, remember that the memory lives in your program, not in the model.

---

## Your tasks

The starter code (`harness/main.py` or `harness/index.js`) already sends one request with a fixed
prompt. Run it once with your API key to check that it works. Then:

### Task 1: Read the prompt from `-p`

When you run `python harness/main.py -p "your prompt"`, the program should send your prompt
instead of the fixed one. Section 5 of the [Primer](primer.md#5-command-line-arguments) explains
how to read command-line arguments.

### Task 2: Handle error responses

When the server answers with an error status, such as `401`, `429` or `500`, print a clear message
that includes the status code and the error text from the server. Then exit with code 1.

- **Python:** `urllib.request.urlopen` raises `urllib.error.HTTPError` when the status is 400 or
  higher. Catch it. `e.code` is the status code and `e.read()` is the response body.
- **JavaScript:** `fetch` does not raise an error for these status codes. You have to check
  `response.ok` yourself (it is `false` for errors), read `response.status`, and get the error text
  with `await response.text()`.

### Task 3: Handle network errors

When the server can't be reached at all (wrong address, no internet), print a clear message and
exit with code 1.

- **Python:** catch `urllib.error.URLError`. Also catch `OSError` and `TimeoutError`, to be safe.
- **JavaScript:** put `await fetch(...)` inside `try { ... } catch (e) { ... }`. In Node.js,
  `e.message` is only "fetch failed". The useful detail, such as `ECONNREFUSED` (nothing is
  listening at that address), is in `e.cause`. Include it in your error message.

### Task 4: Handle the rate limit (status 429)

Pick one approach:

- Treat 429 like any other error (Task 2).
- Or, better: wait 1 to 2 seconds and send the request again. Try at most 2 or 3 times, then show
  the error.

### Task 5: Show how many tokens were used

Print the token counts from `usage` to stderr, for example `[tokens: 15 in, 8 out]`.

- Python: `print(..., file=sys.stderr)`
- JavaScript: `console.error(...)`

The answer goes to stdout and the token counts go to stderr. Keeping them apart means anything
that reads your program's output gets only the answer. Section 6 of the
[Primer](primer.md#6-stdin-stdout-stderr-and-exit-codes) explains stdout and stderr.

### Pseudocode

This is the shape of the program. It is not real code in either language. Write the real version
yourself.

```
function call_llm(messages):
    url  = BASE_URL + "/chat/completions"
    body = { "model": MODEL, "messages": messages }
    repeat up to 3 times:
        try:
            response = send HTTP POST to url, with body as JSON and the headers
                       Content-Type: application/json
                       Authorization: Bearer API_KEY
        if the server could not be reached:
            raise LLMError("Could not reach the server: ...")
        if response.status is 429 and there are tries left:
            wait 1-2 seconds, then try again
        if response.status is 400 or higher:
            raise LLMError("API error " + status + ": " + response body)
        return the response body, parsed from JSON

main:
    prompt = the value after "-p" in the command-line arguments
    try:
        data = call_llm([ {role: "user", content: prompt} ])
        print data.choices[0].message.content
        print the token counts to stderr
        exit with code 0
    if an LLMError happened:
        print "Error: " + the error message, to stderr
        exit with code 1
```

`LLMError` is an error type you create yourself: `class LLMError(Exception)` in Python, or
`class LLMError extends Error` in JavaScript. With your own error type, `main` can catch all API
problems in one place. This becomes useful in later phases, when `call_llm` is called from several
places.

---

## Check your work

### Run the tests

```bash
python tests/run.py 0
```

| Test | What it checks |
|---|---|
| sends a POST to `<LLM_BASE_URL>/chat/completions` | The URL is built correctly |
| sends the API key as `Authorization: Bearer <key>` | The header is correct |
| sends the model name from `LLM_MODEL` | The body is correct |
| sends the `-p` prompt as a user message | Task 1 |
| prints the model's reply and exits with code 0 | You read `choices[0].message.content` |
| handles a 401, a 429 and an unreachable server | Tasks 2, 3 and 4 |

### Try it with a real model

```bash
python harness/main.py -p "Explain what an API is in one sentence."
```

Now check that a wrong key gives a clear error, not a crash:

```bash
LLM_API_KEY=wrong python harness/main.py -p "hi"
```

On Windows PowerShell, run `$env:LLM_API_KEY="wrong"` first, then the command. Afterwards, close
the terminal or set the variable back, otherwise your real key stays replaced.

**Something to try:** run the same prompt twice. Do you get the same answer? Now add
`"temperature": 0` to the request body and try again. The **temperature** setting controls how
random the answers are. At 0, the model always picks the most likely next token, so answers repeat
much more often.

## Common problems

| What you see | What is probably wrong |
|---|---|
| `404` | The URL is wrong. Maybe `/chat/completions` appears twice, or `/v1` is missing. Print the URL and compare it with [Setup](setup.md). |
| `401` even though the key is right | There is a space or a quote mark around the key in `.env`, or the header is missing the space in `Bearer <key>`. |
| Python: `403` or `error code: 1010` | The provider blocks Python's default User-Agent header. The starter sends its own User-Agent. Don't remove that header. |
| JavaScript: `TypeError: Cannot read properties of undefined (reading '0')` | The server returned an error, so the response has no `choices`. Check `response.ok` before you read the body. |

## Be ready to explain

1. What exactly does your program send to the server? Which parts are headers and which part is the body?
2. What does "the API is stateless" mean? What problem does that cause for a chat program?
3. What is a token, and why should you care how many tokens you use?
4. Why do we keep the API key in an environment variable instead of in the code?
5. What is the difference between stdout and stderr? Why do the token counts go to stderr?

Next: [Phase 1: Tools](phase-1.md)
