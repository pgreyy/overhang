"""Board: title row, stat strip, controls, the token table (cards on phones), right rail and the legend."""
import math
from ..levels import SEVERE, WATCH
from .fmt import DASH, E, pct, ratio_txt, usd
from .parts import Carousel, DriverBadge, LevelBadge, Sparkline, SplitBar, StatCard, TxLink, icon
from .tips import RATIO_HEAD, RatioTip, Tip

PAGE = 20  # rows per page


def _funding(v):
    return DASH if v is None else f"{v:+.3f}%"


def _num(v):
    return "" if v is None else f"{v:.6g}"


def BoardRow(x, max_log, m):
    r = x["ratio"]
    bar = (min(1.0, math.log10(max(r, 1)) / max_log) * 100) if r and max_log else 0
    side = x["down"] if x["thinner"] == "down" else x["up"]
    span = "" if x["full_day"] or x["change_h"] is None else f' title="over {x["change_h"]:.0f} hours"'
    off = " is-off" if x["rank"] > PAGE else ""
    return f"""<tr class="row{off}" data-level="{x['level']}" data-sol="{int(x['has_sol'])}" data-sym="{E(x['symbol'].lower())}" data-name="{E(x['cid'])}" data-ratio="{_num(r)}" data-chg="{_num(x['d_ratio'])}" data-oi="{_num(x['oi'])}" data-dep="{_num(x['used'])}" data-fund="{_num(x['funding'])}">
<td class="c-rank mono">{x['rank']}</td>
<td class="c-tok"><a class="row-link" href="/token/{E(x['symbol'])}/"><span class="sym">{E(x['symbol'])}</span><span class="name">{E(x['cid'])}</span></a></td>
<td class="c-lvl">{LevelBadge(x['level'])}</td>
<td class="c-ratio num">{RatioTip(x, m, f"rt-{x['rank']}", f'<span class="mono ratio-v">{ratio_txt(r)}</span>')}<span class="rbar" aria-hidden="true"><span class="rbar-f lv-{x['level']}" style="width:{bar:.0f}%"></span></span></td>
<td class="c-chg num mono" data-label="24h"{span}>{pct(x['d_ratio'])}</td>
<td class="c-oi num" data-label="Open interest"><span class="mono">{usd(x['oi'])}</span><span class="sub mono">{pct(x['d_oi'])}</span></td>
<td class="c-dep num mono" data-label="Depth (2%)">{usd(x['used'])}</td>
<td class="c-src">{SplitBar(side['cex'], side['jup'])}</td>
<td class="c-why">{DriverBadge(x['driver'])}</td>
<td class="c-fund num mono">{_funding(x['funding'])}</td>
<td class="c-trend">{Sparkline(x['spark'])}</td>
<td class="c-rec" data-label="Record">{TxLink(x['record']['tx']) if x['record'] else DASH}</td>
</tr>"""


def _rail(m):
    rising = sorted((x for x in m["tokens"] if x["d_ratio"] is not None and x["ratio"]), key=lambda x: -x["d_ratio"])[:5]
    rows = "".join(
        f'<li><a href="/token/{E(x["symbol"])}/"><span class="r-sym">{E(x["symbol"])}</span>'
        f'<span class="r-ratio mono">{ratio_txt(x["ratio"])}</span>'
        f'<span class="r-why">OI {pct(x["d_oi"])}, depth {pct(x["d_dep"])}</span>'
        f'<span class="r-chg mono">{pct(x["d_ratio"])}</span></a></li>' for x in rising)
    c = m["counts"]
    n = len(m["tokens"]) or 1
    parts = [("severe", "Severe", c["severe"]), ("watch", "Watch", c["watch"]), ("normal", "Normal", c["normal"]),
             ("nodepth", "No depth", c["nodepth"])]
    bar = "".join(f'<span class="lvbar-s lv-{k}" style="width:{v / n * 100:.2f}%"></span>' for k, _, v in parts if v)
    legend = "".join(f'<li><span class="dot lv-{k}" aria-hidden="true"></span>{w}<span class="mono">{v}</span>'
                     f'<span class="mono muted">{v / n * 100:.0f}%</span></li>' for k, w, v in parts if v)
    return f"""<aside class="rail">
<section class="card"><h2 class="h2">Fastest rising</h2><ol class="rise">{rows or '<li class="muted">Not enough history yet.</li>'}</ol></section>
<section class="card"><h2 class="h2">Levels</h2><div class="lvbar" role="img" aria-label="Level shares">{bar}</div><ul class="lvleg">{legend}</ul></section>
</aside>"""


SRC_TH = ('<th class="c-src" scope="col">' + Tip(
    f'Depth source{icon("info", "ic ic-s")}',
    '<span class="sw"><span class="k k-cex"></span>Exchange order books</span><span class="sw"><span class="k k-jup">'
    '</span>Jupiter quotes on Solana</span><span class="tip-note">A fully dark bar means no Solana depth.</span>',
    "src-tip") + '</th>')
RATIO_TH = ('<th class="c-ratio num" scope="col" aria-sort="descending"><span class="th-in">'
            f'<button type="button" class="sort" data-key="ratio">Ratio{icon("sort", "ic ic-s")}</button>'
            + Tip(icon("info", "ic ic-s"), f"<span>{RATIO_HEAD}</span>", "ratio-tip", "tip-icon", "About the ratio")
            + '</span></th>')


def Board(m):
    toks = m["tokens"]
    c = m["counts"]
    sc = m["score"]
    run = m["run"]
    max_r = max((x["ratio"] for x in toks if x["ratio"]), default=1)
    max_log = math.log10(max_r) if max_r > 1 else 1
    cov = run["coverage"]
    tracked_line = (f'Spot <span class="mono">{cov.get("spot_tickers", 0) * 100:.0f}%</span>, Jupiter '
                    f'<span class="mono">{cov.get("jupiter", 0) * 100:.0f}%</span> answered') if cov else "Coverage not recorded"
    badge = ('<span class="badge lv-normal"><span class="dot" aria-hidden="true"></span>Data complete</span>'
             if run["complete"] and not m["latest_incomplete"] else '<span class="badge lv-watch">Incomplete run</span>')
    if m["median"] is not None and m["median_then"] is not None:
        d = m["median"] - m["median_then"]
        hrs = "24h" if m["median_then_h"] and m["median_then_h"] >= 23.5 else f'{m["median_then_h"]:.0f}h'
        med_line = f'<span class="mono">{d:+.1f}x</span> vs {hrs} ago'
    else:
        med_line = "No earlier snapshot to compare"
    lr = m["latest_record"]
    rec_val = E(lr["symbol"]) if lr else DASH
    rec_line = f'<span class="mono">{ratio_txt(lr.get("ratio"))}</span> {TxLink(lr["signature"])}' if lr else "No records yet"
    stats = [StatCard("Tokens tracked", str(len(toks)), tracked_line, badge),
             StatCard("Alerts", str(c["severe"] + c["watch"]),
                        f'<span class="t-sev">{c["severe"]} Severe</span>, <span class="t-wat">{c["watch"]} Watch</span>'),
             StatCard("Median ratio", ratio_txt(m["median"]), med_line),
             StatCard("Latest record", rec_val, rec_line),
             StatCard("Scorecard", f'{sc["scored"]} of {sc["recorded"]}',
                        f'scored; {sc["f_hit"]} of {sc["f_n"]} moved over {sc["large"] * 100:.0f}%')]
    rows = "".join(BoardRow(x, max_log, m) for x in toks)
    n_t = len(toks)
    pager = (f'<nav class="pager" id="pager" aria-label="Board pages"{"" if n_t > PAGE else " hidden"}>'
             f'<button type="button" class="icon-btn pg-b" id="pg-prev" aria-label="Previous page" disabled>{icon("back")}</button>'
             f'<span class="pg-l" id="pg-l" aria-live="polite">1 to {min(PAGE, n_t)} of {n_t}</span>'
             f'<button type="button" class="icon-btn pg-b pg-next" id="pg-next" aria-label="Next page"'
             f'{"" if n_t > PAGE else " disabled"}>{icon("back")}</button></nav>')
    tabs = "".join(f'<button type="button" class="seg-b{" is-on" if k == "all" else ""}" data-level="{k}" '
                   f'aria-pressed="{"true" if k == "all" else "false"}">{w} <span class="mono">{n}</span></button>'
                   for k, w, n in [("all", "All", len(toks)), ("severe", "Severe", c["severe"]),
                                   ("watch", "Watch", c["watch"]), ("normal", "Normal", c["normal"])])

    def th(cls, label, key=None, title=None):
        t = f' title="{title}"' if title else ""
        if key:
            return (f'<th class="{cls}" scope="col" aria-sort="{"descending" if key == "ratio" else "none"}"{t}>'
                    f'<button type="button" class="sort" data-key="{key}">{label}{icon("sort", "ic ic-s")}</button></th>')
        return f'<th class="{cls}" scope="col"{t}>{label}</th>'

    head = (th("c-rank", "#") + th("c-tok", "Token") + th("c-lvl", "Level") + RATIO_TH
            + th("c-chg num", "24h change", "chg") + th("c-oi num", "Open interest", "oi")
            + th("c-dep num", "Depth (2%)", "dep", "Thinner side") + SRC_TH
            + th("c-why", "Why it moved") + th("c-fund num", "Funding", "fund", "Per 8 hours, weighted by open interest")
            + th("c-trend", "Trend") + th("c-rec", "Record"))
    return f"""<div class="title-row">
<div><h1 class="h1">Board</h1><p class="lede">Leveraged bets on perpetual futures compared with spot liquidity, {len(toks)} tokens, updated hourly.</p></div>
<div class="actions"><a class="btn" href="/scorecard/">Scorecard</a><a class="btn btn-primary" href="/method/#verify">Verify</a></div>
</div>
{Carousel(stats, "Summary")}
<div class="controls" role="group" aria-label="Filter tokens">
<div class="seg" id="lv-tabs">{tabs}</div>
<div class="ctl-r"><select id="f-src" class="select" aria-label="Where depth is">
<option value="all">All depth</option><option value="1">Solana and exchanges</option><option value="0">Exchanges only</option></select>
<label class="ctl-q"><span class="sr">Filter tokens</span><input id="f-q" class="input" type="search" placeholder="Filter by symbol" autocomplete="off" spellcheck="false"></label></div>
</div>
<div class="board-grid">
<div class="card table-card"><table class="tbl board" id="board">
<caption class="sr">All tokens, sorted by ratio</caption>
<thead><tr>{head}</tr></thead>
<tbody>{rows}<tr class="empty" hidden><td colspan="12">No tokens match.</td></tr></tbody></table>
{pager}</div>
{_rail(m)}
</div>
<p class="legend">Watch from {WATCH:.0f}x. Severe from {SEVERE:.0f}x. Ratio = open interest divided by depth within 2%.</p>"""
