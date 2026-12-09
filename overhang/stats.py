"""Per-run success and failure counts per data source, and simulated failures for testing."""
import os

STATS = {}
FAIL = {s.strip() for s in os.environ.get("OVERHANG_SIMULATE_FAIL", "").split(",") if s.strip()}


def note(source, ok):
    s = STATS.setdefault(source, {"ok": 0, "fail": 0})
    s["ok" if ok else "fail"] += 1


def simulated(source):
    return source in FAIL
