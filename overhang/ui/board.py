"""Board and BoardRow: stacked rows below 768px, a table from 768px up (layout in components.css)."""
from ..levels import level, smaller_side
from .fmt import E, RISK_LABEL, pct, ratio_txt, usd, when
from .level_chip import LevelChip


def change_line(ch):
    if not ch:
        return "Only one snapshot so far"
    if not ch.get("why"):
        return "Not enough data to compare"
    span = "24h" if ch["full_day"] else f"{ch['hours']:.0f}h"
    return f"Ratio {ch['why']} ({pct(ch['d_ratio'], True)}, {span})"


def BoardRow(r, ch, snap_t):
    lv = level(r)
    incomplete = r.get("complete") is False
    chip = LevelChip("incomplete" if incomplete else lv)
    hide = incomplete or lv == "no depth"
    ratio = "hidden" if incomplete else "n/a" if lv == "no depth" else ratio_txt(r.get("ratio"))
    core = "n/a" if hide else ratio_txt(r.get("ratio_core"))
    risk = f'<span class="risk">{RISK_LABEL}</span>' if lv in ("watch", "severe") and not incomplete else ""
    return (f'<li><a class="board-row" href="/t/{E(r["coin_id"])}.html">'
            f'<span class="tok">{E(r["symbol"])}</span>'
            f'<span class="num ratio" aria-label="Ratio">{ratio}</span>'
            f'<span class="sub">'
            f'<span class="lvl">{chip}{risk}</span>'
            f'<span class="num more" data-k="Core">{core}</span>'
            f'<span class="num more" data-k="Open interest">{usd(r["oi_usd"])}</span>'
            f'<span class="num more" data-k="Down 2%">{usd(r.get("depth_down_usd"))}</span>'
            f'<span class="num more" data-k="Up 2%">{usd(r.get("depth_up_usd"))}</span>'
            f'<span class="chg">{E(change_line(ch))}<span class="obs"> {"Observed " + when(r["observed_at"]) if r.get("observed_at") else "Snapshot " + when(snap_t)}</span></span>'
            f'</span></a></li>')


def Board(rows, changes, snap_t):
    def key(r):
        return (r.get("complete") is False or level(r) == "no depth", -(r.get("ratio") or 0))
    items = "".join(BoardRow(r, changes.get(r["coin_id"]), snap_t) for r in sorted(rows.values(), key=key))
    head = ('<li class="board-head" aria-hidden="true"><span>Token</span><span>Level</span>'
            '<span class="num">Ratio</span><span class="num">Core ratio</span><span class="num">Open interest, USD</span>'
            '<span class="num">Down 2%, USD</span><span class="num">Up 2%, USD</span><span>What changed</span></li>')
    return f'<ul class="board">{head}{items}</ul>'
