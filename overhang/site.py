"""Build the static site from saved snapshots and level-change events.

Run: python3 -m overhang.site [OUT_DIR]   (default: build/site)
With OVERHANG_WWW set, builds into a fresh folder and switches that link to it in one step.
Pages are assembled from the units in overhang/ui; the numbers come from overhang/sitedata.
Every page is plain HTML with the numbers already in it.
"""
import datetime as dt, os, pathlib, shutil, sys
from .net import ROOT
from .levels import SEVERE, WATCH, last_complete, level, run_complete, snapshots, warnings
from .sitedata import (LARGE_MOVE, MIN_SAMPLE, MISS_SWING, STALE_H, WINDOW_H, hit_rates, scorecard_rows,
                       what_changed)
from .ui.board import Board
from .ui.depth_by_side import DepthBySide
from .ui.empty_state import EmptyState
from .ui.fmt import E, NAME, RISK_LABEL, SITE_URL, TAGLINE, ratio_txt, when
from .ui.history_line import HISTORY_JS, HistoryLine
from .ui.layout import Layout
from .ui.method_panel import MethodPanel
from .ui.provenance import Provenance
from .ui.scorecard import Scorecard
from .ui.stamp_list import StampList
from .ui.stress_scenario import STRESS_JS, StressScenario
from .ui.token_header import TokenHeader

STATIC = ROOT / "site_static"


def hit_text(h):
    rate = lambda k, n: f"{h[k]} of {h[n]} ({h[k] / h[n]:.0%})" if h[n] else "0 of 0"
    counts = (f"Large move ({LARGE_MOVE:.0%} or more, either direction, within 24 hours) after flagged tokens: "
              f"{rate('f_hit', 'f_n')}; unflagged tokens: {rate('u_hit', 'u_n')}.")
    if h["f_n"] < MIN_SAMPLE:
        return (f"Scorecard hit rate: not enough data yet ({h['f_n']} scored warnings, at least {MIN_SAMPLE} "
                f"needed). So far: {counts}")
    return f"Scorecard hit rate: {counts}"


def board_page(rows, changes, ctx):
    n_sev = sum(level(r) == "severe" and r.get("complete") is not False for r in rows.values())
    n_w = sum(level(r) == "watch" and r.get("complete") is not False for r in rows.values())
    body = f"""<h1>Board</h1>
<p class="lede">{len(rows)} Solana tokens with perpetual futures on Binance, Bybit and Gate. {n_sev} Severe,
{n_w} Watch (thresholds {WATCH:.0f}x and {SEVERE:.0f}x, provisional). Thinnest first.</p>
<p class="small">"{RISK_LABEL}" marks tokens at Watch or above: a large move in either direction is the claim,
not its direction. {E(ctx['hit_text'])} <a href="/scorecard.html">Scorecard</a>.</p>
{Board(rows, changes, ctx["last_complete"])}
<p class="muted small">Ratio = open interest divided by the spot money needed to move the price 2% on the thinner
side. Open interest and spot depth are different quantities: the ratio compares their sizes and says nothing
about the direction or timing of a move. Coverage is partial on both sides (open interest from three venues,
depth from CoinGecko exchanges plus Jupiter), so the true ratio could be higher or lower. Core ratio counts only
exchanges CoinGecko scores 9 or 10 for trust, plus Solana. See <a href="/method.html">Method</a>.</p>"""
    return Layout(f"{NAME}: {TAGLINE}",
                  "Solana tokens ranked by perpetual futures open interest divided by the spot money needed to move "
                  "the price 2%, with partial coverage stated.", "/", body, ctx)


def token_page(cid, hist, t, raw, events, ctx):
    r = hist[-1][1]
    ch = what_changed(hist)
    if not ch:
        changed = "<p>Only one snapshot so far, so nothing to compare.</p>"
    elif not ch.get("why"):
        changed = f"<p>Not enough data {ch['hours']:.0f} hours ago to compare.</p>"
    else:
        span = f"over the last {ch['hours']:.0f} hours" + ("" if ch["full_day"] else " (less than 24 hours of history)")
        changed = (f"<p><b>Ratio {E(ch['why'])}</b> {span}. Ratio {ratio_txt(ch['r0'])} to {ratio_txt(ch['r1'])} "
                   f"({ch['d_ratio'] * 100:+.1f}%); open interest {ch['d_oi'] * 100:+.1f}%; thinner-side depth "
                   f"{ch['d_dep'] * 100:+.1f}%.</p>")
    body = f"""{TokenHeader(r, ctx['hit_text'])}
<section class="panel"><h2>What changed</h2>{changed}</section>
{DepthBySide(r)}
{Provenance(r, t, raw)}
{StressScenario(r)}
{HistoryLine(hist)}
<section><h2>Level changes</h2>
<p class="muted small">Warnings are timestamped records on Solana devnet. The same token and level is not recorded
again within 24 hours; re-entries and recoveries show here only.</p>
{StampList(events)}</section>"""
    return Layout(f"{r['symbol']}: open interest vs 2% spot depth | {NAME}",
                  f"{r['symbol']} perpetual futures open interest against the spot money needed to move its price 2%, "
                  f"with history and how the number was made.", f"/t/{cid}.html", body, ctx, HISTORY_JS + STRESS_JS)


def scorecard_page(usable, events, ctx):
    body = Scorecard(scorecard_rows(usable, events), ctx["hit_text"], WINDOW_H, MISS_SWING)
    return Layout(f"Scorecard | {NAME}", "Price swings in the 24 hours after each warning against unflagged tokens, "
                  "misses included, with the sample size.", "/scorecard.html", body, ctx)


def method_page(ctx):
    return Layout(f"Method | {NAME}", "How the ratio is built, how depth is combined, what coverage is missing, and "
                  "what the ratio does not claim.", "/method.html", MethodPanel(STALE_H, ctx["calc_version"]), ctx)


def not_found_page(ctx):
    body = "<h1>Page not found</h1>" + EmptyState("There is no page at this address.", "/", "Go to the board")
    return Layout(f"Not found | {NAME}", "This page does not exist on Overhang.", "/404.html", body, ctx)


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
    usable = [s for s in snaps if run_complete(s[2]) is not False]
    built = dt.datetime.now(dt.timezone.utc)
    age_h = (built - dt.datetime.fromisoformat(t)).total_seconds() / 3600
    ctx = {"last_complete": t, "run": raw.get("run"), "stale": age_h > STALE_H, "stale_h": STALE_H,
           "latest_incomplete": None, "calc_version": (raw.get("run") or {}).get("calc_version") or "1",
           "hit_text": hit_text(hit_rates(usable, events))}
    if run_complete(latest[2]) is False:
        ctx["latest_incomplete"] = {"at": latest[0], "reasons": latest[2]["run"].get("reasons") or []}
    hists = {cid: [(st, sr[cid]) for st, sr, _ in usable if cid in sr] for cid in rows}
    if out.exists():
        shutil.rmtree(out)
    (out / "t").mkdir(parents=True)
    (out / "index.html").write_text(board_page(rows, {cid: what_changed(h) for cid, h in hists.items()}, ctx))
    for cid, h in hists.items():
        (out / "t" / f"{cid}.html").write_text(
            token_page(cid, h, t, raw, [w for w in events if w["coin_id"] == cid], ctx))
    (out / "scorecard.html").write_text(scorecard_page(usable, events, ctx))
    (out / "method.html").write_text(method_page(ctx))
    (out / "404.html").write_text(not_found_page(ctx))
    for f in STATIC.iterdir():
        shutil.copy(f, out / f.name)
    paths = ["/", "/scorecard.html", "/method.html"] + [f"/t/{cid}.html" for cid in sorted(rows)]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{t[:10]}</lastmod></url>\n" for p in paths) + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    top = sorted((r for r in rows.values() if level(r) in ("watch", "severe") and r.get("complete") is not False),
                 key=lambda r: -r["ratio"])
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
