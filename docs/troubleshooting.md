# Troubleshooting

When something doesn't work, start by printing things: the URL you call, the JSON body you send
and the response you get back. Most problems become clear once you can see these.

When a test fails, run it again with `-v`. This shows your program's output and the requests it
sent. Add `-k` and part of the test's name to run only that test:

```bash
python tests/run.py 2 -v -k "remembers"
```

---

## Errors from the API

| What you see | Usual cause | What to do |
|---|---|---|
| `401 Unauthorized` | The API key is wrong or missing | Check `.env`: no spaces around `=`, no extra quote marks, and the key has not been deleted. The header must be `Bearer`, a space, then the key. |
| `403` or `error code: 1010` (Python) | The provider blocks Python's default User-Agent header | Send your own `User-Agent` header. The starter code already does. |
| `404 Not Found` | The URL or the model name is wrong | Print the full URL. Check that `/v1` is included and that `/chat/completions` appears exactly once. Check that the model name matches the provider's list exactly. |
| `400 Bad Request` | Something in your JSON is wrong | Print the response body. It says what is wrong. Also see the next section. |
| `429 Too Many Requests` | You reached the rate limit | Wait a little and try again. Use the fake server while you develop (`python tests/mock_server.py`), or switch to your backup provider. You can see your limits on the provider's website. |
| `500` to `599` | A problem on the provider's side | Try again, or switch to your backup provider. |
| Timeout, or "connection refused" | No internet, a wrong URL, or Ollama is not running | Open the base URL in a browser to check it. For Ollama, run `ollama serve`. |

## `400` errors after a tool call

It is almost always one of these:

1. **A tool message without its assistant message.** The assistant message that contains
   `tool_calls` must come before the tool messages.
2. **Ids that don't match.** The `tool_call_id` of each tool message must be the same as the `id`
   of one of the tool calls.
3. **A missing result.** If the model asked for two tools, you must send two tool messages.
4. **`arguments` turned into an object.** In the assistant message you send back, `arguments` must
   still be a string.
5. **Extra fields.** You copied fields such as `reasoning` or `refusal` from the response into the
   history. Keep only `role`, `content` and `tool_calls`.
6. **The history was cut in the wrong place**, for example by `/clear` or by compaction. A tool
   message is left without the call it answers.

## The model doesn't use your tools

- Print the request body and check that `tools` is really in it.
- Check that the model supports tool calling. The provider's model page says so. Small models,
  including most models you run with Ollama, are often bad at it.
- Make the description clearer. "Read a text file from the project and return its contents" works
  much better than "file tool".
- Ask for it in the system prompt, for example: "Use your tools to look at files instead of
  guessing what they contain."
- Try a different model or provider. They behave quite differently.

## The model calls tools with strange arguments

- It gives an absolute path, or a path like `./notes.txt`. Both work if you pass the path straight
  to your file functions.
- It calls a tool that doesn't exist. Your program returns "Error: unknown tool" (Phase 2), and the
  model usually corrects itself.
- The arguments are not valid JSON. This is rare and mostly happens with small models. Catch the
  parsing error and return it as an error result.

## Problems with the tests

| What you see | What to do |
|---|---|
| `harness.json not found` | Run `cp harness.example.json harness.json`, and check that the command inside it is right. |
| `Could not start your harness` | The program name or the file path in `harness.json` is wrong. On Windows, try `"py"` instead of `"python"`. |
| "did not exit within the time limit" | Your program is waiting for something. Usual reasons: EOF is not handled, the program waits for input in `-p` mode, there is no `MAX_STEPS` limit, or (JavaScript) `rl.close()` is never called. |
| "Your harness crashed" | Your program printed a stack trace. Catch the error and print a short message instead. In JavaScript, check for a missing `await`. |
| The tests seem to use your real API key | Your `.env` reader replaces variables that are already set. It must only set variables that are not set yet. |
| Your program works by hand but fails in the tests | The tests run your program inside an empty temporary folder. Make sure it doesn't depend on files in the repository folder. |

## Windows

- `python` is not found: use `py`, both in the terminal and in `harness.json`.
- `cp` doesn't work in Command Prompt: use `copy`, or `xcopy /E` for folders. In PowerShell, use
  `Copy-Item -Recurse`.
- The model uses commands such as `ls` or `cat`: put the operating system in your system prompt
  (Phases 2 and 3).
- Lines end with a strange `\r`: use `.strip()` (Python) or `.trim()` (JavaScript) on text you read
  from files or input.
- Errors about Unicode or encodings when printing: run `set PYTHONUTF8=1` first, and open files
  with `encoding="utf-8"`.

## JavaScript

- `Promise { <pending> }` is printed: you forgot `await`.
- `fetch is not defined`: your Node.js is older than version 18. Install a newer version.
- `require is not defined`: your file is treated as an ES module (it ends in `.mjs`, or
  `package.json` contains `"type": "module"`). Use `import` instead of `require`.
- Chat lines or permission answers go missing: you created more than one `readline` interface.
  Use a single one (see Phase 2).
- The last lines of output are missing: you called `process.exit()` right after printing. Set
  `process.exitCode` instead, and let the program end by itself.
