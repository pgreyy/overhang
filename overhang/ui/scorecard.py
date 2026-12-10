"""Scorecard: metric cards, ratio vs move scatter, and the warning ledger with its sample notice."""
import datetime as dt
from ..levels import SEVERE
from .fmt import DASH, E, pct, ratio_txt, when
from .parts import Carousel, LevelBadge, Notice, StatCard, TxLink


def _rate(hit, n):
    """'0 of 9' while the denominator is under 10, otherwise a percent with the counts under it."""
    if n < 10:
        return f"{hit} of {n}", "too few to show a rate"
    return f"{hit / n * 100:.1f}%", f"{hit} of {n}"


def _scatter(m):
    pts = [r for r in m["ledger"] if r["own"] is not None and r["ratio"]]
    if not pts:
        return ""
    large = m["score"]["large"]
    xs = [r["ratio"] for r in pts]
    xlo, xhi = min(xs + [SEVERE]) * 0.85, max(xs + [SEVERE]) * 1.08
    yhi = max([r["own"] for r in pts] + [large]) * 1.15
    X = lambda v: (v - xlo) / (xhi - xlo) * 100
    Y = lambda v: 100 - v / yhi * 100
    dots, placed = [], []
    for r in sorted(pts, key=lambda r: -r["ratio"]):
        cls = "pt is-scored" if r["scored"] else "pt is-open"
        state = "scored" if r["scored"] else "window open, move so far"
        x, y = X(r["ratio"]), Y(r["own"])
        free = r["scored"] and all(abs(x - a) > 9 or abs(y - b) > 7 for a, b in placed)
        if free:
            placed.append((x, y))
        label = f'<span class="pt-l">{E(r["symbol"])}</span>' if free else ""
        dots.append(f'<a class="{cls} lv-{E(r["level"])}" href="/token/{E(r["symbol"])}/" style="left:{X(r["ratio"]):.2f}%;top:{Y(r["own"]):.2f}%" '
                    f'title="{E(r["symbol"])}: {ratio_txt(r["ratio"])}, largest move {pct(r["own"], False)}, {state}">'
                    f'<span class="sr">{E(r["symbol"])}, {ratio_txt(r["ratio"])}, {pct(r["own"], False)}, {state}</span>{label}</a>')
    step = 0.05 if yhi <= 0.4 else 0.1
    yt = "".join(f'<span class="yt mono" style="top:{Y(v):.1f}%">{v * 100:.0f}%</span>'
                 for v in [k * step for k in range(int(yhi / step) + 1)])
    xstep = 25 if xhi - xlo <= 200 else 50
    xt = "".join(f'<span class="xt mono" style="left:{X(v):.1f}%">{v:.0f}x</span>'
                 for v in range(int(xlo // xstep + 1) * xstep, int(xhi) + 1, xstep))
    n_s = sum(1 for r in pts if r["scored"])
    return f"""<section class="card"><div class="card-head"><h2 class="h2">Ratio at warning and largest 24h move</h2>
<ul class="chart-leg"><li><span class="k k-filled"></span>Scored <span class="mono">{n_s}</span></li>
<li><span class="k k-hollow"></span>Still open <span class="mono">{len(pts) - n_s}</span></li>
<li><span class="k k-move"></span>{large * 100:.0f}% move</li><li><span class="k k-sev"></span>Severe {SEVERE:.0f}x</li></ul></div>
<div class="scatter"><div class="yax">{yt}</div><div class="pa">
<span class="ref ref-y" style="top:{Y(large):.2f}%"></span><span class="ref ref-x" style="left:{X(SEVERE):.2f}%"></span>
{''.join(dots)}</div><div class="xax">{xt}</div></div>
<p class="small muted">Largest move, up or down, within 24 hours of the warning. Open dots: window not closed, move so far.</p>
</section>"""


def _date(r):
    """Full date on wide screens, two short lines on phones; the column header carries UTC."""
    c = r["confirmed"]
    if not c:
        t = "Pending" if r["tx"] else "Not recorded"
        return f'<span class="d-long">{t}</span><span class="d-short"><span>{t}</span></span>'
    d = dt.datetime.fromisoformat(c)
    return (f'<span class="d-long">{d.strftime("%Y-%m-%d %H:%M")}</span>'
            f'<span class="d-short"><span>{d.day} {d.strftime("%b")}</span><span>{d.strftime("%H:%M")}</span></span>')


def ScorecardPage(m):
    s = m["score"]
    small = s["f_n"] < s["min_sample"]
    f_v, f_l = _rate(s["f_hit"], s["f_n"])
    u_v, u_l = _rate(s["u_hit"], s["u_n"])
    strip = Notice("sample", f'<b>Not enough data yet:</b> {s["scored"]} of {s["recorded"]} warnings scored, '
                   f'{s["f_hit"]} of {s["f_n"]} moved over {s["large"] * 100:.0f}%, unflagged {s["u_hit"]} of {s["u_n"]}.',
                   "notice-slim", "sample notice") if small else ""
    cards = [StatCard("Warnings recorded", str(s["recorded"]), f'{s["scored"]} scored, {s["open"]} open'),
             StatCard(f"Flagged, moved over {s['large'] * 100:.0f}%", f_v, f_l),
             StatCard(f"Unflagged, moved over {s['large'] * 100:.0f}%", u_v, u_l)]
    if s["med_flagged"] is not None and s["med_unflagged"] is not None:
        cards.append(StatCard("Median largest move", f'{pct(s["med_flagged"], False)} / {pct(s["med_unflagged"], False)}',
                          "flagged / unflagged, scored windows"))
    counts = {"all": len(m["ledger"]), "scored": sum(r["scored"] for r in m["ledger"])}
    counts["open"] = counts["all"] - counts["scored"]
    tabs = "".join(f'<button type="button" class="seg-b{" is-on" if k == "all" else ""}" data-tab="{k}" '
                   f'aria-pressed="{"true" if k == "all" else "false"}">{w} <span class="mono">{counts[k]}</span></button>'
                   for k, w in (("all", "All"), ("scored", "Scored"), ("open", "Still open")))
    rows = []
    for r in m["ledger"]:
        own = DASH if r["own"] is None else pct(r["own"], False) + ("" if r["scored"] else "*")
        over = DASH if r["over"] is None else ("Yes" if r["over"] else "No")
        status = ('<span class="badge lv-normal">Scored</span>' if r["scored"]
                  else f'<span class="badge muted-b" title="Window closes {when(r["closes"])}">Open</span>')
        rows.append(
            f'<tr data-state="{"scored" if r["scored"] else "open"}"><td class="sticky s1 mono">{r["n"]}</td>'
            f'<td class="sticky s2 mono">{_date(r)}</td>'
            f'<td class="sticky s3"><a href="/token/{E(r["symbol"])}/">{E(r["symbol"])}</a></td><td>{LevelBadge(r["level"])}</td>'
            f'<td class="num mono">{ratio_txt(r["ratio"])}</td><td>{status}</td><td class="num mono">{own}</td>'
            f'<td class="num mono">{pct(r["dchg"])}</td><td class="num mono">{pct(r["med"], False)}</td>'
            f'<td>{over}</td><td>{TxLink(r["tx"])}</td></tr>')
    return f"""<div class="title-row"><div><h1 class="h1">Scorecard</h1>
<p class="lede">Every warning is checked 24 hours later against tokens that were not flagged.</p></div></div>
{Carousel(cards, "Summary")}
{_scatter(m)}
<section class="card" id="ledger"><div class="card-head"><h2 class="h2">Warnings</h2><div class="seg seg-s" id="led-tabs">{''.join(tabs)}</div></div>
{strip}
<div class="tscroll"><table class="tbl ledger"><thead><tr><th class="sticky s1" scope="col">#</th><th class="sticky s2" scope="col"><span class="d-long">Confirmed (UTC)</span><span class="d-short">UTC</span></th>
<th class="sticky s3" scope="col">Token</th><th scope="col">Level</th><th class="num" scope="col">Ratio at warning</th><th scope="col">Status</th>
<th class="num" scope="col">Largest 24h move</th><th class="num" scope="col">Depth change 24h</th><th class="num" scope="col">Unflagged median</th>
<th scope="col">Over {s['large'] * 100:.0f}%</th><th scope="col">Record</th></tr></thead>
<tbody>{''.join(rows)}<tr class="empty" hidden><td colspan="11">No warnings in this view.</td></tr></tbody></table></div>
<p class="small muted">* Window still open: largest move so far.</p></section>"""
