# Overhang

**Overhang shows which Solana tokens carry far more perpetual futures open interest than their spot order books
can absorb, and keeps a timestamped record on Solana devnet each time a token crosses a warning level.**

Live: https://overhang.greyy.cc

Data provided by [CoinGecko](https://www.coingecko.com).

## Judge quick start

1. Open https://overhang.greyy.cc. The **Board** lists every tracked token, thinnest first: open interest, the
   spot money needed to move the price 2% on each side, the ratio between them, and a level chip (Watch or
   Severe). Tokens at Watch or above carry the label **"Elevated move risk (24h)"**.
2. Click any Severe token, for example FIGHT (https://overhang.greyy.cc/token/FIGHT/). The token page shows:
   - the ratio, open interest and depth, and the **"Elevated move risk (24h)"** box with the scorecard result;
   - "Why it moved" over the last 24 hours (open interest, depth, both or neither);
   - "Record": the devnet transaction with its observed, calculated and confirmed times;
   - the ratio history chart since the first hourly snapshot;
   - "Depth within 2%" per side, and the **Stress example** with its assumptions;
   - "How this number was made": every exchange and Jupiter figure that went into the ratio.
3. Click a record link. The Solana Explorer shows the memo `overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME`.
4. Open **Scorecard** for what happened after each warning, with the sample size, and **Method** for the full
   rules (also in [METHOD.md](METHOD.md)).
5. Verify the numbers yourself. The Method page links the latest complete snapshot for download and can
   recompute any token's ratio in your browser. With the downloaded file:

   ```sh
   python3 scripts/verify.py FILE.json.gz --token FIGHT
   ```

   `verify.py` recomputes open interest, both depth sides, the ratio, the core ratio and the level for every
   token from the raw inputs saved in the snapshot, prints saved against recomputed values, and exits with 1 if
   anything differs. To take your own snapshot instead, put a CoinGecko Pro key in `.env` and run
   `python3 -m overhang.collect` (about 30 minutes, Jupiter pacing).

Every page carries this disclaimer: *A fragility signal from partial data, not a forecast of direction or timing.
Not financial advice.* The label claims that a large move in either direction is more likely than usual over the
next 24 hours. It never claims a direction or a time.

![Board](docs/board.png)
![Token page](docs/token.png)
![Scorecard](docs/scorecard.png)

Screenshots of the board, a token page and the scorecard, taken on 2026-12-10.

## Who it is for

- **Traders on Solana tokens** who want to know when a token's leverage is large next to the spot liquidity that
  would absorb forced selling or buying.
- **Market makers and exchange risk teams** who list these perpetuals and want a cross-venue view of depth.
- **Researchers and journalists** who need a public, timestamped record of when a token was flagged, which can
  be checked later against what happened.

## Built during the hackathon

Built entirely during the hackathon, from 1 December 2026. The first commit is dated 8 December 2026, and the
first saved snapshot is from the same day.

## How CoinGecko API is used

All calls use the Pro API (`pro-api.coingecko.com/api/v3`), paced at 120 calls a minute or less. The key is read
from `.env` and never logged.

| Endpoint | What it feeds |
| --- | --- |
| `/coins/list?include_platform=true` | the token list: Solana mint address of each coin |
| `/coins/{id}` | main chain, categories (to skip stablecoins, wrapped, staked and tokenized assets), token decimals for Jupiter quotes |
| `/derivatives/exchanges/{id}?include_tickers=unexpired` for `binance_futures`, `bybit`, `gate_futures` | open interest (USD, one side), funding rate and index price per perpetual |
| `/coins/{id}/tickers?depth=true` | `cost_to_move_up_usd` and `cost_to_move_down_usd`: 2% depth on every spot market |
| `/exchanges/{id}` | the `centralized` flag, so DEX tickers are left out of centralised depth |
| `/exchanges` | trust scores, for the core ratio (trust 9 or 10 only) |

CoinGecko has no history of open interest, so Overhang keeps its own: one snapshot every hour.

**Run completeness rules.** Each run records a run id, start and end time, success and failure counts per source,
coverage and a skipped-run counter. A run is complete only if:

- all three open interest sources loaded (Binance, Bybit, Gate);
- the coin list and the trust scores loaded;
- spot tickers loaded for at least 95% of tokens;
- Jupiter answered for at least 90% of tokens.

Incomplete runs are saved and labelled, but never used for the board or for devnet records. A token whose own data
was incomplete has its ratio hidden.

## How Solana is used

- **Devnet memo stamps.** When a token rises into Watch or Severe between two usable hourly snapshots, Overhang
  sends a Memo program transaction on Solana devnet that writes `overhang|TOKEN|LEVEL|RATIO|SNAPSHOT_TIME`.
  Setting `OVERHANG_MEMO_OMIT_RATIO=1` leaves the ratio out. Each record keeps three times: when the data was
  observed, when the crossing was calculated, and the block time it was confirmed.
- **24-hour cooldown.** The same token and level is not stamped again within 24 hours. Re-entries inside that
  window and recoveries (a fall to a lower level) are shown on the site only.
- **Fail closed.** Nothing is stamped from an incomplete run.
- **Sender.** A small Node script with no packages ([overhang/memo.mjs](overhang/memo.mjs)) signs with ed25519
  from Node's own crypto module.
- **Solana depth.** The Jupiter quote API measures on-chain liquidity: for each token and direction, the trade
  size whose average price is 1% worse than a $20 trade, about a 2% move at the margin. That size is added to the
  matching side of the centralised depth.

## Claims and evidence

Evidence checked against the live site on 2026-12-10 (snapshot 10:05 UTC, run `dc8c0f45710b`, complete).

| Claim | Where in code or data | How to verify |
| --- | --- | --- |
| Ratio = one-sided open interest / thinner side of 2% depth | [overhang/collect.py](overhang/collect.py) writes `ratio`, `oi_usd`, `depth_up_usd`, `depth_down_usd` to each snapshot row | `verify.py`: "saved ratio" against "recomputed" |
| Open interest is CoinGecko's one-sided figure summed over Binance, Bybit and Gate | [overhang/collect.py](overhang/collect.py); `perps[].oi_usd` in each snapshot row | `verify.py` sums `perps[].oi_usd` and compares with `oi_usd` |
| Core ratio uses only trust 9 or 10 venues plus Solana | [overhang/collect.py](overhang/collect.py); `ratio_core` and `cex[venue].trust` in the snapshot | `verify.py`: "saved core" against "recomputed" |
| Levels: Watch 25x, Severe 100x (provisional) | `WATCH`, `SEVERE` in [overhang/levels.py](overhang/levels.py); live board reads "thresholds 25x and 100x, provisional" | `verify.py`: "saved level" against "recomputed" |
| Under $1,000 of depth on the thinner side is "no depth", never flagged | `NO_DEPTH_USD` in [overhang/levels.py](overhang/levels.py) | `verify.py` level column shows `no depth` |
| Incomplete runs are not used for the board or for stamps | `run_complete` in [overhang/levels.py](overhang/levels.py), fail-closed check in [overhang/warn.py](overhang/warn.py); `run.complete` in each snapshot and in `data/runs.log` | `verify.py` prints the snapshot's `complete` flag |
| "Elevated move risk (24h)" appears only at Watch or above | [overhang/ui/board.py](overhang/ui/board.py), [overhang/ui/token.py](overhang/ui/token.py), text in [overhang/ui/fmt.py](overhang/ui/fmt.py) | `verify.py` level for that token is `watch` or `severe` |
| Hit rate for flagged and unflagged tokens, with sample size; "not enough data yet" under 30 scored warnings | `hit_rates`, `MIN_SAMPLE`, `LARGE_MOVE` in [overhang/sitedata.py](overhang/sitedata.py); on 2026-12-10: 21 warnings recorded, 5 scored, flagged 0 of 5, unflagged 4 of 148 | Not covered by `verify.py`. Recompute from saved snapshots and `data/warnings.jsonl` |
| Each rise into Watch or Severe is stamped on devnet, once per 24 hours per token and level | [overhang/warn.py](overhang/warn.py), [overhang/memo.mjs](overhang/memo.mjs); `data/warnings.jsonl` | Explorer: BAN Severe 162.8x, snapshot 2026-12-09 08:25 UTC, [5XjiPPcA...](https://explorer.solana.com/tx/5XjiPPcArhTiqDwRc9j3HQHToQR76azqRabYyVekLvdCMPMx4CWhVcAFCA1FP1s4RNRXJTe8nFoHRikBHNRsHVFD?cluster=devnet); AVA Severe 101.3x, snapshot 2026-12-09 09:05 UTC, [3sV656oB...](https://explorer.solana.com/tx/3sV656oBjzzME8FUGYHDjJ3CNz5aSDJ2iQWTJ4E3nrHAv27qghTY3H7J2P1dwupgq1JvsuJEtxpbnru8THFJAua5?cluster=devnet) |
| Stale banner when the last complete snapshot is over 2 hours old | `STALE_H` in [overhang/sitedata.py](overhang/sitedata.py), [overhang/ui/shell.py](overhang/ui/shell.py), [site_static/app.js](site_static/app.js) | Not covered by `verify.py`. Compare the snapshot time on any page with the clock |
| Funding: OI-weighted rate per 8 hours (the snapshot also stores a lean against 0.01%, None within 0.002%) | `lean` in [overhang/collect.py](overhang/collect.py); `funding_8h_pct`, `lean` and `perps[].funding_8h_pct` in the snapshot | Not covered by `verify.py`. Recompute from `perps[].funding_8h_pct` |
| 66 tokens tracked | live board on 2026-12-10: "66 Solana tokens with perpetual futures on Binance, Bybit and Gate" | `verify.py` lists one line per token |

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
  S --> B["overhang/site.py<br/>overhang/view.py + overhang/ui"]
  WJ --> B
  B --> H["static HTML<br/>build/site"] --> SV["overhang/serve.py<br/>localhost"] --> T["Cloudflare tunnel<br/>overhang.greyy.cc"]
  S --> V["scripts/verify.py<br/>recompute ratios and levels"]
```

On the server a systemd timer runs collect, then warn, then site, at five past every hour
([deploy/systemd/](deploy/systemd/)). Snapshots and devnet records are never rewritten. The site's design
system is in [DESIGN.md](DESIGN.md).

## Limits

- **Provisional thresholds.** Watch at 25x and Severe at 100x were chosen by hand, not fitted to data, and
  may change as the scorecard grows.
- **Single-sided open interest.** A long and its matching short count once. Open interest is not split by
  direction and is not exposure in one direction, and it covers only Binance, Bybit and Gate.
- **Small scorecard sample.** On 2026-12-10, 5 of 21 warnings had a closed 24 hour window. The hit rate reads
  "not enough data yet" until 30 are scored.
- **Stale banner after 2 hours.** If the last complete snapshot is more than 2 hours old, every page says so.
- **Fail-closed runs.** An incomplete run is saved and labelled but never shown on the board or stamped, so a
  source outage shows as an older snapshot, not as a wrong number.
- **Different quantities.** Open interest and spot depth are different things. The ratio compares their sizes; it
  does not say a price will move, which way, or how far.
- **Partial depth.** Depth covers CoinGecko exchanges plus Jupiter; summed depth is market-wide, and one trader
  cannot hit every venue at once. Some small exchanges report very deep books, so the core ratio is shown too.
- **Stress example.** An illustration with fixed assumptions; it does not model exchange margin rules.
- Not financial advice.

Full rules: [METHOD.md](METHOD.md).

## Setup

Needs Python 3.10 or newer (standard library only) and Node 18 or newer (for devnet records).
[.env.example](.env.example) holds placeholders only, no real keys.

```sh
git clone https://github.com/pgreyy/overhang && cd overhang
cp .env.example .env          # then put your CoinGecko Pro key in .env
python3 -m overhang.collect   # one snapshot into data/snapshots (about 30 minutes, mostly Jupiter pacing)
python3 -m overhang.warn      # compare with the previous usable snapshot, stamp crossings on devnet
python3 -m overhang.site      # build the site into build/site
python3 -m overhang.serve 8790 build/site
python3 scripts/verify.py data/snapshots/YYYY/MM/DD/FILE.json.gz   # recompute every ratio and level
```

For devnet stamps, create a keypair (`solana-keygen new -o .local/devnet-stamper.json`) and fund it with devnet
SOL, or point `OVERHANG_STAMP_KEY` at another file. Without a key, warnings are kept and marked as not recorded.

Settings (environment variables): `OVERHANG_DATA` (data folder), `OVERHANG_STAMP_KEY` (devnet keypair),
`OVERHANG_MEMO_OMIT_RATIO` (1 to leave the ratio out of memos), `OVERHANG_SITE_URL` (public address for the
sitemap and share cards), `OVERHANG_WWW` (build into a fresh folder and switch this link to it),
`OVERHANG_SIMULATE_FAIL` (comma list of sources to fail, for testing, for example `cg_derivatives:gate`).

To run it on a server, [deploy/](deploy/) holds the scripts and systemd user units: an hourly collection that then
stamps and rebuilds, a daily data backup, the site on a localhost port, and a Cloudflare tunnel in front of it.

```sh
sudo sh deploy/setup-server.sh KEY.pub         # once, as root: creates the "overhang" user
sh deploy/install.sh overhang@SERVER           # from your computer: code, .env and the timers
```

## Attribution

Data provided by [CoinGecko](https://www.coingecko.com). Solana depth from the Jupiter quote API.

## License

[MIT](LICENSE).
