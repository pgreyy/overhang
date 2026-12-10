"""View model for the site: shapes the latest complete snapshot, stored history and the warning records into
plain dicts the page units read. Reads only; the scorecard maths stays in sitedata."""
import datetime as dt, statistics
from .levels import NO_DEPTH_USD, event_kind, level, run_complete, smaller_side
from .sitedata import LARGE_MOVE, MIN_SAMPLE, STALE_H, WINDOW_H, hit_rates, scorecard_rows, what_changed, window_swings

LEVEL = {"severe": "severe", "watch": "watch", "none": "normal", "no depth": "nodepth"}
DRIVER = {  # what_changed reason -> short badge word
    "barely moved": "Flat",
    "rose: open interest up, depth down": "Both", "rose: open interest up": "OI up",
    "rose: depth down": "Depth down", "rose: neither moved 5% alone": "Mixed",
    "fell: open interest down, depth up": "Both", "fell: open interest down": "OI down",
    "fell: depth up": "Depth up", "fell: neither moved 5% alone": "Mixed",
}
SPARK_POINTS = 24


def _iso(x):
    return dt.datetime.fromisoformat(x)


def _audit(r):
    perp = [{"venue": l["ex"].title(), "contract": l["symbol"], "oi": l.get("oi_usd"),
             "funding": l.get("funding_pct"), "interval_h": l.get("interval_h"), "funding_8h": l.get("funding_8h_pct")}
            for l in r.get("perps", [])]
    spot = [{"source": k, "pairs": v.get("pairs"), "trust": v.get("trust"), "down": v["down"], "up": v["up"],
             "included": True, "note": ""}
            for k, v in sorted(r.get("cex", {}).items(), key=lambda kv: -min(kv[1]["up"], kv[1]["down"]))]
    seen = set()
    for e in r.get("cex_excluded") or []:
        key = (e["venue"], e["pair"], e["reason"])
        if key in seen:
            continue
        seen.add(key)
        spot.append({"source": e["venue"], "pair": e["pair"], "pairs": None, "trust": None, "down": None, "up": None,
                     "included": False, "note": e["reason"]})
    return {"perp": perp, "spot": spot}


def _token(cid, hist, events, t):
    r = hist[-1][1]
    j = r.get("jup") or {}
    ch = what_changed(hist)
    lv = level(r) if r.get("complete") is not False else "incomplete"
    down = {"cex": r.get("cex_down_usd") or 0.0, "jup": j.get("down_usd") or 0.0, "total": r.get("depth_down_usd")}
    up = {"cex": r.get("cex_up_usd") or 0.0, "jup": j.get("up_usd") or 0.0, "total": r.get("depth_up_usd")}
    thinner = "down" if (down["total"] or 0) <= (up["total"] or 0) else "up"
    stamps = sorted((w for w in events if event_kind(w) == "warning" and w.get("signature")),
                    key=lambda w: w["taken_at"])
    rec = stamps[-1] if stamps else None
    spark = [h[1]["ratio"] for h in hist[-SPARK_POINTS:] if h[1].get("ratio")]
    return {
        "cid": cid, "symbol": r["symbol"], "mint": r.get("mint"), "level": LEVEL.get(lv, lv),
        "ratio": r.get("ratio") if lv not in ("incomplete", "no depth") else None,
        "core": r.get("ratio_core") if lv not in ("incomplete", "no depth") else None,
        "oi": r.get("oi_usd"), "price": r.get("price_usd"),
        "d_ratio": ch.get("d_ratio") if ch else None, "d_oi": ch.get("d_oi") if ch else None,
        "d_dep": ch.get("d_dep") if ch else None, "r0": ch.get("r0") if ch else None,
        "change_h": ch.get("hours") if ch else None, "full_day": ch.get("full_day") if ch else False,
        "driver": DRIVER.get(ch.get("why")) if ch and ch.get("why") else None,
        "down": down, "up": up, "thinner": thinner, "used": smaller_side(r),
        "has_sol": bool((j.get("up_usd") or 0) > 0 or (j.get("down_usd") or 0) > 0),
        "funding": r.get("funding_8h_pct"), "spark": spark,
        "record": None if not rec else {"tx": rec["signature"], "observed": rec.get("observed_at") or rec["taken_at"],
                                        "calculated": rec.get("calculated_at"), "confirmed": rec.get("confirmed_at"),
                                        "level": rec["level"], "ratio": rec.get("ratio"), "taken_at": rec["taken_at"]},
        "n_records": len(stamps),
        "observed_at": r.get("observed_at"), "complete": r.get("complete") is not False,
        "missing": r.get("missing"), "jup": j, "audit": _audit(r), "snapshot": t,
        "history": [{"t": ht, "r": hr.get("ratio"), "oi": hr.get("oi_usd"), "d": smaller_side(hr) or None}
                    for ht, hr in hist],
    }


def _unflagged_moves(usable, events):
    """Largest 24h moves of unflagged tokens in every closed window after a warning, each snapshot once.
    Same selection as sitedata.hit_rates, kept as values so a median can be shown."""
    by_t = {t: rows for t, rows, _ in usable}
    times = [t for t, _, _ in usable]
    last = _iso(times[-1]) if times else None
    out, done = [], set()
    for w in events:
        if event_kind(w) != "warning" or w["taken_at"] in done:
            continue
        sw, complete = window_swings(by_t, times, w["taken_at"], last)
        if not complete or w["coin_id"] not in sw:
            continue
        done.add(w["taken_at"])
        out += [v for cid, v in sw.items() if level(by_t[w["taken_at"]][cid]) in ("none", "no depth")]
    return out


def _median_at(rows):
    vals = [r["ratio"] for r in rows.values() if r.get("ratio") and level(r) != "no depth"]
    return statistics.median(vals) if vals else None


def build_model(snaps, events, now=None):
    from .levels import last_complete
    t, rows, raw = last_complete(snaps)
    latest = snaps[-1]
    usable = [s for s in snaps if run_complete(s[2]) is not False]
    now = now or dt.datetime.now(dt.timezone.utc)
    run = raw.get("run") or {}
    latest_incomplete = run_complete(latest[2]) is False
    hists = {cid: [(st, sr[cid]) for st, sr, _ in usable if cid in sr] for cid in rows}
    by_cid = {}
    for w in events:
        by_cid.setdefault(w["coin_id"], []).append(w)
    tokens = [_token(cid, h, by_cid.get(cid, []), t) for cid, h in hists.items()]
    tokens.sort(key=lambda x: -(x["ratio"] or -1))
    for i, x in enumerate(tokens, 1):
        x["rank"] = i

    # median ratio now and at the usable snapshot closest to 24 hours earlier (at least 20 hours back)
    t1 = _iso(t)
    older = [s for s in usable if t1 - _iso(s[0]) >= dt.timedelta(hours=20)]
    med_now = _median_at(rows)
    med_then = _median_at(older[-1][1]) if older else None
    then_h = (t1 - _iso(older[-1][0])).total_seconds() / 3600 if older else None

    hr = hit_rates(usable, events)
    sc = scorecard_rows(usable, events)
    scored = [x for x in sc["rows"] if x["complete"] and x["own"] is not None and x["med"] is not None]
    unfl = _unflagged_moves(usable, events)
    ledger = []
    for i, x in enumerate(sorted(sc["rows"], key=lambda x: x["w"]["taken_at"]), 1):
        w = x["w"]
        done = x in scored
        ledger.append({"n": i, "symbol": w["symbol"], "cid": w["coin_id"], "level": w["level"],
                       "ratio": w.get("ratio"), "taken_at": w["taken_at"], "confirmed": w.get("confirmed_at"),
                       "tx": w.get("signature"), "scored": done, "own": x["own"], "dchg": x["dchg"],
                       "med": x["med"], "n_others": x["n_others"], "over": (x["own"] >= LARGE_MOVE) if done else None,
                       "closes": x["end"].isoformat(), "points": x["points"]})
    ledger.reverse()
    stamped = sorted((w for w in events if event_kind(w) == "warning" and w.get("signature")),
                     key=lambda w: w["taken_at"])
    counts = {k: sum(1 for x in tokens if x["level"] == k) for k in ("severe", "watch", "normal", "nodepth")}
    return {
        "t": t, "now": now.isoformat(),
        "run": {"id": run.get("run_id"), "complete": run.get("complete"), "calc_version": run.get("calc_version") or "1",
                "coverage": run.get("coverage") or {}, "started": run.get("started_at"), "ended": run.get("ended_at"),
                "sources": run.get("sources") or {}, "required": run.get("required") or {}},
        "latest_incomplete": latest[0] if latest_incomplete else None,
        "stale_build": (now - t1).total_seconds() / 3600 > STALE_H or latest_incomplete,
        "first": usable[0][0], "n_snapshots": len(usable),
        "tokens": tokens, "counts": counts,
        "median": med_now, "median_then": med_then, "median_then_h": then_h,
        "latest_record": stamped[-1] if stamped else None,
        "score": {"recorded": sc["n"], "scored": len(scored), "open": sc["n"] - len(scored),
                  "f_n": hr["f_n"], "f_hit": hr["f_hit"], "u_n": hr["u_n"], "u_hit": hr["u_hit"],
                  "med_flagged": statistics.median([x["own"] for x in scored]) if scored else None,
                  "med_unflagged": statistics.median(unfl) if unfl else None, "min_sample": MIN_SAMPLE,
                  "others": sc["others"], "large": LARGE_MOVE, "window_h": WINDOW_H},
        "ledger": ledger, "stale_h": STALE_H, "no_depth_usd": NO_DEPTH_USD,
    }
