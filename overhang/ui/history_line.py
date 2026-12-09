"""HistoryLine: ratio over time from our own hourly snapshots (log scale, start date and sample size shown),
plus the same data as a table."""
import datetime as dt, math
from ..levels import SEVERE, WATCH, level, price
from .empty_state import EmptyState
from .fmt import LEAN_LABEL, ratio_txt, usd, when
from .level_chip import LevelChip


def _chart(pts):
    W, H, L, R, T, B = 720, 220, 52, 12, 10, 26
    lo = min(min(r for _, r in pts), WATCH) / 1.5
    hi = max(max(r for _, r in pts), SEVERE) * 1.5
    t0, t1 = pts[0][0], pts[-1][0]
    span = (t1 - t0).total_seconds() or 1

    def x(t):
        return L + (W - L - R) * ((t - t0).total_seconds() / span if len(pts) > 1 else 0.5)

    def y(v):
        return T + (H - T - B) * (1 - (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)))
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Ratio over time, log scale, '
             f'{len(pts)} hourly points from {t0.strftime("%Y-%m-%d %H:%M")} UTC">']
    for v in (1, 3, 10, 30, 100, 300, 1000, 3000, 10000):
        if lo <= v <= hi:
            parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
                         f'<text x="{L - 6}" y="{y(v) + 4:.1f}" class="tick" text-anchor="end">{v:,}x</text>')
    for v, name in ((WATCH, "Watch"), (SEVERE, "Severe")):
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="line-{name.lower()}"/>'
                     f'<text x="{W - R - 4}" y="{y(v) - 4:.1f}" class="tick" text-anchor="end">{name} {v:.0f}x (provisional)</text>')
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


HISTORY_JS = """<script>
(function(){var tip=document.getElementById('tip');if(!tip)return;
document.querySelectorAll('.dot').forEach(function(d){
d.addEventListener('mouseenter',function(){tip.textContent=d.dataset.tip;tip.hidden=false;});
d.addEventListener('mousemove',function(e){tip.style.left=(e.pageX+12)+'px';tip.style.top=(e.pageY-28)+'px';});
d.addEventListener('mouseleave',function(){tip.hidden=true;});});})();
</script>"""


def HistoryLine(hist):
    """hist: [(iso, row)], oldest first, usable snapshots only."""
    pts = [(dt.datetime.fromisoformat(t), r.get("ratio")) for t, r in hist
           if r.get("ratio") and level(r) != "no depth" and r.get("complete") is not False]
    if not hist:
        return EmptyState("No history yet for this token.", "/", "Back to the board")
    start = when(hist[0][0])
    caption = (f'<p class="muted small">Hourly snapshots taken by Overhang since {start}: {len(hist)} snapshots, '
               f'{len(pts)} with a usable ratio. Log scale.</p>')
    chart = _chart(pts) if pts else EmptyState("No usable ratio in the saved history yet.")
    rows = "".join(
        f'<tr><td data-label="Time">{when(t)}</td><td data-label="Price" class="num">{"n/a" if not price(x) else f"${price(x):.4g}"}</td>'
        f'<td data-label="Open interest" class="num">{usd(x["oi_usd"])}</td>'
        f'<td data-label="Down 2%" class="num">{usd(x.get("depth_down_usd"))}</td>'
        f'<td data-label="Up 2%" class="num">{usd(x.get("depth_up_usd"))}</td>'
        f'<td data-label="Ratio" class="num">{"hidden" if x.get("complete") is False else ratio_txt(x.get("ratio"))}</td>'
        f'<td data-label="Core" class="num">{"hidden" if x.get("complete") is False else ratio_txt(x.get("ratio_core"))}</td>'
        f'<td data-label="Lean">{LEAN_LABEL.get(x.get("lean"), "n/a")}</td>'
        f'<td data-label="Level">{LevelChip("incomplete" if x.get("complete") is False else level(x))}</td></tr>'
        for t, x in reversed(hist))
    table = ('<details class="hist-table"><summary>All snapshots as a table</summary><table class="tbl"><thead><tr>'
             '<th>Time</th><th class="num">Price</th><th class="num">Open interest, USD</th><th class="num">Down 2%, USD</th>'
             '<th class="num">Up 2%, USD</th><th class="num">Ratio</th><th class="num">Core</th><th>Lean</th><th>Level</th>'
             f'</tr></thead><tbody>{rows}</tbody></table></details>')
    return f'<section><h2>Ratio history</h2>{caption}{chart}<div id="tip" class="tip" hidden></div>{table}</section>'
