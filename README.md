# Overhang

Overhang is a cross-market leverage fragility monitor for Solana tokens. It divides perpetual futures open
interest (Binance, Bybit, Gate) by the spot money needed to move each token's price 2%, and keeps a timestamped
record on Solana devnet each time a token rises into a warning level.

**Live:** https://overhang.greyy.cc

Data provided by [CoinGecko](https://www.coingecko.com).

## Screenshots

<!-- Add 2 to 4 screenshots here, for example:
![Board](docs/board.png)
![Token page](docs/token.png)
![Scorecard](docs/scorecard.png)
-->

## What you see

- **Board:** every tracked token from the last complete snapshot: open interest, spot money to move the price 2%
  (thinner side), ratio, core ratio, crowd lean and level (Watch at 25x, Severe at 100x, both provisional).
- **Token page:** downside and upside depth shown separately, what changed over the last 24 hours (open interest,
  depth, both or neither), a "how this number was made" panel, an illustrative stress scenario with its
  assumptions, ratio history, and level changes with three timestamps each.
- **Scorecard:** for each warning, the ratio at the warning, the largest price move over the next 24 hours of
  hourly observations, the change in depth, the median move of unflagged tokens, misses (unflagged tokens that
  moved 20% or more) and the sample size.
- **Status:** every page shows the last complete snapshot time, and a stale banner when it is more than 2 hours old.

## How the CoinGecko API is used

All calls use the Pro API (`pro-api.coingecko.com/api/v3`), paced at 120 calls a minute or less.

| Endpoint | Used for |
| --- | --- |
| `/coins/list?include_platform=true` | Solana mint address of each coin |
| `/coins/{id}` | main chain, categories (to skip stablecoins, wrapped, staked and tokenized assets), token decimals |
| `/derivatives/exchanges/{id}?include_tickers=unexpired` for `binance_futures`, `bybit`, `gate_futures` | open interest (USD, one side), funding rate, spot index price per perpetual |
| `/coins/{id}/tickers?depth=true` | `cost_to_move_up_usd` and `cost_to_move_down_usd` (2% depth) on every spot market |
| `/exchanges/{id}` | the `centralized` flag, so DEX tickers are left out of centralised depth |
| `/exchanges` | trust scores, for the core ratio (trust 9 or 10 only) |

CoinGecko has no history of open interest, so Overhang keeps its own: one snapshot every hour.

## How Solana is used

- **Depth on Solana:** the Jupiter quote API measures on-chain liquidity. For each token and direction we find the
  trade size whose average price is 1% worse than a $20 trade, which is about a 2% move at the margin. Calls are
  paced to the keyless limit of one every 2 seconds.
- **Timestamped records on devnet:** when a token rises into Watch or Severe between two usable hourly snapshots,
  a Memo program transaction records `overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME`. The same token and level is not
  recorded again within 24 hours; re-entries and recoveries are shown on the site only. Setting
  `OVERHANG_MEMO_OMIT_RATIO=1` leaves the ratio out of the memo. Each record keeps the observed time, the
  calculated time and the confirmed block time. The sender is a small Node script with no packages
  (`overhang/memo.mjs`). Examples:
  - BAN, Severe at 162.8x:
    [5XjiPPcA...](https://explorer.solana.com/tx/5XjiPPcArhTiqDwRc9j3HQHToQR76azqRabYyVekLvdCMPMx4CWhVcAFCA1FP1s4RNRXJTe8nFoHRikBHNRsHVFD?cluster=devnet)
  - AVA, Severe at 101.3x:
    [3sV656oB...](https://explorer.solana.com/tx/3sV656oBjzzME8FUGYHDjJ3CNz5aSDJ2iQWTJ4E3nrHAv27qghTY3H7J2P1dwupgq1JvsuJEtxpbnru8THFJAua5?cluster=devnet)

## Method

- **Tokens:** coins whose main chain is Solana (plus RENDER, which has a Solana mint but is filed under Ethereum)
  with a perpetual on Binance, Bybit or Gate. Stablecoins, wrapped and bridged copies, liquid staking tokens and
  tokenized stocks or metals are skipped.
- **Open interest:** CoinGecko's figure, one side, summed over the three exchanges. It is not split by direction
  and is not exposure in one direction.
- **Depth, per side:** each spot ticker's 2% cost, kept only for centralised venues, not stale or anomalous, with
  a spread between 0 and 10%; summed over the pairs on each venue and then over venues. Jupiter's buy size is
  added to the up side and its sell size to the down side.
- **Ratio:** open interest divided by the thinner side. The core ratio uses only venues with CoinGecko trust 9 or
  10, plus Solana.
- **Levels:** Watch at 25x, Severe at 100x, provisional. Under $1,000 of visible depth is "no depth" and never
  flagged.
- **Crowd lean:** funding converted to an 8 hour basis with each exchange's own interval, weighted by open
  interest, against the default 0.01%: Up, Down, or None within 0.002%.
- **Runs:** each run records a run id, start and end time, success and failure counts per source, coverage and
  a skipped-run counter. A run is complete only if all three open interest sources, the coin list and trust scores
  loaded, spot tickers loaded for at least 95% of tokens and Jupiter answered for at least 90%. Incomplete runs are
  saved and labelled, never used for the board or for records.

## Limits

- **Open interest and spot depth are different quantities.** The ratio compares their sizes; it does not say a
  price will move or how far.
- **Coverage is partial on both sides.** Open interest covers three venues; depth covers CoinGecko exchanges plus
  Jupiter. The true ratio could be higher or lower than shown.
- **Summed depth is market-wide.** One trader cannot hit every venue at once.
- **Some small exchanges report very deep books.** The core ratio is shown next to the main one.
- **Thresholds are provisional,** and the scorecard sample is small.
- **The stress scenario is illustrative.** It does not model exchange margin rules.
- Not financial advice.

## Setup

Needs Python 3.10 or newer (standard library only) and Node 18 or newer (for devnet records).

```sh
git clone https://github.com/pgreyy/overhang && cd overhang
cp .env.example .env          # then put your CoinGecko Pro key in .env
python3 -m overhang.collect   # one snapshot into data/snapshots (about 30 minutes, mostly Jupiter pacing)
python3 -m overhang.warn      # compare with the previous usable snapshot, record crossings on devnet
python3 -m overhang.site      # build the site into build/site
python3 -m overhang.serve 8790 build/site
python3 scripts/verify.py data/snapshots/YYYY/MM/DD/FILE.json.gz   # recompute every ratio and level
```

For devnet records, create a keypair (`solana-keygen new -o .local/devnet-stamper.json`) and fund it with devnet
SOL, or point `OVERHANG_STAMP_KEY` at another file. Without a key, warnings are kept and marked as not recorded.

Settings (environment variables): `OVERHANG_DATA` (data folder), `OVERHANG_STAMP_KEY` (devnet keypair),
`OVERHANG_MEMO_OMIT_RATIO` (1 to leave the ratio out of memos), `OVERHANG_SITE_URL` (public address for the
sitemap and share cards), `OVERHANG_WWW` (build into a fresh folder and switch this link to it),
`OVERHANG_SIMULATE_FAIL` (comma list of sources to fail, for testing, for example `cg_derivatives:gate`).

### Running it on a server

`deploy/` holds the scripts and systemd user units: an hourly collection that then records and rebuilds, a daily
data backup, the site on a localhost port, and a Cloudflare tunnel in front of it.

```sh
sudo sh deploy/setup-server.sh KEY.pub         # once, as root: creates the "overhang" user
sh deploy/install.sh overhang@SERVER           # from your computer: code, .env and the timers
```

## Attribution

Data provided by [CoinGecko](https://www.coingecko.com). Solana depth from the Jupiter quote API.
