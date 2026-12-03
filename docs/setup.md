# Setup

This page takes about 15 minutes. Do it before anything else.

## 1. Install the tools

| Tool | Why you need it | How to check |
|---|---|---|
| Python 3.8 or newer | The test runner is written in Python. You need it even if you code in JavaScript. | `python --version`. If that fails, try `python3 --version` (macOS, Linux) or `py --version` (Windows). |
| Node.js 18 or newer | Only if you write your harness in JavaScript | `node --version` |
| A terminal and a code editor | VS Code works well | |
| Git (optional) | To download this repository and save your work | `git --version` |

## 2. Get a free API key

An API key is a secret password that lets your program use a model provider's service.

All the providers below accept requests in the same format, so your code will work with any of
them. To switch providers, you change three settings and nothing else.

Pick one main provider and one backup. Free plans limit how many requests you can send per
minute (this is called a **rate limit**). When many students use the same provider on the same
network, you may hit that limit. If that happens, switch to your backup.

Model names change often. The names below worked when this guide was written. Check the
provider's model list, and choose a model that supports "tool use" or "function calling". You
need this from Phase 1 onwards.

### Option A: Groq (recommended)

Free, no credit card, and very fast.

1. Sign up at <https://console.groq.com> and create a key on the **API Keys** page.
2. Use these settings:
   ```
   LLM_BASE_URL=https://api.groq.com/openai/v1
   LLM_API_KEY=gsk_...
   LLM_MODEL=openai/gpt-oss-120b
   ```
   Other models that support tool use are listed at <https://console.groq.com/docs/models>.
3. You can see your limits (requests and tokens per minute) on the **Limits** page of the console.

### Option B: Google Gemini (good backup)

Free, with fairly high limits. You need a Google account.

1. Create a key at <https://aistudio.google.com/apikey>.
2. Use these settings:
   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
   LLM_API_KEY=your_key
   LLM_MODEL=gemini-2.5-flash
   ```
   Google releases new "Flash" models regularly. Check the current name in AI Studio.

### Option C: OpenRouter (many free models with one key)

1. Create a key at <https://openrouter.ai/keys>.
2. Use these settings:
   ```
   LLM_BASE_URL=https://openrouter.ai/api/v1
   LLM_API_KEY=sk-or-...
   LLM_MODEL=openrouter/free
   ```
   `openrouter/free` picks a free model for you, and it only picks models that support what your
   request needs, such as tool use. You can also choose a specific model whose name ends in `:free`.
   Only use `:free` models or `openrouter/free`; other models cost money.

### Option D: Ollama (runs on your laptop, no key, no internet needed)

Useful if the internet connection is poor. Your laptop needs at least 8 GB of RAM.

1. Install Ollama from <https://ollama.com>, then run `ollama pull qwen2.5-coder:7b`.
2. Use these settings:
   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=qwen2.5-coder:7b
   ```
   Small models like this one are much worse at using tools than the cloud models. If your harness
   behaves strangely with Ollama, try a cloud provider before you assume your code is wrong.

## 3. Put your settings in a `.env` file

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

Open `.env`. Keep one provider's settings, put a `#` in front of the others (or delete them),
and paste in your key.

- Never commit `.env` to git or share your key. This repository's `.gitignore` already excludes
  `.env`. If your key leaks, delete it on the provider's website and create a new one.
- The starter code reads `.env` when it starts. It never replaces a setting that is already set
  in the environment. This matters for the tests: the test runner sets `LLM_BASE_URL` to point at
  the fake server, and your `.env` must not change that. If you rewrite the loader, keep this rule.

## 4. Copy the starter and make your first call

```bash
cp -r starter/python harness          # or: cp -r starter/javascript harness
cp harness.example.json harness.json
```

If you use JavaScript, change `harness.json` to:

```json
{ "command": ["node", "harness/index.js"] }
```

If `python` is not found on your computer, use `"python3"` (macOS, Linux) or `"py"` (Windows) in
`harness.json`, and use the same word wherever this guide says `python`.

Now run it:

```bash
python harness/main.py      # JavaScript: node harness/index.js
```

You should see a short greeting written by the model. If you see an error instead, check
[Troubleshooting](troubleshooting.md).

## 5. Run the tests

```bash
python tests/run.py 0
```

You should see `4 passed, 4 failed`. This is expected. The starter already makes the API call,
and the four failing tests are your tasks for Phase 0. Now open [Phase 0](phase-0.md).

## Optional: use the fake server by hand

The test runner's fake model server can also be started on its own:

```bash
python tests/mock_server.py
```

It prints the settings to use, for example `LLM_BASE_URL=http://127.0.0.1:54321/v1`. Open a
second terminal, set those values, and run your harness there. The fake server answers every
request with the same short reply. This is useful when you want to test your program without
using up your free rate limit.
