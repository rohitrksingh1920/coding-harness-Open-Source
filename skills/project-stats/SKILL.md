---
name: project-stats
description: Count the files and lines of code in the current project, by file type, using a bundled script.
---
# Project stats

Do not count lines yourself - language models are bad at counting. Use the bundled script instead.

1. Run this command with run_command (the path is relative to the project folder):
   python skills/project-stats/scripts/stats.py
   (on Windows, use py instead of python if python is not found)
2. Summarise the result for the user in 2-3 sentences: total files, total lines, and the biggest file.
