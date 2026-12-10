# Overhang method and limits

This file states the same method as the live page at https://overhang.greyy.cc/method/. The page is built
from [overhang/ui/method.py](overhang/ui/method.py), and the thresholds come from
[overhang/levels.py](overhang/levels.py).

Overhang compares two different quantities: perpetual futures open interest, and the spot money needed to move the
price 2%. A high ratio says the open interest is large next to the visible spot depth.

## Levels (provisional)

| Level | Ratio | Constant |
| --- | --- | --- |
| Watch | 25x or more | `WATCH = 25.0` |
| Severe | 100x or more | `SEVERE = 100.0` |
| No depth | thinner side under $1,000 | `NO_DEPTH_USD = 1000.0` |

These thresholds are provisional. A token with under $1,000 of visible depth on the thinner side is shown as "no
depth" and never flagged, because its ratio would only measure missing data.

## The label and what it claims

Tokens at Watch or above carry the label **"Elevated move risk (24h)"**. The claim is that a large move in either
direction is more likely than usual over the next 24 hours. It says nothing about direction or timing.

Next to the label the site shows the scorecard hit rate: the share of 24 hour windows with a move of 20% or more,
in either direction, after flagged tokens and after unflagged tokens at the same snapshots, with the sample size.
Until 30 warnings have been scored it reads "not enough data yet".

Disclaimer, shown on every page: *A fragility signal from partial data, not a forecast of direction or timing. Not
financial advice.*

## Open interest

CoinGecko's open interest in USD for each token's perpetuals on Binance, Bybit and Gate, counted on one side (a
long and its matching short count once), summed over the three. It is not split by direction and is not exposure
in one direction.

## How depth is combined

1. For every spot ticker CoinGecko reports for the token, take `cost_to_move_up_usd` and `cost_to_move_down_usd`:
   the money to move that order book 2%.
2. Keep a ticker only if the venue is centralised (CoinGecko's own flag), the ticker is not marked stale or
   anomalous, it reports depth, and its bid and ask spread is between 0 and 10%.
3. Sum kept tickers per venue (all pairs on the venue) and then over all venues, separately for up and down.
4. Add Solana depth per side: with Jupiter quotes, find the buy size (USDC into the token) and the sell size (token
   into USDC) whose average price is 1% worse than a $20 trade. That is about a 2% move at the margin. The buy size
   is added to the up side, the sell size to the down side.
5. Ratio = open interest / min(up, down).
6. The core ratio repeats this with only venues CoinGecko scores 9 or 10 for trust, plus Solana.

Summing venues describes the whole market. One trader cannot hit every venue at once, and arbitrage between venues
takes time, so the depth any single order meets is smaller than the total shown.

## Coverage is partial on both sides

Open interest covers three venues; other venues also hold positions. Depth covers the exchanges CoinGecko reports
plus Solana liquidity Jupiter can route; some venues and hidden orders are missing, and some small venues report
books deeper than the largest exchanges. So the true ratio could be higher or lower than shown. Depth is a
snapshot, and market makers can add or pull orders quickly.

## What it does not claim

- No direction: a flagged token can move up or down.
- No timing beyond the 24 hour window the scorecard checks.
- No size of move: open interest and spot depth are different quantities, and the ratio compares their sizes only.
- No statement about any one trader's position or any exchange's liquidation rules.

## Runs, coverage and records

A snapshot is taken every hour. Each run records its id, start and end time, success and failure counts for every
source, and coverage. A run is complete only if all three open interest sources, the coin list and the trust
scores loaded, spot tickers loaded for at least 95% of tokens and Jupiter answered for at least 90%. Incomplete
runs are saved and labelled but not used for the board or for records, and a token whose own data was incomplete
has its ratio hidden. If the last complete snapshot is more than 2 hours old, every page shows a stale banner.

When a token rises into Watch or Severe between two usable snapshots, a timestamped record goes to Solana devnet
as a memo (token, level, ratio, snapshot time). The same token and level is not recorded again within 24 hours.
Re-entries and recoveries are shown on the site only. Each record keeps three times: when the data was observed,
when the crossing was calculated, and the block time it was confirmed.

## Funding

Funding is what one side of a perpetual pays the other. Each exchange has a default (0.01% per 8 hours). Every
market is converted to an 8 hour basis with its own payment interval and weighted by open interest. The site shows
that weighted rate per 8 hours. Each snapshot also stores a lean (Up above the default, Down below, None within
0.002%) for anyone reading the raw file.

## Corrections

Saved snapshots and devnet records are never rewritten. Every snapshot stores the calculation version that made it
(current: 2). If an error is found in a calculation, the code is fixed, the version is raised, and the change is
described here and on the method page; older snapshots keep their version so the difference stays visible.

## Check it yourself

Each token page has a "How this number was made" section built from the saved snapshot. The method page
links the latest complete snapshot for download and recomputes any token's ratio in the browser from that file.
[scripts/verify.py](scripts/verify.py) recomputes every ratio, core ratio and level from a saved snapshot and
exits with 1 if anything differs.

## Sources

Open interest, funding, spot depth and trust scores: CoinGecko. Funding intervals: the exchanges' public APIs.
Solana depth: Jupiter quote API.
