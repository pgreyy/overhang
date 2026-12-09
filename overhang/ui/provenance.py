"""Provenance: the "How this number was made" panel, built only from fields saved in the snapshot."""
from ..levels import run_complete, smaller_side
from .fmt import E, ratio_txt, usd, when


def Provenance(r, t, raw):
    run = raw.get("run") or {}
    j = r.get("jup") or {}
    venues = sorted(r.get("cex", {}).items(), key=lambda kv: -min(kv[1]["up"], kv[1]["down"]))
    vrows = "".join(f'<tr><td data-label="Venue">{E(k)}</td><td data-label="Pairs" class="num">{v["pairs"]}</td>'
                    f'<td data-label="Trust" class="num">{v.get("trust") or "n/a"}</td>'
                    f'<td data-label="Up 2%" class="num">{usd(v["up"])}</td><td data-label="Down 2%" class="num">{usd(v["down"])}</td></tr>'
                    for k, v in venues) or '<tr><td colspan="5">None.</td></tr>'
    if "cex_excluded" in r:
        exrows = "".join(f'<tr><td data-label="Venue">{E(e["venue"])}</td><td data-label="Pair">{E(e["pair"])}</td>'
                         f'<td data-label="Why">{E(e["reason"])}</td></tr>' for e in r["cex_excluded"]) \
            or '<tr><td colspan="3">None.</td></tr>'
        excluded = ('<table class="tbl"><thead><tr><th>Venue</th><th>Pair</th><th>Why left out</th></tr></thead>'
                    f'<tbody>{exrows}</tbody></table>')
    else:
        counts = r.get("cex_dropped") or {}
        excluded = "<p>Older snapshot: only counts were saved. " + E(", ".join(
            f"{k.replace('_', ' ')} {v}" for k, v in counts.items())) + "</p>"
    if j.get("status") == "no_route":
        jtxt = "No Jupiter route for this token, so Solana depth is zero."
    elif j:
        jtxt = (f"Reference trade ${j.get('tiny_usd', 20):.0f}. Buy side: {usd(j.get('up_usd'))} reaches an average "
                f"price {j.get('target', 0.01) * 100:.0f}% worse. Sell side: {usd(j.get('down_usd'))}. "
                f"{j.get('calls', 'n/a')} quotes.")
    else:
        jtxt = "No Jupiter data in this snapshot."
    missing = r.get("missing")
    miss = ("<p>Older snapshot: missing data was not recorded.</p>" if missing is None else
            "<ul>" + "".join(f"<li>{E(m)}</li>" for m in missing) + "</ul>" if missing else "<p>Nothing missing.</p>")
    comp = run_complete(raw)
    state = "complete" if comp else "incomplete" if comp is False else "coverage not recorded (older run)"
    return f"""<details class="panel prov"><summary>How this number was made</summary>
<p>Snapshot {when(t)}. Run <span class="num">{E(run.get('run_id', 'n/a'))}</span>, {state}. Token data observed
{when(r.get('observed_at'))}. Calculation version {E(str(run.get('calc_version') or '1'))}.</p>
<p>Open interest: {', '.join(E(l['ex'].title() + ' ' + l['symbol']) for l in r['perps'])}, summed.</p>
<h3>Spot venues counted (2% depth, all pairs on the venue)</h3>
<table class="tbl"><thead><tr><th>Venue</th><th class="num">Pairs</th><th class="num">Trust</th><th class="num">Up 2%, USD</th><th class="num">Down 2%, USD</th></tr></thead>
<tbody>{vrows}</tbody></table>
<h3>Left out</h3>{excluded}
<h3>Solana (Jupiter)</h3><p>{jtxt}</p>
<h3>Missing data</h3>{miss}
<p>Headline: up {usd(r.get('cex_up_usd'))} + {usd(j.get('up_usd') or 0)}; down {usd(r.get('cex_down_usd'))} +
{usd(j.get('down_usd') or 0)}; thinner side {usd(smaller_side(r))}; {usd(r['oi_usd'])} / {usd(smaller_side(r))}
= {ratio_txt(r.get('ratio'))}. Reproduce with <code>python3 scripts/verify.py SNAPSHOT_FILE</code>.</p>
</details>"""
