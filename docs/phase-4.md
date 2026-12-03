# Phase 4: Skills

Time: about 1.5 hours. Tests: `python tests/run.py 4`

## What you will build

Your program will support **skills**. A skill is a set of written instructions, sometimes with
scripts, that teaches the model how to do one particular job. Both the user and the model can
load a skill when it is needed.

```
$ ls skills/
explain  project-stats  write-tests

$ python harness/main.py
> /help
Commands: /help, /clear, /exit
Skills:
  /explain        - Explain a file or concept to a beginner programmer, step by step.
  /project-stats  - Count the files and lines of code in the current project, by file type, using a bundled script.
  /write-tests    - Write unit tests for a given source file, run them, and report the results.
> /explain calc.py
calc.py is a small calculator module. Let's go through it step by step...
> How big is this project?
  -> use_skill({"name": "project-stats"})
  -> run_command({"command": "python skills/project-stats/scripts/stats.py"})
The project has 4 Python files with 93 lines in total. The biggest file is test_calc.py.
```

## What you will learn

- Why the context window has to be used carefully
- **Progressive disclosure**: tell the model what is available, and give it the details only when
  it needs them
- How to read a simple file format: a short header followed by Markdown text
- The two ways a skill can start: the user asks for it, or the model chooses it

---

## How it works

### Why skills?

Imagine you want your assistant to write commit messages in your team's style, to write tests
with a particular framework, and to explain code to beginners. Each of these needs about a page of
instructions. You could put all of those pages into the system prompt, but then:

- every request would carry every page, which costs tokens and uses up your rate limit
- the model would read instructions that have nothing to do with the current task, which can
  confuse it
- with 50 skills, the system prompt would become huge

Skills avoid this with **progressive disclosure**:

1. The system prompt contains only a one-line summary of each skill: its name and a description.
   This is short and cheap.
2. The full instructions are loaded only when the skill is actually used.

Tools work the same way. The model sees a short list first, and the details arrive only when they
are needed.

### What a skill looks like

A skill is a folder inside `skills/`. It contains a file called `SKILL.md`, and it can contain
other files such as scripts:

```
skills/
  explain/
    SKILL.md
  project-stats/
    SKILL.md
    scripts/
      stats.py
```

`SKILL.md` has two parts. It starts with a short header between two `---` lines (this header is
called **frontmatter**). The instructions follow, written in Markdown:

```markdown
---
name: explain
description: Explain a file or concept to a beginner programmer, step by step.
---
# Explain

Explain $ARGUMENTS to a beginner programmer.
1. If it is a file in the project, read it first with read_file.
2. Start with ONE sentence saying what it does overall.
3. Then walk through it in small numbered steps, in plain words.
```

- `name` and `description` go into the system prompt. They form the list of available skills.
- Everything after the second `---` is the instructions. They are loaded only when the skill is used.
- `$ARGUMENTS` is replaced with whatever the user typed after the skill name.

### Two ways to load a skill

**The user loads it** by typing `/explain calc.py`.
Your program finds the skill `explain`, takes its instructions, replaces `$ARGUMENTS` with
`calc.py`, and sends the result as the user's message. The model then follows the instructions.

**The model loads it.** The user asks "How big is this project?". The model sees `project-stats`
in the list of skills in its system prompt, and calls the tool `use_skill` with
`{"name": "project-stats"}`. Your program returns the skill's instructions as the tool result. The
model reads them and follows them, which may involve more tool calls.

### Skills with scripts

A skill can include scripts, and its instructions can tell the model to run them with the
`run_command` tool from Phase 3. For that, the model needs to know where the skill's folder is.
So whenever you load a skill, put its folder path at the top:

```
Skill folder: skills/project-stats

# Project stats
Run `python skills/project-stats/scripts/stats.py` and report the totals to the user.
```

Scripts are useful for jobs that models do badly. Counting lines accurately is one example. A
small script gives the right answer every time; a model may not.

---

## Your tasks

### Task 1: Find the skills

When your program starts, look for files matching `skills/*/SKILL.md` in the working directory.
For each file, read the `name` and `description` from the header and keep the instructions that
follow it. Store the skills in a dictionary (or a JavaScript object) with the name as the key. If
there is no `skills/` folder, there are simply no skills. That is not an error.

### Task 2: List the skills in the system prompt

Add a section to the system prompt with one line per skill, in the form `- name: description`.
Also explain that a skill can be loaded with the `use_skill` tool. Don't include the instructions
themselves.

### Task 3: Load a skill with `/name arguments`

In your slash command code, check whether the command is the name of a skill. If it is, build the
skill text: the folder path, then the instructions with `$ARGUMENTS` replaced by what the user
typed after the name. Then treat that text as the user's message.

If the instructions don't contain `$ARGUMENTS` but the user typed something after the name, add
it at the end, for example `ARGUMENTS: calc.py`.

An unknown command still prints `Unknown command: /word`. Make `/help` list the skills too.

### Task 4: The `use_skill` tool

Add a tool called `use_skill` with one argument, `name`. It returns the same skill text as Task 3
(folder path and instructions). If no skill has that name, return an error message that lists the
skills that do exist.

### Task 5: Write your own skill

Create at least one useful skill of your own, in the `skills/` folder of the project you will use
for your demo (for example `~/playground/skills/`). Also keep a copy in your repository, for example
in `my-skills/`, so the evaluators can read it. You will show it in your evaluation.

### Pseudocode

```
function load_skills():
    skills = empty dictionary
    if there is no "skills" folder:
        return skills
    for each folder F inside "skills":
        if the file F/SKILL.md exists:
            text = read F/SKILL.md
            header, instructions = split_frontmatter(text)
            name = header["name"], or the folder name if there is no name
            skills[name] = {
                name: name,
                description: header["description"],
                instructions: instructions,
                folder: "skills/" + F
            }
    return skills

function split_frontmatter(text):
    if text does not start with "---":
        return empty header, text
    header_text  = the lines between the first "---" and the second "---"
    instructions = everything after the second "---"
    header = empty dictionary
    for each line in header_text that looks like "key: value":
        header[key] = value, with spaces trimmed
    return header, instructions

function render_skill(skill, arguments):
    text = skill.instructions
    if text contains "$ARGUMENTS":
        replace "$ARGUMENTS" in text with arguments
    else if arguments is not empty:
        text = text + "\n\nARGUMENTS: " + arguments
    return "Skill folder: " + skill.folder + "\n\n" + text

in handle_input, when the line is "/word rest":
    handle /exit, /clear and /help as before (/help now also lists the skills)
    if word is the name of a skill:
        line = render_skill(SKILLS[word], rest)
        continue below as a normal user message
    otherwise:
        print "Unknown command: /" + word
        return

tool use_skill(name):
    if name is not in SKILLS:
        return "Error: unknown skill " + name + ". Available skills: " + all skill names
    return render_skill(SKILLS[name], "")
```

### Language notes

**Python**

- Find the files with `pathlib.Path("skills").glob("*/SKILL.md")`, or with `os.listdir("skills")`.
- Split the header from the instructions with `text.split("---", 2)`. For a file that starts with
  `---`, this returns three parts: an empty string, the header, and the instructions. The `2` makes
  sure a `---` inside the instructions doesn't split them again.
- `"/explain calc.py".partition(" ")` returns `("/explain", " ", "calc.py")`: the command and the
  rest in one step.

**JavaScript**

- Find the files with `fs.readdirSync("skills")` and `fs.existsSync(path.join("skills", name, "SKILL.md"))`.
- This regular expression splits the header from the instructions:
  `/^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$/`. Group 1 is the header, group 2 the instructions.
- `text.replaceAll("$ARGUMENTS", args)` replaces every occurrence.
- Always write the folder path with forward slashes (`skills/explain`), also on Windows.

You don't need a YAML library. Reading simple `key: value` lines yourself is enough.

---

## Check your work

### Run the tests

```bash
python tests/run.py 4
python tests/run.py all
```

| Test | What it checks |
|---|---|
| advertises skill names + descriptions in the system prompt (not the full body) | Tasks 1 and 2 |
| works normally when there is no skills/ folder | Task 1 |
| /skill-name loads the skill's instructions into the conversation | Task 3, including removing the header |
| /skill-name arguments replace $ARGUMENTS, or are added at the end | Task 3 |
| unknown /command, /help lists the skills, skills in chat mode | Task 3 |
| use_skill: advertised, returns the instructions and the folder, error for an unknown name | Task 4 |
| end-to-end: load a skill, then run its bundled script | Tasks 3 and 4 together with Phase 3 |

### Try it with a real model

Copy the practice project and the example skills into a separate folder:

```bash
cp -r examples/playground ~/playground
cp -r examples/skills ~/playground/skills
cd ~/playground
python <path-to-this-repo>/harness/main.py
```

Then try:

```
> /help
> /explain calc.py
> How many lines of code does this project have?
> /write-tests utils.py
```

For the third question, check whether the model chooses the `project-stats` skill by itself. If
it doesn't, improve the skill's description (the model decides from the description), or explain
skills more clearly in your system prompt.

## Common problems

| What you see | What is probably wrong |
|---|---|
| The model receives the `---` header | Remove everything up to and including the second `---` before you send the instructions. |
| A skill name ends with `\r` on Windows | The file has Windows line endings. Use `.strip()` (Python) or `.trim()` (JavaScript) on names and values. |
| `/help` shows no skills | Skills are found relative to the working directory. Start your harness inside the folder that contains `skills/`. |
| The model can't find the skill's script | You didn't include the skill's folder path when you loaded it. |

## Be ready to explain

1. What is progressive disclosure? Why not put every skill's full instructions in the system prompt?
2. What happens, message by message, when I type `/explain calc.py`?
3. What happens when the model decides to use a skill by itself? How is that different from question 2?
4. How does a skill's script get run? Which part you built earlier makes that possible?
5. Show me the skill you wrote. Why is it useful?
6. What is the difference between a skill and a tool?

Next: [Phase 5: Stretch goals](phase-5.md)
