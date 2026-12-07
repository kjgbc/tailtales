"""Tests for src/solana_memo.py -- no network, no signing, no keypair.

Run from the project root:
    python3 -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.solana_memo import (
    MAX_MEMO_BYTES,
    MEMO_PROGRAM_ID,
    build_memo_template,
    build_memo_text,
    is_base58,
    template_json,
    validate_template,
)

STORY = {
    "id": "biggest-mover-2026-12-07",
    "type": "biggest-mover",
    "headline": "MoonCat (MCAT) up +48.2% in 24h -- Solana's biggest long-tail mover",
    "bullets": ["24h change: +48.2% (7d: +61.0%)",
                "Price: $0.042000 | market cap: $12.00M",
                "24h volume: $30.00M"],
    "generated_date": "2026-12-07",
}


class TestMemoTemplate(unittest.TestCase):
    def test_structure(self):
        tpl = build_memo_template(STORY)
        self.assertEqual(tpl["network"], "solana-mainnet")
        self.assertEqual(tpl["story_id"], STORY["id"])
        self.assertEqual(tpl["fee_payer"], "YOUR_WALLET_ADDRESS")
        self.assertEqual(tpl["recent_blockhash"], "FETCH_AT_SIGNING_TIME")
        self.assertEqual(len(tpl["instructions"]), 1)
        ix = tpl["instructions"][0]
        self.assertEqual(ix["program"], "Memo")
        self.assertEqual(ix["program_id"], MEMO_PROGRAM_ID)
        self.assertEqual(ix["accounts"], [])

    def test_zero_sol(self):
        tpl = build_memo_template(STORY)
        self.assertEqual(tpl["lamports"], 0)
        self.assertEqual(tpl["sol_transferred"], 0)
        # No transfer instruction of any kind.
        for ix in tpl["instructions"]:
            self.assertNotEqual(ix["program"], "SystemProgram")
            self.assertNotIn("transfer", ix["program"].lower())

    def test_labelled_unsigned(self):
        tpl = build_memo_template(STORY)
        self.assertIn("UNSIGNED", tpl["label"])
        self.assertIn("UNSIGNED", tpl["warning"])
        self.assertIn("own wallet", tpl["warning"])

    def test_memo_size_limit(self):
        tpl = build_memo_template(STORY)
        memo = tpl["instructions"][0]["data"]
        self.assertLessEqual(len(memo.encode("utf-8")), MAX_MEMO_BYTES)
        self.assertEqual(tpl["memo_bytes"], len(memo.encode("utf-8")))
        self.assertEqual(tpl["memo_max_bytes"], MAX_MEMO_BYTES)

    def test_memo_contains_headline_and_figure(self):
        memo = build_memo_text(STORY)
        self.assertIn("MoonCat", memo)
        self.assertIn("+48.2%", memo)
        self.assertIn("2026-12-07", memo)

    def test_long_headline_truncated_to_limit(self):
        story = dict(STORY)
        story["headline"] = "X" * 2000
        memo = build_memo_text(story)
        self.assertLessEqual(len(memo.encode("utf-8")), MAX_MEMO_BYTES)
        # Truncation must not split a UTF-8 character.
        memo.encode("utf-8").decode("utf-8")

    def test_multibyte_truncation_safe(self):
        story = dict(STORY)
        story["headline"] = "代币" * 400  # 3 bytes per CJK char
        memo = build_memo_text(story)
        self.assertLessEqual(len(memo.encode("utf-8")), MAX_MEMO_BYTES)
        memo.encode("utf-8").decode("utf-8")

    def test_program_id_is_base58(self):
        self.assertTrue(is_base58(MEMO_PROGRAM_ID))
        self.assertFalse(is_base58("0OIl"))  # 0, O, I, l are not base58
        self.assertFalse(is_base58(""))

    def test_validate_template_passes(self):
        self.assertEqual(validate_template(build_memo_template(STORY)), [])

    def test_validate_template_catches_tampering(self):
        tpl = build_memo_template(STORY)
        tpl["lamports"] = 1000
        self.assertTrue(validate_template(tpl))
        tpl2 = build_memo_template(STORY)
        tpl2["instructions"][0]["data"] = "Y" * (MAX_MEMO_BYTES + 1)
        self.assertTrue(validate_template(tpl2))
        tpl3 = build_memo_template(STORY)
        tpl3["instructions"].append({"program": "SystemProgram",
                                     "program_id": "11111111111111111111111111111111",
                                     "data": "", "accounts": []})
        self.assertTrue(validate_template(tpl3))

    def test_template_is_json_serialisable_and_deterministic(self):
        tpl = build_memo_template(STORY)
        first = template_json(tpl)
        second = template_json(build_memo_template(STORY))
        self.assertEqual(first, second)
        json.loads(first)  # must parse

    def test_empty_story_still_valid(self):
        tpl = build_memo_template({})
        self.assertEqual(validate_template(tpl), [])
        self.assertEqual(tpl["lamports"], 0)


if __name__ == "__main__":
    unittest.main()
