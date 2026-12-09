"""One snapshot: perp open interest and funding lean (Binance, Bybit, Gate) against 2% spot depth
(centralised spot books in CoinGecko plus Solana on-chain depth from Jupiter).

Every run records a run id, start and end time, success and failure counts per source, and whether the
required coverage was met. A run that misses required coverage is saved but marked incomplete, and the
stamper will not stamp from it.

Run: python3 -m overhang.collect [--limit N] [--only id1,id2]
Writes snapshots/YYYY/MM/DD/YYYYMMDDTHHMMZ.json.gz under the data folder and appends a line to runs.log.
Set OVERHANG_SIMULATE_FAIL to a comma list of source names (for example "cg_derivatives:gate") to make
those sources fail, for testing.
"""
import argparse, datetime as dt, gzip, json, sys, time, uuid
from . import cg, jup
from .net import DATA, get_json
from .stats import FAIL, STATS, note, simulated

CALC_VERSION = "2"
DAY = 86400
PERP_EX = {"binance_futures": "binance", "bybit": "bybit", "gate_futures": "gate"}
EXTRA_IDS = {"render-token"}  # Solana mint, but CoinGecko files it under Ethereum
BASELINE_8H = 0.01            # default funding, percent per 8 hours, on all three exchanges
LEAN_TOL_8H = 0.002           # within this of the default counts as no lean
MAX_SPREAD_PCT = 10.0         # books with a negative or wider spread are treated as broken
CORE_TRUST = 9                # "core" depth counts only exchanges with CoinGecko trust score 9 or 10
MIN_TICKER_COVERAGE = 0.95    # share of tokens whose CoinGecko spot tickers must load
MIN_JUP_COVERAGE = 0.90       # share of tokens that must get a Jupiter answer (a depth or "no route")
SNAP = DATA / "snapshots"
STATE = DATA / "state.json"
TRUST = {}


def fetch(source, fn):
    """Call fn() unless the source is simulated as failing; count the outcome."""
    d = {"_error": "simulated"} if simulated(source) else fn()
    ok = not (isinstance(d, dict) and "_error" in d)
    note(source, ok)
    return d, ok


def excluded(cats):
    out = []
    for c in cats:
        l = c.lower()
        if ("stablecoin" in l and "issuer" not in l) or l.startswith("wrapped") \
           or "liquid staking token" in l or "liquid staked" in l or "restaking token" in l \
           or l.startswith("tokenized") or "xstocks" in l or "ondo tokenized" in l:
            out.append(c)
    return out


def funding_intervals():
    """Hours between funding payments per exchange and symbol, from each exchange's public API."""
    iv = {"binance": {}, "bybit": {}, "gate": {}}
    b, _ = fetch("funding:binance", lambda: get_json("https://fapi.binance.com/fapi/v1/fundingInfo", gap=0.3))
    for x in b if isinstance(b, list) else []:
        iv["binance"][x["symbol"]] = float(x["fundingIntervalHours"])
    cursor = ""
    for _ in range(10):
        p = {"category": "linear", "limit": 1000}
        if cursor:
            p["cursor"] = cursor
        y, ok = fetch("funding:bybit", lambda: get_json("https://api.bybit.com/v5/market/instruments-info", p, gap=0.3))
        r = y.get("result", {}) if ok and isinstance(y, dict) else {}
        for x in r.get("list", []):
            if x.get("fundingInterval"):
                iv["bybit"][x["symbol"]] = float(x["fundingInterval"]) / 60
        cursor = r.get("nextPageCursor") or ""
        if not cursor:
            break
    g, _ = fetch("funding:gate", lambda: get_json("https://api.gateio.ws/api/v4/futures/usdt/contracts", gap=0.3))
    for x in g if isinstance(g, list) else []:
        iv["gate"][x["name"]] = float(x["funding_interval"]) / 3600
    return iv


def lean(rate_8h):
    if rate_8h is None:
        return None
    if abs(rate_8h - BASELINE_8H) <= LEAN_TOL_8H:
        return "none"
    return "up" if rate_8h > BASELINE_8H else "down"


def trust_scores():
    ts, ok_all = {}, True
    for page in range(1, 6):
        d, ok = fetch("cg_exchanges_trust", lambda: cg.get("/exchanges", {"per_page": 250, "page": page}, ttl=DAY))
        ok_all &= ok
        if not ok or not isinstance(d, list) or not d:
            break
        ts.update({e["id"]: e.get("trust_score") for e in d})
    return ts, ok_all


def is_centralised(ex_id):
    d = cg.get(f"/exchanges/{ex_id}", ttl=7 * DAY)
    # CoinGecko answers 404 for DEX venues: that is an answer, not a failure.
    ok = not (isinstance(d, dict) and "_error" in d and d["_error"] != 404)
    note("cg_exchange_detail", ok)
    return isinstance(d, dict) and d.get("centralized") is True


def cex_depth(cid):
    """Sum 2% depth per centralised venue (all its pairs), per side. Returns venues, exclusions, ok."""
    per_ex, excluded_venues = {}, []
    page, ok_all = 1, True
    while page <= 10:
        d, ok = fetch("cg_tickers", lambda: cg.get(f"/coins/{cid}/tickers", {"depth": "true", "page": page}))
        if not ok:
            ok_all = False
            break
        tk = d.get("tickers", []) if isinstance(d, dict) else []
        for t in tk:
            if t.get("coin_id") != cid:
                continue
            ex = t["market"]["identifier"]
            pair = f"{t.get('base')}/{t.get('target')}"
            if not is_centralised(ex):
                excluded_venues.append({"venue": ex, "pair": pair, "reason": "DEX or not centralised"})
                continue
            if t.get("is_anomaly") or t.get("is_stale"):
                excluded_venues.append({"venue": ex, "pair": pair, "reason": "marked stale or anomalous"})
                continue
            up, dn = t.get("cost_to_move_up_usd"), t.get("cost_to_move_down_usd")
            if not up or not dn:
                excluded_venues.append({"venue": ex, "pair": pair, "reason": "no depth reported"})
                continue
            sp = t.get("bid_ask_spread_percentage")
            if sp is None or sp < 0 or sp > MAX_SPREAD_PCT:
                excluded_venues.append({"venue": ex, "pair": pair,
                                        "reason": f"spread {sp if sp is None else round(sp, 2)}% outside 0 to {MAX_SPREAD_PCT:.0f}%"})
                continue
            e = per_ex.setdefault(ex, {"up": 0.0, "down": 0.0, "pairs": 0, "trust": TRUST.get(ex)})
            e["up"] += up
            e["down"] += dn
            e["pairs"] += 1
        if len(tk) < 100:
            break
        page += 1
    return per_ex, excluded_venues, ok_all


def universe():
    """Solana-main tokens (plus EXTRA_IDS) with a perp on the three exchanges, minus excluded kinds."""
    clist, ok = fetch("cg_coins_list", lambda: cg.get("/coins/list", {"include_platform": "true"}, ttl=DAY))
    if not ok or not isinstance(clist, list):
        return {}, {}, {}, False
    sol = {c["id"]: c["platforms"]["solana"] for c in clist if (c.get("platforms") or {}).get("solana")}
    perps, deriv_ok = {}, {}
    for ex, name in PERP_EX.items():
        d, ok = fetch(f"cg_derivatives:{name}", lambda: cg.get(f"/derivatives/exchanges/{ex}", {"include_tickers": "unexpired"}))
        deriv_ok[name] = ok
        for t in (d.get("tickers", []) if ok else []):
            if t.get("contract_type") == "perpetual" and t.get("coin_id") in sol:
                perps.setdefault(t["coin_id"], []).append((name, t))
    coins, skipped = {}, {}
    for cid in sorted(perps):
        info, ok = fetch("cg_coin_detail", lambda: cg.get(
            f"/coins/{cid}", {"localization": "false", "tickers": "false", "market_data": "false",
                              "community_data": "false", "developer_data": "false"}, ttl=DAY))
        if not ok or not isinstance(info, dict):
            skipped[cid] = "coin detail unavailable"
            continue
        if info.get("asset_platform_id") != "solana" and cid not in EXTRA_IDS:
            continue
        bad = excluded([c for c in info.get("categories") or [] if c])
        if bad:
            skipped[cid] = "excluded: " + ", ".join(bad)
            continue
        dec = ((info.get("detail_platforms") or {}).get("solana") or {}).get("decimal_place")
        coins[cid] = {"symbol": (info.get("symbol") or "").upper(), "mint": sol[cid], "decimals": dec,
                      "perps": perps[cid]}
    return coins, skipped, deriv_ok, True


def previous_jup():
    """Jupiter depths from the latest snapshot, used as starting guesses to save quote calls."""
    files = sorted(SNAP.glob("*/*/*/*.json.gz"))
    if not files:
        return {}
    try:
        rows = json.loads(gzip.decompress(files[-1].read_bytes()))["rows"]
    except Exception:
        return {}
    return {r["coin_id"]: r["jup"] for r in rows if r.get("jup") and r["jup"].get("up_usd") is not None}


def skipped_runs(started):
    """Hourly runs that should have started since the last one but did not."""
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    last = st.get("last_started_at")
    since = 0
    if last:
        gap_h = (started - dt.datetime.fromisoformat(last)).total_seconds() / 3600
        since = max(0, round(gap_h) - 1)
    total = st.get("skipped_total", 0) + since
    STATE.write_text(json.dumps({"last_started_at": started.isoformat(timespec="seconds"), "skipped_total": total}))
    return since, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex[:12]
    started = dt.datetime.now(dt.timezone.utc)
    skipped_since, skipped_total = skipped_runs(started)
    coins, skipped, deriv_ok, list_ok = universe()
    if a.only:
        coins = {k: v for k, v in coins.items() if k in a.only.split(",")}
    if a.limit:
        coins = dict(list(coins.items())[: a.limit])
    iv = funding_intervals()
    prev = previous_jup()
    trust, trust_ok = trust_scores()
    TRUST.update(trust)
    rows = []
    for cid, c in coins.items():
        missing = []
        legs, w_sum, oi_sum = [], 0.0, 0.0
        for ex, t in c["perps"]:
            oi = t.get("open_interest_usd") or 0.0
            hrs = iv[ex].get(t["symbol"])
            fr = t.get("funding_rate")
            r8 = fr * 8 / hrs if (fr is not None and hrs) else None
            if hrs is None:
                missing.append(f"funding interval for {ex} {t['symbol']}")
            legs.append({"ex": ex, "symbol": t["symbol"], "oi_usd": oi, "funding_pct": fr,
                         "interval_h": hrs, "funding_8h_pct": r8, "lean": lean(r8),
                         "index_price": t.get("index"), "last_traded": t.get("last_traded")})
            oi_sum += oi
            if r8 is not None:
                w_sum += r8 * oi
        for name, ok in deriv_ok.items():
            if not ok:
                missing.append(f"open interest from {name} (source failed)")
        r8_all = w_sum / oi_sum if oi_sum else None
        idx = sorted(l["index_price"] for l in legs if l["index_price"])
        price = idx[len(idx) // 2] if idx else None  # median spot index across the perp venues
        per_ex, excl, cex_ok = cex_depth(cid)
        if not cex_ok:
            missing.append("CoinGecko spot tickers (source failed)")
        cex_up = sum(e["up"] for e in per_ex.values())
        cex_dn = sum(e["down"] for e in per_ex.values())
        core = [e for e in per_ex.values() if (e["trust"] or 0) >= CORE_TRUST]
        core_up, core_dn = sum(e["up"] for e in core), sum(e["down"] for e in core)
        jd, jup_ok = None, False
        if simulated("jupiter"):
            note("jupiter", False)
        elif c["decimals"] is None:
            missing.append("token decimals, so no Jupiter quote")
            note("jupiter", False)
        else:
            pj = prev.get(cid) or {}
            jd = jup.depth(c["mint"], c["decimals"], start_up=pj.get("up_usd") or 20000,
                           start_down=pj.get("down_usd") or 20000)
            jup_ok = jd is not None and (jd.get("status") == "no_route"
                                         or (jd.get("up_usd") is not None and jd.get("down_usd") is not None))
            note("jupiter", jup_ok)
        if jd and jd.get("status") == "no_route":
            missing.append("no Jupiter route for this token")
        elif not jup_ok:
            missing.append("Jupiter depth (quote failed)")
        j_up = (jd or {}).get("up_usd") or 0.0
        j_dn = (jd or {}).get("down_usd") or 0.0
        up, dn = cex_up + j_up, cex_dn + j_dn
        row_complete = cex_ok and jup_ok and all(deriv_ok.values()) and trust_ok
        rows.append({
            "coin_id": cid, "symbol": c["symbol"], "mint": c["mint"], "price_usd": price,
            "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "complete": row_complete, "missing": missing,
            "oi_usd": oi_sum, "perps": legs, "funding_8h_pct": r8_all, "lean": lean(r8_all),
            "cex": per_ex, "cex_excluded": excl, "cex_up_usd": cex_up, "cex_down_usd": cex_dn,
            "jup": jd, "depth_up_usd": up, "depth_down_usd": dn,
            "ratio": oi_sum / min(up, dn) if min(up, dn) > 0 else None,
            "core_up_usd": core_up + j_up, "core_down_usd": core_dn + j_dn,
            "ratio_core": oi_sum / min(core_up + j_up, core_dn + j_dn) if min(core_up + j_up, core_dn + j_dn) > 0 else None,
        })
        print(f"{c['symbol']:>10} oi {oi_sum/1e6:7.2f}M cex {cex_up/1e3:8.1f}/{cex_dn/1e3:8.1f}k "
              f"jup {j_up/1e3:8.1f}/{j_dn/1e3:8.1f}k{'' if row_complete else '  INCOMPLETE'}", flush=True)

    n = len(rows) or 1
    tick_cov = sum(1 for r in rows if "CoinGecko spot tickers (source failed)" not in r["missing"]) / n
    jup_cov = sum(1 for r in rows if "Jupiter depth (quote failed)" not in r["missing"]
                  and "token decimals, so no Jupiter quote" not in r["missing"]) / n
    reasons = []
    if not list_ok:
        reasons.append("CoinGecko coin list failed")
    for name, ok in deriv_ok.items():
        if not ok:
            reasons.append(f"open interest source {name} failed")
    if not trust_ok:
        reasons.append("exchange trust scores failed")
    if not rows:
        reasons.append("no tokens collected")
    if rows and tick_cov < MIN_TICKER_COVERAGE:
        reasons.append(f"spot tickers loaded for {tick_cov:.0%} of tokens (need {MIN_TICKER_COVERAGE:.0%})")
    if rows and jup_cov < MIN_JUP_COVERAGE:
        reasons.append(f"Jupiter answered for {jup_cov:.0%} of tokens (need {MIN_JUP_COVERAGE:.0%})")
    ended = dt.datetime.now(dt.timezone.utc)
    run = {"run_id": run_id, "started_at": started.isoformat(timespec="seconds"),
           "ended_at": ended.isoformat(timespec="seconds"), "complete": not reasons, "reasons": reasons,
           "sources": STATS, "coverage": {"tokens": len(rows), "spot_tickers": round(tick_cov, 4),
                                          "jupiter": round(jup_cov, 4)},
           "required": {"open_interest_sources": list(deriv_ok) or list(PERP_EX.values()),
                        "spot_tickers_min": MIN_TICKER_COVERAGE, "jupiter_min": MIN_JUP_COVERAGE,
                        "trust_scores": True, "coin_list": True},
           "skipped_runs_since_last": skipped_since, "skipped_runs_total": skipped_total,
           "calc_version": CALC_VERSION, "simulated_failures": sorted(FAIL)}
    snap = {"taken_at": run["started_at"], "duration_s": round((ended - started).total_seconds()),
            "jupiter_calls": jup.calls[0], "run": run, "skipped": skipped, "rows": rows,
            "method": {"calc_version": CALC_VERSION,
                       "oi": "CoinGecko open_interest_usd, one side, Binance+Bybit+Gate perpetuals, summed",
                       "cex_depth": "CoinGecko cost_to_move_up/down_usd (2%) per ticker, centralised venues only, "
                                    "not stale or anomalous, spread 0 to 10%, summed over pairs and venues per side",
                       "jup_depth": f"Jupiter quote size (USD) whose average price is {jup.TARGET:.0%} worse than a "
                                    f"${jup.TINY_USD:.0f} trade, per side, added to the centralised total",
                       "ratio": "open interest / min(up depth, down depth)",
                       "core": f"same with venues of CoinGecko trust {CORE_TRUST} or more, plus Jupiter",
                       "lean": f"OI-weighted funding per 8h vs {BASELINE_8H}% default, +/-{LEAN_TOL_8H}"}}
    out = SNAP / started.strftime("%Y/%m/%d") / (started.strftime("%Y%m%dT%H%MZ") + ".json.gz")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(snap).encode()))
    tmp.rename(out)
    status = "complete" if run["complete"] else "INCOMPLETE (" + "; ".join(reasons) + ")"
    line = (f"{run['started_at']} run={run_id} {status} tokens={len(rows)} secs={snap['duration_s']} "
            f"jup_calls={jup.calls[0]} skipped_since_last={skipped_since} file={out.relative_to(DATA)}")
    with open(DATA / "runs.log", "a") as f:
        f.write(line + "\n")
    print(line)


def run():
    try:
        return main()
    except Exception as e:
        # A crash still leaves a line in the run log, so a lost run is never silent.
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "runs.log", "a") as f:
            f.write(f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} FAILED "
                    f"{type(e).__name__}: {str(e)[:200]}\n")
        raise


if __name__ == "__main__":
    sys.exit(run())
