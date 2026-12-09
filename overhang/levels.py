"""Shared rules: warning levels, snapshot loading, prices."""
import gzip, json
from .net import DATA

WATCH = 25.0
SEVERE = 100.0
NO_DEPTH_USD = 1000.0   # smaller side below this counts as "no depth" and is never flagged
RANK = {"no depth": 0, "none": 0, "watch": 1, "severe": 2}


def smaller_side(r):
    return min(r.get("depth_up_usd") or 0.0, r.get("depth_down_usd") or 0.0)


def level(r):
    if smaller_side(r) < NO_DEPTH_USD or not r.get("ratio"):
        return "no depth"
    if r["ratio"] >= SEVERE:
        return "severe"
    if r["ratio"] >= WATCH:
        return "watch"
    return "none"


def price(r):
    """Spot index price from the perp venues; older snapshots fall back to the Jupiter mid price."""
    if r.get("price_usd"):
        return r["price_usd"]
    j = r.get("jup") or {}
    if j.get("ref_buy") and j.get("ref_sell"):
        return (j["ref_buy"] + j["ref_sell"]) / 2
    return None


def snapshots():
    """All snapshots, oldest first, as (taken_at, {coin_id: row}, raw)."""
    out = []
    for f in sorted((DATA / "snapshots").glob("*/*/*/*.json.gz")):
        try:
            s = json.loads(gzip.decompress(f.read_bytes()))
        except Exception:
            continue
        out.append((s["taken_at"], {r["coin_id"]: r for r in s["rows"]}, s))
    out.sort(key=lambda x: x[0])
    return out


def warnings():
    f = DATA / "warnings.jsonl"
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()]


def run_complete(raw):
    """True or False for runs that recorded coverage; None for older snapshots that did not."""
    return (raw.get("run") or {}).get("complete")


def last_complete(snaps):
    """Latest snapshot whose run met required coverage (older unrecorded snapshots count, labelled legacy)."""
    for s in reversed(snaps):
        if run_complete(s[2]) is not False:
            return s
    return None


def event_kind(w):
    return w.get("kind", "warning")
