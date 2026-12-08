"""CoinGecko Pro calls. The key is read from .env in the project root and never logged."""
import os
from .net import ROOT, get_json

BASE = "https://pro-api.coingecko.com/api/v3"
DAY = 86400


def _key():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("COINGECKO_API_KEY="):
                return line.split("=", 1)[1].strip().strip("\"'")
    k = os.environ.get("COINGECKO_API_KEY")
    if not k:
        raise SystemExit("COINGECKO_API_KEY missing")
    return k


_HDR = {"x-cg-pro-api-key": _key()}


def get(path, params=None, ttl=0):
    # 0.5 s between calls is 120 a minute, well under the plan's 500.
    return get_json(BASE + path, params, headers=_HDR, gap=0.5, ttl=ttl)
