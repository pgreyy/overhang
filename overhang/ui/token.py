"""Token page: top row, header card (level and ratio, why it moved, record), history chart, depth within 2%,
stress example and how this number was made."""
import datetime as dt, json, math
from ..levels import SEVERE, WATCH
from .fmt import DASH, E, RISK_LABEL, day, day_short, pct, ratio_txt, usd, usd_full, when
from .parts import DriverBadge, LevelBadge, Notice, SplitBar, TxLink, icon
from .tips import RatioTip

RANGES = [("24H", 24), ("7D", 24 * 7), ("14D", 24 * 14), ("30D", 24 * 30)]
ASSUMPTIONS = [
    "Spot depth only, taken from the latest complete snapshot and held fixed. Books refill and move.",
    "All counted venues are hit at once. One trader cannot do that, so this overstates reachable depth.",
    "The forced amount is a share of total open interest, all on one side. Open interest is counted on one side "
    "and is not split by direction.",
    "Liquidity pulled is a straight cut to the 2% depth on that side.",
    "Exchange margin rules, futures order books and liquidation engines are not modelled.",
]


def _iso(x):
    return dt.datetime.fromisoformat(x)


def _ticks_lin(lo, hi, n=3):
    return [lo + (hi - lo) * k / n for k in range(n + 1)]


GAP_H = 3  # hours without a usable snapshot that count as a gap: shaded, and the lines break there


def _segments(xs, vals, ts):
    """Polyline point lists, split wherever the time between two snapshots is over GAP_H."""
    segs, cur = [], []
    for i, (x, v) in enumerate(zip(xs, vals)):
        if cur and (_iso(ts[i]) - _iso(ts[i - 1])).total_seconds() / 3600 > GAP_H:
            segs.append(cur)
            cur = []
        cur.append((x, v))
    segs.append(cur)
    out = []
    for s in segs:
        if len(s) == 1:  # a lone snapshot: a short tick so it stays visible
            s = [(s[0][0] - 0.002, s[0][1]), (s[0][0] + 0.002, s[0][1])]
        out.append(" ".join(f"{x * 1000:.1f},{y:.2f}" for x, y in s))
    return out


def _chart(points, key):
    pts = [p for p in points if p["r"] and p["oi"] and p["d"]]
    if len(pts) < 2:
        return None
    t0, t1 = _iso(pts[0]["t"]), _iso(pts[-1]["t"])
    span = (t1 - t0).total_seconds() or 1
    xs = [(_iso(p["t"]) - t0).total_seconds() / span for p in pts]
    rs = [p["r"] for p in pts]
    rlo, rhi = min(rs), max(rs)
    pad = (rhi - rlo) * 0.12 or rhi * 0.1
    rlo, rhi = max(0, rlo - pad), rhi + pad
    for th in (WATCH, SEVERE):  # keep a threshold in view when it sits just outside
        if rlo * 0.8 <= th < rlo:
            rlo = th * 0.95
        if rhi < th <= rhi * 1.25:
            rhi = th * 1.05
    yr = lambda v: (v - rlo) / (rhi - rlo)
    us = [p["oi"] for p in pts] + [p["d"] for p in pts]
    ulo, uhi = math.log10(min(us) / 1.6), math.log10(max(us) * 1.6)
    yu = lambda v: (math.log10(v) - ulo) / (uhi - ulo)
    W = 1000.0
    ts = [p["t"] for p in pts]
    line = "".join(f'<polyline class="ln-ratio" points="{s}"/>'
                   for s in _segments(xs, [(1 - yr(r)) * 100 for r in rs], ts))
    dep = "".join(f'<polyline class="ln-dep" points="{s}"/>'
                  for s in _segments(xs, [(1 - yu(p["d"])) * 100 for p in pts], ts))
    gaps = [(xs[i - 1], xs[i]) for i in range(1, len(pts))
            if (_iso(ts[i]) - _iso(ts[i - 1])).total_seconds() / 3600 > GAP_H]
    gap_r = "".join(f'<rect class="gap" x="{a * W:.1f}" y="0" width="{(b - a) * W:.1f}" height="100"/>' for a, b in gaps)
    gap_l = "".join(f'<span class="gap-l" style="left:{(a + b) / 2 * 100:.1f}%">{"No data yet" if i == 0 and a == 0 else "No data"}</span>'
                    for i, (a, b) in enumerate(gaps) if b - a >= 0.08)
    bw = max(1.5, min(14.0, W / len(pts) * 0.55))
    bars = "".join(f'<rect x="{x * W - bw / 2:.1f}" y="{(1 - yu(p["oi"])) * 100:.2f}" width="{bw:.1f}" '
                   f'height="{yu(p["oi"]) * 100:.2f}"/>' for x, p in zip(xs, pts))
    thr = "".join(
        f'<line class="thr thr-{c}" x1="0" x2="{W:.0f}" y1="{(1 - yr(v)) * 100:.2f}" y2="{(1 - yr(v)) * 100:.2f}"/>'
        for v, c in ((WATCH, "watch"), (SEVERE, "severe")) if rlo <= v <= rhi)
    thr_lbl = "".join(f'<span class="thr-l thr-{c}" style="top:{(1 - yr(v)) * 100:.1f}%">{w} {v:.0f}x</span>'
                      for v, c, w in ((WATCH, "watch", "Watch"), (SEVERE, "severe", "Severe")) if rlo <= v <= rhi)
    rt = "".join(f'<span class="yt mono" style="top:{(1 - yr(v)) * 100:.1f}%">{v:,.0f}x</span>' for v in _ticks_lin(rlo, rhi))
    ut = "".join(f'<span class="yt mono" style="top:{(1 - yu(10 ** e)) * 100:.1f}%">{usd(10 ** e)}</span>'
                 for e in range(math.ceil(ulo), math.floor(uhi) + 1))
    fmt_t = lambda s: _iso(s).strftime("%d %b %H:%M")
    xt = "".join(f'<span class="xt mono" style="left:{f * 100:.0f}%">{fmt_t(pts[i]["t"])}</span>'
                 for f, i in ((0, 0), (0.5, min(range(len(xs)), key=lambda k: abs(xs[k] - 0.5))), (1, len(pts) - 1)))
    data = [[round(x, 5), round(yr(p["r"]), 4), fmt_t(p["t"]) + " UTC", ratio_txt(p["r"]), usd(p["oi"]), usd(p["d"])]
            for x, p in zip(xs, pts)]
    return f"""<div class="chart" data-range="{key}" hidden>
<div class="plot plot-r"><div class="yax">{rt}</div><div class="pa">
<svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{gap_r}{thr}{line}</svg>{thr_lbl}{gap_l}</div></div>
<div class="plot plot-u"><div class="yax">{ut}</div><div class="pa">
<svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{gap_r}<g class="bars-oi">{bars}</g>{dep}</svg></div></div>
<div class="xax">{xt}</div>
<div class="hover" aria-hidden="true"><span class="cross"></span><span class="hdot"></span><div class="tip"></div></div>
<script type="application/json" class="chart-data">{json.dumps(data, separators=(",", ":"))}</script>
</div>"""


def _charts(x):
    hist = x["history"]
    end = _iso(hist[-1]["t"])
    span_h = (end - _iso(hist[0]["t"])).total_seconds() / 3600
    out, btns = [], []
    prev = 0
    for key, hrs in RANGES:
        if key != "24H" and span_h <= prev:
            break
        pts = [p for p in hist if (end - _iso(p["t"])).total_seconds() / 3600 <= hrs]
        c = _chart(pts, key)
        if c:
            out.append(c)
            btns.append(key)
        prev = hrs
    if not out:
        return '<p class="muted">Not enough history for a chart yet.</p>'
    default = btns[-1]
    out = [c.replace(f'data-range="{default}" hidden', f'data-range="{default}"') for c in out]
    seg = "".join(f'<button type="button" class="seg-b{" is-on" if k == default else ""}" data-range="{k}" '
                  f'aria-pressed="{"true" if k == default else "false"}">{k}</button>' for k in btns)
    return (f'<div class="chart-head"><ul class="chart-leg"><li><span class="k k-ratio"></span>Ratio</li>'
            f'<li><span class="k k-oi"></span>Open interest</li><li><span class="k k-dep"></span>Depth (2%), thinner side</li></ul>'
            f'<div class="seg seg-s" id="ranges">{seg}</div></div><div class="charts">{"".join(out)}</div>')


def _why(x):
    if x["d_ratio"] is None:
        return '<p class="muted">Only one snapshot so far.</p>'
    span = "24 hours" if x["full_day"] else f"{x['change_h']:.0f} hours"
    oi_w = "rose" if x["d_oi"] >= 0 else "fell"
    dep_w = "rose" if x["d_dep"] >= 0 else "fell"
    return (f'<div class="why-top">{DriverBadge(x["driver"])}<span class="mono">{ratio_txt(x["r0"])}</span>'
            f'<span class="muted">to</span><span class="mono">{ratio_txt(x["ratio"])}</span>'
            f'<span class="mono muted">{pct(x["d_ratio"])}</span></div>'
            f'<p>Open interest {oi_w} <span class="mono">{abs(x["d_oi"]) * 100:.1f}%</span>, depth {dep_w} '
            f'<span class="mono">{abs(x["d_dep"]) * 100:.1f}%</span> over {span}.</p>')


def _record(x):
    rec = x["record"]
    if not rec:
        return f'<p class="rec-line"><span class="rec-l">Record</span><span class="muted">No record. Records are written from {WATCH:.0f}x.</span></p>'
    hm = lambda iso: _iso(iso).strftime("%H:%M") if iso else None
    conf = hm(rec["confirmed"]) or "pending"
    more = f'<span class="muted">latest of {x["n_records"]}</span>' if x["n_records"] > 1 else ""
    return (f'<p class="rec-line"><span class="rec-l">Record</span>{LevelBadge(rec["level"])}'
            f'<span>{ratio_txt(rec["ratio"])}</span>'
            f'<span>{day_short(rec["observed"])}: observed {hm(rec["observed"])}, calculated {hm(rec["calculated"]) or DASH}, '
            f'confirmed {conf} UTC</span><span class="txrow">{TxLink(rec["tx"], copy=True)}</span>{more}</p>')


def _risk(x, m):
    if x["level"] not in ("watch", "severe"):
        return ""
    s = m["score"]
    small = s["f_n"] < s["min_sample"]
    badge = '<span class="badge lv-watch">Not enough data yet</span>' if small else ""
    second = f'<p class="risk-2">{s["f_n"]} scored, {s["min_sample"]} needed</p>' if small else ""
    body = (f'<p class="risk-1"><span class="risk-h">{RISK_LABEL}</span>'
            f'<span>Scorecard: {s["f_hit"]} of {s["f_n"]} flagged tokens moved over {s["large"] * 100:.0f}% within '
            f'24 hours.</span>{badge}</p>{second}')
    return Notice("risk", body, "risk-strip", "move risk notice")


def _depth(x):
    def block(key, title):
        s = x[key]
        used = x["thinner"] == key
        tag = '<span class="badge acc">Used in ratio</span>' if used else ""
        return (f'<div class="dblock{" is-used" if used else ""}"><div class="dhead"><h3 class="h3">{title}</h3>{tag}</div>'
                f'<p class="dtotal mono">{usd_full(s["total"])}</p>{SplitBar(s["cex"], s["jup"])}'
                f'<dl class="kv kv-2"><dt><span class="k k-cex"></span>Exchanges</dt><dd class="mono">{usd_full(s["cex"])}</dd>'
                f'<dt><span class="k k-jup"></span>Jupiter</dt><dd class="mono">{usd_full(s["jup"])}</dd></dl></div>')
    return (f'<section class="card"><h2 class="h2">Depth within 2%</h2><div class="dgrid">'
            f'{block("down", "Downside")}{block("up", "Upside")}</div></section>')


def _stress(x):
    oi = x["oi"] or 0
    down, up = x["down"]["total"] or 0, x["up"]["total"] or 0
    u, p = 0.10, 0.0
    forced, left = oi * u, down * (1 - p)
    mult = f"{forced / left:,.1f}x" if left > 0 else DASH
    items = "".join(f"<li>{E(a)}</li>" for a in ASSUMPTIONS)
    return f"""<section class="card stress" id="stress" data-oi="{oi:.2f}" data-down="{down:.2f}" data-up="{up:.2f}">
<div class="card-head"><h2 class="h2">Stress example</h2><span class="badge example-b">Example only, not a forecast</span></div>
<div class="seg seg-s" id="st-side" role="group" aria-label="Side">
<button type="button" class="seg-b is-on" data-side="down" aria-pressed="true">Long liquidation</button>
<button type="button" class="seg-b" data-side="up" aria-pressed="false">Short squeeze</button></div>
<label class="slider"><span class="slider-l">Forced unwind <span class="mono" id="st-u-v">10%</span> of open interest</span>
<input type="range" id="st-u" min="5" max="40" step="1" value="10"></label>
<label class="slider"><span class="slider-l">Liquidity pulled <span class="mono" id="st-p-v">0%</span></span>
<input type="range" id="st-p" min="0" max="50" step="1" value="0"></label>
<dl class="outs">
<div><dt>Forced amount</dt><dd class="mono" id="st-f">{usd(forced)}</dd></div>
<div><dt>Depth left</dt><dd class="mono" id="st-l">{usd(left)}</dd></div>
<div><dt>Forced / depth left</dt><dd class="mono" id="st-m">{mult}</dd></div>
</dl>
<details class="disc"><summary>Assumptions</summary><ul>{items}</ul></details>
</section>"""


def _audit(x, m):
    a = x["audit"]
    tot = sum(p["oi"] or 0 for p in a["perp"])
    def f4(v):
        return DASH if v is None else f"{v:+.4f}%"

    def hrs(v):
        return DASH if v is None else f"{v:.0f}h"

    prow = "".join(f'<tr><td>{E(p["venue"])}</td><td class="mono">{E(p["contract"])}</td>'
                   f'<td class="num mono">{usd_full(p["oi"])}</td><td class="num mono">{f4(p["funding"])}</td>'
                   f'<td class="num mono">{hrs(p["interval_h"])}</td><td class="num mono">{f4(p["funding_8h"])}</td></tr>'
                   for p in a["perp"])
    srow = []
    for s in a["spot"]:
        if s["included"]:
            srow.append(f'<tr><td>{E(s["source"])}</td><td class="num mono">{s["pairs"] or DASH}</td>'
                        f'<td class="num mono">{s["trust"] or DASH}</td><td class="num mono">{usd_full(s["down"])}</td>'
                        f'<td class="num mono">{usd_full(s["up"])}</td><td>Included</td></tr>')
        else:
            srow.append(f'<tr class="out"><td><s>{E(s["source"])}</s></td><td class="mono pair" colspan="2"><s>{E(s["pair"])}</s></td>'
                        f'<td class="num mono">{DASH}</td><td class="num mono">{DASH}</td><td>Left out: {E(s["note"])}</td></tr>')
    j = x["jup"]
    jstate = "Included" if x["has_sol"] else ("Left out: no Jupiter route" if j.get("status") == "no_route" else "Left out: no quote")
    srow.append(f'<tr><td>Jupiter (Solana)</td><td class="num mono">{DASH}</td><td class="num mono">{DASH}</td>'
                f'<td class="num mono">{usd_full(x["down"]["jup"])}</td><td class="num mono">{usd_full(x["up"]["jup"])}</td>'
                f'<td>{jstate}</td></tr>')
    srow.append(f'<tr class="tot"><td>Total</td><td></td><td></td><td class="num mono">{usd_full(x["down"]["total"])}</td>'
                f'<td class="num mono">{usd_full(x["up"]["total"])}</td><td></td></tr>')
    missing = x["missing"]
    miss = ("" if not missing else '<p class="small">Missing for this token: ' + E("; ".join(missing)) + "</p>")
    return f"""<section class="card" id="made"><h2 class="h2">How this number was made</h2>
<p class="small muted">Run <span class="mono">{E(m['run']['id'] or DASH)}</span>, snapshot <span class="mono">{when(m['t'])}</span>, token observed <span class="mono">{when(x['observed_at'])}</span>.</p>
<p class="formula mono">{usd_full(tot)} / {usd_full(x['used'])} = {ratio_txt(x['ratio'])}</p>
<h3 class="h3">Open interest by exchange</h3>
<div class="tscroll"><table class="tbl"><thead><tr><th scope="col">Exchange</th><th scope="col">Contract</th><th class="num" scope="col">Open interest</th>
<th class="num" scope="col">Funding</th><th class="num" scope="col">Interval</th><th class="num" scope="col">Per 8h</th></tr></thead>
<tbody>{prow}<tr class="tot"><td>Total</td><td></td><td class="num mono">{usd_full(tot)}</td><td></td><td></td><td></td></tr></tbody></table></div>
<h3 class="h3">Spot depth by source</h3>
<div class="tscroll"><table class="tbl"><thead><tr><th scope="col">Source</th><th class="num" scope="col">Pairs</th><th class="num" scope="col">Trust</th>
<th class="num" scope="col">Bid side, 2% down</th><th class="num" scope="col">Ask side, 2% up</th><th scope="col">Status</th></tr></thead>
<tbody>{''.join(srow)}</tbody></table></div>{miss}
</section>"""


def TokenPage(x, m):
    top8 = [t for t in m["tokens"] if t["ratio"]][:8]
    cur = ' aria-current="page"'
    sw = "".join(f'<a class="chip{" is-on" if t["cid"] == x["cid"] else ""}" href="/token/{E(t["symbol"])}/"'
                 f'{cur if t["cid"] == x["cid"] else ""}><span>{E(t["symbol"])}</span>'
                 f'<span class="mono muted">{ratio_txt(t["ratio"])}</span></a>' for t in top8)
    sw = (f'<span class="sw-l small muted">Top {len(top8)} by ratio</span>{sw}'
          f'<a class="chip chip-all" href="/">All {len(m["tokens"])}</a>')
    side = x["down"] if x["thinner"] == "down" else x["up"]
    fund = DASH if x["funding"] is None else f'{x["funding"]:+.4f}% per 8h'
    return f"""<div class="top-row">
<a class="back" href="/">{icon('back')}Board</a>
<nav class="switcher" aria-label="Highest ratios">{sw}</nav>
<span class="hist-from small muted">History from {day(x['history'][0]['t'])}</span>
</div>
<section class="card tok-head">
<div class="z z-main">
<div class="tok-id"><h1 class="h1">{E(x['symbol'])}</h1><span class="name">{E(x['cid'])}</span>{LevelBadge(x['level'])}</div>
<p class="hero">{RatioTip(x, m, "rt-hero", ratio_txt(x['ratio']))}</p>
<dl class="kv"><dt>Open interest</dt><dd>{usd_full(x['oi'])}</dd>
<dt>Depth (2%)</dt><dd>{usd_full(x['used'])} <span class="muted">{'downside' if x['thinner'] == 'down' else 'upside'}</span></dd></dl>
</div>
<div class="z z-side"><h2 class="h2">Why it moved</h2>{_why(x)}
<p class="small">Funding {fund}</p>
{_record(x)}</div>
{_risk(x, m)}
</section>
<section class="card chart-card"><h2 class="h2">History</h2>{_charts(x)}</section>
<div class="two">{_depth(x)}{_stress(x)}</div>
{_audit(x, m)}"""
