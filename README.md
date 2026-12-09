# Overhang

Overhang compares the perpetual futures bets on Solana tokens (open interest on Binance, Bybit and Gate) with the
money needed to move each token's spot price 2%. When the bets are many times larger than the spot depth, the token
is flagged, and every warning is recorded on Solana devnet.

**Live:** https://overhang.greyy.cc

Data provided by [CoinGecko](https://www.coingecko.com).

## Screenshots

<!-- Add 2 to 4 screenshots here, for example:
![Board](docs/board.png)
![Token page with position check](docs/token.png)
![Scorecard](docs/scorecard.png)
-->

## What you see

- **Board:** every tracked token, thinnest first: bets (open interest), money to move the price 2% (smaller
  side), ratio, core ratio, crowd lean and level (Watch at 25x, Severe at 100x).
- **Token page:** ratio history from the hourly snapshots, the perpetual markets behind it, its warnings, and a
  position check: enter a size, leverage and direction to see what price move wipes the position out and how that
  compares with the visible depth.
- **Scorecard:** for each warning, the token's largest price move in the next 24 hours against the median move of
  tokens that were not flagged, with misses (unflagged tokens that moved 20% or more) listed.
- **Method:** what the ratio means and what it does not.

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

Open interest is taken as CoinGecko reports it, counted on one side. Gate's own `total_size` field counts both
sides: on the contracts we checked it was exactly twice the `position_size` field, which Gate documents as the
total long position.

CoinGecko has no history of open interest, so Overhang keeps its own: one snapshot every hour.

## How Solana is used

- **Depth on Solana:** the Jupiter quote API measures on-chain liquidity. For each token and direction we find the
  trade size whose average price is 1% worse than a $20 trade, which is about a 2% move at the margin. Calls are
  paced to the keyless limit of one every 2 seconds.
- **Warnings on devnet:** when a token crosses Watch or Severe between two hourly snapshots, a Memo program
  transaction records `overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME`. The sender is a small Node script with no
  packages (`overhang/memo.mjs`). Examples:
  - BAN, Severe at 162.8x:
    [5XjiPPcA...](https://explorer.solana.com/tx/5XjiPPcArhTiqDwRc9j3HQHToQR76azqRabYyVekLvdCMPMx4CWhVcAFCA1FP1s4RNRXJTe8nFoHRikBHNRsHVFD?cluster=devnet)
  - AVA, Severe at 101.3x:
    [3sV656oB...](https://explorer.solana.com/tx/3sV656oBjzzME8FUGYHDjJ3CNz5aSDJ2iQWTJ4E3nrHAv27qghTY3H7J2P1dwupgq1JvsuJEtxpbnru8THFJAua5?cluster=devnet)

## Method

- **Tokens:** coins whose main chain is Solana (plus RENDER, which has a Solana mint but is filed under Ethereum)
  with a perpetual on Binance, Bybit or Gate. Stablecoins, wrapped and bridged copies, liquid staking tokens and
  tokenized stocks or metals are skipped.
- **Bets:** open interest summed over the three exchanges.
- **Depth:** 2% depth from every centralised spot market CoinGecko reports, skipping tickers marked stale or
  anomalous and books with a negative spread or one over 10%, plus Solana depth from Jupiter.
- **Ratio:** bets divided by the thinner side (up or down). The core ratio does the same using only exchanges with
  CoinGecko trust 9 or 10, plus Solana.
- **Levels:** Watch at 25x, Severe at 100x. Under $1,000 of visible depth is shown as "no depth" and never
  flagged.
- **Crowd lean:** funding converted to an 8 hour basis with each exchange's own interval, weighted by open
  interest, against the default 0.01%: Up, Down, or None within 0.002%.

## Limits

- **The 2% depth is spot only.** Futures order books are not counted.
- **Thinness is an "at least" claim.** Bets are counted on three exchanges only, so total bets are at least what
  is shown. Depth is a snapshot, and market makers can add orders quickly.
- **Some small exchanges report very deep books.** The core ratio is shown next to the main one so the difference
  is visible.
- **The scorecard is young.** A warning needs 24 hours of hourly data before it is scored, and a handful of
  warnings says nothing about whether the method works.
- **Tokens close to a line can be warned again** each time they dip under it and come back.
- Not financial advice.

## Setup

Needs Python 3.10 or newer (standard library only) and Node 18 or newer (for devnet stamps).

```sh
git clone https://github.com/pgreyy/overhang && cd overhang
cp .env.example .env          # then put your CoinGecko Pro key in .env
python3 -m overhang.collect   # one snapshot into data/snapshots (about 30 minutes, mostly Jupiter pacing)
python3 -m overhang.warn      # compare the last two snapshots, stamp crossings on devnet
python3 -m overhang.site      # build the site into build/site
python3 -m overhang.serve 8790 build/site
```

For devnet stamps, create a keypair (`solana-keygen new -o .local/devnet-stamper.json`), fund it with devnet SOL,
or point `OVERHANG_STAMP_KEY` at another file. Without a key, warnings are kept and marked as not yet stamped.

Settings (environment variables): `OVERHANG_DATA` (data folder), `OVERHANG_STAMP_KEY` (devnet keypair),
`OVERHANG_SITE_URL` (public address for the sitemap and share cards), `OVERHANG_WWW` (build into a fresh folder and
switch this link to it).

### Running it on a server

`deploy/` holds the scripts and systemd user units: an hourly collection that then stamps and rebuilds, a daily
data backup, the site on a localhost port, and a Cloudflare tunnel in front of it.

```sh
sudo sh deploy/setup-server.sh KEY.pub         # once, as root: creates the "overhang" user
sh deploy/install.sh overhang@SERVER           # from your computer: code, .env and the timers
```

## Attribution

Data provided by [CoinGecko](https://www.coingecko.com). Solana depth from the Jupiter quote API.
