"""Shared text formatting and site constants for the page units."""
import datetime as dt, html, os

E = html.escape
SITE_URL = (os.environ.get("OVERHANG_SITE_URL") or "https://overhang.greyy.cc").rstrip("/")
REPO_URL = "https://github.com/pgreyy/overhang"
NAME = "Overhang"
TAGLINE = "a cross-market leverage fragility monitor for Solana tokens"
RISK_LABEL = "Elevated move risk (24h)"
DISCLAIMER = "A fragility signal from partial data, not a forecast of direction or timing. Not financial advice."
EXPLORER = "https://explorer.solana.com/tx/{}?cluster=devnet"
DASH = "&#8211;"  # en dash, shown in empty cells only


def usd(x):
    """Compact dollars for tables: $224K, $36.47M."""
    if x is None:
        return DASH
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:.2f}B"
    if a >= 1e6:
        return f"${x / 1e6:.2f}M"
    if a >= 1e3:
        return f"${x / 1e3:.0f}K"
    return f"${x:,.0f}"


def usd_full(x):
    return DASH if x is None else f"${x:,.0f}"


def ratio_txt(x):
    return DASH if x is None else f"{x:,.1f}x"


def pct(x, sign=True):
    """x is a fraction (0.123 is 12.3%)."""
    if x is None:
        return DASH
    return f"{x * 100:+.1f}%" if sign else f"{x * 100:.1f}%"


def hhmm(iso):
    return dt.datetime.fromisoformat(iso).strftime("%H:%M UTC") if iso else DASH


def when(iso):
    return dt.datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M UTC") if iso else DASH


def day(iso):
    d = dt.datetime.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def day_short(iso):
    d = dt.datetime.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b')}"


def hm(iso):
    return dt.datetime.fromisoformat(iso).strftime("%H:%M") if iso else DASH


def short_tx(sig):
    return f"{sig[:4]}...{sig[-4:]}" if sig else DASH
