"""Page shell: head tags, old-data banner, header (brand, centred nav, search, status), the shared dropdown,
footer and the phone tab bar."""
import json
from .fmt import DISCLAIMER, E, NAME, REPO_URL, SITE_URL, hhmm, ratio_txt
from .parts import MARK, NOTICE_KEYS, LevelBadge, Notice, icon

ASSET_V = "10"
HEAD_JS = ("<script>(function(d){d.classList.add('js');try{var t=localStorage.getItem('ov-theme');"
           "if(t==='light'||t==='dark')d.setAttribute('data-theme',t);}catch(e){}try{var k=[%s];for(var i=0;i<k.length;i++)"
           "if(localStorage.getItem('ov-notice-'+k[i])==='closed')d.classList.add('nd-'+k[i]);}catch(e){}})"
           "(document.documentElement)</script>") % ",".join("'%s'" % k for k in NOTICE_KEYS)


def _search_data(m):
    return json.dumps([{"s": x["symbol"], "id": x["cid"], "r": x["ratio"], "l": x["level"]} for x in m["tokens"]],
                      separators=(",", ":"))


def _dropdown(m):
    top = [x for x in m["tokens"] if x["ratio"]][:3]
    first = top[0]["symbol"] if top else None
    sc = m["score"]

    def row(href, title, line, badge=""):
        return (f'<a class="dd-row" href="{href}"><span class="dd-text"><span class="dd-title">{title}</span>'
                f'<span class="dd-line mono">{line}</span></span>{badge}</a>')

    tok = "".join(row(f"/token/{E(x['symbol'])}/", E(x["symbol"]), f"{E(x['cid'])} &middot; {ratio_txt(x['ratio'])}",
                      LevelBadge(x["level"])) for x in top)
    if first:
        tok += row(f"/token/{E(first)}/#stress", "Stress example", f"{E(first)}, highest ratio now")
    score = (row("/scorecard/#ledger", f"All warnings ({sc['recorded']})", "Every warning since 8 Dec")
             + row("/scorecard/?tab=scored#ledger", f"Scored ({sc['scored']})", "24 hour window closed")
             + row("/scorecard/?tab=open#ledger", f"Still open ({sc['open']})", "Window not closed yet"))
    meth = (row("/method/#formula", "Formula", "open interest / thinner depth")
            + row("/method/#checks", "Data checks", "what makes a run complete")
            + row("/method/#verify", "Verify yourself", "scripts/verify.py"))
    return (f'<div class="dd" id="dd" hidden><div class="dd-inner">'
            f'<div class="dd-pane" data-for="token">{tok}</div>'
            f'<div class="dd-pane" data-for="scorecard">{score}</div>'
            f'<div class="dd-pane" data-for="method">{meth}</div></div></div>')


def Layout(m, title, desc, path, body, active, extra_head=""):
    url = SITE_URL + path
    top = next((x["symbol"] for x in m["tokens"] if x["ratio"]), m["tokens"][0]["symbol"])
    sc = m["score"]
    items = [("board", "Board", "/", str(len(m["tokens"]))),
             ("token", "Token", f"/token/{E(top)}/", ""),
             ("scorecard", "Scorecard", "/scorecard/", f"{sc['scored']} of {sc['recorded']}"),
             ("method", "Method", "/method/", "")]
    cur = ' aria-current="page"'
    nav = "".join(
        f'<a class="nav-item{" is-active" if k == active else ""}" data-key="{k}" href="{href}"'
        f'{cur if k == active else ""}>{label}'
        + (f'<span class="nav-count mono">{cnt}</span>' if cnt else "") + "</a>" for k, label, href, cnt in items)
    tabs = "".join(
        f'<a class="tab{" is-active" if k == active else ""}" href="{href}"'
        f'{cur if k == active else ""}>{icon(k)}<span>{label}</span></a>'
        for k, label, href, _ in items)
    upd = hhmm(m["t"])
    stale = m["stale_build"]
    status_txt = (f"Data is old. Showing last full update at {upd}" if stale else f"Data complete. Updated {upd}")
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#0B0F14">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(desc)}">
<meta name="twitter:image" content="{SITE_URL}/og.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/archivo-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/chivo-mono-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/syne-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
{HEAD_JS}
<link rel="stylesheet" href="/tokens.css?v={ASSET_V}">
<link rel="stylesheet" href="/site.css?v={ASSET_V}">
{extra_head}</head>
<body data-page="{active}" data-updated="{E(m['t'])}" data-stale-h="{m['stale_h']}">
<a class="skip" href="#main">Skip to content</a>
<div class="banner" id="stale" role="status"{'' if stale else ' hidden'}><div class="wrap">{Notice("stale", f'{icon("clock")}<span>Data is old. Showing the last full update from <span class="mono">{upd}</span>.</span><span class="badge example" id="stale-example" hidden>Example</span>', "notice-banner", "old-data notice")}</div></div>
<header class="hdr"><div class="wrap hdr-in">
<a class="brand" href="/" aria-label="{NAME}, Board">{MARK}<span class="wordmark" aria-hidden="true">overhang</span></a>
<nav class="nav" aria-label="Main"><div class="nav-track" id="nav">{nav}<span class="nav-pill" aria-hidden="true"></span><span class="nav-line" aria-hidden="true"></span></div></nav>
<div class="tools">
<div class="search" id="search" role="search">
<label class="sr" for="q">Search tokens</label>
<span class="search-ic">{icon('search')}</span>
<input id="q" type="search" placeholder="Search token" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="false" aria-controls="q-list" aria-autocomplete="list">
<kbd class="kbd">Ctrl K</kbd>
<button type="button" class="icon-btn search-close" id="q-close">{icon('close')}<span class="sr">Close search</span></button>
<ul class="q-list" id="q-list" role="listbox" hidden></ul>
</div>
<button type="button" class="icon-btn search-open" id="q-open">{icon('search')}<span class="sr">Search tokens</span></button>
<span class="status{' is-stale' if stale else ''}" id="status" data-hhmm="{upd}"><button type="button" class="status-btn" aria-describedby="status-card" aria-expanded="false"><span class="status-dot" aria-hidden="true"></span><span class="sr">Data status</span></button><span class="status-card" id="status-card" role="tooltip">{status_txt}</span></span>
</div></div>{_dropdown(m)}</header>
<main id="main" class="wrap main">
{body}
</main>
{Footer(top)}
<nav class="tabbar" aria-label="Main">{tabs}</nav>
<script type="application/json" id="search-data">{_search_data(m)}</script>
<script src="/app.js?v={ASSET_V}" defer></script>
</body>
</html>
"""


def Footer(top):
    ext = ' rel="noopener"'

    def col(head, links):
        return (f'<div class="fcol"><h2 class="fhead">{head}</h2><ul>'
                + "".join(f'<li><a href="{h}"{ext if h.startswith("http") else ""}>{t}</a></li>'
                          for t, h in links) + "</ul></div>")
    product = [("Board", "/"), ("Token", f"/token/{E(top)}/"), ("Stress example", f"/token/{E(top)}/#stress"),
               ("Scorecard", "/scorecard/"), ("Verify", "/method/#verify")]
    resources = [("Method", "/method/"), ("Formula", "/method/#formula"), ("Data checks", "/method/#checks"),
                 ("Attribution", "/method/#attribution"), ("Record guide", "/method/#records")]
    project = [("GitHub", REPO_URL), ("README", REPO_URL + "#readme"), ("License", REPO_URL + "/blob/master/LICENSE")]
    return f"""<footer class="ftr"><div class="wrap">
<div class="ftop">
<div class="fbrand"><a class="brand" href="/" aria-label="{NAME}">{MARK}<span class="wordmark" aria-hidden="true">overhang</span></a>
<p>Overhang compares leveraged bets on perpetual futures with the spot liquidity available to absorb them.
{DISCLAIMER}</p></div>
<div class="flinks">{col("Product", product)}{col("Resources", resources)}{col("Project", project)}</div>
</div>
<div class="fbar"><p>&copy; 2026 Overhang contributors. Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>.</p>
<p class="fbar-r"><a href="/method/#disclaimer">Disclaimer</a><a href="/method/">Method</a>
<button type="button" class="linkish" id="preview-stale">Preview old-data state</button>
<button type="button" class="icon-btn theme-btn" id="theme-btn" aria-label="Switch to light theme">{icon("moon", "ic i-moon")}{icon("sun", "ic i-sun")}</button></p></div>
</div></footer>"""
