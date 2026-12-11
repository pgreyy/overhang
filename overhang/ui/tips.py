"""Small "i" tooltips: one component for the Depth source header, the Ratio header and every ratio value.
Ratio cards are built only from the stored snapshot values for that token and run; a line whose value is
missing is left out."""
from ..levels import SEVERE, WATCH
from .fmt import E, hhmm, ratio_txt, usd

MUTED = "Where leverage is stacked on thin liquidity. Not a forecast of direction or timing."


def Tip(trigger, card, tid, cls="", label=""):
    """trigger is the visible button content; card is the tooltip body. Opens on hover, focus and tap."""
    aria = f' aria-label="{E(label)}"' if label else ""
    return (f'<span class="th-tip {cls}"><button type="button" class="tip-btn" aria-expanded="false" '
            f'aria-describedby="{tid}"{aria}>{trigger}</button>'
            f'<span class="tip-card" id="{tid}" role="tooltip">{card}</span></span>')


RATIO_HEAD = (f"Open interest divided by the thinner side of spot depth within 2%. "
              f"Watch from {WATCH:.0f}x, Severe from {SEVERE:.0f}x.")


def _names(xs, most=4):
    xs = list(dict.fromkeys(xs))
    if len(xs) <= most:
        return ", ".join(xs)
    return ", ".join(xs[:most]) + f" and {len(xs) - most} more"


def RatioCard(x, m):
    sym = E(x["symbol"])
    if x["level"] == "nodepth":
        return (f'<b class="tip-h">{sym} ratio</b><span>Not enough spot depth to compute a ratio.</span>'
                f'<span class="tip-note">{MUTED}</span>')
    if x["ratio"] is None:
        return (f'<b class="tip-h">{sym} ratio</b><span>Ratio hidden: this token\'s data was incomplete this run.</span>'
                f'<span class="tip-note">{MUTED}</span>')
    out = [f'<b class="tip-h">{sym} ratio <span class="mono">{ratio_txt(x["ratio"])}</span></b>']
    if x["oi"] is not None:
        by = {}
        for p in x["audit"]["perp"]:
            if p["oi"] is not None:
                by[p["venue"]] = by.get(p["venue"], 0.0) + p["oi"]
        split = "".join(f'<span class="tip-kv"><span>{E(v)}</span><span class="mono">{usd(o)}</span></span>'
                        for v, o in by.items())
        out.append(f'<span>Open interest: <span class="mono">{usd(x["oi"])}</span>'
                   + (f'<span class="tip-split">{split}<span class="tip-sub">Each position counted once.</span></span>'
                      if split else "") + "</span>")
    if x["used"]:
        side = "down" if x["thinner"] == "down" else "up"
        out.append(f'<span>Thinner side of spot depth: <span class="mono">{usd(x["used"])}</span> to move the price '
                   f'{side} 2%</span>')
    spot = x["audit"]["spot"]
    used = [s for s in spot if s["included"]]
    core = [s["source"] for s in used if (s["trust"] or 0) >= 9]
    src = []
    if used:
        t = f'{len(used)} exchange{"s" if len(used) != 1 else ""}'
        if core:
            t += f' ({len(core)} with trust score 9 or 10: {E(_names(core))})'
        src.append(t)
    if x["has_sol"]:
        src.append("Jupiter quotes")
    if src:
        out.append(f'<span>Depth from: {" and ".join(src)}</span>')
    left = [s["source"] for s in spot if not s["included"]]
    if left:
        out.append(f'<span>Left out: {E(_names(left))}</span>')
    if x["oi"] is not None and x["used"]:
        out.append(f'<span>Worked out as: <span class="mono">{usd(x["oi"])}</span> divided by '
                   f'<span class="mono">{usd(x["used"])}</span> = <span class="mono">{ratio_txt(x["ratio"])}</span></span>')
    run = m["run"]
    if m.get("t"):
        full = run["complete"] and x["complete"]
        out.append(f'<span>Checked: {"full data" if full else "data incomplete"} this run, updated '
                   f'<span class="mono">{hhmm(m["t"])}</span></span>')
    out.append(f'<span class="tip-note">{MUTED}</span>')
    return "".join(out)


def RatioTip(x, m, tid, trigger):
    return Tip(trigger, RatioCard(x, m), tid, "tip-wide")
