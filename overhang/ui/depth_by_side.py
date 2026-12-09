"""DepthBySide: downside and upside 2% spot depth, each split into centralised venues and Solana."""
from ..levels import smaller_side
from .fmt import usd


def DepthBySide(r):
    j = r.get("jup") or {}
    thinner = "down" if (r.get("depth_down_usd") or 0) <= (r.get("depth_up_usd") or 0) else "up"

    def side(name, key, cex, jk):
        mark = ' <span class="muted">(thinner side, used for the ratio)</span>' if name.lower().startswith(thinner) else ""
        return (f'<div class="side"><h3>{name}{mark}</h3><p class="num big">{usd(r.get(key))}</p>'
                f'<p class="muted small">Centralised venues <span class="num">{usd(r.get(cex))}</span> + Solana '
                f'<span class="num">{usd(j.get(jk) or 0)}</span></p></div>')
    return f"""<section class="panel depth"><h2>Spot money to move the price 2%</h2>
<div class="sides">{side("Downside", "depth_down_usd", "cex_down_usd", "down_usd")}{side("Upside", "depth_up_usd", "cex_up_usd", "up_usd")}</div>
<p class="muted small">Summed over every counted venue. One trader cannot hit every venue at once. Headline uses the
thinner side: <span class="num">{usd(smaller_side(r))}</span>.</p></section>"""
