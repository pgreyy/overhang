"""TokenHeader: name, level chip, ratio strip, the move-risk label with its hit rate and disclaimer."""
from ..levels import level
from .fmt import DISCLAIMER, E, LEAN_LABEL, RISK_LABEL, ratio_txt, usd
from .level_chip import LevelChip


def TokenHeader(r, hit_text):
    lv = level(r)
    incomplete = r.get("complete") is False
    hide = incomplete or lv == "no depth"
    chip = LevelChip("incomplete" if incomplete else lv)
    risk = ""
    if lv in ("watch", "severe") and not incomplete:
        risk = (f'<p class="risk-line"><span class="risk">{RISK_LABEL}</span> {E(hit_text)} '
                f'<a href="/scorecard.html">Scorecard</a>.</p><p class="disclaimer">{DISCLAIMER}</p>')
    note = '<p class="muted">This token\'s data was incomplete in the last complete run, so its ratio is hidden.</p>' if incomplete else ""
    return f"""<section class="token-head">
<h1>{E(r['symbol'])} <span class="muted id">{E(r['coin_id'])}</span></h1>
<p class="chips">{chip} <span class="muted">Thresholds are provisional.</span></p>{risk}{note}
<dl class="strip">
<div><dt>Ratio</dt><dd class="num">{"hidden" if incomplete else ratio_txt(None if hide else r.get('ratio'))}</dd></div>
<div><dt>Core ratio</dt><dd class="num">{"hidden" if incomplete else ratio_txt(None if hide else r.get('ratio_core'))}</dd></div>
<div><dt>Open interest, USD</dt><dd class="num">{usd(r['oi_usd'])}</dd></div>
<div><dt>Crowd lean</dt><dd>{LEAN_LABEL.get(r.get('lean'), 'n/a')}</dd></div>
</dl>
<p class="muted small">Open interest is not split by direction: every long has a matching short, so it is not
exposure in one direction. Mint <code>{E(r['mint'])}</code></p>
</section>"""
