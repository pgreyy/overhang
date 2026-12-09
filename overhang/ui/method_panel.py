"""MethodPanel: how the number is made, coverage on both sides, what it does not claim, corrections."""
from ..levels import NO_DEPTH_USD, SEVERE, WATCH
from .fmt import DISCLAIMER, NAME, RISK_LABEL, TAGLINE, usd


def MethodPanel(stale_h, calc_version):
    return f"""<article class="method">
<h1>Method and limits</h1>
<p>{NAME} is {TAGLINE}. It compares two different quantities: perpetual futures open interest, and the spot
money needed to move the price 2%. A high ratio says the open interest is large next to the visible spot depth.
Tokens at Watch or above carry the label "{RISK_LABEL}": the claim is that a large move in either direction is
more likely than usual over the next 24 hours. It says nothing about direction or timing, and the hit rate shown
beside it says how often that has held so far. {DISCLAIMER}</p>
<section class="panel"><h2>Open interest</h2>
<p>CoinGecko's open interest in USD for each token's perpetuals on Binance, Bybit and Gate, counted on one side
(a long and its matching short count once), summed over the three. It is not split by direction and is not
exposure in one direction.</p></section>
<section class="panel"><h2>How depth is combined</h2>
<ol>
<li>For every spot ticker CoinGecko reports for the token, we take <code>cost_to_move_up_usd</code> and
<code>cost_to_move_down_usd</code>: the money to move that order book 2%.</li>
<li>We keep a ticker only if the venue is centralised (CoinGecko's own flag), the ticker is not marked stale or
anomalous, it reports depth, and its bid and ask spread is between 0 and 10%.</li>
<li>Kept tickers are summed per venue (all pairs on the venue) and then over all venues, separately for up and
down.</li>
<li>Solana depth is added per side: with Jupiter quotes we find the buy size (USDC into the token) and the sell
size (token into USDC) whose average price is 1% worse than a $20 trade. That is about a 2% move at the margin.
The buy size is added to the up side, the sell size to the down side.</li>
<li>The headline uses the thinner of the two sides: ratio = open interest / min(up, down).</li>
<li>The core ratio repeats this with only venues CoinGecko scores 9 or 10 for trust, plus Solana.</li>
</ol>
<p>Summing venues describes the whole market. One trader cannot hit every venue at once, and arbitrage between
venues takes time, so the depth any single order meets is smaller than the total shown.</p></section>
<section class="panel"><h2>Coverage is partial on both sides</h2>
<p>Open interest covers three venues; other venues also hold positions. Depth covers the exchanges CoinGecko
reports plus Solana liquidity Jupiter can route; some venues and hidden orders are missing, and some small venues
report books deeper than the largest exchanges. So the true ratio could be higher or lower than shown. Depth is a
snapshot, and market makers can add or pull orders quickly.</p></section>
<section class="panel"><h2>What it does not claim</h2>
<ul>
<li>No direction: a flagged token can move up or down.</li>
<li>No timing beyond the 24 hour window the scorecard checks.</li>
<li>No size of move: open interest and spot depth are different quantities, and the ratio compares their sizes only.</li>
<li>No statement about any one trader's position or any exchange's liquidation rules.</li>
</ul></section>
<section class="panel"><h2>Levels</h2>
<p>Watch at {WATCH:.0f}x and Severe at {SEVERE:.0f}x. These thresholds are provisional. Under {usd(NO_DEPTH_USD)} of
visible depth on the thinner side is shown as "no depth" and never flagged, because its ratio would only measure
missing data.</p></section>
<section class="panel"><h2>Runs, coverage and records</h2>
<p>A snapshot is taken every hour. Each run records its id, start and end time, success and failure counts for
every source, and coverage. A run is complete only if all three open interest sources, the coin list and the
trust scores loaded, spot tickers loaded for at least 95% of tokens and Jupiter answered for at least 90%.
Incomplete runs are saved and labelled but not used for the board or for records, and a token whose own data was
incomplete has its ratio hidden. If the last complete snapshot is more than {stale_h} hours old, every page shows a
stale banner.</p>
<p>When a token rises into Watch or Severe between two usable snapshots, a timestamped record goes to Solana
devnet as a memo (token, level, ratio, snapshot time). The same token and level is not recorded again within 24
hours. Re-entries and recoveries are shown on the site only. Each record keeps three times: when the data was
observed, when the crossing was calculated, and the block time it was confirmed.</p></section>
<section class="panel"><h2>Crowd lean</h2>
<p>Funding is what one side of a perpetual pays the other. Each exchange has a default (0.01% per 8 hours). We
convert every market to an 8 hour basis with its own payment interval, weight by open interest, and show Up when
the rate is above the default, Down when below, and None within 0.002%.</p></section>
<section class="panel"><h2>Corrections</h2>
<p>Saved snapshots and devnet records are never rewritten. Every snapshot stores the calculation version that
made it (current: {calc_version}). If we find an error in a calculation, we fix the code, raise the version, and
describe the change here; older snapshots keep their version so the difference stays visible.</p></section>
<section class="panel"><h2>Check it yourself</h2>
<p>Each token page has a "How this number was made" panel built from the saved snapshot. The source code includes
a verifier that recomputes every ratio, core ratio and level from a saved snapshot.</p></section>
<section class="panel"><h2>Sources</h2>
<p>Open interest, funding, spot depth and trust scores: CoinGecko. Funding intervals: the exchanges' public APIs.
Solana depth: Jupiter quote API.</p></section>
</article>"""
