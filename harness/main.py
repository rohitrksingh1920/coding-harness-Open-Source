import json
import os
import platform
import signal
import subprocess
import sys
import urllib.error
import urllib.request

MAX_STEPS = 20
MAX_TOOL_RESULT = 10_000


class HarnessError(Exception):
    pass


def load_dotenv(path):
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8-sig") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def call_llm(messages, tools=None):
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    if not base_url or not model:
        raise HarnessError("Please set LLM_BASE_URL and LLM_MODEL in .env.")
    body = {"model": model, "messages": messages}
    if tools is not None:
        body["tools"] = tools
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "User-Agent": "coding-harness/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(detail)
            detail = parsed.get("error", {}).get("message", detail)
        except (ValueError, AttributeError):
            pass
        raise HarnessError("API error %s: %s" % (exc.code, detail))
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise HarnessError("Could not reach the model API: %s" % exc)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise HarnessError("The model API returned an invalid response: %s" % exc)

    usage = data.get("usage") or {}
    if usage:
        print("[tokens: %s in, %s out]" % (
            usage.get("prompt_tokens", "?"), usage.get("completion_tokens", "?")), file=sys.stderr)
    choices = data.get("choices") or []
    if not choices or not isinstance(choices[0].get("message"), dict):
        raise HarnessError("The model API response did not contain an assistant message.")
    return choices[0]["message"]


def parse_args(argv):

    auto_yes = "--yes" in argv

    prompt = None
    if "-p" in argv:

        index = argv.index("-p")

        if index + 1 >= len(argv):
            raise HarnessError("-p requires a prompt")
        prompt = argv[index + 1]

    return prompt, auto_yes


def project_path(path):
    root = os.path.realpath(os.getcwd())
    target = os.path.realpath(os.path.join(root, path))
    try:
        inside = os.path.commonpath([root, target]) == root
    except ValueError:
        inside = False
    if not inside:
        raise ValueError("path must stay inside the project folder")
    return target


def read_file(path):
    try:
        with open(project_path(path), "r", encoding="utf-8") as source:
            content = source.read()
        return truncate(content, MAX_TOOL_RESULT)
    except (OSError, ValueError) as exc:
        return "Error: could not read %s: %s" % (path, exc)


def tool_definition(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def build_system_prompt(skills):
    cwd = os.getcwd()
    prompt = (
        "You are a practical coding assistant working in the user's project folder: %s.\n"
        "Operating system: %s.\n"
        "Inspect relevant files before changing them. Explain your plan briefly, make focused changes, "
        "and run appropriate checks when useful. Use project-relative paths.\n"
        "Tools: read_file reads project files; write_file changes a file and asks the user first; "
        "run_command runs a shell command and asks the user first; use_skill loads skill instructions; "
        "run_subagent delegates focused work with fresh history.\n"
        "Keep tool use focused. Treat tool errors as feedback and recover when possible."
    ) % (cwd, platform.system())
    if skills:
        prompt += "\n\nAvailable skills (their full instructions load only when used):\n"
        prompt += "\n".join("- %s: %s" % (name, skill["description"] or "No description")
                             for name, skill in sorted(skills.items()))
    agents_path = os.path.join(cwd, "AGENTS.md")
    if os.path.isfile(agents_path):
        try:
            with open(agents_path, encoding="utf-8-sig") as source:
                instructions = source.read()
            prompt += "\n\nProject instructions (from AGENTS.md):\n" + instructions
        except OSError as exc:
            print("Warning: could not read AGENTS.md: %s" % exc, file=sys.stderr)
    return prompt


def agent_loop(messages, tools, skills, auto_yes, allow_subagents=True):
    for _ in range(MAX_STEPS):
        try:
            if estimate_tokens(messages) > int(os.environ.get("LLM_CONTEXT_LIMIT", "100000")):
                messages[:] = compact_history(messages, tools)
            response = call_llm(messages, tools)
        except (HarnessError, ValueError) as exc:
            raise HarnessError(str(exc))
        calls = response.get("tool_calls") or []
        assistant_message = {"role": response.get("role", "assistant"), "content": response.get("content")}
        if calls:
            assistant_message["tool_calls"] = calls
        messages.append(assistant_message)
        if not calls:
            return response.get("content") or ""
        for call in calls:
            call_id = call.get("id", "")
            function = call.get("function") or {}
            name = function.get("name", "")
            arguments_json = function.get("arguments", "{}")
            print("  -> %s(%s)" % (name, arguments_json), file=sys.stderr)
            result = execute_tool(name, arguments_json, skills, auto_yes, allow_subagents)
            messages.append({"role": "tool", "tool_call_id": call_id,
                             "content": truncate(str(result), MAX_TOOL_RESULT)})
    return "Stopped: reached the step limit."


def print_help(skills):
    print("Commands: /help, /clear, /exit")
    if skills:
        print("Skills:")
        for name, skill in sorted(skills.items()):
            print("  /%s - %s" % (name, skill["description"] or "No description"))


def process_input(line, messages, tools, skills, auto_yes):
    stripped = line.strip()
    if stripped == "/exit":
        return False
    if stripped == "/clear":
        del messages[1:]
        print("Conversation cleared.")
        return True
    if stripped == "/help":
        print_help(skills)
        return True
    if stripped.startswith("/"):
        command, _, arguments = stripped[1:].partition(" ")
        if command in skills:
            messages.append({"role": "user", "content": skill_result(command, arguments, skills)})
        else:
            print("Unknown command: /%s" % command)
            return True
    else:
        messages.append({"role": "user", "content": line})
    try:
        answer = agent_loop(messages, tools, skills, auto_yes)
        if answer:
            print(answer)
    except HarnessError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return "error"
    return True


def ask_permission(description, auto_yes):
    if auto_yes:
        return True
    print("%s [y/N] " % description, end="", flush=True)
    answer = sys.stdin.readline()
    return answer.strip().lower() in ("y", "yes")


def write_file(path, content, auto_yes):
    if not ask_permission("Allow write_file to %s (%d characters)?" % (path, len(content)), auto_yes):
        return "Denied: the user did not allow this write."
    try:
        target = project_path(path)
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as destination:
            destination.write(content)
        return "Wrote %d characters to %s" % (len(content), path)
    except (OSError, ValueError) as exc:
        return "Error: could not write %s: %s" % (path, exc)


def run_command(command, auto_yes):
    if not ask_permission("Allow run_command: %s ?" % command, auto_yes):
        return "Denied: the user did not allow this command."
    try:
        timeout = float(os.environ.get("LLM_COMMAND_TIMEOUT", "30"))
        if timeout <= 0:
            timeout = 30
    except ValueError:
        timeout = 30
    try:
        process_options = {}
        if os.name == "nt":
            process_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            process_options["start_new_session"] = True
        process = subprocess.Popen(
            command,
            shell=True,
            cwd=os.getcwd(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            **process_options
        )
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            return truncate("exit code: %s\n%s%s" % (process.returncode, stdout, stderr), MAX_TOOL_RESULT)
        except subprocess.TimeoutExpired:
            if os.name == "nt":

                try:
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=5, check=False)
                except (OSError, subprocess.SubprocessError):
                    process.kill()
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    process.kill()
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            return "Error: command timed out after %s seconds" % timeout
    except (OSError, ValueError) as exc:
        return "Error: could not run command: %s" % exc


def discover_skills():
    skills = {}
    root = os.path.join(os.getcwd(), "skills")
    if not os.path.isdir(root):
        return skills
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return skills
    for folder in names:
        skill_file = os.path.join(root, folder, "SKILL.md")
        if not os.path.isfile(skill_file):
            continue
        try:
            with open(skill_file, encoding="utf-8-sig") as source:
                raw = source.read()
        except OSError:
            continue
        name, description, body = folder, "", raw
        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) == 3:
                for line in parts[1].splitlines():
                    if ":" not in line:
                        continue
                    key, value = line.split(":", 1)
                    if key.strip() == "name":
                        name = value.strip().strip("\"'") or folder
                    elif key.strip() == "description":
                        description = value.strip().strip("\"'")
                body = parts[2].lstrip("\r\n")
        skills[name] = {"folder": folder, "description": description, "body": body}
    return skills


def skill_result(name, arguments="", skills=None):
    skills = skills if skills is not None else discover_skills()
    skill = skills.get(name)
    if not skill:
        return "Error: unknown skill %s. Available skills: %s" % (name, ", ".join(sorted(skills)) or "none")
    body = skill["body"]
    if "$ARGUMENTS" in body:
        body = body.replace("$ARGUMENTS", arguments)
    elif arguments:
        body += "\n\nARGUMENTS: " + arguments
    return "Skill folder: skills/%s\n\n%s" % (skill["folder"], body)


def estimate_tokens(messages):
    return len(json.dumps(messages, ensure_ascii=False)) // 4


def compact_history(messages, tools):
    if len(messages) < 4:
        return messages
    system = messages[0]
    user_indexes = [i for i, message in enumerate(messages) if message.get("role") == "user"]
    if not user_indexes:
        return messages
    latest_user = user_indexes[-1]

    tail = messages[latest_user:]
    old = messages[1:latest_user]
    if not old:
        return messages
    summary_prompt = (
        "Summarize this earlier coding-assistant conversation for continuity. Keep key facts, "
        "decisions, project paths, and unfinished work. Be concise.\n\n" +
        json.dumps(old, ensure_ascii=False)
    )
    summary_message = call_llm([
        {"role": "system", "content": "You summarize conversation history accurately and briefly."},
        {"role": "user", "content": summary_prompt},
    ])
    summary = summary_message.get("content") or "Earlier conversation was compacted."

    return [system, {"role": "user", "content": "Summary of earlier conversation:\n" + summary},
            {"role": "assistant", "content": "Understood. I will continue from this summary."}] + tail


def run_subagent(task, skills, auto_yes):
    child_tools = build_tools(skills, allow_subagents=False)
    child_messages = [
        {"role": "system", "content": build_system_prompt(skills) +
         "\nYou are a subagent. Complete the assigned task and return a concise summary."},
        {"role": "user", "content": task},
    ]
    return agent_loop(child_messages, child_tools, skills, auto_yes, allow_subagents=False)


def truncate(value, limit):
    if len(value) <= limit:
        return value
    return value[:limit] + "\n[output truncated: %d more characters]" % (len(value) - limit)


def build_tools(skills, allow_subagents=True):
    tools = [
        tool_definition("read_file", "Read a UTF-8 text file inside the project folder.",
                        {"path": {"type": "string", "description": "Project-relative file path"}}, ["path"]),
        tool_definition("write_file", "Create or replace a UTF-8 text file inside the project folder. Requires user permission.",
                        {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
        tool_definition("run_command", "Run a shell command in the project folder. Requires user permission.",
                        {"command": {"type": "string"}}, ["command"]),
        tool_definition("use_skill", "Load a skill's full instructions by its name when they are useful.",
                        {"name": {"type": "string"}}, ["name"]),
    ]
    if allow_subagents:
        tools.append(tool_definition("run_subagent", "Delegate a focused research or coding task to a separate agent with fresh conversation history.",
                                     {"task": {"type": "string"}}, ["task"]))
    return tools


def execute_tool(name, arguments_json, skills, auto_yes, allow_subagents):
    try:
        args = json.loads(arguments_json) if isinstance(arguments_json, str) else arguments_json
        if not isinstance(args, dict):
            return "Error: tool arguments must be a JSON object"
        if name == "read_file":
            return read_file(args["path"])
        if name == "write_file":
            if not isinstance(args.get("path"), str) or not isinstance(args.get("content"), str):
                return "Error: write_file requires string path and content arguments"
            return write_file(args["path"], args["content"], auto_yes)
        if name == "run_command":
            if not isinstance(args.get("command"), str):
                return "Error: run_command requires a string command argument"
            return run_command(args["command"], auto_yes)
        if name == "use_skill":
            if not isinstance(args.get("name"), str):
                return "Error: use_skill requires a string name argument"
            return skill_result(args["name"], skills=skills)
        if name == "run_subagent":
            if not allow_subagents:
                return "Error: subagents cannot start another subagent"
            task = args.get("task")
            if not isinstance(task, str):
                return "Error: run_subagent requires a string task argument"
            return run_subagent(task, skills, auto_yes)
        return "Error: unknown tool %s" % name
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        return "Error: %s" % exc


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    load_dotenv(os.path.join(script_dir, "..", ".env"))
    load_dotenv(os.path.join(os.getcwd(), ".env"))
    try:
        prompt, auto_yes = parse_args(sys.argv[1:])
        skills = discover_skills()
        messages = [{"role": "system", "content": build_system_prompt(skills)}]
        tools = build_tools(skills)
        if prompt is not None:
            result = process_input(prompt, messages, tools, skills, auto_yes)
            return 1 if result == "error" else 0
        while True:
            try:
                line = input("> ")
            except EOFError:
                return 0
            if not line.strip():
                continue
            result = process_input(line, messages, tools, skills, auto_yes)
            if result is False:
                return 0
            if result == "error":
                return 1
    except HarnessError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
