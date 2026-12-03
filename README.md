# Build Your Own Coding Harness

In this project you will build your own coding assistant that runs in the terminal, similar to
Claude Code. You will build it from scratch, in one day, in Python or JavaScript.

When you finish, you will be able to open a terminal in any folder and type something like:

```
> Create a Python calculator with tests and run them.
```

Your program will then read files, write files and run commands on its own, ask you for
permission before anything risky, and keep going until the task is done.

You don't need a paid API key. Every step works with free models.

## How a coding assistant works

A large language model (LLM) can only do one thing: it reads text and writes text. It cannot
open a file or run a program.

So how does a tool like Claude Code edit your files? There is a normal program around the model,
called the **harness**. The harness talks to the model, and when the model asks for something
("please read `app.py`"), the harness does it and sends the result back.

```
            ┌───────────────────────── your harness ─────────────────────────┐
  you ───►  │  1. send the conversation + a list of tools to the LLM          │
            │  2. LLM replies: "please run read_file('app.py')"               │ ◄──► LLM API
            │  3. harness runs read_file, adds the result to the conversation │      (Groq, Gemini,
            │  4. go back to step 1 ... until the LLM replies with plain text │       OpenRouter, ...)
            └────────────────────────────────────────────────────────────────┘
                                   │ reads / writes / runs
                                   ▼
                             your project files
```

The model asks for a tool, the harness runs it, the result goes back to the model, and this
repeats until the model gives a final answer. This cycle is called the **agent loop**, and every
coding assistant is built around it. Today you will build the loop and everything around it.

## The phases

Do the phases in order. Each phase has a guide in [`docs/`](docs/) and a set of automatic tests.

| Phase | What you build | What you learn | Time |
|---|---|---|---|
| [0. Talk to the LLM](docs/phase-0.md) | A program that sends one prompt and prints the answer | An LLM API is an ordinary web request, and it remembers nothing between requests | 45 min |
| [1. Tools](docs/phase-1.md) | A `read_file` tool the model can ask for | The model never runs anything itself. It asks, and your program does the work | 1 hr |
| [2. The agent loop](docs/phase-2.md) | The loop, a chat mode with memory, slash commands | An agent is a loop around the API | 1.5 hr |
| [3. Write, run, stay safe](docs/phase-3.md) | `write_file`, `run_command`, permission prompts | Why a program that runs AI-written commands needs safety checks | 1 hr |
| [4. Skills](docs/phase-4.md) | Instruction files (`SKILL.md`) that the user or the model can load | Why you load knowledge only when it is needed | 1.5 hr |
| [5. Stretch goals](docs/phase-5.md) (optional) | Subagents, `AGENTS.md`, compaction | How to handle long and complex tasks | Any time left |

Before you start, read these three pages. They take about 20 minutes.

1. [Setup](docs/setup.md): get a free API key and make your first call.
2. [Primer](docs/primer.md): HTTP, JSON, environment variables and other basics. Skip the parts you already know.
3. [Contract](docs/contract.md): the exact rules your program must follow so the tests can check it.

Keep the [Glossary](docs/glossary.md) and [Troubleshooting](docs/troubleshooting.md) pages open
while you work.

## Quick start

```bash
# 1. Copy the starter code for your language into a folder called harness/
cp -r starter/python harness          # Python
cp -r starter/javascript harness      # or JavaScript

# 2. Tell the test runner how to start your program
cp harness.example.json harness.json  # JavaScript: edit the command inside it

# 3. Add your free API key (see docs/setup.md)
cp .env.example .env

# 4. Run your program against the real model
python harness/main.py                # JavaScript: node harness/index.js

# 5. Run the Phase 0 tests
python tests/run.py 0
```

If the `python` command is not found, use `python3` (macOS and Linux) or `py` (Windows) instead,
both in the terminal and in `harness.json`. On Windows, also use `copy` (or `xcopy /E` for folders)
instead of `cp`.

## How the tests work

The tests don't use a real model. The test runner starts a fake model server on your computer,
tells your program to use it, and then checks three things:

- what your program sent: the JSON of every request (messages, tools, tool results)
- what your program did: which files it created, which commands it ran, whether it asked for permission
- what your program printed, and whether it exited without crashing

Because the fake server gives scripted answers, the tests are free, work without internet and
take a few seconds.

```bash
python tests/run.py 0          # tests for one phase
python tests/run.py 0 1 2      # tests for several phases
python tests/run.py all        # all required phases (0 to 4)
python tests/run.py 3 -v       # also show your program's output for failed tests
python tests/run.py 3 -k deny  # only the tests with "deny" in their name
```

The test runner is written in Python, so you need Python 3.8 or newer installed even if you write
your harness in JavaScript.

When a test fails, read its message first. If you need more detail, open
[`tests/cases.py`](tests/cases.py) and find the test. Each test is about ten lines long and shows
exactly what it expects.

Passing the tests is not the end of a phase. Each guide also has a "Try it with a real model"
section. Real models behave less predictably than the fake one, so always try that part too.

## Rules for the day

- **Language.** Use Python, or JavaScript with Node.js 18 or newer. You may use libraries, but
  write the API calls and the agent loop yourself. Do not use an agent framework such as LangChain
  or the OpenAI Agents SDK. The point of the day is to build that part yourself.
- **Understand your code.** At the end of the day you will explain your harness in a one-to-one
  evaluation: what you built, how it works and why you made your choices. Every phase guide ends
  with a list of questions under "Be ready to explain". Use them to prepare.
- **AI assistants.** Follow your event's rules about using AI coding tools. Either way, you must
  be able to explain every part of your code.
- **Safety.** Your harness will run commands written by an AI. Test it inside a separate practice
  folder, never in your home folder, and keep the permission prompts switched on (Phase 3).

## What's in this repository

```
README.md                this page
harness.example.json     copy to harness.json; tells the tests how to start your program
.env.example             copy to .env; your model settings (never commit .env)
docs/
  setup.md               free model providers, API keys, first run
  primer.md              HTTP, JSON, environment variables, stdin/stdout, processes
  contract.md            the exact behaviour the tests check
  phase-0.md ... phase-5.md
  glossary.md            every term used in the guides
  troubleshooting.md     common errors and how to fix them
starter/
  python/main.py         Phase 0 starting point (no packages needed)
  javascript/index.js    Phase 0 starting point (no packages needed)
examples/
  skills/                sample skills to try in Phase 4
  playground/            a small project with bugs, for trying out your harness
tests/
  run.py                 the test runner
  cases.py               all the tests, grouped by phase
  mock_server.py         the fake model server
  framework.py           test runner internals
```
