"""Shared text formatting and site constants for the page units."""
import datetime as dt, html, os

E = html.escape
SITE_URL = (os.environ.get("OVERHANG_SITE_URL") or "https://overhang.greyy.cc").rstrip("/")
NAME = "Overhang"
TAGLINE = "a cross-market leverage fragility monitor for Solana tokens"
RISK_LABEL = "Elevated move risk (24h)"
DISCLAIMER = "A fragility signal from partial data, not a forecast of direction or timing. Not financial advice."
LEAN_LABEL = {"up": "Up", "down": "Down", "none": "None", None: "n/a"}


def usd(x):
    if x is None:
        return "n/a"
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:.2f}B"
    if a >= 1e6:
        return f"${x / 1e6:.2f}M"
    if a >= 1e3:
        return f"${x / 1e3:.1f}K"
    return f"${x:,.0f}"


def ratio_txt(x):
    return "n/a" if x is None else f"{x:,.1f}x"


def pct(x, sign=False):
    if x is None:
        return "n/a"
    return f"{x * 100:+.1f}%" if sign else f"{x * 100:.1f}%"


def when(iso):
    return dt.datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M UTC") if iso else "not recorded"


def icon(name):
    """Font Awesome icon, hidden from screen readers (the word next to it carries the meaning)."""
    return f'<i class="fa-solid {name}" aria-hidden="true"></i>'
