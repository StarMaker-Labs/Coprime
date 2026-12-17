#!/usr/bin/env python3
"""Conformance: ./resonate must print the reference output. Emits GitHub annotations on failure."""
import os, shlex, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = int(os.environ.get("CONFORMANCE_TIMEOUT", "45"))
MAX_ANNOTATIONS = 15
ENTRYPOINT = "resonate"


def annotate(title, msg):
    msg = msg.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::error title={title}::{msg}")


def command(path):
    if os.access(path, os.X_OK):
        return [path]
    with open(path, "rb") as f:
        first = f.readline().decode("utf-8", "replace").strip()
    if first.startswith("#!"):
        return shlex.split(first[2:]) + [path]
    return ["sh", path]


def main():
    entry = os.path.join(os.getcwd(), ENTRYPOINT)
    if not os.path.isfile(entry):
        annotate("conformance", f"./{ENTRYPOINT} does not exist")
        return 1
    golden = subprocess.run([sys.executable, os.path.join(HERE, "oracle.py")],
                            capture_output=True, text=True, check=True).stdout
    try:
        p = subprocess.run(command(entry), capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        annotate("conformance", f"./{ENTRYPOINT} did not finish within {TIMEOUT}s")
        return 1
    out = p.stdout.replace("\r\n", "\n")
    if p.returncode != 0:
        tail = (p.stderr or "").strip().splitlines()[-MAX_ANNOTATIONS:]
        annotate("conformance", f"./{ENTRYPOINT} exited with {p.returncode}\n" + "\n".join(tail))
        return 1
    if out.rstrip("\n") == golden.rstrip("\n"):
        print("conformance: ok")
        return 0
    want, got = golden.rstrip("\n").split("\n"), out.rstrip("\n").split("\n")
    shown = 0
    for i in range(max(len(want), len(got))):
        w = want[i] if i < len(want) else "<nothing>"
        g = got[i] if i < len(got) else "<nothing>"
        if w != g:
            annotate("conformance", f"line {i + 1}: expected {w!r}, got {g!r}")
            shown += 1
            if shown >= MAX_ANNOTATIONS:
                break
    if p.stderr.strip():
        annotate("conformance", "stderr: " + p.stderr.strip()[-1500:])
    return 1


if __name__ == "__main__":
    sys.exit(main())
