"""Structured events. Silent unless COPRIME_TRACE is set; never writes to stdout."""
from __future__ import annotations

import json
import os
import sys
import time
from contextlib import contextmanager

TRACE = bool(os.environ.get("COPRIME_TRACE"))


def event(name: str, **fields) -> None:
    if TRACE:
        print(json.dumps({"event": name, **fields}, default=str), file=sys.stderr)


@contextmanager
def span(name: str, **fields):
    start = time.perf_counter()
    try:
        yield
    finally:
        event(name, ms=round((time.perf_counter() - start) * 1000, 3), **fields)

# TODO: exporters (OpenTelemetry, Prometheus). One function per backend, same signature as event().
