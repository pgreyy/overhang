"""Compare the latest snapshot with the previous usable one and record level changes.

- A rise into Watch or Severe is a warning and is stamped on Solana devnet with a memo, unless the same
  token and level was stamped in the previous 24 hours: then it is a re-entry, shown on the site only.
- A fall to a lower level is a recovery, shown on the site only.
- Nothing is stamped if the latest run missed required coverage, or for a token whose own data is incomplete.
- Each warning keeps three times: observed (when the token's data was read), calculated (when this step found
  the crossing) and confirmed (block time of the devnet transaction).

Run: python3 -m overhang.warn
Settings: OVERHANG_STAMP_KEY (devnet keypair path), OVERHANG_MEMO_OMIT_RATIO=1 to leave the ratio out of memos.
"""
import datetime as dt, json, os, pathlib, subprocess, urllib.request
from .net import DATA, ROOT
from .levels import RANK, event_kind, level, run_complete, snapshots, warnings

KEY = pathlib.Path(os.environ.get("OVERHANG_STAMP_KEY") or ROOT / ".local" / "devnet-stamper.json")
LOG = DATA / "warnings.jsonl"
RPC = os.environ.get("OVERHANG_DEVNET_RPC") or "https://api.devnet.solana.com"
OMIT_RATIO = os.environ.get("OVERHANG_MEMO_OMIT_RATIO", "0") == "1"
COOLDOWN_H = 24


def memo_text(w):
    if OMIT_RATIO:
        return f"overhang|{w['symbol']}|{w['level']}|{w['taken_at']}"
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


def block_time(slot):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getBlockTime", "params": [slot]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read()).get("result")
    except Exception:
        return None


def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat(timespec="seconds") if ts else None


def save(all_w):
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(w) + "\n" for w in all_w))
    tmp.rename(LOG)


def main():
    snaps = snapshots()
    known = warnings()
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    # Fill confirmed block times for earlier stamps that lack one.
    for w in known:
        if w.get("signature") and not w.get("confirmed_at") and w.get("slot"):
            w["confirmed_at"] = iso(block_time(w["slot"]))

    if not snaps:
        print("no snapshots")
        return
    t, cur, raw = snaps[-1]
    if run_complete(raw) is not True:
        reasons = "; ".join((raw.get("run") or {}).get("reasons") or ["no coverage record"])
        save(known)
        print(f"latest snapshot {t} is incomplete ({reasons}): nothing stamped")
        return
    prev_snap = next((s for s in reversed(snaps[:-1]) if run_complete(s[2]) is not False), None)
    if prev_snap is None:
        save(known)
        print("no earlier usable snapshot: nothing to compare")
        return
    _, prev, _ = prev_snap

    seen = {(w["coin_id"], w["taken_at"], w["level"]) for w in known}
    new = []
    t_dt = dt.datetime.fromisoformat(t)
    for cid, r in cur.items():
        if cid not in prev:
            continue  # first sighting is a baseline, not a crossing
        lv, lp = level(r), level(prev[cid])
        if RANK[lv] == RANK[lp] or (cid, t, lv) in seen:
            continue
        ev = {"coin_id": cid, "symbol": r["symbol"], "level": lv, "from": lp, "ratio": r.get("ratio"),
              "taken_at": t, "observed_at": r.get("observed_at") or t, "calculated_at": now}
        if RANK[lv] < RANK[lp]:
            ev.update(kind="recovery", onchain=False)
        elif not r.get("complete", False):
            ev.update(kind="not stamped", onchain=False, note="this token's data was incomplete")
        else:
            recent = [w for w in known + new if w["coin_id"] == cid and w["level"] == lv
                      and event_kind(w) == "warning" and w.get("signature")
                      and t_dt - dt.datetime.fromisoformat(w["taken_at"]) < dt.timedelta(hours=COOLDOWN_H)]
            if recent:
                ev.update(kind="re-entry", onchain=False, note=f"stamped within the last {COOLDOWN_H} hours")
            else:
                ev.update(kind="warning", onchain=True)
        new.append(ev)

    all_w = known + new
    for w in all_w:
        if event_kind(w) != "warning" or w.get("signature"):
            continue
        w["memo"] = memo_text(w)
        res = stamp(w["memo"])
        if res.get("signature"):
            w.update(signature=res["signature"], slot=res["slot"], signer=res["signer"], cluster="devnet",
                     confirmed_at=iso(res.get("block_time")) or iso(block_time(res["slot"])))
            w.pop("stamp_error", None)
        else:
            w["stamp_error"] = res.get("error", "unknown")
    save(all_w)
    for w in new:
        print(event_kind(w), w["symbol"], w["from"], "->", w["level"],
              f"{w['ratio']:.1f}x" if w.get("ratio") else "", w.get("signature") or w.get("stamp_error") or "")
    print(f"events total {len(all_w)}, new {len(new)}, "
          f"unstamped warnings {sum(1 for w in all_w if event_kind(w) == 'warning' and not w.get('signature'))}")


if __name__ == "__main__":
    main()
