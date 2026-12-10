"""Shared pieces: inline SVG icons, the brand mark, level and driver badges, sparkline, depth split bar,
record links and stat cards. One icon set: inline SVG only."""
from .fmt import DASH, EXPLORER, E, short_tx

MARK = ('<svg class="mark" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
        '<rect x="3" y="19" width="18" height="2"/><rect x="5" y="9" width="4" height="10"/>'
        '<rect x="5" y="5" width="16" height="4"/></svg>')

_PATHS = {
    "board": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 9v11"/>',
    "token": '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M9.5 10.5h4a1.5 1.5 0 0 1 0 3h-3"/>',
    "scorecard": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "method": '<path d="M5 4h10l4 4v12H5z"/><path d="M15 4v4h4M8 12h8M8 16h6"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "external": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "back": '<path d="M15 5l-7 7 7 7"/>',
    "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
    "sort": '<path d="M8 10l4-4 4 4M8 14l4 4 4-4"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.8v.2"/>',
}


def icon(name, cls="ic"):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_PATHS[name]}</svg>')


LEVEL_WORD = {"severe": "Severe", "watch": "Watch", "normal": "Normal", "nodepth": "No depth",
              "incomplete": "Incomplete", "none": "Normal", "no depth": "No depth"}


def LevelBadge(lv):
    lv = {"none": "normal", "no depth": "nodepth"}.get(lv, lv)
    return f'<span class="badge lv-{E(lv)}"><span class="dot" aria-hidden="true"></span>{LEVEL_WORD.get(lv, lv)}</span>'


def DriverBadge(word):
    return f'<span class="badge drv">{E(word)}</span>' if word else DASH


def Sparkline(vals, w=72, h=22):
    if len(vals) < 2:
        return f'<span class="spark-empty">{DASH}</span>'
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pts = " ".join(f"{i * (w - 2) / (len(vals) - 1) + 1:.1f},{h - 2 - (v - lo) / span * (h - 4):.1f}"
                   for i, v in enumerate(vals))
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="Ratio, last {len(vals)} hourly points"><polyline points="{pts}"/></svg>')


def SplitBar(cex, jup):
    tot = (cex or 0) + (jup or 0)
    if tot <= 0:
        return f'<span class="muted">{DASH}</span>'
    c = cex / tot * 100
    return (f'<span class="split" role="img" aria-label="Exchanges {c:.0f}%, Jupiter {100 - c:.0f}%" '
            f'title="Exchanges {c:.0f}%, Jupiter {100 - c:.0f}%"><span class="split-cex" style="width:{c:.1f}%"></span>'
            f'<span class="split-jup" style="width:{100 - c:.1f}%"></span></span>')


def TxLink(sig, copy=False):
    if not sig:
        return DASH
    a = (f'<a class="tx mono" href="{EXPLORER.format(E(sig))}" rel="noopener" target="_blank" title="{E(sig)}">'
         f'{short_tx(sig)}{icon("external", "ic ic-s")}<span class="sr">Open on Solana Explorer (devnet)</span></a>')
    if copy:
        a += (f'<button type="button" class="icon-btn copy" data-copy="{E(sig)}" title="Copy signature">'
              f'{icon("copy")}<span class="sr">Copy signature</span></button>')
    return a


def StatCard(label, value, line, badge=""):
    return (f'<div class="card stat"><div class="stat-top"><span class="stat-label">{label}</span>{badge}</div>'
            f'<div class="stat-value mono">{value}</div><div class="stat-line">{line}</div></div>')


NOTICE_KEYS = ("stale", "sample", "risk")


def Notice(key, body, cls="", label="notice"):
    """A notice with a close button; once closed, a small i button in the same spot reopens it.
    The closed state is remembered in localStorage and applied by a class on <html> before first paint."""
    return (f'<div class="notice {cls}" data-notice="{key}"><div class="notice-body">{body}</div>'
            f'<button type="button" class="notice-x" data-dismiss="{key}" title="Close">{icon("close")}'
            f'<span class="sr">Close {label}</span></button>'
            f'<button type="button" class="notice-i" data-reopen="{key}" title="Show {label}">{icon("info")}'
            f'<span class="sr">Show {label}</span></button></div>')


def Carousel(cards, label):
    """One row of stat cards. CSS container queries set how many show (one per 300px); app.js slides the row
    when there are more cards than fit. The dots row keeps its height whether shown or not."""
    dots = "".join(f'<button type="button" class="car-dot" data-i="{i}"><span class="sr">Card {i + 1} of {len(cards)}</span></button>'
                   for i in range(len(cards)))
    return (f'<section class="car" aria-label="{label}" aria-roledescription="carousel"><div class="car-vp">'
            f'<div class="car-track">{"".join(cards)}</div></div><div class="car-dots">{dots}</div></section>')
