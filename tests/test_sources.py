import unittest

from solbot.sources.dexscreener import best_pairs, parse_pair
from solbot.sources.jupiter import parse_quote
from solbot.sources.rugcheck import parse_summary

JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"


def pair(liq, quote="SOL", chain="solana", mint=JUP, price="0.85"):
    return {
        "chainId": chain, "dexId": "raydium", "pairAddress": f"pair{liq}",
        "baseToken": {"address": mint, "name": "Jupiter", "symbol": "JUP"},
        "quoteToken": {"address": "x", "symbol": quote},
        "priceUsd": price,
        "txns": {"h1": {"buys": 120, "sells": 80}},
        "volume": {"h1": 50000, "h24": 900000},
        "priceChange": {"m5": 0.2, "h1": 2.5, "h6": -1, "h24": 4.1},
        "liquidity": {"usd": liq},
        "fdv": 1200000000,
        "pairCreatedAt": 1700000000000,
    }


class DexScreenerTest(unittest.TestCase):
    def test_parse_pair(self):
        s = parse_pair(pair(2_000_000))
        self.assertEqual(s.mint, JUP)
        self.assertAlmostEqual(s.price_usd, 0.85)
        self.assertEqual((s.buys_h1, s.sells_h1), (120, 80))
        self.assertEqual(s.volume_h24, 900000)
        self.assertEqual(s.change_h1, 2.5)
        self.assertAlmostEqual(s.age_hours(1700000000 + 7200), 2.0)

    def test_parse_pair_rejects_missing_price(self):
        self.assertIsNone(parse_pair(pair(1, price=None)))

    def test_best_pair_picks_most_liquid_accepted_quote(self):
        pairs = [pair(1_000_000), pair(5_000_000), pair(9_000_000, quote="BONK"),
                 pair(9_000_000, chain="ethereum")]
        best = best_pairs(pairs, {JUP})
        self.assertEqual(best[JUP].liquidity_usd, 5_000_000)

    def test_best_pair_ignores_unwanted(self):
        self.assertEqual(best_pairs([pair(1_000_000, mint="other")], {JUP}), {})


class JupiterTest(unittest.TestCase):
    def test_parse_quote(self):
        q = parse_quote({"inAmount": "20000000", "outAmount": "23456789", "priceImpactPct": "0.0012"},
                        "a", "b")
        self.assertEqual(q.out_amount, 23456789)
        self.assertAlmostEqual(q.price_impact_pct, 0.12)

    def test_parse_quote_bad(self):
        self.assertIsNone(parse_quote({"error": "no route"}, "a", "b"))


class RugCheckTest(unittest.TestCase):
    def test_danger_fails(self):
        r = parse_summary("m", {"score_normalised": 12, "risks": [
            {"name": "Freeze Authority still enabled", "level": "danger"},
            {"name": "Low liquidity", "level": "warn"}]}, max_score=30)
        self.assertFalse(r.ok)
        self.assertEqual(r.reasons, ["danger: Freeze Authority still enabled"])

    def test_high_score_fails(self):
        self.assertFalse(parse_summary("m", {"score_normalised": 55, "risks": []}, 30).ok)

    def test_clean_passes(self):
        self.assertTrue(parse_summary("m", {"score_normalised": 1, "risks": []}, 30).ok)


if __name__ == "__main__":
    unittest.main()
