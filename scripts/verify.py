"""Recompute every ratio, core ratio and level in a saved snapshot from its raw saved inputs, and print a
comparison with the values the collector stored.

Run: python3 scripts/verify.py SNAPSHOT.json.gz [--token SYMBOL]
Exit code 0 when everything matches, 1 when anything differs.
"""
import argparse, gzip, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from overhang.levels import NO_DEPTH_USD, SEVERE, WATCH  # noqa: E402  (thresholds only)

CORE_TRUST = 9


def recompute(r):
    oi = sum(l["oi_usd"] or 0 for l in r["perps"])
    venues = r.get("cex") or {}
    cex_up = sum(v["up"] for v in venues.values())
    cex_dn = sum(v["down"] for v in venues.values())
    core_up = sum(v["up"] for v in venues.values() if (v.get("trust") or 0) >= CORE_TRUST)
    core_dn = sum(v["down"] for v in venues.values() if (v.get("trust") or 0) >= CORE_TRUST)
    j = r.get("jup") or {}
    j_up, j_dn = j.get("up_usd") or 0.0, j.get("down_usd") or 0.0
    up, dn = cex_up + j_up, cex_dn + j_dn
    ratio = oi / min(up, dn) if min(up, dn) > 0 else None
    core = oi / min(core_up + j_up, core_dn + j_dn) if min(core_up + j_up, core_dn + j_dn) > 0 else None
    if min(up, dn) < NO_DEPTH_USD or not ratio:
        lv = "no depth"
    else:
        lv = "severe" if ratio >= SEVERE else "watch" if ratio >= WATCH else "none"
    return {"oi": oi, "up": up, "down": dn, "ratio": ratio, "core": core, "level": lv}


def saved_level(r):
    side = min(r.get("depth_up_usd") or 0, r.get("depth_down_usd") or 0)
    if side < NO_DEPTH_USD or not r.get("ratio"):
        return "no depth"
    return "severe" if r["ratio"] >= SEVERE else "watch" if r["ratio"] >= WATCH else "none"


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot")
    ap.add_argument("--token")
    a = ap.parse_args()
    s = json.loads(gzip.decompress(pathlib.Path(a.snapshot).read_bytes()))
    run = s.get("run") or {}
    print(f"snapshot {s['taken_at']}  run {run.get('run_id', 'n/a')}  complete {run.get('complete', 'not recorded')}  "
          f"calc version {run.get('calc_version', '1')}")
    print(f"{'token':>12} {'saved ratio':>12} {'recomputed':>12} {'saved core':>11} {'recomputed':>11} "
          f"{'saved level':>11} {'recomputed':>11}  match")
    bad = 0
    for r in sorted(s["rows"], key=lambda r: -(r.get("ratio") or 0)):
        if a.token and r["symbol"] != a.token.upper():
            continue
        c = recompute(r)
        ok = (same(c["ratio"], r.get("ratio")) and same(c["core"], r.get("ratio_core"))
              and same(c["oi"], r["oi_usd"]) and c["level"] == saved_level(r))
        bad += not ok
        f = lambda x: "n/a" if x is None else f"{x:,.3f}"
        print(f"{r['symbol']:>12} {f(r.get('ratio')):>12} {f(c['ratio']):>12} {f(r.get('ratio_core')):>11} "
              f"{f(c['core']):>11} {saved_level(r):>11} {c['level']:>11}  {'yes' if ok else 'NO'}")
    print(f"\n{bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
