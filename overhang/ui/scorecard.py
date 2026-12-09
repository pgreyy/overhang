"""Scorecard: each recorded warning against the unflagged median, sample size shown, "too early" until the
24 hour window has closed."""
from .empty_state import EmptyState
from .fmt import E, pct, ratio_txt, when
from .level_chip import LevelChip
from .stamp_list import stamp_link


def Scorecard(sc, hit_text, window_h, miss_swing):
    n, done, beat = sc["n"], sc["done"], sc["beat"]
    if n == 0:
        return EmptyState("No warnings recorded yet, so there is nothing to score.", "/", "Back to the board")
    if done:
        verdict = (f"In {beat} of {done} scored warnings the flagged token's largest move was bigger than the median "
                   f"unflagged token's. That is far too small a sample to say whether the levels mean anything.")
    else:
        verdict = f"Too early: no warning has a closed {window_h} hour window yet."
    rows = []
    for x in sc["rows"]:
        w = x["w"]
        if x["complete"]:
            status = f"Scored, {x['points']} hourly points"
        else:
            status = f"Too early, window closes {x['end'].strftime('%Y-%m-%d %H:%M UTC')} ({x['points']} points so far)"
        miss = (f"Yes, {len(x['misses'])}: " + ", ".join(f"{s} {v * 100:.0f}%" for v, s in x["misses"])) if x["misses"] else "No"
        rows.append(
            f'<tr><td data-label="Warning">{when(w["taken_at"])}</td>'
            f'<td data-label="Token"><a href="/t/{E(w["coin_id"])}.html">{E(w["symbol"])}</a></td>'
            f'<td data-label="Level">{LevelChip(w["level"])}</td>'
            f'<td data-label="Ratio at warning" class="num">{ratio_txt(w["ratio"])}</td>'
            f'<td data-label="Max swing" class="num">{pct(x["own"])} <span class="muted">(n={x["points"]})</span></td>'
            f'<td data-label="Depth change" class="num">{pct(x["dchg"], True)}</td>'
            f'<td data-label="Unflagged median" class="num">{pct(x["med"])} <span class="muted">(n={x["n_others"]})</span></td>'
            f'<td data-label="Miss">{E(miss)}</td><td data-label="Status">{E(status)}</td>'
            f'<td data-label="Record">{stamp_link(w)}</td></tr>')
    o = sc["others"]
    return f"""<h1>Scorecard</h1>
<div class="panel score-head">
<p><b>Sample: {n} warning{'s' if n != 1 else ''} recorded, {done} scored.</b> {E(verdict)}</p>
<p class="small">{E(hit_text)}</p>
<p class="muted small">Not scored: {o['re-entry']} re-entries, {o['recovery']} recoveries and {o['not stamped']}
crossings skipped for incomplete data.</p></div>
<p class="muted small">For each warning: the token's largest move, up or down, over the next {window_h} hours of
hourly observations (spot index prices from the perp venues, so moves between snapshots are missed); the change in
thinner-side depth from the warning to the last snapshot in the window; and the median move of tokens not flagged
at that moment. A miss is an unflagged token that moved {miss_swing * 100:.0f}% or more in the same window. This
compares what happened; it is not a test of a forecast.</p>
<table class="tbl"><thead><tr><th>Warning time</th><th>Token</th><th>Level</th><th class="num">Ratio at warning</th>
<th class="num">Max swing, next {window_h}h (n = hourly points)</th><th class="num">Depth change</th>
<th class="num">Unflagged median (n = tokens)</th><th>Miss, {miss_swing * 100:.0f}%+ unflagged</th><th>Status</th><th>Devnet record</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>"""
