"""Print the top 25 by OI / smaller depth side and the spread of ratios, from the latest snapshot
(or a file given as the first argument)."""
import gzip, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from overhang.net import DATA  # noqa: E402

f = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((DATA / "snapshots").glob("*/*/*/*.json.gz"))[-1]
s = json.loads(gzip.decompress(f.read_bytes()))
rows = [r for r in s["rows"] if r["ratio"]]
print(f"snapshot {s['taken_at']}  tokens {len(s['rows'])}  with ratio {len(rows)}  run {s['duration_s']}s  "
      f"jupiter calls {s['jupiter_calls']}\n")
k = lambda x: f"{x / 1e3:,.0f}"
print("| # | Token | OI $M | Lean | CEX +2% / -2% $k | Jupiter +/- $k | Total smaller side $k | OI / depth | Core-only ratio |")
print("|---|---|---|---|---|---|---|---|---|")
for i, r in enumerate(sorted(rows, key=lambda r: -r["ratio"])[:25], 1):
    j = r["jup"] or {}
    rc = f"{r['ratio_core']:,.0f}x" if r.get("ratio_core") else "n/a"
    print(f"| {i} | {r['symbol']} | {r['oi_usd'] / 1e6:.1f} | {r['lean']} | {k(r['cex_up_usd'])} / {k(r['cex_down_usd'])} | "
          f"{k(j.get('up_usd') or 0)} / {k(j.get('down_usd') or 0)} | {k(min(r['depth_up_usd'], r['depth_down_usd']))} | "
          f"{r['ratio']:,.1f}x | {rc} |")


def spread(name, vals):
    v = sorted(vals)
    q = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]
    print(f"\n{name} (n={len(v)}): min {v[0]:.2f}  p10 {q(.1):.2f}  p25 {q(.25):.2f}  median {q(.5):.2f}  "
          f"p75 {q(.75):.2f}  p90 {q(.9):.2f}  max {v[-1]:.2f}")
    for lo, hi in ((0, 1), (1, 2), (2, 5), (5, 10), (10, 25), (25, 50), (50, 100), (100, 1e18)):
        n = sum(lo <= x < hi for x in v)
        print(f"  {lo:>4}x to {'more' if hi > 1e17 else str(hi) + 'x':>5}: {n:3d} {'#' * n}")


spread("OI / smaller depth side, all centralised + Jupiter", [r["ratio"] for r in rows])
spread("Same, core exchanges (trust 9-10) + Jupiter", [r["ratio_core"] for r in rows if r.get("ratio_core")])
lean = {}
for r in s["rows"]:
    lean[r["lean"]] = lean.get(r["lean"], 0) + 1
print("\nfunding lean:", lean)
print("no Jupiter route:", [r["symbol"] for r in s["rows"] if not r["jup"]])
print("skipped:", s["skipped"])
