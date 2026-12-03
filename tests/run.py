#!/usr/bin/env python3
"""
Test runner for the "Build Your Own Coding Harness" project.

Usage (from the repository root):
    python tests/run.py 0          # run Phase 0 tests
    python tests/run.py 2 3        # run Phase 2 and Phase 3 tests
    python tests/run.py all        # run Phases 0-4 (the required ones)
    python tests/run.py 5          # run the optional stretch tests
    python tests/run.py 3 -v       # verbose: show your harness's output on failure
    python tests/run.py 3 -k deny  # only tests whose name contains "deny"

How it works:
  * Reads harness.json to learn how to start YOUR harness.
  * For every test it starts a fake LLM server (tests/mock_server.py), creates a
    fresh temporary folder with some files in it, and runs your harness inside
    that folder with LLM_BASE_URL pointing at the fake server.
  * It then checks what your harness printed, which files exist, and the exact
    JSON requests your harness sent to the fake server.

Only the Python standard library is used (Python 3.8+).
"""

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from framework import CASES, CheckFailed, Ctx, PHASE_TITLES, REQUIRED_PHASES, load_command  # noqa: E402


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv):
    verbose = "-v" in argv or "--verbose" in argv
    keyword = None
    if "-k" in argv:
        i = argv.index("-k")
        keyword = argv[i + 1] if i + 1 < len(argv) else None
        argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if not a.startswith("-")]
    if not args:
        print(__doc__)
        return 2
    phases = []
    for a in args:
        if a == "all":
            phases.extend(REQUIRED_PHASES)
        elif a.isdigit() and int(a) in PHASE_TITLES:
            phases.append(int(a))
        else:
            print("Unknown phase %r. Use 0-5 or 'all'." % a)
            return 2

    import cases  # noqa: F401  (registers the test cases)

    command = load_command()
    print("Harness command: %s\n" % " ".join(command))

    passed = failed = 0
    failures = []
    for phase in sorted(set(phases)):
        selected = [c for c in CASES if c["phase"] == phase and (not keyword or keyword in c["name"])]
        print(PHASE_TITLES[phase])
        for c in selected:
            ctx = Ctx(command, verbose)
            try:
                c["fn"](ctx)
                passed += 1
                print("  [PASS] %s" % c["name"])
            except CheckFailed as e:
                failed += 1
                failures.append(c["name"])
                print("  [FAIL] %s\n      %s" % (c["name"], e))
                if verbose:
                    print(ctx.debug_dump())
            except Exception:
                failed += 1
                failures.append(c["name"])
                print("  [ERROR] %s (the test itself hit an unexpected problem)" % c["name"])
                print("      " + traceback.format_exc().replace("\n", "\n      "))
                if verbose:
                    print(ctx.debug_dump())
            finally:
                ctx.cleanup()
        print()

    print("=" * 60)
    print("%d passed, %d failed" % (passed, failed))
    if failed and not verbose:
        print("Tip: add -v to see your harness's output and the requests it sent.")
    if not failed:
        print("All selected tests passed. Nice work!")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
