"""Tests for src/stories.py -- fixed fixture, no network, deterministic.

Run from the project root:
    python3 -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.stories import generate_stories, stories_json

# Words that would indicate an invented news catalyst. Ledes must never
# contain them -- "why it moved" may only state what the data shows.
BANNED_CATALYST_WORDS = [
    "announced", "announcement", "partnership", "partnered", "listing",
    "listed", "launch", "launched", "rumor", "rumour", "news", "ceo",
    "upgrade", "mainnet", "airdrop", "etf", "whale", "bought the dip",
    "breaking", "exclusive", "insider", "sec approval", "binance",
    "coinbase", "hack", "exploit",
]

FIXTURE = {
    "fetched_at": "2026-12-07T09:00:00Z",
    "markets": [
        {"id": "solana", "symbol": "sol", "name": "Solana",
         "current_price": 120.5, "market_cap": 65_000_000_000,
         "total_volume": 2_000_000_000,
         "price_change_percentage_24h": 2.5,
         "price_change_percentage_7d_in_currency": 5.0},
        {"id": "mooncat", "symbol": "mcat", "name": "MoonCat",
         "current_price": 0.042, "market_cap": 12_000_000,
         "total_volume": 30_000_000,
         "price_change_percentage_24h": 48.2,
         "price_change_percentage_7d_in_currency": 61.0},
        {"id": "dustbit", "symbol": "dbt", "name": "DustBit",
         "current_price": 0.0011, "market_cap": 4_000_000,
         "total_volume": 500_000,
         "price_change_percentage_24h": -12.0,
         "price_change_percentage_7d_in_currency": -20.0},
        {"id": "quietcoin", "symbol": "qt", "name": "QuietCoin",
         "current_price": 1.25, "market_cap": 80_000_000,
         "total_volume": 800_000,
         "price_change_percentage_24h": 1.0,
         "price_change_percentage_7d_in_currency": 2.0},
    ],
    "market_charts": {
        "mooncat": {"prices": [[1765000000000 + i * 3600000, 0.02 + i * 0.001]
                               for i in range(48)]},
        "dustbit": {"prices": [[1765000000000 + i * 3600000, 0.001 + (i % 5) * 0.0002]
                               for i in range(48)]},
        "solana": {"prices": [[1765000000000 + i * 3600000, 115.0 + i * 0.1]
                              for i in range(48)]},
    },
    "coins_detail": {
        "mooncat": {"platforms": {"solana": "MCaT111111111111111111111111111111111111111"}},
        "solana": {"platforms": {"solana": "So11111111111111111111111111111111111111112"}},
    },
    "trending_pools": {
        "data": [
            {"attributes": {
                "name": "MCAT / SOL",
                "base_token_price_usd": "0.042",
                "volume_usd": {"h24": "1234567.89"},
                "reserve_in_usd": "890123.45",
                "pool_created_at": "2026-12-05T10:00:00Z",
                "price_change_percentage": {"h24": "48.2"}},
             "relationships": {"base_token": {"data": {"id": "solana_MCaT111111111111111111111111111111111111111"}}}},
        ]
    },
}


class TestStoryGeneration(unittest.TestCase):
    def setUp(self):
        self.stories = generate_stories(FIXTURE)

    def test_all_five_types_present(self):
        types = [s["type"] for s in self.stories]
        self.assertEqual(types, ["biggest-mover", "volume-surge",
                                 "new-pool-spotlight", "solana-pulse",
                                 "volatility-watch"])

    def test_biggest_mover_is_mooncat(self):
        story = self.stories[0]
        self.assertEqual(story["token"]["id"], "mooncat")
        self.assertIn("48.2%", story["headline"])
        self.assertIn("MoonCat", story["headline"])

    def test_volume_surge_ratio_is_real(self):
        # MoonCat: 30,000,000 / 12,000,000 = 2.5x -- the highest ratio.
        story = self.stories[1]
        self.assertEqual(story["token"]["id"], "mooncat")
        self.assertIn("2.5x", story["headline"])
        self.assertIn("2.50x", story["bullets"][0])

    def test_headline_and_lede_contain_real_numbers(self):
        for story in self.stories:
            text = story["headline"] + " " + story["lede"]
            self.assertRegex(text, r"\d", f"{story['type']} has no digits")
            self.assertEqual(len(story["bullets"]), 3)
            for bullet in story["bullets"]:
                self.assertRegex(bullet, r"\d", f"bullet without a number: {bullet}")

    def test_no_invented_catalyst_words(self):
        for story in self.stories:
            text = (story["headline"] + " " + story["lede"] + " "
                    + " ".join(story["bullets"])).lower()
            for word in BANNED_CATALYST_WORDS:
                self.assertNotIn(word, text,
                                 f"{story['type']} contains banned word {word!r}")

    def test_chart_data_present_where_source_exists(self):
        by_type = {s["type"]: s for s in self.stories}
        # mooncat / solana charts come from market_chart fixtures.
        self.assertGreater(len(by_type["biggest-mover"]["chart"]), 0)
        self.assertGreater(len(by_type["solana-pulse"]["chart"]), 0)
        self.assertGreater(len(by_type["volatility-watch"]["chart"]), 0)
        for point in by_type["biggest-mover"]["chart"]:
            self.assertIn("t", point)
            self.assertIn("p", point)
        # Pool spotlight has no price series source: empty chart is honest.
        self.assertEqual(by_type["new-pool-spotlight"]["chart"], [])

    def test_mint_and_solscan_link(self):
        by_type = {s["type"]: s for s in self.stories}
        mover = by_type["biggest-mover"]
        self.assertEqual(mover["mint"], "MCaT111111111111111111111111111111111111111")
        self.assertEqual(mover["solscan_url"],
                         "https://solscan.io/token/MCaT111111111111111111111111111111111111111")
        pool = by_type["new-pool-spotlight"]
        self.assertEqual(pool["mint"], "MCaT111111111111111111111111111111111111111")
        self.assertTrue(pool["solscan_url"].startswith("https://solscan.io/token/"))

    def test_mint_empty_when_unknown_never_invented(self):
        fixture = json.loads(json.dumps(FIXTURE))
        fixture["coins_detail"] = {}  # no detail -> no mint known
        stories = generate_stories(fixture)
        mover = stories[0]
        self.assertEqual(mover["mint"], "")
        self.assertEqual(mover["solscan_url"], "")

    def test_solana_pulse_counts(self):
        story = self.stories[3]
        # Gainers: SOL, MoonCat, QuietCoin (3); losers: DustBit (1).
        self.assertIn("3 of 4", story["headline"])
        self.assertIn("$65.00B", story["lede"])  # SOL market cap
        self.assertIn("3 gainers vs 1 losers", story["bullets"][1])

    def test_volatility_watch_range(self):
        story = self.stories[4]
        # MoonCat 0.020 -> 0.067 over 48 points = 235% range, widest.
        self.assertEqual(story["token"]["id"], "mooncat")
        self.assertIn("235.0%", story["headline"])

    def test_determinism_byte_identical(self):
        first = stories_json(generate_stories(FIXTURE))
        second = stories_json(generate_stories(FIXTURE))
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first), json.loads(second))

    def test_generated_date_from_snapshot(self):
        for story in self.stories:
            self.assertEqual(story["generated_date"], "2026-12-07")
            self.assertTrue(story["sources"])

    def test_empty_input(self):
        self.assertEqual(generate_stories({}), [])
        self.assertEqual(generate_stories(None), [])
        self.assertEqual(generate_stories({"fetched_at": "2026-12-07T00:00:00Z"}), [])

    def test_pool_figures_from_string_numerics(self):
        # GeckoTerminal returns numbers as strings; they must still render.
        pool = self.stories[2]
        self.assertIn("$1.23M", pool["headline"])  # 1,234,567.89 h24 volume
        self.assertIn("$1.23M", pool["bullets"][0])
        self.assertIn("$890.12K", pool["bullets"][0])  # liquidity
        self.assertIn("$0.042000", pool["bullets"][1])
        self.assertIn("+48.2%", pool["bullets"][1])

    def test_volume_surge_neutral_when_ratio_below_one(self):
        fixture = json.loads(json.dumps(FIXTURE))
        for row in fixture["markets"]:
            row["total_volume"] = 100_000  # all ratios < 1
        stories = generate_stories(fixture)
        surge = stories[1]
        self.assertNotIn("surge", surge["headline"].lower())
        self.assertNotIn("surge", surge["lede"].lower())
        self.assertIn("highest volume-to-market-cap ratio", surge["lede"])

    def test_geckoterminal_network_prefix_stripped_from_mint(self):
        # GeckoTerminal ids are "solana_<mint>"; the mint must not carry it.
        pool = self.stories[2]
        self.assertEqual(pool["mint"], "MCaT111111111111111111111111111111111111111")
        self.assertNotIn("solana_", pool["mint"])
        self.assertTrue(pool["solscan_url"].endswith(pool["mint"]))

    def test_markets_page2_reaches_long_tail(self):
        # Page 1 all >= $100M, page 2 holds the <$100M tail.
        fixture = json.loads(json.dumps(FIXTURE))
        fixture["markets"] = [dict(r, market_cap=500_000_000) for r in FIXTURE["markets"]]
        fixture["markets_page2"] = [
            {"id": "tinytoken", "symbol": "tiny", "name": "TinyToken",
             "current_price": 0.5, "market_cap": 9_000_000,
             "total_volume": 1_000_000,
             "price_change_percentage_24h": 99.0,
             "price_change_percentage_7d_in_currency": 120.0},
        ]
        stories = generate_stories(fixture)
        mover = stories[0]
        self.assertEqual(mover["type"], "biggest-mover")
        self.assertEqual(mover["token"]["id"], "tinytoken")
        self.assertIn("99.0%", mover["headline"])

    def test_missing_pools_still_builds_other_stories(self):
        fixture = json.loads(json.dumps(FIXTURE))
        del fixture["trending_pools"]
        stories = generate_stories(fixture)
        types = [s["type"] for s in stories]
        self.assertNotIn("new-pool-spotlight", types)
        self.assertEqual(len(stories), 4)


if __name__ == "__main__":
    unittest.main()


class FrontendPayloadTest(unittest.TestCase):
    """build_frontend_payload must include meta/briefing/archive so a
    rerun of generate.py never silently drops them (regression)."""

    def test_payload_has_meta_briefing_archive(self):
        from src.generate import build_frontend_payload
        stories = json.load(open(os.path.join(
            os.path.dirname(__file__), "..", "data",
            "stories-2026-12-07.json")))
        snap = {"fetched_at": "2026-12-07T01:28:00Z"}
        payload = build_frontend_payload(snap, stories)
        self.assertEqual(payload["meta"]["snapshot_date"], "2026-12-07")
        self.assertFalse(payload["meta"]["sample"])
        self.assertEqual(len(payload["briefing"]["highlights"]),
                         len(stories))
        self.assertEqual(len(payload["archive"]), len(stories))
        self.assertEqual(payload["stories"], stories)
        self.assertIn("SOL", payload["briefing"]["summary"])
