"""Numbers behind the site pages: swings after warnings, hit rates, what changed, scorecard rows.
No HTML here."""
import datetime as dt, statistics
from .levels import event_kind, level, price, smaller_side

WINDOW_H = 24
STALE_H = 2
MISS_SWING = 0.20        # an unflagged token that swung this much in the window counts as a miss
LARGE_MOVE = MISS_SWING  # a "large move": 20% or more in either direction within the window
MIN_SAMPLE = 30          # scored warnings needed before the hit rate is shown as meaningful
CHANGE_TOL = 0.05        # moves under 5% count as "did not move" in the what-changed line


def window_swings(by_t, times, t_iso, last):
    """Largest move, either way, of every token over the 24 hours after snapshot t_iso (hourly points).
    Returns ({coin_id: swing}, complete)."""
    t0 = dt.datetime.fromisoformat(t_iso)
    end = t0 + dt.timedelta(hours=WINDOW_H)
    base = by_t.get(t_iso, {})
    window = [by_t[t] for t in times if t0 < dt.datetime.fromisoformat(t) <= end]
    out = {}
    for cid, r in base.items():
        p0 = price(r)
        ps = [price(rows[cid]) for rows in window if cid in rows and price(rows[cid])]
        if p0 and ps:
            out[cid] = max(abs(p / p0 - 1) for p in ps)
    return out, last is not None and last >= end - dt.timedelta(hours=1)


def hit_rates(snaps, events):
    """Share of 24 hour windows with a large move: after each recorded warning, and for tokens that were
    not flagged at those same snapshots (each token and snapshot counted once)."""
    by_t = {t: rows for t, rows, _ in snaps}
    times = [t for t, _, _ in snaps]
    last = dt.datetime.fromisoformat(times[-1]) if times else None
    f_n = f_hit = u_n = u_hit = 0
    done_snaps = set()
    for w in events:
        if event_kind(w) != "warning":
            continue
        sw, complete = window_swings(by_t, times, w["taken_at"], last)
        if not complete or w["coin_id"] not in sw:
            continue
        f_n += 1
        f_hit += sw[w["coin_id"]] >= LARGE_MOVE
        if w["taken_at"] in done_snaps:
            continue
        done_snaps.add(w["taken_at"])
        for cid, v in sw.items():
            if level(by_t[w["taken_at"]][cid]) in ("none", "no depth"):
                u_n += 1
                u_hit += v >= LARGE_MOVE
    return {"f_n": f_n, "f_hit": f_hit, "u_n": u_n, "u_hit": u_hit}


def what_changed(hist):
    """Compare the latest point with the one closest to 24 hours earlier. hist: [(iso, row)], oldest first.
    Returns None when there is nothing to compare, else a dict with the reason and the numbers."""
    t1, r1 = hist[-1]
    t1d = dt.datetime.fromisoformat(t1)
    older = [(t, r) for t, r in hist[:-1] if t1d - dt.datetime.fromisoformat(t) >= dt.timedelta(hours=20)]
    if older:
        t0, r0 = older[-1]
    elif len(hist) > 1:
        t0, r0 = hist[0]
    else:
        return None
    hours = (t1d - dt.datetime.fromisoformat(t0)).total_seconds() / 3600
    if not r0.get("ratio") or not r1.get("ratio") or not smaller_side(r0) or not r0.get("oi_usd"):
        return {"hours": hours, "full_day": bool(older), "why": None}
    d_ratio = r1["ratio"] / r0["ratio"] - 1
    d_oi = r1["oi_usd"] / r0["oi_usd"] - 1
    d_dep = smaller_side(r1) / smaller_side(r0) - 1
    if abs(d_ratio) < CHANGE_TOL:
        why = "barely moved"
    elif d_ratio > 0:
        a, b = d_oi > CHANGE_TOL, d_dep < -CHANGE_TOL
        why = ("rose: open interest up, depth down" if a and b else "rose: open interest up" if a else
               "rose: depth down" if b else "rose: neither moved 5% alone")
    else:
        a, b = d_oi < -CHANGE_TOL, d_dep > CHANGE_TOL
        why = ("fell: open interest down, depth up" if a and b else "fell: open interest down" if a else
               "fell: depth up" if b else "fell: neither moved 5% alone")
    return {"hours": hours, "full_day": bool(older), "why": why, "r0": r0["ratio"], "r1": r1["ratio"],
            "d_ratio": d_ratio, "d_oi": d_oi, "d_dep": d_dep}


def scorecard_rows(snaps, events):
    """One dict per recorded warning, newest first, plus counts of events not scored."""
    by_t = {t: rows for t, rows, _ in snaps}
    times = [t for t, _, _ in snaps]
    last = dt.datetime.fromisoformat(times[-1]) if times else None
    warns = [w for w in events if event_kind(w) == "warning"]
    out, done, beat = [], 0, 0
    for w in sorted(warns, key=lambda w: w["taken_at"], reverse=True):
        t0 = dt.datetime.fromisoformat(w["taken_at"])
        end = t0 + dt.timedelta(hours=WINDOW_H)
        base = by_t.get(w["taken_at"], {})
        win_t = [t for t in times if t0 < dt.datetime.fromisoformat(t) <= end]
        sw, complete = window_swings(by_t, times, w["taken_at"], last)
        own = sw.get(w["coin_id"])
        d0 = smaller_side(base[w["coin_id"]]) if w["coin_id"] in base else None
        d_end = next((smaller_side(by_t[t][w["coin_id"]]) for t in reversed(win_t) if w["coin_id"] in by_t[t]), None)
        dchg = (d_end / d0 - 1) if d0 and d_end is not None else None
        others = {cid: v for cid, v in sw.items() if cid in base and level(base[cid]) in ("none", "no depth")}
        med = statistics.median(others.values()) if others else None
        misses = sorted(((v, base[k]["symbol"]) for k, v in others.items() if v >= MISS_SWING), reverse=True)
        if complete and own is not None and med is not None:
            done += 1
            beat += own > med
        out.append({"w": w, "own": own, "dchg": dchg, "med": med, "n_others": len(others), "misses": misses,
                    "complete": complete, "end": end, "points": len(win_t)})
    others_n = {k: sum(1 for w in events if event_kind(w) == k) for k in ("re-entry", "recovery", "not stamped")}
    return {"rows": out, "n": len(warns), "done": done, "beat": beat, "others": others_n}
