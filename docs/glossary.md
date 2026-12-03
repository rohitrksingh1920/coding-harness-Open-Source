# Glossary

The terms used in this project, in alphabetical order.

| Term | Meaning |
|---|---|
| Agent | A model that works in a loop. It chooses an action (a tool call), sees the result, and decides the next step by itself until the task is done. |
| Agent loop | The loop at the centre of an agent: call the model; if it asked for tools, run them and add the results; repeat. The loop stops when the model replies with text only. See [Phase 2](phase-2.md). |
| AGENTS.md | A file in a project's main folder with rules for coding assistants, such as how to run the tests. It is added to the system prompt. Claude Code uses a file called `CLAUDE.md` for the same purpose. See [Phase 5](phase-5.md). |
| API | Application Programming Interface. A service that programs use, rather than people. In this project: a URL that accepts JSON and returns JSON. |
| API key | A secret that tells an API who you are. It is sent in the `Authorization` header. Keep it as private as a password. |
| Arguments (of a tool call) | The values the model gives to a tool, for example `{"path": "notes.txt"}`. They arrive as a string containing JSON. |
| Assistant message | A message with the role `assistant`: something the model said, or a tool call it made. |
| Base URL | The part that all of an API's addresses start with, for example `https://api.groq.com/openai/v1`. Endpoints are added to the end of it. |
| Bearer | The word that comes before the API key in the `Authorization` header: `Bearer <your key>`. |
| Chat Completions API | The request and response format (`POST /chat/completions` with a list of `messages`) that OpenAI created and most other providers also accept. |
| Compaction | Making a long conversation shorter by replacing old messages with a summary, so it still fits in the context window. See [Phase 5](phase-5.md). |
| Context window | The largest amount of text, counted in tokens, that a model can read in one request. It includes the system prompt, the history, the tool descriptions and the tool results. |
| Endpoint | One specific address of an API that does one job, for example `/chat/completions`. |
| Environment variable | A named setting that a program receives from the terminal it was started in, for example `LLM_MODEL`. See [Primer, section 4](primer.md#4-environment-variables). |
| EOF | End of file. It means there is no more input on stdin. Your chat loop must stop when it reaches EOF. |
| Exit code | The number a program returns when it ends. `0` means success; any other number means failure. |
| Frontmatter | A short header at the top of a file, between two `---` lines, made of `key: value` lines. `SKILL.md` files start with one. |
| Function calling | Another name for tool calling. |
| Harness | The program around a model. It gives the model tools, runs the agent loop, keeps the conversation and asks for permission before risky actions. Claude Code is a harness. You are building one. |
| HTTP | The rules programs use to send requests and receive responses over the internet. See [Primer, section 1](primer.md#1-http). |
| JSON | A text format for structured data, made of objects `{}`, arrays `[]`, strings, numbers, `true`, `false` and `null`. See [Primer, section 2](primer.md#2-json). |
| JSON Schema | JSON that describes what other JSON should look like. Used to describe a tool's arguments. See [Primer, section 3](primer.md#3-json-schema). |
| LLM | Large language model. A model that reads text and predicts the text that comes next. On its own, it cannot take any action. |
| MAX_STEPS | The highest number of rounds the agent loop may run for one task, so a confused model can't loop forever. |
| Messages | The list of messages that makes up a conversation. The whole list is sent with every request. |
| Mock server | The fake model server used by the tests. It gives scripted answers and records the requests your program sends. |
| One-shot mode | Running your program with `-p "prompt"`: it does one task, prints the answer and exits. |
| Permission question | The `[y/N]` question your program asks before it runs a risky tool. |
| Progressive disclosure | Giving the model only short summaries at first, and the full details only when they are needed. This is how skills save tokens. See [Phase 4](phase-4.md). |
| Prompt | Text sent to a model. The user prompt is what the user writes; the system prompt is the developer's instructions. |
| Provider | A company or program that runs models and makes them available through an API, such as Groq, Google Gemini, OpenRouter, or Ollama on your own computer. |
| Rate limit | The maximum number of requests or tokens you may send per minute or per day. Going over it returns the status code `429`. |
| REPL | Read, evaluate, print, loop: a program that reads a line, works on it, prints the result and repeats. Your chat mode is a REPL. |
| Role | Who wrote a message: `system`, `user`, `assistant` or `tool`. |
| Skill | A folder with a `SKILL.md` file (name, description and instructions) and sometimes scripts. The user loads it with `/name`, or the model loads it with `use_skill`. See [Phase 4](phase-4.md). |
| Slash command | A line that starts with `/`, such as `/clear`. Your program handles it itself instead of sending it to the model. |
| Stateless | Not remembering anything between requests. LLM APIs are stateless, so your program has to keep the conversation. |
| Status code | The number in an HTTP response that says how the request went: `200` success, `401` wrong key, `429` rate limit, and so on. |
| stdin, stdout, stderr | A program's three standard streams: input, normal output, and error and log output. See [Primer, section 6](primer.md#6-stdin-stdout-stderr-and-exit-codes). |
| Streaming | Receiving the model's answer in small pieces while it is being written, instead of all at once at the end. |
| Subagent | A second agent with its own empty history, started by the main agent to do part of a task. Only its final answer goes back to the main agent. See [Phase 5](phase-5.md). |
| System prompt | The first message in the conversation, with the role `system`. It holds the developer's instructions to the model. |
| Temperature | A setting that controls how random the answers are. At `0` the answers are the most predictable; higher values make them more varied. |
| Token | The unit that models read and write: a small piece of text, usually 3 to 4 characters. Limits and prices are counted in tokens. |
| Tool | A function your program offers to the model. It is described by a name, a description and a JSON Schema for its arguments. |
| Tool call | The model's request to run a tool. It has an `id`, the tool's name and the arguments. It appears in `message.tool_calls`. |
| Tool result | A message with the role `tool` and a `tool_call_id`. It holds the tool's output as a string. |
| Truncation | Cutting long text, such as command output, to a maximum length and adding a note that it was cut. |
| Working directory | The folder a program is running in. Relative file paths start from this folder. Your harness treats it as the user's project. |
