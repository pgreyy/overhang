"""Solana on-chain depth from the Jupiter quote API (keyless tier: 0.5 requests per second).

For each direction we find the trade size, in USD, whose average price is 1% worse than a tiny
reference trade. For a straight-line order book that is roughly a 2% move in the marginal price,
so it lines up with the exchanges' "cost to move 2%" figure.
"""
import math
from .net import get_json

URL = "https://api.jup.ag/swap/v1/quote"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
GAP = 2.1          # seconds between calls, just under the keyless 0.5 per second
TINY_USD = 20.0
TARGET = 0.01      # 1% worse average price
MAX_USD = 50e6
calls = [0]


def _quote(inp, out, amount):
    calls[0] += 1
    d = get_json(URL, {"inputMint": inp, "outputMint": out, "amount": int(amount), "slippageBps": 50},
                 gap=GAP)
    if isinstance(d, dict) and d.get("_error") == 400:
        return 0  # "No routes found": the size is beyond the available liquidity
    if not isinstance(d, dict) or "outAmount" not in d:
        return None
    return int(d["outAmount"])


def _search(worse, start):
    """worse(usd) -> fractional price penalty or None. Returns USD size where penalty is about TARGET."""
    lo, lo_w = None, None
    hi, hi_w = None, None
    s = max(500.0, min(start, MAX_USD))
    w = worse(s)
    if w is None:
        return None
    if w < TARGET:
        lo, lo_w = s, w
        while True:
            s *= 4
            if s > MAX_USD:
                return MAX_USD  # deeper than we measure
            w = worse(s)
            if w is None:
                return None
            if w >= TARGET:
                hi, hi_w = s, w
                break
            lo, lo_w = s, w
    else:
        hi, hi_w = s, w
        while True:
            s /= 4
            if s < 50:
                return s
            w = worse(s)
            if w is None:
                return None
            if w < TARGET:
                lo, lo_w = s, w
                break
            hi, hi_w = s, w
    for _ in range(3):  # bisect in log space
        m = math.sqrt(lo * hi)
        w = worse(m)
        if w is None:
            break
        if w < TARGET:
            lo, lo_w = m, w
        else:
            hi, hi_w = m, w
    # interpolate between the bracket on penalty
    if hi_w == lo_w:
        return lo
    t = (TARGET - lo_w) / (hi_w - lo_w)
    return math.exp(math.log(lo) + t * (math.log(hi) - math.log(lo)))


def depth(mint, decimals, start_up=5000.0, start_down=5000.0):
    """Return {"up_usd", "down_usd", "ref_buy", "ref_sell", "calls"} or None if no route."""
    c0 = calls[0]
    scale = 10 ** decimals
    got = _quote(USDC, mint, TINY_USD * 1e6)
    if got == 0:
        return {"status": "no_route", "up_usd": None, "down_usd": None, "tiny_usd": TINY_USD,
                "target": TARGET, "calls": calls[0] - c0}
    if not got:
        return None
    p_buy = TINY_USD / (got / scale)          # USD per token, buying
    tiny_tok = TINY_USD / p_buy * scale
    got = _quote(mint, USDC, tiny_tok)
    if got == 0:
        return {"status": "no_route", "up_usd": None, "down_usd": None, "tiny_usd": TINY_USD,
                "target": TARGET, "calls": calls[0] - c0}
    if not got:
        return None
    p_sell = (got / 1e6) / (tiny_tok / scale)  # USD per token, selling

    def up(usd):
        o = _quote(USDC, mint, usd * 1e6)
        return None if o is None else 1.0 if o == 0 else (usd / (o / scale)) / p_buy - 1

    def down(usd):
        tok = usd / p_sell * scale
        o = _quote(mint, USDC, tok)
        return None if o is None else 1.0 if o == 0 else 1 - ((o / 1e6) / (tok / scale)) / p_sell

    u = _search(up, start_up)
    d = _search(down, start_down)
    return {"status": "ok" if u is not None and d is not None else "partial", "up_usd": u, "down_usd": d,
            "ref_buy": p_buy, "ref_sell": p_sell, "tiny_usd": TINY_USD, "target": TARGET, "calls": calls[0] - c0}
