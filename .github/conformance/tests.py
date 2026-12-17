#!/usr/bin/env python3
"""Tests: run the repository's own tests/. GitHub annotations on failure."""
import os, subprocess, sys

TIMEOUT = int(os.environ.get("TESTS_TIMEOUT", "150"))
MAX_ANNOTATED = 15
FAILED = ("FAILED ", "ERROR ", "FAIL: ", "ERROR: ")


def annotate(title, msg):
    msg = msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::error title={title}::{msg}")


def main():
    if not os.path.isdir("tests"):
        print("tests: there is no tests/ folder")
        return 0
    try:
        import pytest  # noqa: F401
        cmd = [sys.executable, "-m", "pytest", "-q", "-rfE",
               "-p", "no:cacheprovider", "tests"]
    except ImportError:
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
    wide = {**os.environ, "COLUMNS": "240"}  # whole summary lines
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=TIMEOUT, env=wide)
    except subprocess.TimeoutExpired:
        annotate("tests", f"the tests did not finish within {TIMEOUT}s")
        return 1
    lines = (p.stdout + "\n" + p.stderr).strip().splitlines()
    print("\n".join(lines))
    if p.returncode in (0, 5):  # 5: nothing to collect
        return 0
    failed = [l for l in lines if l.startswith(FAILED)]
    shown = failed[:MAX_ANNOTATED] or lines[-MAX_ANNOTATED:]
    if len(failed) > MAX_ANNOTATED:
        shown.append(f"... and {len(failed) - MAX_ANNOTATED} more")
    if lines and lines[-1] not in shown:
        shown.append(lines[-1])
    annotate("tests", "\n".join(shown))
    return 1


if __name__ == "__main__":
    sys.exit(main())
