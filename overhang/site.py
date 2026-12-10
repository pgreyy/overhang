"""Build the static site from saved snapshots and level-change events.

Run: python3 -m overhang.site [OUT_DIR]   (default: build/site)
With OVERHANG_WWW set, builds into a fresh folder and switches that link to it in one step.
The numbers come from overhang/view (which reads overhang/sitedata); the pages from overhang/ui.
Every page is plain HTML with the numbers already in it; site_static/app.js only adds interaction.
"""
import datetime as dt, gzip, json, os, pathlib, shutil, sys
from .net import DATA, ROOT
from .levels import SEVERE, WATCH, last_complete, snapshots, warnings
from .view import build_model
from .ui.board import Board
from .ui.fmt import NAME, SITE_URL, TAGLINE, ratio_txt, when
from .ui.method import MethodPage
from .ui.scorecard import ScorecardPage
from .ui.shell import Layout
from .ui.token import TokenPage

STATIC = ROOT / "site_static"


def _redirect(to):
    url = SITE_URL + to
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Moved | {NAME}</title>'
            f'<meta name="robots" content="noindex"><link rel="canonical" href="{url}">'
            f'<meta http-equiv="refresh" content="0; url={to}"></head>'
            f'<body><p>This page moved to <a href="{to}">{url}</a>.</p></body></html>')


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _snapshot_file(t, raw):
    """The saved file of the snapshot taken at t; written fresh from the loaded data if it cannot be found."""
    d = dt.datetime.fromisoformat(t)
    name = d.strftime("%Y%m%dT%H%MZ.json.gz")
    f = DATA / "snapshots" / d.strftime("%Y/%m/%d") / name
    return (name, f.read_bytes()) if f.exists() else (name, gzip.compress(json.dumps(raw).encode()))


def build(out):
    snaps = snapshots()
    if not snaps:
        raise SystemExit("no snapshots")
    lc = last_complete(snaps)
    if lc is None:
        raise SystemExit("no complete snapshot yet")
    m = build_model(snaps, warnings())
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copytree(STATIC, out, dirs_exist_ok=True)
    snap_name, snap_bytes = _snapshot_file(m["t"], lc[2])
    (out / "data").mkdir()
    (out / "data" / snap_name).write_bytes(snap_bytes)

    n = len(m["tokens"])
    _write(out / "index.html", Layout(
        m, f"{NAME}: {TAGLINE}", f"{n} Solana tokens ranked by perpetual futures open interest divided by the spot "
        "money needed to move the price 2%, updated hourly.", "/", Board(m), "board"))
    for x in m["tokens"]:
        _write(out / "token" / x["symbol"] / "index.html", Layout(
            m, f"{x['symbol']}: {ratio_txt(x['ratio'])} open interest to 2% depth | {NAME}",
            f"{x['symbol']} perpetual futures open interest against the spot money needed to move its price 2%, "
            "with history, a stress example and how the number was made.",
            f"/token/{x['symbol']}/", TokenPage(x, m), "token"))
        _write(out / "t" / f"{x['cid']}.html", _redirect(f"/token/{x['symbol']}/"))
    _write(out / "scorecard" / "index.html", Layout(
        m, f"Scorecard | {NAME}", "Every warning checked 24 hours later against tokens that were not flagged, with "
        "the sample size.", "/scorecard/", ScorecardPage(m), "scorecard"))
    _write(out / "method" / "index.html", Layout(
        m, f"Method | {NAME}", "How the ratio is made, the data checks, the levels, the records, and how to verify "
        "every number yourself.", "/method/", MethodPage(m, snap_name), "method"))
    _write(out / "scorecard.html", _redirect("/scorecard/"))
    _write(out / "method.html", _redirect("/method/"))
    _write(out / "404.html", Layout(
        m, f"Not found | {NAME}", "This page does not exist on Overhang.", "/404.html",
        '<div class="title-row"><div><h1 class="h1">Page not found</h1><p class="lede">There is no page at this '
        'address.</p></div></div><p><a class="btn btn-primary" href="/">Go to the board</a></p>', ""))

    t = m["t"]
    paths = ["/", "/scorecard/", "/method/"] + [f"/token/{x['symbol']}/" for x in m["tokens"]]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{t[:10]}</lastmod></url>\n" for p in paths) + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    top = [x for x in m["tokens"] if x["level"] in ("watch", "severe")]
    (out / "llms.txt").write_text(
        f"# {NAME}\n\n> {NAME} is {TAGLINE}. It divides perpetual futures open interest (Binance, Bybit, Gate) by "
        "the spot money needed to move the price 2% on the thinner side (CoinGecko exchanges plus Jupiter). "
        "Coverage is partial on both sides, so the true ratio could be higher or lower. Thresholds are "
        "provisional. Data provided by CoinGecko. Hourly snapshots.\n\n"
        f"Last complete snapshot: {when(t)}. Watch at {WATCH:.0f}x, Severe at {SEVERE:.0f}x.\n\n## Pages\n\n"
        f"- [Board]({SITE_URL}/): all tokens, highest ratio first\n"
        f"- [Scorecard]({SITE_URL}/scorecard/): every warning checked 24 hours later\n"
        f"- [Method]({SITE_URL}/method/): formula, inputs, data checks, records, verification\n"
        f"- [Latest snapshot]({SITE_URL}/data/{snap_name}): the raw saved inputs, gzip JSON\n\n"
        "## Flagged now\n\n" + "".join(f"- [{x['symbol']}]({SITE_URL}/token/{x['symbol']}/): "
                                        f"{x['level']}, {ratio_txt(x['ratio'])}\n" for x in top))
    return n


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
