"""Deterministic story engine for TailTales (stdlib only).

Builds 5 story types from a CoinGecko snapshot. Every figure comes from
the snapshot; nothing is invented. Ledes only state what the data shows --
never a news catalyst ("why it moved" = volume / price / liquidity facts).

Story types:
  1. biggest-mover      -- top 24h gainer in the Solana ecosystem, mcap < $100M
  2. volume-surge       -- 24h volume / market-cap ratio outlier
  3. new-pool-spotlight -- from GeckoTerminal trending pools (age + liquidity)
  4. solana-pulse       -- SOL price, ecosystem total mcap, gainers vs losers
  5. volatility-watch   -- largest 7d price range from market_chart data

Each story: id, type, headline, lede, bullets (3 real-number bullets),
chart (7d price points, may be [] when no chart source exists), token,
mint ("" when unknown -- never invented), solscan_url, sources,
generated_date.
"""

import json
from datetime import datetime

LONG_TAIL_MCAP_USD = 100_000_000
MAX_CHART_POINTS = 48
SOLSCAN_TOKEN_URL = "https://solscan.io/token/{}"


# ---------------------------------------------------------------- helpers
def _num(value, default=None):
    """Numeric value or None. GeckoTerminal returns numbers as strings,
    so numeric strings are coerced (e.g. "2673163.66" -> 2673163.66)."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return value if value == value else default  # NaN -> default
    if isinstance(value, str):
        try:
            parsed = float(value)
        except ValueError:
            return default
        return parsed if parsed == parsed else default
    return default


def _fmt_usd(value):
    """$1.23, $12.3K, $4.56M, $7.89B -- None-safe."""
    if value is None:
        return "n/a"
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1_000_000_000:
        return f"{sign}${v / 1e9:.2f}B"
    if v >= 1_000_000:
        return f"{sign}${v / 1e6:.2f}M"
    if v >= 1_000:
        return f"{sign}${v / 1e3:.2f}K"
    return f"{sign}${v:.2f}"


def _fmt_price(value):
    if value is None:
        return "n/a"
    if value >= 10:
        return f"${value:,.2f}"
    if value >= 1:
        return f"${value:.4f}"
    return f"${value:.6f}"


def _fmt_pct(value):
    if value is None:
        return "n/a"
    return f"{value:+.1f}%"


def _fmt_int(value):
    if value is None:
        return "n/a"
    return f"{int(value):,}"


def _date_of(snapshot):
    fetched = snapshot.get("fetched_at") or ""
    try:
        return datetime.fromisoformat(fetched.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return fetched[:10] if fetched else "unknown"


def _downsample(prices, limit=MAX_CHART_POINTS):
    """prices: [[ms, price], ...] -> [{"t": ms, "p": price}, ...], evenly sampled."""
    if not prices:
        return []
    if len(prices) <= limit:
        return [{"t": int(t), "p": float(p)} for t, p in prices]
    step = len(prices) / limit
    out = []
    for i in range(limit):
        t, p = prices[int(i * step)]
        out.append({"t": int(t), "p": float(p)})
    return out


def _solscan(mint):
    return SOLSCAN_TOKEN_URL.format(mint) if mint else ""


def _mint_from_detail(snapshot, coin_id):
    detail = (snapshot.get("coins_detail") or {}).get(coin_id) or {}
    platforms = detail.get("platforms") or {}
    mint = platforms.get("solana") or ""
    return mint if isinstance(mint, str) else ""


def _story_base(snapshot, story_id, story_type, token):
    return {
        "id": story_id,
        "type": story_type,
        "token": token,
        "mint": "",
        "solscan_url": "",
        "chart": [],
        "sources": [],
        "generated_date": _date_of(snapshot),
    }


def _all_markets(snapshot):
    """Page 1 + page 2 of /coins/markets (page 2 holds the <$100M tail)."""
    return ((snapshot.get("markets") or [])
            + (snapshot.get("markets_page2") or []))


def _long_tail(markets):
    out = []
    for row in markets or []:
        mcap = _num(row.get("market_cap"))
        if mcap is not None and mcap < LONG_TAIL_MCAP_USD:
            out.append(row)
    return out


def _strip_network_prefix(token_ref):
    """GeckoTerminal base_token ids are 'solana_<mint>'; mint is the part
    after the prefix. Plain mint addresses pass through unchanged."""
    if isinstance(token_ref, str) and token_ref.startswith("solana_"):
        return token_ref[len("solana_"):]
    return token_ref or ""


# ---------------------------------------------------------------- stories
def _biggest_mover(snapshot, date):
    markets = _long_tail(_all_markets(snapshot))
    ranked = [r for r in markets
              if _num(r.get("price_change_percentage_24h")) is not None]
    if not ranked:
        return None
    row = max(ranked, key=lambda r: r["price_change_percentage_24h"])
    coin_id = row.get("id", "")
    name, sym = row.get("name", "?"), (row.get("symbol") or "?").upper()
    chg24 = row["price_change_percentage_24h"]
    chg7 = _num(row.get("price_change_percentage_7d_in_currency"))
    price = _num(row.get("current_price"))
    mcap = _num(row.get("market_cap"))
    vol = _num(row.get("total_volume"))
    chart = _downsample((snapshot.get("market_charts") or {})
                        .get(coin_id, {}).get("prices") or [])
    story = _story_base(snapshot, f"biggest-mover-{date}", "biggest-mover",
                        {"id": coin_id, "name": name, "symbol": sym})
    story["headline"] = (f"{name} ({sym}) up {_fmt_pct(chg24)} in 24h -- "
                         f"Solana's biggest long-tail mover")
    lede = (f"{name} ({sym}) rose {_fmt_pct(chg24)} over the past 24 hours to "
            f"{_fmt_price(price)}, the largest one-day gain among Solana "
            f"ecosystem tokens with a market cap under $100M. "
            f"Its market cap now stands at {_fmt_usd(mcap)} on 24h trading "
            f"volume of {_fmt_usd(vol)}.")
    if chg7 is not None:
        lede += f" Over the past 7 days the token is {_fmt_pct(chg7)}."
    story["lede"] = lede
    story["bullets"] = [
        f"24h change: {_fmt_pct(chg24)} (7d: {_fmt_pct(chg7)})",
        f"Price: {_fmt_price(price)} | market cap: {_fmt_usd(mcap)}",
        f"24h volume: {_fmt_usd(vol)}",
    ]
    story["chart"] = chart
    story["mint"] = _mint_from_detail(snapshot, coin_id)
    story["solscan_url"] = _solscan(story["mint"])
    story["sources"] = [
        "CoinGecko /coins/markets?category=solana-ecosystem",
        f"CoinGecko /coins/{coin_id}/market_chart?days=7",
    ]
    if story["mint"]:
        story["sources"].append(f"CoinGecko /coins/{coin_id} (platforms.solana)")
    return story


def _volume_surge(snapshot, date):
    markets = _long_tail(_all_markets(snapshot))
    scored = []
    for row in markets:
        mcap = _num(row.get("market_cap"))
        vol = _num(row.get("total_volume"))
        if mcap and mcap > 0 and vol is not None:
            scored.append((vol / mcap, row))
    if not scored:
        return None
    ratio, row = max(scored, key=lambda item: item[0])
    coin_id = row.get("id", "")
    name, sym = row.get("name", "?"), (row.get("symbol") or "?").upper()
    chg24 = _num(row.get("price_change_percentage_24h"))
    price = _num(row.get("current_price"))
    mcap = _num(row.get("market_cap"))
    vol = _num(row.get("total_volume"))
    chart = _downsample((snapshot.get("market_charts") or {})
                        .get(coin_id, {}).get("prices") or [])
    story = _story_base(snapshot, f"volume-surge-{date}", "volume-surge",
                        {"id": coin_id, "name": name, "symbol": sym})
    if ratio >= 1.0:
        story["headline"] = (f"{name} ({sym}) traded {ratio:.1f}x its market cap "
                             f"in 24h -- volume surge")
        story["lede"] = (f"{name} ({sym}) recorded {_fmt_usd(vol)} of trading "
                         f"volume in the past 24 hours, equal to {ratio:.1f}x its "
                         f"{_fmt_usd(mcap)} market cap -- the highest "
                         f"volume-to-market-cap ratio among long-tail Solana "
                         f"tokens in this snapshot. Its price moved "
                         f"{_fmt_pct(chg24)} over the same period, to "
                         f"{_fmt_price(price)}.")
    else:
        # No long-tail token traded more than its market cap today: report
        # the highest ratio factually instead of claiming a surge.
        story["headline"] = (f"{name} ({sym}) leads the long tail on volume: "
                             f"{ratio:.2f}x its market cap in 24h")
        story["lede"] = (f"{name} ({sym}) recorded {_fmt_usd(vol)} of trading "
                         f"volume in the past 24 hours, equal to {ratio:.2f}x "
                         f"its {_fmt_usd(mcap)} market cap -- the highest "
                         f"volume-to-market-cap ratio among long-tail Solana "
                         f"tokens in this snapshot. No long-tail token traded "
                         f"more than its market cap today. Its price moved "
                         f"{_fmt_pct(chg24)} over the same period, to "
                         f"{_fmt_price(price)}.")
    story["bullets"] = [
        f"24h volume / market cap: {ratio:.2f}x",
        f"24h volume: {_fmt_usd(vol)} | market cap: {_fmt_usd(mcap)}",
        f"24h price change: {_fmt_pct(chg24)} | price: {_fmt_price(price)}",
    ]
    story["chart"] = chart
    story["mint"] = _mint_from_detail(snapshot, coin_id)
    story["solscan_url"] = _solscan(story["mint"])
    story["sources"] = [
        "CoinGecko /coins/markets?category=solana-ecosystem",
        f"CoinGecko /coins/{coin_id}/market_chart?days=7",
    ]
    if story["mint"]:
        story["sources"].append(f"CoinGecko /coins/{coin_id} (platforms.solana)")
    return story


def _new_pool_spotlight(snapshot, date):
    pools = ((snapshot.get("trending_pools") or {}).get("data") or [])
    if not pools:
        return None
    pool = pools[0]
    attrs = pool.get("attributes") or {}
    rels = (pool.get("relationships") or {}).get("base_token", {}).get("data") or {}
    mint = _strip_network_prefix(rels.get("id") or "")
    name = attrs.get("name") or "Unnamed pool"
    price = _num(attrs.get("base_token_price_usd"), None)
    try:
        price = float(price) if price is not None else None
    except (TypeError, ValueError):
        price = None
    vol24 = _num(attrs.get("volume_usd", {}).get("h24"))
    liq = _num(attrs.get("reserve_in_usd"))
    created = attrs.get("pool_created_at") or "unknown date"
    chg24 = _num((attrs.get("price_change_percentage") or {}).get("h24"))
    story = _story_base(snapshot, f"new-pool-spotlight-{date}",
                        "new-pool-spotlight",
                        {"id": mint, "name": name, "symbol": ""})
    story["headline"] = (f"Pool spotlight: {name} -- "
                         f"{_fmt_usd(vol24)} traded in 24h")
    story["lede"] = (f"The {name} pool is trending on GeckoTerminal with "
                     f"{_fmt_usd(vol24)} of 24h volume and "
                     f"{_fmt_usd(liq)} of liquidity in reserve. "
                     f"The pool was created on {created} and its base token "
                     f"is priced at {_fmt_price(price)} "
                     f"({_fmt_pct(chg24)} over 24h).")
    story["bullets"] = [
        f"24h volume: {_fmt_usd(vol24)} | liquidity: {_fmt_usd(liq)}",
        f"Base token price: {_fmt_price(price)} (24h: {_fmt_pct(chg24)})",
        f"Pool created: {created}",
    ]
    story["chart"] = []  # GeckoTerminal trending_pools carries no price series
    story["mint"] = mint
    story["solscan_url"] = _solscan(mint)
    story["sources"] = [
        "GeckoTerminal /networks/solana/trending_pools",
    ]
    return story


def _solana_pulse(snapshot, date):
    markets = _all_markets(snapshot)
    if not markets:
        return None
    sol = next((r for r in markets if r.get("id") == "solana"), None)
    total_mcap = sum(_num(r.get("market_cap")) or 0 for r in markets)
    gainers = sum(1 for r in markets
                  if (_num(r.get("price_change_percentage_24h")) or 0) > 0)
    losers = sum(1 for r in markets
                 if (_num(r.get("price_change_percentage_24h")) or 0) < 0)
    sol_price = _num(sol.get("current_price")) if sol else None
    sol_chg24 = _num(sol.get("price_change_percentage_24h")) if sol else None
    sol_chg7 = (_num(sol.get("price_change_percentage_7d_in_currency"))
                if sol else None)
    sol_mcap = _num(sol.get("market_cap")) if sol else None
    chart = _downsample((snapshot.get("market_charts") or {})
                        .get("solana", {}).get("prices") or [])
    story = _story_base(snapshot, f"solana-pulse-{date}", "solana-pulse",
                        {"id": "solana", "name": "Solana", "symbol": "SOL"})
    story["headline"] = (f"Solana pulse: SOL {_fmt_price(sol_price)} "
                         f"({_fmt_pct(sol_chg24)} 24h), {gainers} of "
                         f"{len(markets)} ecosystem tokens green")
    story["lede"] = (f"Solana (SOL) is trading at {_fmt_price(sol_price)}, "
                     f"{_fmt_pct(sol_chg24)} over the past 24 hours and "
                     f"{_fmt_pct(sol_chg7)} over 7 days, with a market cap "
                     f"of {_fmt_usd(sol_mcap)}. Across the top "
                     f"{len(markets)} Solana ecosystem tokens in this "
                     f"snapshot, {gainers} rose and {losers} fell in 24h, "
                     f"for a combined market cap of {_fmt_usd(total_mcap)}.")
    story["bullets"] = [
        f"SOL: {_fmt_price(sol_price)} (24h {_fmt_pct(sol_chg24)}, "
        f"7d {_fmt_pct(sol_chg7)})",
        f"Ecosystem movers: {gainers} gainers vs {losers} losers "
        f"(of {len(markets)} tokens)",
        f"Combined market cap of top {len(markets)}: {_fmt_usd(total_mcap)}",
    ]
    story["chart"] = chart
    story["mint"] = _mint_from_detail(snapshot, "solana")
    story["solscan_url"] = _solscan(story["mint"])
    story["sources"] = [
        "CoinGecko /coins/markets?category=solana-ecosystem",
        "CoinGecko /coins/solana/market_chart?days=7",
    ]
    if story["mint"]:
        story["sources"].append("CoinGecko /coins/solana (platforms.solana)")
    return story


def _volatility_watch(snapshot, date):
    charts = snapshot.get("market_charts") or {}
    markets = {r.get("id"): r for r in _all_markets(snapshot)}
    best = None
    for coin_id, chart in charts.items():
        prices = [p for _, p in (chart.get("prices") or []) if p]
        if len(prices) < 2:
            continue
        lo, hi = min(prices), max(prices)
        if lo <= 0:
            continue
        rng = (hi - lo) / lo * 100
        if best is None or rng > best[0]:
            best = (rng, coin_id, lo, hi)
    if best is None:
        return None
    rng, coin_id, lo, hi = best
    row = markets.get(coin_id) or {}
    name, sym = row.get("name", coin_id), (row.get("symbol") or "?").upper()
    chg7 = _num(row.get("price_change_percentage_7d_in_currency"))
    price = _num(row.get("current_price"))
    story = _story_base(snapshot, f"volatility-watch-{date}", "volatility-watch",
                        {"id": coin_id, "name": name, "symbol": sym})
    story["headline"] = (f"Volatility watch: {name} ({sym}) swung "
                         f"{rng:.1f}% between its 7d low and high")
    story["lede"] = (f"{name} ({sym}) had the widest 7-day price range of the "
                     f"tokens charted here, moving between a low of "
                     f"{_fmt_price(lo)} and a high of {_fmt_price(hi)} -- a "
                     f"{rng:.1f}% swing. It now trades at "
                     f"{_fmt_price(price)}, {_fmt_pct(chg7)} over 7 days. "
                     f"The range is a measure of past price movement only; "
                     f"it says nothing about where the price goes next.")
    story["bullets"] = [
        f"7d range: {_fmt_price(lo)} - {_fmt_price(hi)} ({rng:.1f}%)",
        f"Current price: {_fmt_price(price)} | 7d change: {_fmt_pct(chg7)}",
        f"Range computed from {len((charts.get(coin_id) or {}).get('prices') or [])} "
        f"hourly 7d price points",
    ]
    story["chart"] = _downsample((charts.get(coin_id) or {}).get("prices") or [])
    story["mint"] = _mint_from_detail(snapshot, coin_id)
    story["solscan_url"] = _solscan(story["mint"])
    story["sources"] = [
        f"CoinGecko /coins/{coin_id}/market_chart?days=7",
        "CoinGecko /coins/markets?category=solana-ecosystem",
    ]
    if story["mint"]:
        story["sources"].append(f"CoinGecko /coins/{coin_id} (platforms.solana)")
    return story


# ---------------------------------------------------------------- entry
def generate_stories(snapshot):
    """Deterministic: same snapshot -> same stories, same order."""
    if not isinstance(snapshot, dict) or not snapshot:
        return []
    date = _date_of(snapshot)
    builders = (_biggest_mover, _volume_surge, _new_pool_spotlight,
                _solana_pulse, _volatility_watch)
    stories = []
    for build in builders:
        try:
            story = build(snapshot, date)
        except (KeyError, TypeError, ValueError, AttributeError):
            story = None
        if story is not None:
            stories.append(story)
    return stories


def stories_json(stories):
    """Canonical serialisation (sorted keys) for byte-identical output."""
    return json.dumps(stories, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
