"""Find tokens that crossed a warning line between the last two snapshots and stamp each on
Solana devnet with a memo. Warnings that could not be stamped yet are retried on the next run.

Run: python3 -m overhang.warn
The devnet keypair path comes from OVERHANG_STAMP_KEY (default .local/devnet-stamper.json).
"""
import json, os, pathlib, subprocess
from .net import DATA, ROOT
from .levels import RANK, level, snapshots, warnings

KEY = pathlib.Path(os.environ.get("OVERHANG_STAMP_KEY") or ROOT / ".local" / "devnet-stamper.json")
LOG = DATA / "warnings.jsonl"


def memo_text(w):
    return f"overhang|{w['symbol']}|{w['level']}|{w['ratio']:.1f}x|{w['taken_at']}"


def stamp(text):
    if not KEY.exists():
        return {"error": "no stamping key on this machine"}
    p = subprocess.run(["node", str(ROOT / "overhang" / "memo.mjs"), str(KEY), text],
                       capture_output=True, text=True, timeout=120)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": "memo sender gave no answer"}


def main():
    snaps = snapshots()
    known = warnings()
    seen = {(w["coin_id"], w["taken_at"], w["level"]) for w in known}
    new = []
    if len(snaps) >= 2:
        (_, prev, _), (t, cur, _) = snaps[-2], snaps[-1]
        for cid, r in cur.items():
            if cid not in prev:
                continue  # first sighting is a baseline, not a crossing
            lv, lp = level(r), level(prev[cid])
            if lv in ("watch", "severe") and RANK[lv] > RANK[lp] and (cid, t, lv) not in seen:
                new.append({"coin_id": cid, "symbol": r["symbol"], "level": lv, "from": lp,
                            "ratio": r["ratio"], "taken_at": t})
    all_w = known + new
    for w in all_w:
        if w.get("signature"):
            continue
        w["memo"] = memo_text(w)
        res = stamp(w["memo"])
        if res.get("signature"):
            w.update(signature=res["signature"], slot=res["slot"], signer=res["signer"], cluster="devnet")
            w.pop("stamp_error", None)
        else:
            w["stamp_error"] = res.get("error", "unknown")
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(w) + "\n" for w in all_w))
    tmp.rename(LOG)
    for w in new:
        print("crossing", w["symbol"], w["from"], "->", w["level"], f"{w['ratio']:.1f}x",
              w.get("signature") or w.get("stamp_error"))
    print(f"warnings total {len(all_w)}, new {len(new)}, unstamped {sum(1 for w in all_w if not w.get('signature'))}")


if __name__ == "__main__":
    main()
