# Overhang

Overhang is a cross-market leverage fragility monitor for Solana tokens. It divides perpetual futures open
interest (Binance, Bybit, Gate) by the spot money needed to move each token's price 2%, and keeps a timestamped
record on Solana devnet each time a token rises into a warning level.

**Live:** https://overhang.greyy.cc

Data provided by [CoinGecko](https://www.coingecko.com).

## The label: "Elevated move risk (24h)"

Tokens at Watch (25x) or above carry the label **"Elevated move risk (24h)"**. It claims that a large move in either
direction is more likely than usual over the next 24 hours. It never claims a direction, a fall, or a time. Next to
it the site shows the scorecard hit rate for flagged and unflagged tokens with the sample size, and "not enough
data yet" until 30 warnings have been scored.

Every page carries this disclaimer:

> A fragility signal from partial data, not a forecast of direction or timing. Not financial advice.

The full method and the provisional thresholds are in [METHOD.md](METHOD.md), the same text as the live
[method page](https://overhang.greyy.cc/method.html). The site's design system (tokens, components, states) is in
[DESIGN.md](DESIGN.md).

## Screenshots

Board, token page and scorecard, taken from the live site on 2026-12-10.

![Board](docs/board.png)
![Token page](docs/token.png)
![Scorecard](docs/scorecard.png)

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

## Architecture

```mermaid
flowchart LR
  CG["CoinGecko Pro API<br/>open interest, funding,<br/>spot depth, trust"] --> C
  EX["Exchange APIs<br/>funding intervals"] --> C
  J["Jupiter quote API<br/>Solana depth"] --> C
  C["overhang/collect.py<br/>hourly run"] --> S[("data/snapshots<br/>one gzip JSON per hour<br/>+ runs.log")]
  S --> W["overhang/warn.py<br/>level crossings"]
  W --> M["overhang/memo.mjs"] --> D["Solana devnet<br/>Memo program"]
  W --> WJ[("data/warnings.jsonl")]
  S --> B["overhang/site.py<br/>+ overhang/ui units"]
  WJ --> B
  B --> H["static HTML<br/>build/site"] --> SV["overhang/serve.py<br/>localhost"] --> T["Cloudflare tunnel<br/>overhang.greyy.cc"]
  S --> V["scripts/verify.py<br/>recompute ratios and levels"]
```

On the server a systemd timer runs collect, then warn, then site, at five past every hour
([deploy/systemd/](deploy/systemd/)). Snapshots and records are never rewritten.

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

Short version below; the full text is in [METHOD.md](METHOD.md).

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

## Claims and how to check them

[scripts/verify.py](scripts/verify.py) reads one saved snapshot, recomputes open interest, both depth sides, the
ratio, the core ratio and the level for every token from the raw saved inputs, and prints saved against recomputed
values. It exits with 0 when everything matches and 1 when anything differs.

```sh
python3 scripts/verify.py data/snapshots/YYYY/MM/DD/FILE.json.gz            # every token
python3 scripts/verify.py data/snapshots/YYYY/MM/DD/FILE.json.gz --token ARX
```

| Claim | Where it is made (code) and shown (data, site) | How to verify |
| --- | --- | --- |
| Ratio = one-sided open interest / thinner side of 2% depth | [overhang/collect.py](overhang/collect.py) writes `ratio`, `oi_usd`, `depth_up_usd`, `depth_down_usd` to each snapshot row; board and token page | `verify.py`: "saved ratio" vs "recomputed" |
| Open interest is CoinGecko's one-sided figure summed over Binance, Bybit and Gate | [overhang/collect.py](overhang/collect.py); `perps` list in each snapshot row; token page "How this number was made" | `verify.py` sums `perps[].oi_usd` and compares with `oi_usd` |
| Core ratio uses only trust 9 or 10 venues plus Solana | [overhang/collect.py](overhang/collect.py); `ratio_core` and `cex[venue].trust` in the snapshot; board and token page | `verify.py`: "saved core" vs "recomputed" |
| Levels: Watch 25x, Severe 100x (provisional) | `WATCH`, `SEVERE` in [overhang/levels.py](overhang/levels.py); level chip on board and token page; [METHOD.md](METHOD.md) | `verify.py`: "saved level" vs "recomputed" |
| Under $1,000 of depth is "no depth" and never flagged | `NO_DEPTH_USD` in [overhang/levels.py](overhang/levels.py); "No depth" chip | `verify.py` level column shows `no depth` |
| Incomplete runs are not used for the board or for records | `run_complete` in [overhang/levels.py](overhang/levels.py), fail-closed check in [overhang/warn.py](overhang/warn.py); `run.complete` in each snapshot and `complete` or `INCOMPLETE` in `data/runs.log` | `verify.py` prints the snapshot's `complete` flag; compare with the snapshot time on the board |
| "Elevated move risk (24h)" appears only at Watch or above | [overhang/ui/board.py](overhang/ui/board.py), [overhang/ui/token_header.py](overhang/ui/token_header.py), label text in [overhang/ui/fmt.py](overhang/ui/fmt.py) | `verify.py` level for the token is `watch` or `severe` |
| Hit rate for flagged vs unflagged tokens, with sample size; "not enough data yet" under 30 | `hit_rates`, `MIN_SAMPLE`, `LARGE_MOVE` in [overhang/sitedata.py](overhang/sitedata.py); `hit_text` in [overhang/site.py](overhang/site.py); scorecard page and token pages | Not covered by `verify.py`. Recompute from the saved snapshots and `data/warnings.jsonl` |
| Each rise into Watch or Severe is recorded on Solana devnet, once per 24 hours per token and level | [overhang/warn.py](overhang/warn.py), [overhang/memo.mjs](overhang/memo.mjs); `data/warnings.jsonl`; token page "Level changes" with explorer links | Open the transaction on the devnet explorer, read the memo, then run `verify.py FILE --token SYM` on the snapshot named in the memo |
| Stale banner when the last complete snapshot is over 2 hours old | `STALE_H` in [overhang/sitedata.py](overhang/sitedata.py), [overhang/ui/stale_banner.py](overhang/ui/stale_banner.py); every page | Not covered by `verify.py`. Compare the page's snapshot time with the clock |
| Crowd lean: OI-weighted funding per 8 hours against 0.01%, None within 0.002% | `lean` in [overhang/collect.py](overhang/collect.py); `lean` and per-perp funding in the snapshot; board and token page | Not covered by `verify.py`. Recompute from the `perps` funding fields in the snapshot |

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
