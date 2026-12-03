"""Count files and lines of code per file extension. Skips hidden folders and the skills folder."""
import os
from collections import defaultdict

SKIP_DIRS = {".git", "node_modules", "__pycache__", "skills", ".venv", "venv"}
totals = defaultdict(lambda: [0, 0])  # extension -> [files, lines]
biggest = ("", 0)

for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
    for name in files:
        path = os.path.join(root, name)
        ext = os.path.splitext(name)[1] or "(none)"
        try:
            with open(path, encoding="utf-8") as f:
                lines = sum(1 for _ in f)
        except (UnicodeDecodeError, OSError):
            continue  # skip binary / unreadable files
        totals[ext][0] += 1
        totals[ext][1] += lines
        if lines > biggest[1]:
            biggest = (path, lines)

print("%-10s %6s %8s" % ("type", "files", "lines"))
for ext, (n, lines) in sorted(totals.items(), key=lambda kv: -kv[1][1]):
    print("%-10s %6d %8d" % (ext, n, lines))
print("TOTAL: %d files, %d lines" % (sum(v[0] for v in totals.values()), sum(v[1] for v in totals.values())))
if biggest[0]:
    print("Biggest file: %s (%d lines)" % (biggest[0], biggest[1]))
