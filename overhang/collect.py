"""One snapshot: perp open interest and funding lean (Binance, Bybit, Gate) against 2% depth
(all centralised spot books in CoinGecko plus Solana on-chain depth from Jupiter).

Run: python3 -m overhang.collect [--limit N] [--only id1,id2]
Writes data/snapshots/YYYY/MM/DD/YYYYMMDDTHHMMZ.json.gz and appends a line to data/runs.log.
"""
import argparse, datetime as dt, gzip, json, sys, time
from . import cg, jup
from .net import DATA, get_json

DAY = 86400
PERP_EX = {"binance_futures": "binance", "bybit": "bybit", "gate_futures": "gate"}
EXTRA_IDS = {"render-token"}  # Solana mint, but CoinGecko files it under Ethereum
BASELINE_8H = 0.01            # default funding, percent per 8 hours, on all three exchanges
LEAN_TOL_8H = 0.002           # within this of the default counts as no lean
MAX_SPREAD_PCT = 10.0         # books with a negative or wider spread are treated as broken
CORE_TRUST = 9                # "core" depth counts only exchanges with CoinGecko trust score 9 or 10
SNAP = DATA / "snapshots"
TRUST = {}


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
    b = get_json("https://fapi.binance.com/fapi/v1/fundingInfo", gap=0.3)
    for x in b if isinstance(b, list) else []:
        iv["binance"][x["symbol"]] = float(x["fundingIntervalHours"])
    cursor = ""
    for _ in range(10):
        p = {"category": "linear", "limit": 1000}
        if cursor:
            p["cursor"] = cursor
        y = get_json("https://api.bybit.com/v5/market/instruments-info", p, gap=0.3)
        r = y.get("result", {}) if isinstance(y, dict) else {}
        for x in r.get("list", []):
            if x.get("fundingInterval"):
                iv["bybit"][x["symbol"]] = float(x["fundingInterval"]) / 60
        cursor = r.get("nextPageCursor") or ""
        if not cursor:
            break
    g = get_json("https://api.gateio.ws/api/v4/futures/usdt/contracts", gap=0.3)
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
    ts = {}
    for page in range(1, 6):
        d = cg.get("/exchanges", {"per_page": 250, "page": page}, ttl=DAY)
        if not isinstance(d, list) or not d:
            break
        ts.update({e["id"]: e.get("trust_score") for e in d})
    return ts


def is_centralised(ex_id):
    d = cg.get(f"/exchanges/{ex_id}", ttl=7 * DAY)
    return isinstance(d, dict) and d.get("centralized") is True


def cex_depth(cid):
    per_ex, dropped = {}, {"stale_or_anomaly": 0, "no_depth": 0, "broken_book": 0, "dex_or_unknown": 0}
    page = 1
    while page <= 10:
        d = cg.get(f"/coins/{cid}/tickers", {"depth": "true", "page": page})
        tk = d.get("tickers", []) if isinstance(d, dict) else []
        for t in tk:
            if t.get("coin_id") != cid:
                continue
            ex = t["market"]["identifier"]
            if not is_centralised(ex):
                dropped["dex_or_unknown"] += 1
                continue
            if t.get("is_anomaly") or t.get("is_stale"):
                dropped["stale_or_anomaly"] += 1
                continue
            up, dn = t.get("cost_to_move_up_usd"), t.get("cost_to_move_down_usd")
            if not up or not dn:
                dropped["no_depth"] += 1
                continue
            sp = t.get("bid_ask_spread_percentage")
            if sp is None or sp < 0 or sp > MAX_SPREAD_PCT:
                dropped["broken_book"] += 1
                continue
            e = per_ex.setdefault(ex, {"up": 0.0, "down": 0.0, "pairs": 0, "trust": TRUST.get(ex)})
            e["up"] += up
            e["down"] += dn
            e["pairs"] += 1
        if len(tk) < 100:
            break
        page += 1
    return per_ex, dropped


def universe():
    """Solana-main tokens (plus EXTRA_IDS) with a perp on the three exchanges, minus excluded kinds."""
    clist = cg.get("/coins/list", {"include_platform": "true"}, ttl=DAY)
    sol = {c["id"]: c["platforms"]["solana"] for c in clist if (c.get("platforms") or {}).get("solana")}
    perps = {}
    for ex, name in PERP_EX.items():
        d = cg.get(f"/derivatives/exchanges/{ex}", {"include_tickers": "unexpired"})
        for t in d.get("tickers", []):
            if t.get("contract_type") == "perpetual" and t.get("coin_id") in sol:
                perps.setdefault(t["coin_id"], []).append((name, t))
    coins, skipped = {}, {}
    for cid in sorted(perps):
        info = cg.get(f"/coins/{cid}", {"localization": "false", "tickers": "false", "market_data": "false",
                                         "community_data": "false", "developer_data": "false"}, ttl=DAY)
        if not isinstance(info, dict) or "_error" in info:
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
    return coins, skipped


def previous_jup():
    """Jupiter depths from the latest snapshot, used as starting guesses to save quote calls."""
    files = sorted(SNAP.glob("*/*/*/*.json.gz"))
    if not files:
        return {}
    try:
        rows = json.loads(gzip.decompress(files[-1].read_bytes()))["rows"]
    except Exception:
        return {}
    return {r["coin_id"]: r["jup"] for r in rows if r.get("jup")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    t0 = time.time()
    now = dt.datetime.now(dt.timezone.utc)
    coins, skipped = universe()
    if a.only:
        coins = {k: v for k, v in coins.items() if k in a.only.split(",")}
    if a.limit:
        coins = dict(list(coins.items())[: a.limit])
    iv = funding_intervals()
    prev = previous_jup()
    TRUST.update(trust_scores())
    rows = []
    for cid, c in coins.items():
        legs, w_sum, oi_sum = [], 0.0, 0.0
        for ex, t in c["perps"]:
            oi = t.get("open_interest_usd") or 0.0
            hrs = iv[ex].get(t["symbol"])
            fr = t.get("funding_rate")
            r8 = fr * 8 / hrs if (fr is not None and hrs) else None
            legs.append({"ex": ex, "symbol": t["symbol"], "oi_usd": oi, "funding_pct": fr,
                         "interval_h": hrs, "funding_8h_pct": r8, "lean": lean(r8),
                         "index_price": t.get("index"), "last_traded": t.get("last_traded")})
            oi_sum += oi
            if r8 is not None:
                w_sum += r8 * oi
        r8_all = w_sum / oi_sum if oi_sum else None
        idx = sorted(l["index_price"] for l in legs if l["index_price"])
        price = idx[len(idx) // 2] if idx else None  # median spot index across the perp venues
        per_ex, dropped = cex_depth(cid)
        cex_up = sum(e["up"] for e in per_ex.values())
        cex_dn = sum(e["down"] for e in per_ex.values())
        core = [e for e in per_ex.values() if (e["trust"] or 0) >= CORE_TRUST]
        core_up, core_dn = sum(e["up"] for e in core), sum(e["down"] for e in core)
        jd = None
        if c["decimals"] is not None:
            pj = prev.get(cid) or {}
            jd = jup.depth(c["mint"], c["decimals"], start_up=pj.get("up_usd") or 20000,
                           start_down=pj.get("down_usd") or 20000)
        j_up = (jd or {}).get("up_usd") or 0.0
        j_dn = (jd or {}).get("down_usd") or 0.0
        up, dn = cex_up + j_up, cex_dn + j_dn
        rows.append({
            "coin_id": cid, "symbol": c["symbol"], "mint": c["mint"], "price_usd": price,
            "oi_usd": oi_sum, "perps": legs, "funding_8h_pct": r8_all, "lean": lean(r8_all),
            "cex": per_ex, "cex_dropped": dropped, "cex_up_usd": cex_up, "cex_down_usd": cex_dn,
            "jup": jd, "depth_up_usd": up, "depth_down_usd": dn,
            "ratio": oi_sum / min(up, dn) if min(up, dn) > 0 else None,
            "core_up_usd": core_up + j_up, "core_down_usd": core_dn + j_dn,
            "ratio_core": oi_sum / min(core_up + j_up, core_dn + j_dn) if min(core_up + j_up, core_dn + j_dn) > 0 else None,
        })
        print(f"{c['symbol']:>10} oi {oi_sum/1e6:7.2f}M cex {cex_up/1e3:8.1f}/{cex_dn/1e3:8.1f}k "
              f"jup {j_up/1e3:8.1f}/{j_dn/1e3:8.1f}k", flush=True)
    snap = {"taken_at": now.isoformat(timespec="seconds"), "duration_s": round(time.time() - t0),
            "jupiter_calls": jup.calls[0], "skipped": skipped, "rows": rows,
            "method": {"oi": "CoinGecko open_interest_usd, single-sided, Binance+Bybit+Gate perpetuals",
                       "cex_depth": "CoinGecko cost_to_move_up/down_usd (2%), centralised venues, not stale or "
                                    "anomalous, spread 0 to 10%",
                       "jup_depth": "Jupiter quote size with 1% worse average price than a $20 trade",
                       "lean": f"OI-weighted funding per 8h vs {BASELINE_8H}% default, +/-{LEAN_TOL_8H}"}}
    out = SNAP / now.strftime("%Y/%m/%d") / (now.strftime("%Y%m%dT%H%MZ") + ".json.gz")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(snap).encode()))
    tmp.rename(out)
    line = f"{now.isoformat(timespec='seconds')} ok tokens={len(rows)} secs={snap['duration_s']} " \
           f"jup_calls={jup.calls[0]} file={out.relative_to(DATA)}"
    with open(DATA / "runs.log", "a") as f:
        f.write(line + "\n")
    print(line)


if __name__ == "__main__":
    sys.exit(main())
