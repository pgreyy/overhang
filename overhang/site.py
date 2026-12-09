"""Build the static site from saved snapshots and level-change events.

Run: python3 -m overhang.site [OUT_DIR]   (default: build/site)
With OVERHANG_WWW set, builds into a fresh folder and switches that link to it in one step.
Every page is plain HTML with the numbers already in it. Scripts only add the stale-data check, the chart
hover and the stress scenario box.
"""
import datetime as dt, html, json, math, os, pathlib, shutil, statistics, sys
from .net import ROOT
from .levels import (NO_DEPTH_USD, SEVERE, WATCH, event_kind, last_complete, level, price, run_complete,
                     smaller_side, snapshots, warnings)

SITE_URL = (os.environ.get("OVERHANG_SITE_URL") or "https://overhang.greyy.cc").rstrip("/")
STATIC = ROOT / "site_static"
MISS_SWING = 0.20    # an unflagged token that swung this much in the window counts as a miss
WINDOW_H = 24
STALE_H = 2
CHANGE_TOL = 0.05    # moves under 5% count as "did not move" in the what-changed line
NAME = "Overhang"
TAGLINE = "a cross-market leverage fragility monitor for Solana tokens"
ATTR = ('<p class="attr">Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>. '
        'Solana depth from Jupiter quotes.</p>')
LEVEL_LABEL = {"severe": "Severe", "watch": "Watch", "none": "", "no depth": "no depth"}
LEAN_LABEL = {"up": "Up", "down": "Down", "none": "None", None: "n/a"}
KIND_LABEL = {"warning": "Warning", "re-entry": "Re-entry (site only)", "recovery": "Recovery (site only)",
              "not stamped": "Not stamped (incomplete data)"}
E = html.escape


def usd(x):
    if x is None:
        return "n/a"
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:.2f}B"
    if a >= 1e6:
        return f"${x / 1e6:.2f}M"
    if a >= 1e3:
        return f"${x / 1e3:.1f}k"
    return f"${x:,.0f}"


def ratio_txt(x):
    if x is None:
        return "n/a"
    return f"{x:,.0f}x" if x >= 100 else f"{x:.1f}x"


def pct(x, sign=False):
    if x is None:
        return "n/a"
    return f"{x * 100:+.1f}%" if sign else f"{x * 100:.1f}%"


def when(iso):
    return dt.datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M UTC") if iso else "not recorded"


def level_badge(lv):
    if lv in ("severe", "watch"):
        return f'<span class="badge {lv}">{LEVEL_LABEL[lv]}</span>'
    return E(LEVEL_LABEL.get(lv, ""))


STATUS = {}  # filled in build(): last complete time, latest run state


def status_bar():
    lc = STATUS["last_complete"]
    age_h = (STATUS["built"] - dt.datetime.fromisoformat(lc)).total_seconds() / 3600 if lc else None
    stale = age_h is None or age_h > STALE_H
    note = ""
    if STATUS.get("latest_incomplete"):
        note = (f' The latest run at {when(STATUS["latest_incomplete"]["at"])} was incomplete '
                f'({E("; ".join(STATUS["latest_incomplete"]["reasons"]))}), so it is not used.')
    banner = (f'<div class="stale" id="stale"{"" if stale else " hidden"}>Data is stale: the last complete snapshot '
              f'is more than {STALE_H} hours old. Numbers below may no longer hold.</div>')
    return (f'{banner}<p class="status" data-complete-at="{E(lc or "")}">Last complete snapshot: '
            f'<b>{when(lc)}</b>.{note}</p>')


STALE_JS = f"""<script>
(function(){{var s=document.querySelector('[data-complete-at]'),b=document.getElementById('stale');
if(!s||!b)return;var t=Date.parse(s.dataset.completeAt);
if(!t||Date.now()-t>{STALE_H}*3600*1000)b.hidden=false;}})();
</script>"""


def page(title, desc, path, body, script=""):
    url = SITE_URL + path
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}/og.png"><meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{SITE_URL}/og.png">
<link rel="stylesheet" href="/style.css">
</head><body>
<header><a class="brand" href="/">{NAME}</a><span class="tag">{TAGLINE}</span>
<nav><a href="/">Board</a><a href="/scorecard.html">Scorecard</a><a href="/method.html">Method</a></nav></header>
<main>{status_bar()}{body}</main>
<footer>{ATTR}<p>Open interest on Binance, Bybit and Gate against spot depth. Thresholds are provisional.
Not advice.</p></footer>
{STALE_JS}{script}
</body></html>
"""


def board(t, rows):
    def key(r):
        return (level(r) == "no depth", -(r.get("ratio") or 0))
    trs = []
    for r in sorted(rows.values(), key=key):
        lv = level(r)
        ratio = "n/a" if lv == "no depth" else ratio_txt(r.get("ratio"))
        core = "n/a" if lv == "no depth" else ratio_txt(r.get("ratio_core"))
        trs.append(
            f'<tr class="lv-{lv.replace(" ", "-")}"><td><a href="/t/{E(r["coin_id"])}.html">{E(r["symbol"])}</a></td>'
            f'<td class="n">{usd(r["oi_usd"])}</td><td class="n">{usd(smaller_side(r))}</td>'
            f'<td class="n">{ratio}</td><td class="n">{core}</td><td>{LEAN_LABEL.get(r.get("lean"), "n/a")}</td>'
            f'<td>{level_badge(lv)}</td></tr>')
    n_sev = sum(level(r) == "severe" for r in rows.values())
    n_w = sum(level(r) == "watch" for r in rows.values())
    body = f"""<h1>Board</h1>
<p class="meta">{len(rows)} Solana tokens with perpetual futures on Binance, Bybit and Gate.
{n_sev} Severe, {n_w} Watch. Thinnest first.</p>
<div class="scroll"><table>
<thead><tr><th>Token</th><th class="n">Bets (open interest)</th><th class="n">Money to move price 2% (smaller side)</th>
<th class="n">Ratio</th><th class="n">Core ratio</th><th>Crowd lean</th><th>Level</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>
<p class="note">Ratio = open interest divided by the spot money needed to move the price 2% on the thinner side.
Open interest and spot depth are different quantities: the ratio compares their sizes, it does not say how far a
price would move. Coverage is partial on both sides (open interest from three venues, depth from CoinGecko
exchanges plus Jupiter), so the true ratio could be higher or lower. Watch at {WATCH:.0f}x and Severe at
{SEVERE:.0f}x are provisional thresholds. Under {usd(NO_DEPTH_USD)} of visible depth is shown as "no depth" and
never flagged. Core ratio counts only exchanges CoinGecko scores 9 or 10 for trust, plus Solana.
See <a href="/method.html">Method</a>.</p>
<p class="note">Crowd lean is the funding rate against each exchange's default: Up means longs pay shorts more
than the default, Down means less (or shorts pay).</p>"""
    return page(f"{NAME}: {TAGLINE}",
                "Solana tokens ranked by perpetual futures open interest divided by the spot money needed to move "
                "the price 2%, with partial coverage stated.", "/", body)


def chart(points):
    """Ratio over time, log scale, with the two lines. points: [(iso, ratio)]."""
    pts = [(dt.datetime.fromisoformat(t), r) for t, r in points if r]
    if not pts:
        return "<p>No ratio history yet.</p>"
    W, H, L, R, T, B = 720, 220, 48, 12, 10, 26
    lo = min(min(r for _, r in pts), WATCH) / 1.5
    hi = max(max(r for _, r in pts), SEVERE) * 1.5
    t0, t1 = pts[0][0], pts[-1][0]
    span = (t1 - t0).total_seconds() or 1

    def x(t):
        return L + (W - L - R) * ((t - t0).total_seconds() / span if len(pts) > 1 else 0.5)

    def y(v):
        return T + (H - T - B) * (1 - (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)))
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Ratio over time, log scale">']
    for v in (1, 3, 10, 30, 100, 300, 1000, 3000, 10000):
        if lo <= v <= hi:
            parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
                         f'<text x="{L - 6}" y="{y(v) + 4:.1f}" class="tick" text-anchor="end">{v:,}x</text>')
    for v, name in ((WATCH, "Watch"), (SEVERE, "Severe")):
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="line-{name.lower()}"/>'
                     f'<text x="{W - R - 4}" y="{y(v) - 4:.1f}" class="tick" text-anchor="end">{name} {v:.0f}x</text>')
    if len(pts) > 1:
        d = " ".join(f"{'M' if i == 0 else 'L'}{x(t):.1f},{y(v):.1f}" for i, (t, v) in enumerate(pts))
        parts.append(f'<path d="{d}" class="series"/>')
    for t, v in pts:
        parts.append(f'<circle cx="{x(t):.1f}" cy="{y(v):.1f}" r="4" class="dot" '
                     f'data-tip="{t.strftime("%Y-%m-%d %H:%M UTC")}: {ratio_txt(v)}"/>')
    parts.append(f'<text x="{L}" y="{H - 6}" class="tick">{t0.strftime("%Y-%m-%d %H:%M")}</text>')
    if len(pts) > 1:
        parts.append(f'<text x="{W - R}" y="{H - 6}" class="tick" text-anchor="end">{t1.strftime("%Y-%m-%d %H:%M")} UTC</text>')
    parts.append("</svg>")
    return "".join(parts)


TOKEN_JS = """<script>
(function(){
  var tip=document.getElementById('tip');
  document.querySelectorAll('.dot').forEach(function(d){
    d.addEventListener('mouseenter',function(){tip.textContent=d.dataset.tip;tip.hidden=false;});
    d.addEventListener('mousemove',function(e){tip.style.left=(e.pageX+12)+'px';tip.style.top=(e.pageY-28)+'px';});
    d.addEventListener('mouseleave',function(){tip.hidden=true;});
  });
  var f=document.getElementById('pos'); if(!f) return;
  var D=JSON.parse(f.dataset.depth);
  function money(x){var a=Math.abs(x);return a>=1e6?'$'+(x/1e6).toFixed(2)+'M':a>=1e3?'$'+(x/1e3).toFixed(1)+'k':'$'+x.toFixed(0);}
  function run(){
    var size=parseFloat(f.size.value)||0, lev=parseFloat(f.lev.value)||1, longSide=f.side.value==='long';
    var move=1/lev, depth=longSide?D.down:D.up, core=longSide?D.core_down:D.core_up;
    var px=D.price?D.price*(longSide?1-move:1+move):null;
    var out=document.getElementById('posout');
    if(!depth||depth<D.min){out.innerHTML='<p>No visible spot depth on the side against this position, so no scenario.</p>';return;}
    var reach=depth*(move/0.02), own=0.02*size/depth;
    out.innerHTML='<p>Under the assumptions below, a '+(longSide?'fall':'rise')+' of <b>'+(move*100).toFixed(1)+'%</b>'+
      (px?' (to about $'+px.toPrecision(4)+')':'')+' would use up the margin of this position.</p>'+
      '<p>In the latest complete snapshot, '+money(depth)+' of spot '+(longSide?'selling':'buying')+' moved the price 2% '+(longSide?'down':'up')+
      ' across all counted venues ('+money(core)+' on core venues). Scaled in a straight line, that is about <b>'+money(reach)+'</b> to reach that price.</p>'+
      '<p>Closing this position in spot, '+money(size)+' against '+money(depth)+' is roughly a '+(own*100).toFixed(2)+'% move on its own, on the same assumptions.</p>';
  }
  f.addEventListener('input',run); run();
})();
</script>"""

ASSUMPTIONS = """<ul class="assume">
<li>The margin is used up after a price move of 1 divided by leverage. Real exchanges liquidate earlier, using
maintenance margin, fees, funding and their own mark price. Exchange margin rules are not modelled.</li>
<li>Spot depth only, taken from the latest complete snapshot and held fixed. Books refill and move.</li>
<li>Depth beyond 2% is a straight-line scale of the 2% figure. Real books are not straight lines.</li>
<li>All counted venues are hit at once. One trader cannot do that; it is an upper bound on reachable depth.</li>
<li>Futures order books and liquidation engines are not modelled.</li>
</ul>"""


def what_changed(hist):
    """Compare the latest point with the one closest to 24 hours earlier."""
    t1, r1 = hist[-1]
    t1d = dt.datetime.fromisoformat(t1)
    older = [(t, r) for t, r in hist[:-1] if t1d - dt.datetime.fromisoformat(t) >= dt.timedelta(hours=20)]
    if older:
        t0, r0 = older[-1]
    elif len(hist) > 1:
        t0, r0 = hist[0]
    else:
        return "<p>Only one snapshot so far, so nothing to compare.</p>"
    hours = (t1d - dt.datetime.fromisoformat(t0)).total_seconds() / 3600
    if not r0.get("ratio") or not r1.get("ratio") or not smaller_side(r0) or not r0.get("oi_usd"):
        return f"<p>Not enough data {hours:.0f} hours ago to compare.</p>"
    d_ratio = r1["ratio"] / r0["ratio"] - 1
    d_oi = r1["oi_usd"] / r0["oi_usd"] - 1
    d_dep = smaller_side(r1) / smaller_side(r0) - 1
    span = f"over the last {hours:.0f} hours" + ("" if older else " (less than 24 hours of history)")
    facts = (f"Ratio {ratio_txt(r0['ratio'])} to {ratio_txt(r1['ratio'])} ({pct(d_ratio, True)}); open interest "
             f"{pct(d_oi, True)}; thinner-side depth {pct(d_dep, True)}.")
    if abs(d_ratio) < CHANGE_TOL:
        why = "The ratio barely moved"
    elif d_ratio > 0:
        a, b = d_oi > CHANGE_TOL, d_dep < -CHANGE_TOL
        why = ("The ratio rose because open interest rose and depth fell" if a and b else
               "The ratio rose because open interest rose" if a else
               "The ratio rose because depth fell" if b else
               "The ratio rose, but neither open interest nor depth moved more than 5% on its own")
    else:
        a, b = d_oi < -CHANGE_TOL, d_dep > CHANGE_TOL
        why = ("The ratio fell because open interest fell and depth rose" if a and b else
               "The ratio fell because open interest fell" if a else
               "The ratio fell because depth rose" if b else
               "The ratio fell, but neither open interest nor depth moved more than 5% on its own")
    return f"<p><b>{why}</b> {span}. {facts}</p>"


def provenance(r, t, raw):
    run = raw.get("run") or {}
    j = r.get("jup") or {}
    venues = sorted(r.get("cex", {}).items(), key=lambda kv: -min(kv[1]["up"], kv[1]["down"]))
    vrows = "".join(f"<tr><td>{E(k)}</td><td class='n'>{v['pairs']}</td><td class='n'>{v.get('trust') or 'n/a'}</td>"
                    f"<td class='n'>{usd(v['up'])}</td><td class='n'>{usd(v['down'])}</td></tr>" for k, v in venues)
    if "cex_excluded" in r:
        ex = r["cex_excluded"]
        exrows = "".join(f"<tr><td>{E(e['venue'])}</td><td>{E(e['pair'])}</td><td>{E(e['reason'])}</td></tr>"
                         for e in ex) or "<tr><td colspan='3'>None.</td></tr>"
        excluded = f"<table><thead><tr><th>Venue</th><th>Pair</th><th>Why left out</th></tr></thead><tbody>{exrows}</tbody></table>"
    else:
        counts = r.get("cex_dropped") or {}
        excluded = "<p>Older snapshot: only counts were saved. " + E(", ".join(f"{k.replace('_', ' ')} {v}"
                                                                                for k, v in counts.items())) + "</p>"
    if j.get("status") == "no_route":
        jtxt = "No Jupiter route for this token, so Solana depth is zero."
    elif j:
        jtxt = (f"Reference trade ${j.get('tiny_usd', 20):.0f}. Buy side: {usd(j.get('up_usd'))} reaches an average "
                f"price {j.get('target', 0.01) * 100:.0f}% worse. Sell side: {usd(j.get('down_usd'))}. "
                f"{j.get('calls', 'n/a')} quotes.")
    else:
        jtxt = "No Jupiter data in this snapshot."
    missing = r.get("missing")
    miss = ("<p>Older snapshot: missing data was not recorded.</p>" if missing is None else
            "<ul>" + "".join(f"<li>{E(m)}</li>" for m in missing) + "</ul>" if missing else "<p>Nothing missing.</p>")
    comp = run_complete(raw)
    runline = (f"Run {E(run.get('run_id', 'n/a'))}, {'complete' if comp else 'incomplete' if comp is False else 'coverage not recorded (older run)'}"
               f". Token data observed {when(r.get('observed_at'))}.")
    return f"""<details class="prov"><summary>How this number was made</summary>
<p>Snapshot {when(t)}. {runline} Calculation version {E(str(run.get('calc_version') or '1'))}.</p>
<p>Open interest: {', '.join(E(l['ex'].title() + ' ' + l['symbol']) for l in r['perps'])}, summed.</p>
<h3>Spot venues counted (2% depth, all pairs on the venue)</h3>
<table><thead><tr><th>Venue</th><th class="n">Pairs</th><th class="n">Trust</th><th class="n">Up</th><th class="n">Down</th></tr></thead>
<tbody>{vrows or '<tr><td colspan="5">None.</td></tr>'}</tbody></table>
<h3>Left out</h3>{excluded}
<h3>Solana (Jupiter)</h3><p>{jtxt}</p>
<h3>Missing data</h3>{miss}
<p>Headline: ({usd(r.get('cex_up_usd'))} + {usd(j.get('up_usd') or 0)}) up, ({usd(r.get('cex_down_usd'))} +
{usd(j.get('down_usd') or 0)}) down; thinner side {usd(smaller_side(r))}; {usd(r['oi_usd'])} / {usd(smaller_side(r))}
= {ratio_txt(r.get('ratio'))}. Reproduce with <code>python3 scripts/verify.py SNAPSHOT_FILE</code>.</p>
</details>"""


def event_line(w):
    kind = event_kind(w)
    ratio = f" at {ratio_txt(w['ratio'])}" if w.get("ratio") else ""
    head = f"{KIND_LABEL.get(kind, kind)}: {E((w.get('from') or '').title())} to {E(w['level'].title())}{ratio}."
    times = (f" Observed {when(w.get('observed_at') or w['taken_at'])}; calculated "
             f"{when(w.get('calculated_at'))}; confirmed block time {when(w.get('confirmed_at')) if w.get('signature') else 'not on chain'}.")
    return f"<li>{head}{times} {stamp_link(w)}</li>"


def stamp_link(w):
    if w.get("signature"):
        return (f'Timestamped record on Solana devnet: <a href="https://explorer.solana.com/tx/{E(w["signature"])}'
                f'?cluster=devnet" rel="noopener">{E(w["signature"][:12])}...</a>')
    if event_kind(w) == "warning":
        return "Not yet recorded on devnet."
    return E(w.get("note", ""))


def token_page(cid, hist, t, raw, events):
    r = hist[-1][1]
    lv = level(r)
    j = r.get("jup") or {}
    rows = []
    for ht, x in reversed(hist):
        rows.append(f"<tr><td>{when(ht)}</td><td class='n'>{price_txt(price(x))}</td><td class='n'>{usd(x['oi_usd'])}</td>"
                    f"<td class='n'>{usd(x.get('depth_down_usd'))}</td><td class='n'>{usd(x.get('depth_up_usd'))}</td>"
                    f"<td class='n'>{ratio_txt(x.get('ratio'))}</td><td class='n'>{ratio_txt(x.get('ratio_core'))}</td>"
                    f"<td>{LEAN_LABEL.get(x.get('lean'), 'n/a')}</td><td>{level_badge(level(x))}</td></tr>")
    depth = {"up": r.get("depth_up_usd") or 0, "down": r.get("depth_down_usd") or 0,
             "core_up": r.get("core_up_usd") or 0, "core_down": r.get("core_down_usd") or 0,
             "price": price(r), "min": NO_DEPTH_USD}
    legs = "".join(f"<tr><td>{E(l['ex'].title())}</td><td>{E(l['symbol'])}</td><td class='n'>{usd(l['oi_usd'])}</td>"
                   f"<td>{LEAN_LABEL.get(l.get('lean'), 'n/a')}</td><td class='n'>{l['interval_h'] or 'n/a'}h</td></tr>"
                   for l in r["perps"])
    ev = "".join(event_line(w) for w in sorted(events, key=lambda w: w["taken_at"], reverse=True)) or "<li>None so far.</li>"
    body = f"""<h1>{E(r['symbol'])} <small>{E(cid)}</small></h1>
<p class="meta">Level: {level_badge(lv) or 'below Watch'}. Mint <code>{E(r['mint'])}</code></p>
<table class="kv">
<tr><th>Open interest</th><td>{usd(r['oi_usd'])} <small>(every long has a matching short: this is not exposure in one direction)</small></td></tr>
<tr><th>Downside: spot money to move price 2% down</th><td>{usd(r.get('depth_down_usd'))}
<small>= centralised {usd(r.get('cex_down_usd'))} + Solana {usd(j.get('down_usd') or 0)}</small></td></tr>
<tr><th>Upside: spot money to move price 2% up</th><td>{usd(r.get('depth_up_usd'))}
<small>= centralised {usd(r.get('cex_up_usd'))} + Solana {usd(j.get('up_usd') or 0)}</small></td></tr>
<tr><th>Ratio (open interest / thinner side)</th><td>{ratio_txt(r.get('ratio'))}</td></tr>
<tr><th>Core ratio</th><td>{ratio_txt(r.get('ratio_core'))}</td></tr>
<tr><th>Crowd lean</th><td>{LEAN_LABEL.get(r.get('lean'), 'n/a')}</td></tr>
</table>
<h2>What changed</h2>
{what_changed(hist)}
{provenance(r, t, raw)}
<h2>Illustrative stress scenario</h2>
<p class="note">A sizing illustration, not a liquidation calculator.</p>
<form id="pos" class="pos" data-depth='{E(json.dumps(depth))}' onsubmit="return false">
<label>Position size (USD) <input name="size" type="number" min="0" step="100" value="10000"></label>
<label>Leverage <input name="lev" type="number" min="1" max="200" step="1" value="10"></label>
<label>Direction <select name="side"><option value="long">Long</option><option value="short">Short</option></select></label>
</form>
<div id="posout" class="posout"><p>Turn on scripts to use the scenario.</p></div>
<p class="note">Assumptions:</p>{ASSUMPTIONS}
<h2>Ratio history</h2>
{chart([(ht, x.get('ratio')) for ht, x in hist if level(x) != 'no depth'])}
<div id="tip" class="tip" hidden></div>
<div class="scroll"><table>
<thead><tr><th>Time</th><th class="n">Price</th><th class="n">Open interest</th><th class="n">Down 2%</th><th class="n">Up 2%</th>
<th class="n">Ratio</th><th class="n">Core</th><th>Lean</th><th>Level</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<h2>Perpetual markets</h2>
<table><thead><tr><th>Exchange</th><th>Contract</th><th class="n">Open interest</th><th>Lean</th><th class="n">Funding every</th></tr></thead>
<tbody>{legs}</tbody></table>
<h2>Level changes</h2>
<p class="note">Warnings are timestamped records on Solana devnet. The same token and level is not recorded again
within 24 hours; re-entries and recoveries show here only.</p>
<ul class="events">{ev}</ul>"""
    return page(f"{r['symbol']}: open interest vs 2% spot depth | {NAME}",
                f"{r['symbol']} perpetual futures open interest against the spot money needed to move its price 2%, "
                f"with history and how the number was made.", f"/t/{cid}.html", body, TOKEN_JS)


def price_txt(p):
    return "n/a" if not p else f"${p:.4g}"


def scorecard(snaps, events):
    by_t = {t: rows for t, rows, _ in snaps}
    times = [t for t, _, _ in snaps]
    last = dt.datetime.fromisoformat(times[-1]) if times else None
    warns = [w for w in events if event_kind(w) == "warning"]
    others_n = {k: sum(1 for w in events if event_kind(w) == k) for k in ("re-entry", "recovery", "not stamped")}
    items, done, beat = [], 0, 0
    for w in sorted(warns, key=lambda w: w["taken_at"], reverse=True):
        t0 = dt.datetime.fromisoformat(w["taken_at"])
        end = t0 + dt.timedelta(hours=WINDOW_H)
        base = by_t.get(w["taken_at"], {})
        win_t = [t for t in times if t0 < dt.datetime.fromisoformat(t) <= end]
        window = [by_t[t] for t in win_t]
        complete = last is not None and last >= end - dt.timedelta(hours=1)

        def swing(cid):
            p0 = price(base[cid]) if cid in base else None
            ps = [price(rows[cid]) for rows in window if cid in rows and price(rows[cid])]
            if not p0 or not ps:
                return None
            return max(abs(p / p0 - 1) for p in ps)
        own = swing(w["coin_id"])
        d0 = smaller_side(base[w["coin_id"]]) if w["coin_id"] in base else None
        d_end = next((smaller_side(rows[w["coin_id"]]) for rows in reversed(window) if w["coin_id"] in rows), None)
        dchg = (d_end / d0 - 1) if d0 and d_end is not None else None
        others = {cid: swing(cid) for cid, r in base.items() if level(r) in ("none", "no depth")}
        others = {k: v for k, v in others.items() if v is not None}
        med = statistics.median(others.values()) if others else None
        misses = sorted(((v, base[k]["symbol"]) for k, v in others.items() if v >= MISS_SWING), reverse=True)
        if complete and own is not None and med is not None:
            done += 1
            beat += own > med
        status = (f"complete, {len(win_t)} hourly points" if complete else
                  f"pending until {end.strftime('%Y-%m-%d %H:%M UTC')} ({len(win_t)} hourly points so far)")
        miss_txt = (f"yes: {len(misses)} (" + ", ".join(f"{s} {v * 100:.0f}%" for v, s in misses) + ")") if misses else "no"
        items.append(
            f"<tr><td>{when(w['taken_at'])}</td><td><a href='/t/{E(w['coin_id'])}.html'>{E(w['symbol'])}</a></td>"
            f"<td>{level_badge(w['level'])}</td><td class='n'>{ratio_txt(w['ratio'])}</td>"
            f"<td class='n'>{pct(own)}</td><td class='n'>{pct(dchg, True)}</td>"
            f"<td class='n'>{pct(med)} <small>({len(others)} tokens)</small></td>"
            f"<td>{E(miss_txt)}</td><td>{E(status)}</td><td>{stamp_link(w)}</td></tr>")
    n = len(warns)
    if n == 0:
        verdict = "There are no warnings yet, so there is nothing to score."
    else:
        scored = (f"In {beat} of those {done} the flagged token's largest move was bigger than the median unflagged "
                  f"token's. " if done else "None has been scored yet. ")
        verdict = (f"Sample size: {n} warning{'s' if n != 1 else ''} recorded, {done} with a full {WINDOW_H} hours "
                   f"of data. " + scored + "That is far too small a sample to say anything about whether the levels "
                   "mean something. Read this as a log, not as evidence.")
    body = f"""<h1>Scorecard</h1>
<p class="verdict">{E(verdict)}</p>
<p class="note">Not scored here: {others_n['re-entry']} re-entries, {others_n['recovery']} recoveries and
{others_n['not stamped']} crossings skipped for incomplete data.</p>
<p class="note">For each warning we take the token's price at the warning snapshot and its largest move, up or
down, over the next {WINDOW_H} hours. Prices are hourly observations (spot index prices from the perp venues), so
moves between snapshots are missed. Depth change compares the thinner side at the warning with the last snapshot
in the window. The median is over tokens that were not flagged at that moment. A miss is an unflagged token that
moved {MISS_SWING * 100:.0f}% or more in the same window. This is a comparison of what happened, not a test of a
forecast.</p>
<div class="scroll"><table>
<thead><tr><th>Warning time</th><th>Token</th><th>Level</th><th class="n">Ratio at warning</th>
<th class="n">Max swing, next {WINDOW_H}h</th><th class="n">Depth change</th><th class="n">Median unflagged swing</th>
<th>Miss ({MISS_SWING * 100:.0f}%+ unflagged)</th><th>Status</th><th>Devnet record</th></tr></thead>
<tbody>{''.join(items) or '<tr><td colspan="10">No warnings yet.</td></tr>'}</tbody></table></div>"""
    return page(f"Scorecard | {NAME}", "Price swings in the 24 hours after each warning against unflagged tokens, "
                "misses included, with the sample size.", "/scorecard.html", body)


def method():
    body = f"""<h1>Method</h1>
<p>{NAME} is {TAGLINE}. It compares two different quantities: perpetual futures open interest, and the spot
money needed to move the price 2%. A high ratio says the open interest is large next to the visible spot depth.
It does not say a price will move, or how far.</p>
<h2>Open interest</h2>
<p>CoinGecko's open interest in USD for each token's perpetuals on Binance, Bybit and Gate, counted on one side
(a long and its matching short count once), summed over the three. It is not split by direction and is not
exposure in one direction.</p>
<h2>How depth is combined</h2>
<ol>
<li>For every spot ticker CoinGecko reports for the token, we take <code>cost_to_move_up_usd</code> and
<code>cost_to_move_down_usd</code>: the money to move that order book 2%.</li>
<li>We keep a ticker only if the venue is centralised (CoinGecko's own flag), the ticker is not marked stale or
anomalous, it reports depth, and its bid and ask spread is between 0 and 10%.</li>
<li>Kept tickers are summed per venue (all pairs on the venue) and then over all venues, separately for up and
down.</li>
<li>Solana depth is added per side: with Jupiter quotes we find the buy size (USDC into the token) and the sell
size (token into USDC) whose average price is 1% worse than a $20 trade. That is about a 2% move at the margin.
The buy size is added to the up side, the sell size to the down side.</li>
<li>The headline uses the thinner of the two sides: ratio = open interest / min(up, down).</li>
<li>The core ratio repeats this with only venues CoinGecko scores 9 or 10 for trust, plus Solana.</li>
</ol>
<p>Summing venues describes the whole market. One trader cannot hit every venue at once, and arbitrage between
venues takes time, so the depth any single order meets is smaller than the total shown.</p>
<h2>Coverage is partial on both sides</h2>
<p>Open interest covers three venues; other venues also hold positions. Depth covers the exchanges CoinGecko
reports plus Solana liquidity Jupiter can route; some venues and hidden orders are missing, and some small venues
report books deeper than the largest exchanges. So the true ratio could be higher or lower than shown. Depth is a
snapshot, and market makers can add or pull orders quickly.</p>
<h2>Levels</h2>
<p>Watch at {WATCH:.0f}x and Severe at {SEVERE:.0f}x. These thresholds are provisional. Under {usd(NO_DEPTH_USD)} of
visible depth on the thinner side is shown as "no depth" and never flagged, because its ratio would only measure
missing data.</p>
<h2>Runs, coverage and records</h2>
<p>A snapshot is taken every hour. Each run records its id, start and end time, success and failure counts for
every source, and coverage. A run is complete only if all three open interest sources, the coin list and the
trust scores loaded, spot tickers loaded for at least 95% of tokens and Jupiter answered for at least 90%.
Incomplete runs are saved and labelled but not used for the board or for records. If the last complete snapshot
is more than {STALE_H} hours old, every page shows a stale banner.</p>
<p>When a token rises into Watch or Severe between two usable snapshots, a timestamped record goes to Solana
devnet as a memo (token, level, ratio, snapshot time). The same token and level is not recorded again within 24
hours. Re-entries and recoveries are shown on the site only. Each record keeps three times: when the data was
observed, when the crossing was calculated, and the block time it was confirmed.</p>
<h2>Crowd lean</h2>
<p>Funding is what one side of a perpetual pays the other. Each exchange has a default (0.01% per 8 hours). We
convert every market to an 8 hour basis with its own payment interval, weight by open interest, and show Up when
the rate is above the default, Down when below, and None within 0.002%.</p>
<h2>Check it yourself</h2>
<p>Each token page has a "How this number was made" panel built from the saved snapshot. The source code includes
a verifier that recomputes every ratio, core ratio and level from a saved snapshot.</p>
<h2>Sources</h2>
<p>Open interest, funding, spot depth and trust scores: CoinGecko. Funding intervals: the exchanges' public APIs.
Solana depth: Jupiter quote API.</p>"""
    return page(f"Method | {NAME}", "How the ratio is built, how depth is combined, what coverage is missing, and "
                "what the ratio does not say.", "/method.html", body)


def build(out):
    snaps = snapshots()
    if not snaps:
        raise SystemExit("no snapshots")
    lc = last_complete(snaps)
    if lc is None:
        raise SystemExit("no complete snapshot yet")
    events = warnings()
    t, rows, raw = lc
    latest = snaps[-1]
    STATUS.clear()
    STATUS.update(built=dt.datetime.now(dt.timezone.utc), last_complete=t, latest_incomplete=None)
    if run_complete(latest[2]) is False:
        STATUS["latest_incomplete"] = {"at": latest[0], "reasons": latest[2]["run"].get("reasons") or []}
    usable = [s for s in snaps if run_complete(s[2]) is not False]
    if out.exists():
        shutil.rmtree(out)
    (out / "t").mkdir(parents=True)
    (out / "index.html").write_text(board(t, rows))
    for cid in rows:
        hist = [(st, sr[cid]) for st, sr, _ in usable if cid in sr]
        (out / "t" / f"{cid}.html").write_text(
            token_page(cid, hist, t, raw, [w for w in events if w["coin_id"] == cid]))
    (out / "scorecard.html").write_text(scorecard(usable, events))
    (out / "method.html").write_text(method())
    for f in STATIC.iterdir():
        shutil.copy(f, out / f.name)
    paths = ["/", "/scorecard.html", "/method.html"] + [f"/t/{cid}.html" for cid in sorted(rows)]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{t[:10]}</lastmod></url>\n" for p in paths) + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    top = sorted((r for r in rows.values() if level(r) in ("watch", "severe")), key=lambda r: -r["ratio"])
    (out / "llms.txt").write_text(
        f"# {NAME}\n\n> {NAME} is {TAGLINE}. It divides perpetual futures open interest (Binance, Bybit, Gate) by "
        "the spot money needed to move the price 2% on the thinner side (CoinGecko exchanges plus Jupiter). "
        "Coverage is partial on both sides, so the true ratio could be higher or lower. Thresholds are "
        "provisional. Data provided by CoinGecko. Hourly snapshots.\n\n"
        f"Last complete snapshot: {when(t)}. Watch at {WATCH:.0f}x, Severe at {SEVERE:.0f}x.\n\n## Pages\n\n"
        f"- [Board]({SITE_URL}/): all tokens, thinnest first\n"
        f"- [Scorecard]({SITE_URL}/scorecard.html): price swings 24 hours after each warning, misses included\n"
        f"- [Method]({SITE_URL}/method.html): how depth is combined, coverage limits, runs and records\n\n"
        "## Flagged now\n\n" + "".join(f"- [{r['symbol']}]({SITE_URL}/t/{r['coin_id']}.html): "
                                        f"{level(r)}, {ratio_txt(r['ratio'])}\n" for r in top))
    return len(rows)


def publish(www):
    """Build into a fresh folder next to the www link, then switch the link in one step."""
    www = pathlib.Path(www)
    builds = www.parent / "builds"
    builds.mkdir(parents=True, exist_ok=True)
    out = builds / dt.datetime.now(dt.timezone.utc).strftime("site-%Y%m%dT%H%M%SZ")
    n = build(out)
    tmp = www.parent / (www.name + ".new")
    if tmp.is_symlink() or tmp.exists():
        tmp.unlink()
    tmp.symlink_to(out)
    os.replace(tmp, www)
    for old in sorted(builds.glob("site-*"))[:-3]:  # keep the last three builds
        shutil.rmtree(old)
    return n, out


if __name__ == "__main__":
    if os.environ.get("OVERHANG_WWW"):
        n, out = publish(os.environ["OVERHANG_WWW"])
    else:
        out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "site"
        n = build(out)
    print(f"built {n} token pages into {out}")
