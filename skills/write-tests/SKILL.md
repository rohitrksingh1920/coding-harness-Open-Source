---
name: write-tests
description: Write unit tests for a given source file, run them, and report the results.
---
# Write tests

Write unit tests for: $ARGUMENTS

1. Read the file with read_file and list the functions it contains.
2. For each function, cover a normal case, an edge case (empty input, zero, negative numbers...) and an error case if relevant.
3. Use the language's built-in test framework (Python: unittest, JavaScript: node:test) so nothing needs installing.
4. Save the tests next to the file as test_<name>.py (or <name>.test.js) with write_file.
5. Run them with run_command (python -m unittest -v test_<name>.py, or node --test).
6. Report which tests pass and fail. If a test fails because the CODE is wrong (not the test), say so clearly but do not change the code unless asked.
