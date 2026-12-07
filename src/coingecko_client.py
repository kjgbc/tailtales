"""Keyless CoinGecko client for TailTales (stdlib only, $0 cost).

Endpoints (verified working keyless in the TailWatch PoC, see SPEC):
  - GET /ping
  - GET /coins/markets (category=solana-ecosystem, per_page=50)
  - GET /coins/{id}/market_chart (days=7)
  - GET /search/trending
  - GeckoTerminal GET /networks/solana/trending_pools
    (NO ?include=base_token -- that variant 401s)

Rate limits: keyless ~5 calls/min per IP. Every call is spaced >= 15 s
apart, 429 responses trigger exponential backoff (30 s, 60 s, 120 s).
All responses are cached as local JSON so a retry never re-hits the API
for data already fetched.

No API key is required. If COINGECKO_API_KEY is set in the environment it
is sent as the x-cg-demo-api-key header (demo key); it is never logged.
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
GECKOTERMINAL_BASE = "https://api.geckoterminal.com/api/v2"

MIN_INTERVAL_SECONDS = 15.0
BACKOFF_SECONDS = (30, 60, 120)
MAX_ATTEMPTS = 4  # 1 initial try + 3 backoff retries
DEFAULT_CACHE_TTL_SECONDS = 3600  # 1 hour; 0 = always fetch live


def _utcnow_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class CoinGeckoClient:
    """Minimal keyless client. stdlib only."""

    def __init__(self, cache_dir="data/cache", min_interval=MIN_INTERVAL_SECONDS,
                 cache_ttl=DEFAULT_CACHE_TTL_SECONDS, api_key=None):
        self.cache_dir = cache_dir
        self.min_interval = min_interval
        self.cache_ttl = cache_ttl
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY") or None
        self._last_call_at = 0.0
        os.makedirs(self.cache_dir, exist_ok=True)

    # -- cache -----------------------------------------------------------
    def _cache_path(self, url):
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return os.path.join(self.cache_dir, digest + ".json")

    def _cache_read(self, url):
        if self.cache_ttl <= 0:
            return None  # ttl 0 = always fetch live, never serve cache
        path = self._cache_path(url)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                record = json.load(fh)
        except (OSError, ValueError):
            return None
        if record.get("url") != url:
            return None
        age = time.time() - record.get("cached_at_epoch", 0)
        if age > self.cache_ttl:
            return None
        return record.get("data")

    def _cache_read_any(self, url):
        """Stale cache copy regardless of TTL -- 429 fallback only."""
        path = self._cache_path(url)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                record = json.load(fh)
        except (OSError, ValueError):
            return None
        return record.get("data") if record.get("url") == url else None

    def _cache_write(self, url, data):
        record = {
            "url": url,
            "cached_at": _utcnow_iso(),
            "cached_at_epoch": time.time(),
            "data": data,
        }
        try:
            with open(self._cache_path(url), "w", encoding="utf-8") as fh:
                json.dump(record, fh)
        except OSError:
            pass  # cache is best-effort; a failed write must not break a fetch

    # -- transport -------------------------------------------------------
    def _throttle(self):
        wait = self.min_interval - (time.time() - self._last_call_at)
        if wait > 0:
            time.sleep(wait)

    def _http_get(self, url):
        """One GET with 429 exponential backoff. Returns parsed JSON.

        On final failure, returns a stale cache copy if one exists,
        else re-raises.
        """
        headers = {
            "User-Agent": "TailTales/1.0 (CoinGecko Long Tail hackathon; keyless)",
            "Accept": "application/json",
        }
        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key
        last_error = None
        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            self._last_call_at = time.time()
            req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                self._cache_write(url, payload)
                return payload
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 429 and attempt < MAX_ATTEMPTS - 1:
                    wait = BACKOFF_SECONDS[attempt]
                    print(f"[coingecko] 429 on {url} -- backing off {wait}s "
                          f"(attempt {attempt + 1}/{MAX_ATTEMPTS})", flush=True)
                    time.sleep(wait)
                    continue
                raise
            except urllib.error.URLError as exc:
                last_error = exc
                if attempt < MAX_ATTEMPTS - 1:
                    wait = BACKOFF_SECONDS[attempt]
                    print(f"[coingecko] network error {exc} -- retry in {wait}s",
                          flush=True)
                    time.sleep(wait)
                    continue
                raise
        # All attempts exhausted: fall back to any stale cache copy.
        stale = self._cache_read_any(url)
        if stale is not None:
            print(f"[coingecko] using stale cache for {url} after {last_error}",
                  flush=True)
            return stale
        raise RuntimeError(f"GET {url} failed after {MAX_ATTEMPTS} attempts: "
                           f"{last_error}")

    def get(self, url):
        cached = self._cache_read(url)
        if cached is not None:
            return cached
        return self._http_get(url)

    # -- endpoints -------------------------------------------------------
    def ping(self):
        return self.get(COINGECKO_BASE + "/ping")

    def markets(self, per_page=50, page=1):
        url = (COINGECKO_BASE + "/coins/markets"
               "?vs_currency=usd&category=solana-ecosystem"
               "&order=market_cap_desc"
               f"&per_page={per_page}&page={page}"
               "&price_change_percentage=24h,7d&sparkline=true")
        return self.get(url)

    def market_chart(self, coin_id, days=7):
        url = (COINGECKO_BASE + f"/coins/{coin_id}/market_chart"
               f"?vs_currency=usd&days={days}")
        return self.get(url)

    def coin_detail(self, coin_id):
        """Full /coins/{id} -- used only to read platforms.solana (mint)."""
        url = (COINGECKO_BASE + f"/coins/{coin_id}"
               "?localization=false&tickers=false&market_data=false"
               "&community_data=false&developer_data=false&sparkline=false")
        return self.get(url)

    def trending(self):
        return self.get(COINGECKO_BASE + "/search/trending")

    def trending_pools(self):
        # NOTE: do NOT add ?include=base_token -- that variant returns 401.
        url = GECKOTERMINAL_BASE + "/networks/solana/trending_pools"
        return self.get(url)

    # -- combined snapshot ----------------------------------------------
    def fetch_all(self, chart_coin_ids=(), detail_coin_ids=()):
        """Fetch every endpoint once, sequentially, with throttling.

        Returns a snapshot dict ready to be written to data/snapshot-*.json.
        chart_coin_ids / detail_coin_ids are fetched after the main calls.
        """
        fetched_at = _utcnow_iso()
        snapshot = {
            "fetched_at": fetched_at,
            "source": "CoinGecko API (keyless) + GeckoTerminal",
            "attribution": "Data by CoinGecko API",
            "endpoints": {
                "ping": COINGECKO_BASE + "/ping",
                "markets": (COINGECKO_BASE + "/coins/markets"
                            "?vs_currency=usd&category=solana-ecosystem"
                            "&order=market_cap_desc&per_page=50&page=1"
                            "&price_change_percentage=24h,7d&sparkline=true"),
                "markets_page2": (COINGECKO_BASE + "/coins/markets"
                            "?vs_currency=usd&category=solana-ecosystem"
                            "&order=market_cap_desc&per_page=50&page=2"
                            "&price_change_percentage=24h,7d&sparkline=true"),
                "trending": COINGECKO_BASE + "/search/trending",
                "trending_pools": (GECKOTERMINAL_BASE
                                   + "/networks/solana/trending_pools"),
                "market_chart_template": (COINGECKO_BASE
                    + "/coins/{id}/market_chart?vs_currency=usd&days=7"),
            },
        }
        print("[fetch] ping ...", flush=True)
        snapshot["ping"] = self.ping()
        print("[fetch] markets (solana-ecosystem, 50) ...", flush=True)
        snapshot["markets"] = self.markets(per_page=50, page=1)
        # Page 2: the top 50 by market cap are ALL >= ~$237M, so the
        # <$100M long tail is only reached on page 2 (ranks 51-100).
        # Same endpoint, second page -- documented in snapshot["endpoints"].
        print("[fetch] markets page 2 (solana-ecosystem, 50) ...", flush=True)
        snapshot["markets_page2"] = self.markets(per_page=50, page=2)
        print("[fetch] trending ...", flush=True)
        snapshot["trending"] = self.trending()
        print("[fetch] trending pools (GeckoTerminal) ...", flush=True)
        snapshot["trending_pools"] = self.trending_pools()
        snapshot["market_charts"] = {}
        for coin_id in chart_coin_ids:
            print(f"[fetch] market_chart 7d: {coin_id} ...", flush=True)
            snapshot["market_charts"][coin_id] = self.market_chart(coin_id, days=7)
        snapshot["coins_detail"] = {}
        for coin_id in detail_coin_ids:
            print(f"[fetch] coin detail: {coin_id} ...", flush=True)
            snapshot["coins_detail"][coin_id] = self.coin_detail(coin_id)
        snapshot["fetch_completed_at"] = _utcnow_iso()
        return snapshot


if __name__ == "__main__":
    client = CoinGeckoClient(cache_ttl=0)  # live fetch, ignore fresh cache
    snap = client.fetch_all()
    print(json.dumps({k: (len(v) if isinstance(v, list) else v)
                      for k, v in snap.items() if k != "markets"}, indent=2)[:800])
    print("markets rows:", len(snap.get("markets", [])))
