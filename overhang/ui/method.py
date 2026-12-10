"""Method: every rule, in plain sentences, with a sticky section list. Text follows METHOD.md."""
from ..levels import NO_DEPTH_USD, SEVERE, WATCH
from .fmt import DISCLAIMER, E, RISK_LABEL, ratio_txt, when

SECTIONS = [("formula", "Formula"), ("inputs", "Inputs"), ("levels", "Levels"), ("checks", "Data checks"),
            ("records", "Records"), ("verify", "Verify yourself"), ("limits", "Limits"), ("sources", "Sources")]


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
    return f"""<div class="title-row"><div><h1 class="h1">Method</h1>
<p class="lede">How the ratio is made, what is checked, and how to verify it.</p></div></div>
<div class="docs">
<nav class="toc" aria-label="Sections"><ul>{toc}</ul>
<label class="toc-sel"><span class="sr">Go to section</span><select class="select" id="toc-sel">{sel}</select></label></nav>
<article class="doc">
<section id="formula"><h2 class="h2">Formula</h2>
<p class="formula mono">ratio = open interest / thinner side depth within 2%</p>
<p>Open interest and spot depth are different quantities. A high ratio says the open interest is large next to the
visible spot depth. The thinner side is the smaller of the money needed to move the price 2% down and 2% up.</p>
<p>The core ratio repeats this with only venues CoinGecko scores 9 or 10 for trust, plus Solana.</p></section>

<section id="inputs"><h2 class="h2">Inputs</h2>
<p><b>Open interest.</b> CoinGecko's open interest in USD for each token's perpetuals on Binance, Bybit and Gate,
counted on one side (a long and its matching short count once), summed over the three. It is not split by
direction and is not exposure in one direction.</p>
<p><b>Spot depth.</b> For every spot ticker CoinGecko reports for the token, we take <code>cost_to_move_up_usd</code>
and <code>cost_to_move_down_usd</code>: the money to move that order book 2%. Kept tickers are summed per venue and
then over all venues, separately for up and down.</p>
<p><b>Solana depth.</b> With Jupiter quotes we find the buy size (USDC into the token) and the sell size (token into
USDC) whose average price is 1% worse than a $20 trade, about a 2% move at the margin. The buy size is added to the
up side, the sell size to the down side.</p>
<p><b>Funding.</b> Each market is converted to an 8 hour basis with its own payment interval and weighted by open
interest. The default is 0.01% per 8 hours.</p></section>

<section id="levels"><h2 class="h2">Levels</h2>
<table class="tbl tbl-s"><thead><tr><th scope="col">Level</th><th scope="col">Ratio</th></tr></thead><tbody>
<tr><td>Severe</td><td class="mono">{SEVERE:.0f}x or more</td></tr>
<tr><td>Watch</td><td class="mono">{WATCH:.0f}x or more</td></tr>
<tr><td>Normal</td><td class="mono">under {WATCH:.0f}x</td></tr>
<tr><td>No depth</td><td>thinner side under <span class="mono">${NO_DEPTH_USD:,.0f}</span>, never flagged</td></tr>
</tbody></table>
<p>These thresholds are provisional. Tokens at Watch or above carry the label "{RISK_LABEL}": the claim is that a
large move in either direction is more likely than usual over the next 24 hours. It says nothing about direction or
timing. The scorecard shows how often that has held, with the sample size, and says "Not enough data yet" until 30
warnings have been scored.</p></section>

<section id="checks"><h2 class="h2">Data checks</h2>
<p>A snapshot is taken every hour. A run counts as complete only if every check below passes. Incomplete runs are
saved and labelled, but not used for the board or for records, and a token whose own data was incomplete has its
ratio hidden.</p>
<table class="tbl tbl-s"><thead><tr><th scope="col">Check</th><th scope="col">Threshold</th></tr></thead><tbody>{crow}</tbody></table>
<p class="small muted">{latest}</p></section>

<section id="records"><h2 class="h2">Records</h2>
<p>When a token rises into Watch or Severe between two usable snapshots, a record goes to Solana devnet as a memo:
<code>overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME</code>. The same token and level is not recorded again within 24
hours. Re-entries inside that window and falls to a lower level are shown on the site only.</p>
<p>Each record keeps three times: when the data was observed, when the crossing was calculated, and the block time
it was confirmed. Until the block time is read back, the confirmed time shows as Pending.</p>
<p>Saved snapshots and records are never rewritten. Every snapshot stores the calculation version that made it
(current: {E(str(run['calc_version']))}). If a calculation is corrected, the version goes up and the change is described here.</p></section>

<section id="verify"><h2 class="h2">Verify yourself</h2>
<p>Download the latest complete snapshot and recompute every ratio, core ratio and level with the script in the
repository. It prints saved against recomputed values and exits with 1 if anything differs.</p>
<p><a class="btn" href="/data/{E(snap_name)}" download>Download snapshot <span class="mono">{E(snap_name)}</span></a></p>
<pre class="code"><code>python3 scripts/verify.py {E(snap_name)} --token SYMBOL</code></pre>
<div class="recompute" id="recompute" data-snap="/data/{E(snap_name)}">
<label class="field"><span class="field-l">Token</span><select class="select" id="rc-tok">{opts}</select></label>
<button type="button" class="btn btn-primary" id="rc-go">Recompute here</button>
<div class="rc-out" id="rc-out" aria-live="polite"></div>
<p class="small muted">Recomputed in your browser from the snapshot file: open interest summed over the perpetuals,
divided by the thinner of the summed up and down depth.</p>
</div></section>

<section id="limits"><h2 class="h2">Limits</h2>
<ul class="list">
<li>No direction: a flagged token can move up or down.</li>
<li>No timing beyond the 24 hour window the scorecard checks.</li>
<li>No size of move: the ratio compares sizes only.</li>
<li>No statement about any one trader's position or any exchange's liquidation rules.</li>
<li>Coverage is partial on both sides. Open interest covers three venues; depth covers the exchanges CoinGecko
reports plus Solana liquidity Jupiter can route. The true ratio could be higher or lower than shown.</li>
<li>Summed depth describes the whole market. One trader cannot hit every venue at once, so the depth any single
order meets is smaller than the total shown. Some small venues report books deeper than the largest exchanges,
which is why the core ratio is shown too.</li>
<li>Depth is a snapshot, and market makers can add or pull orders quickly.</li>
<li>The stress example is an illustration with fixed assumptions, not a forecast.</li>
</ul>
<p class="disclaimer" id="disclaimer">{DISCLAIMER}</p></section>

<section id="sources"><h2 class="h2">Sources</h2>
<p>Open interest, funding, spot depth and trust scores: CoinGecko. Funding intervals: the exchanges' public APIs.</p>
<div class="attr" id="attribution">
<p>Data provided by <a href="https://www.coingecko.com" rel="noopener">CoinGecko</a>.</p>
<p>Solana depth from Jupiter quotes.</p>
<p>Records on Solana Devnet carry no financial value.</p></div></section>
</article></div>"""
