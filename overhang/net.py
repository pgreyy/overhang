"""HTTP GET with per-host pacing, retries and an optional on-disk cache. Standard library only."""
import gzip, hashlib, http.client, json, os, pathlib, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("OVERHANG_DATA") or ROOT / "data")
CACHE = DATA / "cache"
UA = "overhang-collector/0.1"
_last = {}


def get_json(url, params=None, headers=None, gap=0.5, ttl=0, tries=6):
    """GET url and return parsed JSON. gap: seconds between calls to the same host.
    ttl: seconds a cached copy stays valid (0 means always fetch). Errors return {"_error": code}."""
    q = urllib.parse.urlencode(params or {})
    full = url + ("?" + q if q else "")
    f = None
    if ttl:
        CACHE.mkdir(parents=True, exist_ok=True)
        f = CACHE / (hashlib.sha1(full.encode()).hexdigest()[:20] + ".json.gz")
        if f.exists() and time.time() - f.stat().st_mtime < ttl:
            return json.loads(gzip.decompress(f.read_bytes()))
    host = urllib.parse.urlparse(url).netloc
    for attempt in range(tries):
        wait = gap - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        req = urllib.request.Request(full, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            return {"_error": e.code}
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            # dropped connections, resets, timeouts and bad JSON are retried, then counted as a failure
            time.sleep(min(60, 5 * 2 ** attempt))
            continue
        if f:
            f.write_bytes(gzip.compress(json.dumps(data).encode()))
        return data
    return {"_error": "gave up"}
