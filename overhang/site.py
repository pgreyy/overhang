"""Build the static site from saved snapshots and warnings.

Run: python3 -m overhang.site [OUT_DIR]   (default: build/site)
Every page is plain HTML with the numbers already in it; the only script is the position box
and chart hover on token pages.
"""
import datetime as dt, html, json, math, os, pathlib, shutil, statistics, sys
from .net import ROOT
from .levels import NO_DEPTH_USD, SEVERE, WATCH, level, price, smaller_side, snapshots, warnings

SITE_URL = (os.environ.get("OVERHANG_SITE_URL") or "https://overhang.greyy.cc").rstrip("/")
STATIC = ROOT / "site_static"
MISS_SWING = 0.20   # an unflagged token that swung this much in the window counts as a miss
WINDOW_H = 24
ATTR = ('<p class="attr">Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>. '
        'Solana depth from Jupiter quotes.</p>')
LEVEL_LABEL = {"severe": "Severe", "watch": "Watch", "none": "", "no depth": "no depth"}
LEAN_LABEL = {"up": "Up", "down": "Down", "none": "None", None: "n/a"}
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


def when(iso):
    return dt.datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M UTC")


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
<header><a class="brand" href="/">Overhang</a>
<nav><a href="/">Board</a><a href="/scorecard.html">Scorecard</a><a href="/method.html">Method</a></nav></header>
<main>{body}</main>
<footer>{ATTR}<p>Derivatives bets on Binance, Bybit and Gate against spot order books. Not advice.</p></footer>
{script}
</body></html>
"""


def board(t, rows):
    def key(r):
        lv = level(r)
        return (lv == "no depth", -(r.get("ratio") or 0))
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
<p class="meta">Snapshot {when(t)}. {len(rows)} Solana tokens with perpetual futures on Binance, Bybit and Gate.
{n_sev} Severe, {n_w} Watch. Thinnest first.</p>
<div class="scroll"><table>
<thead><tr><th>Token</th><th class="n">Bets (open interest)</th><th class="n">Money to move price 2% (smaller side)</th>
<th class="n">Ratio</th><th class="n">Core ratio</th><th>Crowd lean</th><th>Level</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>
<p class="note">Ratio = bets divided by the money needed to move the spot price 2% on its thinner side.
Watch at {WATCH:.0f}x, Severe at {SEVERE:.0f}x. Tokens with under {usd(NO_DEPTH_USD)} of visible depth are marked
"no depth" and never flagged. Core ratio counts only exchanges CoinGecko scores 9 or 10 for trust, plus Solana.
The 2% depth is spot only and the ratio is an "at least" figure: see <a href="/method.html">Method</a>.</p>
<p class="note">Crowd lean is the funding rate against each exchange's default: Up means longs are paying
shorts above the default, Down means shorts are paying.</p>"""
    return page("Overhang: derivatives bets against spot depth on Solana tokens",
                "Board of Solana tokens ranked by perpetual futures open interest divided by the money needed "
                "to move the spot price 2%.", "/", body)


def level_badge(lv):
    if lv in ("severe", "watch"):
        return f'<span class="badge {lv}">{LEVEL_LABEL[lv]}</span>'
    return E(LEVEL_LABEL.get(lv, ""))


def chart(points):
    """Ratio over time, log scale, with the two warning lines. points: [(iso, ratio)]."""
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
    d.addEventListener('mouseenter',function(e){tip.textContent=d.dataset.tip;tip.hidden=false;});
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
    if(!depth||depth<D.min){out.innerHTML='<p>No visible spot depth on the side against you, so no estimate.</p>';return;}
    var reach=depth*(move/0.02), own=0.02*size/depth;
    out.innerHTML='<p>A '+(longSide?'fall':'rise')+' of <b>'+(move*100).toFixed(1)+'%</b>'+
      (px?' (to about $'+px.toPrecision(4)+')':'')+' wipes out your margin. Fees and maintenance margin make it come a bit sooner.</p>'+
      '<p>On the spot books we see, '+money(depth)+' of '+(longSide?'selling':'buying')+' moves the price 2% '+(longSide?'down':'up')+
      ' ('+money(core)+' on core exchanges only). A straight line from there says about <b>'+money(reach)+'</b> would reach your wipe-out price. '+
      'Books usually thin out further from the price, so it is likely less.</p>'+
      '<p>If your own position were closed in the spot market, '+money(size)+' against '+money(depth)+' of depth is roughly a <b>'+(own*100).toFixed(2)+'%</b> move by itself.</p>'+
      '<p>All bets on this token: '+money(D.oi)+', which is '+(D.oi/depth).toFixed(1)+' times the 2% depth on this side.</p>';
  }
  f.addEventListener('input',run); run();
})();
</script>"""


def token_page(cid, hist, last_t, warns):
    r = hist[-1][1]
    lv = level(r)
    rows = []
    for t, x in reversed(hist):
        rows.append(f"<tr><td>{when(t)}</td><td class='n'>{price_txt(price(x))}</td><td class='n'>{usd(x['oi_usd'])}</td>"
                    f"<td class='n'>{usd(smaller_side(x))}</td><td class='n'>{ratio_txt(x.get('ratio'))}</td>"
                    f"<td class='n'>{ratio_txt(x.get('ratio_core'))}</td><td>{LEAN_LABEL.get(x.get('lean'), 'n/a')}</td>"
                    f"<td>{level_badge(level(x))}</td></tr>")
    depth = {"up": r.get("depth_up_usd") or 0, "down": r.get("depth_down_usd") or 0,
             "core_up": r.get("core_up_usd") or 0, "core_down": r.get("core_down_usd") or 0,
             "oi": r["oi_usd"], "price": price(r), "min": NO_DEPTH_USD}
    legs = "".join(f"<tr><td>{E(l['ex'].title())}</td><td>{E(l['symbol'])}</td><td class='n'>{usd(l['oi_usd'])}</td>"
                   f"<td>{LEAN_LABEL.get(l.get('lean'), 'n/a')}</td><td class='n'>{l['interval_h'] or 'n/a'}h</td></tr>"
                   for l in r["perps"])
    wl = "".join(f"<li>{when(w['taken_at'])}: {E(w['level'].title())} at {ratio_txt(w['ratio'])}, "
                 f"{stamp_link(w)}</li>" for w in warns) or "<li>None so far.</li>"
    j = r.get("jup") or {}
    body = f"""<h1>{E(r['symbol'])} <small>{E(cid)}</small></h1>
<p class="meta">Snapshot {when(last_t)}. Level: {level_badge(lv) or 'below Watch'}.
Mint <code>{E(r['mint'])}</code></p>
<table class="kv">
<tr><th>Bets (open interest)</th><td>{usd(r['oi_usd'])}</td></tr>
<tr><th>Money to move price 2% up / down</th><td>{usd(r.get('depth_up_usd'))} / {usd(r.get('depth_down_usd'))}</td></tr>
<tr><th>of which Solana (Jupiter)</th><td>{usd(j.get('up_usd'))} / {usd(j.get('down_usd'))}</td></tr>
<tr><th>Ratio (smaller side)</th><td>{ratio_txt(r.get('ratio'))}</td></tr>
<tr><th>Core ratio</th><td>{ratio_txt(r.get('ratio_core'))}</td></tr>
<tr><th>Crowd lean</th><td>{LEAN_LABEL.get(r.get('lean'), 'n/a')}</td></tr>
</table>
<h2>Position check</h2>
<form id="pos" class="pos" data-depth='{E(json.dumps(depth))}' onsubmit="return false">
<label>My size (USD) <input name="size" type="number" min="0" step="100" value="10000"></label>
<label>Leverage <input name="lev" type="number" min="1" max="200" step="1" value="10"></label>
<label>Which way <select name="side"><option value="long">Long</option><option value="short">Short</option></select></label>
</form>
<div id="posout" class="posout"><p>Open this page with scripts on to use the position check.</p></div>
<h2>Ratio history</h2>
{chart([(t, x.get('ratio')) for t, x in hist if level(x) != 'no depth'])}
<div id="tip" class="tip" hidden></div>
<div class="scroll"><table>
<thead><tr><th>Time</th><th class="n">Price</th><th class="n">Bets</th><th class="n">2% depth (smaller)</th>
<th class="n">Ratio</th><th class="n">Core</th><th>Lean</th><th>Level</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<h2>Perpetual markets</h2>
<table><thead><tr><th>Exchange</th><th>Contract</th><th class="n">Open interest</th><th>Lean</th><th class="n">Funding every</th></tr></thead>
<tbody>{legs}</tbody></table>
<h2>Warnings</h2><ul>{wl}</ul>"""
    return page(f"{r['symbol']}: bets vs 2% depth | Overhang",
                f"{r['symbol']} perpetual futures open interest against the money needed to move its spot price 2%, "
                f"with history.", f"/t/{cid}.html", body, TOKEN_JS)


def price_txt(p):
    return "n/a" if not p else f"${p:.4g}"


def stamp_link(w):
    if w.get("signature"):
        return (f'stamped on Solana devnet: <a href="https://explorer.solana.com/tx/{E(w["signature"])}?cluster=devnet" '
                f'rel="noopener">{E(w["signature"][:12])}...</a>')
    return "not yet stamped on devnet"


def scorecard(snaps, warns):
    by_t = {t: rows for t, rows, _ in snaps}
    times = [t for t, _, _ in snaps]
    last = dt.datetime.fromisoformat(times[-1]) if times else None
    items, done = [], 0
    beat = 0
    for w in sorted(warns, key=lambda w: w["taken_at"], reverse=True):
        t0 = dt.datetime.fromisoformat(w["taken_at"])
        end = t0 + dt.timedelta(hours=WINDOW_H)
        base = by_t.get(w["taken_at"], {})
        window = [by_t[t] for t in times if t0 < dt.datetime.fromisoformat(t) <= end]
        complete = last is not None and last >= end - dt.timedelta(hours=1)

        def swing(cid):
            p0 = price(base[cid]) if cid in base else None
            ps = [price(rows[cid]) for rows in window if cid in rows and price(rows[cid])]
            if not p0 or not ps:
                return None
            return max(abs(p / p0 - 1) for p in ps)
        own = swing(w["coin_id"])
        others = {cid: swing(cid) for cid, r in base.items() if level(r) in ("none", "no depth")}
        others = {k: v for k, v in others.items() if v is not None}
        med = statistics.median(others.values()) if others else None
        misses = sorted(((v, base[k]["symbol"]) for k, v in others.items() if v >= MISS_SWING), reverse=True)
        if complete and own is not None and med is not None:
            done += 1
            beat += own > med
        status = "complete" if complete else f"pending until {end.strftime('%Y-%m-%d %H:%M UTC')}"
        miss_txt = ", ".join(f"{s} {v * 100:.0f}%" for v, s in misses) or "none"
        items.append(
            f"<tr><td>{when(w['taken_at'])}</td><td><a href='/t/{E(w['coin_id'])}.html'>{E(w['symbol'])}</a></td>"
            f"<td>{level_badge(w['level'])}</td><td class='n'>{ratio_txt(w['ratio'])}</td>"
            f"<td class='n'>{pct(own)}</td><td class='n'>{pct(med)} <small>({len(others)} tokens)</small></td>"
            f"<td>{E(miss_txt)}</td><td>{E(status)}</td><td>{stamp_link(w)}</td></tr>")
    n = len(warns)
    if n == 0:
        verdict = "There are no warnings yet, so there is nothing to score."
    else:
        scored = (f"In {beat} of those {done} the flagged token swung more than the median unflagged token. "
                  if done else "None has been scored yet. ")
        verdict = (f"{n} warning{'s' if n != 1 else ''} so far, {done} with a full {WINDOW_H} hours of data. "
                   + scored + "That is far too few to say whether the warnings mean anything. "
                   "Read this as a log, not as evidence.")
    body = f"""<h1>Scorecard</h1>
<p class="verdict">{E(verdict)}</p>
<p class="note">For each warning we take the token's price at the warning snapshot and find its largest move, up or
down, over the next {WINDOW_H} hours of hourly snapshots. We compare it with the same measure for every token that
was not flagged at that moment. A miss is an unflagged token that moved {MISS_SWING * 100:.0f}% or more in the same
window: the board did not warn about it. Prices are spot index prices from the perp venues.</p>
<div class="scroll"><table>
<thead><tr><th>Warning time</th><th>Token</th><th>Level</th><th class="n">Ratio</th><th class="n">Its swing</th>
<th class="n">Median unflagged swing</th><th>Misses (unflagged, {MISS_SWING * 100:.0f}% or more)</th><th>Status</th><th>Devnet record</th></tr></thead>
<tbody>{''.join(items) or '<tr><td colspan="9">No warnings yet.</td></tr>'}</tbody></table></div>"""
    return page("Scorecard | Overhang", "How warnings compared with price swings in the 24 hours after them, "
                "misses included.", "/scorecard.html", body)


def pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def method():
    body = f"""<h1>Method</h1>
<h2>What the ratio means</h2>
<p>Bets are the open interest on perpetual futures for the token on Binance, Bybit and Gate, counted on one side
(a long and the matching short count once). The money to move the price 2% is the cost of pushing the spot price
2% up, and 2% down, through the order books we can see. The ratio divides bets by the thinner of the two sides.</p>
<h2>The 2% depth is spot</h2>
<p>Depth comes from spot markets only: every centralised exchange CoinGecko reports for the token, skipping tickers
it marks stale or anomalous and books with an impossible spread, plus Solana on-chain liquidity measured with
Jupiter quotes. On Solana we find the trade size whose average price is 1% worse than a tiny trade, which is about
a 2% move at the margin. Futures order books are not counted.</p>
<h2>Thinness is an "at least" claim</h2>
<p>Bets are counted on three exchanges only. Other venues also hold open interest, so the true total of bets is at
least what we show. Depth is a snapshot: market makers can add orders quickly, and some liquidity is hidden. The
ratio says the market looked at least this thin at the moment of the snapshot, nothing more.</p>
<p>Some smaller exchanges report books deeper than the largest exchanges do. The core ratio counts only exchanges
CoinGecko scores 9 or 10 for trust, plus Solana. When the two ratios differ a lot, small venues are carrying most of
the depth.</p>
<h2>Levels</h2>
<p>Watch at {WATCH:.0f}x, Severe at {SEVERE:.0f}x. A token with under {usd(NO_DEPTH_USD)} of visible depth on its
thinner side is shown as "no depth" and never flagged, because its ratio would only measure missing data. When a
token crosses a line between two hourly snapshots, we write a short memo on Solana devnet: token, level, ratio and
snapshot time.</p>
<h2>Crowd lean</h2>
<p>Funding is what one side of a perpetual pays the other. Each exchange has a default rate (0.01% per 8 hours).
We convert every market to an 8 hour basis using its own payment interval, weight by open interest, and show Up
when longs pay above the default, Down when it is below, and None when it is within 0.002% of it.</p>
<h2>Sources</h2>
<p>Open interest, funding and centralised depth: CoinGecko. Funding intervals: the exchanges' public APIs. Solana
depth: Jupiter quote API. Snapshots are taken every hour and kept.</p>"""
    return page("Method | Overhang", "How Overhang measures perpetual futures bets against spot depth, and what the "
                "ratio does and does not say.", "/method.html", body)


def build(out):
    snaps = snapshots()
    if not snaps:
        raise SystemExit("no snapshots")
    warns = warnings()
    if out.exists():
        shutil.rmtree(out)
    (out / "t").mkdir(parents=True)
    t, rows, _ = snaps[-1]
    (out / "index.html").write_text(board(t, rows))
    for cid in rows:
        hist = [(st, sr[cid]) for st, sr, _ in snaps if cid in sr]
        (out / "t" / f"{cid}.html").write_text(
            token_page(cid, hist, t, [w for w in warns if w["coin_id"] == cid]))
    (out / "scorecard.html").write_text(scorecard(snaps, warns))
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
        "# Overhang\n\n> Solana tokens ranked by perpetual futures open interest (Binance, Bybit, Gate) divided by "
        "the money needed to move the spot price 2% on the thinner side. Data provided by CoinGecko; Solana depth "
        "from Jupiter quotes. Hourly snapshots.\n\n"
        f"Latest snapshot: {when(t)}. Watch at {WATCH:.0f}x, Severe at {SEVERE:.0f}x.\n\n## Pages\n\n"
        f"- [Board]({SITE_URL}/): all tokens, thinnest first\n"
        f"- [Scorecard]({SITE_URL}/scorecard.html): price swings 24 hours after each warning, misses included\n"
        f"- [Method]({SITE_URL}/method.html): what the ratio means; depth is spot only; thinness is an at least claim\n\n"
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
