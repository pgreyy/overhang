"""Method: every rule, in plain sentences, with a sticky section list. Text follows METHOD.md."""
from ..levels import NO_DEPTH_USD, SEVERE, WATCH
from .fmt import DISCLAIMER, E, RISK_LABEL, ratio_txt, when

SECTIONS = [("formula", "Formula"), ("inputs", "Inputs"), ("levels", "Levels"), ("checks", "Data checks"),
            ("records", "Records"), ("limits", "Limits"), ("sources", "Sources"), ("verify", "Verify yourself")]


def _rows(items):
    """Short labelled rows: a bold label beside one or two sentences."""
    return '<dl class="rows">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in items) + "</dl>"


def _mini(label, body, note=""):
    n = f'<p class="mini-n">{note}</p>' if note else ""
    return f'<div class="mini"><h3 class="mini-h">{label}</h3><p>{body}</p>{n}</div>'


def MethodPage(m, snap_name):
    run = m["run"]
    req = run["required"] or {}
    cov = run["coverage"] or {}
    spot_min = req.get("spot_tickers_min", 0.95)
    jup_min = req.get("jupiter_min", 0.9)
    toc = "".join(f'<li><a href="#{k}">{t}</a></li>' for k, t in SECTIONS)
    opts = "".join(f'<option value="{E(x["symbol"])}" data-ratio="{x["ratio"]!r}">{E(x["symbol"])}</option>'
                   for x in m["tokens"] if x["ratio"])
    sel = "".join(f'<option value="#{k}">{t}</option>' for k, t in SECTIONS)
    checks = [
        ("Open interest sources", "Binance, Bybit and Gate all loaded"),
        ("Coin list and trust scores", "both loaded"),
        ("Spot tickers", f"loaded for at least {spot_min * 100:.0f}% of tokens"),
        ("Jupiter quotes", f"answered for at least {jup_min * 100:.0f}% of tokens"),
        ("Spot ticker kept", "centralised venue, not stale or anomalous, reports depth, spread 0 to 10%"),
        ("Data age", f"banner when the last complete snapshot is over {m['stale_h']} hours old"),
    ]
    crow = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in checks)
    latest = (f'Latest run <span class="mono">{E(run["id"] or "")}</span> at <span class="mono">{when(m["t"])}</span>: '
              f'spot <span class="mono">{cov.get("spot_tickers", 0) * 100:.0f}%</span>, Jupiter '
              f'<span class="mono">{cov.get("jupiter", 0) * 100:.0f}%</span>, '
              f'{"complete" if run["complete"] else "incomplete"}.') if cov else ""
    formula = _rows([
        ("Meaning", "A high ratio says the open interest is large next to the visible spot depth. Open interest and "
                    "spot depth are different quantities."),
        ("Thinner side", "The smaller of the money needed to move the price 2% down and 2% up."),
        ("Core ratio", "The same ratio with only venues CoinGecko scores 9 or 10 for trust, plus Solana."),
    ])
    inputs = "".join([
        _mini("Open interest", "CoinGecko's open interest in USD for each token's perpetuals on Binance, Bybit and "
              "Gate, summed over the three. Counted on one side (a long and its matching short count once), so it "
              "is not split by direction and is not exposure in one direction."),
        _mini("Spot depth", "For every spot ticker CoinGecko reports for the token, the money to move that order book "
              "2%. Kept tickers are summed per venue and then over all venues, separately for up and down.",
              "Fields used: <code>cost_to_move_up_usd</code> and <code>cost_to_move_down_usd</code>."),
        _mini("Solana depth", "Jupiter quotes give the buy size (USDC into the token) and the sell size (token into "
              "USDC) whose average price is 1% worse than a $20 trade, about a 2% move at the margin. The buy size "
              "is added to the up side, the sell size to the down side."),
        _mini("Funding", "Each market is converted to an 8 hour basis with its own payment interval and weighted by "
              "open interest. The default is 0.01% per 8 hours."),
    ])
    levels = _rows([
        ("Status", "These thresholds are provisional."),
        ("Label", f'Tokens at Watch or above carry the label "{RISK_LABEL}": a large move in either direction is '
                  "more likely than usual over the next 24 hours."),
        ("Not a forecast", "It says nothing about direction or timing."),
        ("Scorecard", 'Shows how often that has held, with the sample size, and says "Not enough data yet" until '
                      "30 warnings have been scored."),
    ])
    check_rows = _rows([
        ("Schedule", "A snapshot is taken every hour."),
        ("Complete", "A run counts as complete only if every check below passes."),
        ("Incomplete", "Saved and labelled, but not used for the board or for records. A token whose own data was "
                       "incomplete has its ratio hidden."),
    ])
    verify_rows = _rows([
        ("What", "Download the latest complete snapshot and recompute every ratio, core ratio and level with the "
                 "script in the repository."),
        ("Result", "It prints saved against recomputed values and exits with 1 if anything differs."),
    ])
    return f"""<div class="title-row"><div><h1 class="h1">Method</h1>
<p class="lede">How the ratio is made, what is checked, and how to verify it.</p></div></div>
<div class="docs">
<nav class="toc" aria-label="Sections"><ul>{toc}</ul>
<label class="toc-sel"><span class="sr">Go to section</span><select class="select" id="toc-sel">{sel}</select></label></nav>
<article class="doc">
<section id="formula" class="card m-full"><h2 class="h2">Formula</h2>
<p class="formula mono">ratio = open interest / thinner side depth within 2%</p>
{formula}</section>

<section id="inputs" class="card m-full"><h2 class="h2">Inputs</h2>
<div class="minis">{inputs}</div></section>

<section id="levels" class="card"><h2 class="h2">Levels</h2>
<table class="tbl tbl-s"><thead><tr><th scope="col">Level</th><th scope="col">Ratio</th></tr></thead><tbody>
<tr><td>Severe</td><td class="mono">{SEVERE:.0f}x or more</td></tr>
<tr><td>Watch</td><td class="mono">{WATCH:.0f}x or more</td></tr>
<tr><td>Normal</td><td class="mono">under {WATCH:.0f}x</td></tr>
<tr><td>No depth</td><td>thinner side under <span class="mono">${NO_DEPTH_USD:,.0f}</span>, never flagged</td></tr>
</tbody></table>
{levels}</section>

<section id="checks" class="card"><h2 class="h2">Data checks</h2>
<table class="tbl tbl-s"><thead><tr><th scope="col">Check</th><th scope="col">Threshold</th></tr></thead><tbody>{crow}</tbody></table>
{check_rows}
<p class="small muted">{latest}</p></section>

<section id="records" class="card"><h2 class="h2">Records</h2>
<ul class="list">
<li>When a token rises into Watch or Severe between two usable snapshots, a record goes to Solana devnet as a memo:
<code>overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME</code>.</li>
<li>The same token and level is not recorded again within 24 hours.</li>
<li>Re-entries inside that window and falls to a lower level are shown on the site only.</li>
<li>Each record keeps three times: when the data was observed, when the crossing was calculated, and the block time
it was confirmed.</li>
<li>Until the block time is read back, the confirmed time shows as Pending.</li>
<li>Saved snapshots and records are never rewritten.</li>
<li>Every snapshot stores the calculation version that made it (current: {E(str(run['calc_version']))}). If a
calculation is corrected, the version goes up and the change is described here.</li>
</ul></section>

<section id="limits" class="card m-wide"><h2 class="h2">Limits</h2>
<ul class="list">
<li>No direction: a flagged token can move up or down.</li>
<li>No timing beyond the 24 hour window the scorecard checks.</li>
<li>No size of move: the ratio compares sizes only.</li>
<li>No statement about any one trader's position or any exchange's liquidation rules.</li>
<li>Coverage is partial on both sides. Open interest covers three venues; depth covers the exchanges CoinGecko
reports plus Solana liquidity Jupiter can route.</li>
<li>The true ratio could be higher or lower than shown.</li>
<li>Summed depth describes the whole market. One trader cannot hit every venue at once, so the depth any single
order meets is smaller than the total shown.</li>
<li>Some small venues report books deeper than the largest exchanges, which is why the core ratio is shown too.</li>
<li>Depth is a snapshot, and market makers can add or pull orders quickly.</li>
<li>The stress example is an illustration with fixed assumptions, not a forecast.</li>
</ul>
<p class="disclaimer" id="disclaimer">{DISCLAIMER}</p></section>

<section id="sources" class="card m-side"><h2 class="h2">Sources</h2>
<ul class="srcs" id="attribution">
<li><b>CoinGecko</b>Open interest, funding, spot depth and trust scores.</li>
<li><b>Exchanges</b>Funding intervals, from their public APIs.</li>
<li><b>Jupiter</b>Solana depth from Jupiter quotes.</li>
<li><b>Solana Devnet</b>Records on Solana Devnet carry no financial value.</li>
<li><b>Credit</b>Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>.</li>
</ul></section>

<section id="verify" class="card m-full"><h2 class="h2">Verify yourself</h2>
<div class="vf" id="recompute" data-snap="/data/{E(snap_name)}">
<div class="vf-l">
{verify_rows}
<p><a class="btn" href="/data/{E(snap_name)}" download>Download snapshot <span class="mono">{E(snap_name)}</span></a></p>
<pre class="code"><code>python3 scripts/verify.py {E(snap_name)} --token SYMBOL</code></pre>
<div class="rc-ctl"><label class="field"><span class="field-l">Token</span><select class="select" id="rc-tok">{opts}</select></label>
<button type="button" class="btn btn-primary" id="rc-go">Recompute here</button></div>
</div>
<div class="vf-r">
<h3 class="mini-h">Result</h3>
<p class="small muted rc-hint">Pick a token and press Recompute here. The result shows here.</p>
<div class="rc-out" id="rc-out" aria-live="polite"></div>
<p class="small muted">Recomputed in your browser from the snapshot file: open interest summed over the perpetuals,
divided by the thinner of the summed up and down depth.</p>
</div></div></section>
</article></div>"""
