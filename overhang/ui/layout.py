"""Layout: head (meta, Open Graph, Twitter, favicon, theme colour, Font Awesome), nav, freshness, footer."""
from .fmt import DISCLAIMER, E, NAME, SITE_URL, TAGLINE
from .freshness_bar import FreshnessBar
from .stale_banner import StaleBanner, stale_script

FA = "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css"


def Layout(title, desc, path, body, ctx, script=""):
    url = SITE_URL + path
    img = SITE_URL + "/og.png"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#0B0E12">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website"><meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{img}">
<link rel="stylesheet" href="{FA}" crossorigin="anonymous" referrerpolicy="no-referrer">
<link rel="stylesheet" href="/tokens.css"><link rel="stylesheet" href="/components.css">
<link rel="stylesheet" href="/site.css">
</head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-head"><div class="wrap head-row">
<a class="brand" href="/">{NAME}</a><span class="tagline">{TAGLINE}</span>
<nav aria-label="Main"><a href="/">Board</a><a href="/scorecard.html">Scorecard</a><a href="/method.html">Method</a></nav>
</div></header>
<div class="wrap">{FreshnessBar(ctx)}{StaleBanner(ctx["stale"], ctx["stale_h"])}</div>
<main id="main" class="wrap">{body}</main>
<footer class="site-foot"><div class="wrap">
<p class="attr">Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>. Solana depth from Jupiter quotes.</p>
<p>Open interest on Binance, Bybit and Gate against spot depth. Thresholds are provisional.</p>
<p class="disclaimer">{DISCLAIMER}</p>
</div></footer>
{stale_script(ctx["stale_h"])}{script}
</body></html>
"""
