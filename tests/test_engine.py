import os
import tempfile
import unittest

from solbot.config import Config, load_config
from solbot.engine import Engine
from solbot.report import render, render_scan, summary
from solbot.sim import SimMarket
from solbot.store import Store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_sim(days=3.0, seed=3):
    cfg = Config()
    market = SimMarket(seed=seed, step_seconds=cfg.poll_seconds)
    cfg.core_tokens = market.core_tokens
    store = Store(":memory:")
    engine = Engine(cfg, store, market, market, market, clock=lambda: market.now)
    for _ in range(int(days * 86400 / cfg.poll_seconds)):
        market.advance()
        engine.step()
    return cfg, market, store, engine


class EngineSimTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.market, cls.store, cls.engine = run_sim()

    def test_trades_happen(self):
        self.assertGreater(len(self.store.trades()), 0)

    def test_ledger_reconciles_cash(self):
        cash = self.cfg.paper.starting_cash_usd
        for t in self.store.trades():
            cash += -(t["usd"] + t["fee_usd"]) if t["side"] == "buy" else t["usd"] - t["fee_usd"]
        self.assertAlmostEqual(cash, self.engine.cash, places=6)

    def test_equity_snapshots_consistent(self):
        for row in self.store.equity_curve():
            self.assertGreaterEqual(row["cash"], 0)
            self.assertAlmostEqual(row["equity"], row["cash"] + row["positions_value"], places=9)

    def test_position_limits(self):
        self.assertLessEqual(len(self.store.open_positions()), self.cfg.risk.max_positions)

    def test_unsafe_and_young_tokens_never_traded(self):
        traded = {t["symbol"] for t in self.store.trades()}
        self.assertNotIn("SCAM", traded)  # fails the safety check
        self.assertNotIn("NEWB", traded)  # younger than min_age_hours

    def test_report_renders(self):
        text = render(self.store)
        self.assertIn("Bot return", text)
        self.assertIn("Hold SOL instead", text)
        self.assertIsNotNone(summary(self.store)["sol_hold_return_pct"])

    def test_scan_renders(self):
        text = render_scan(self.engine.scan())
        self.assertIn("SCAM", text)
        self.assertIn("FILTERED", text)


class EngineRestartTest(unittest.TestCase):
    def test_state_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "bot.db")
            cfg = Config()
            market = SimMarket(seed=5)
            cfg.core_tokens = market.core_tokens
            store = Store(db)
            engine = Engine(cfg, store, market, market, market, clock=lambda: market.now)
            for _ in range(1500):
                market.advance()
                engine.step()
            cash, open_ids = engine.cash, [p.id for p in store.open_positions()]
            store.close()

            store2 = Store(db)
            engine2 = Engine(cfg, store2, market, market, market, clock=lambda: market.now)
            self.assertAlmostEqual(engine2.cash, cash)
            self.assertEqual([p.id for p in store2.open_positions()], open_ids)
            market.advance()
            engine2.step()  # warm tick history is reused, no crash
            store2.close()


class ConfigTest(unittest.TestCase):
    def test_example_config_loads(self):
        cfg = load_config(os.path.join(ROOT, "config.example.toml"))
        self.assertEqual(cfg.paper.starting_cash_usd, 100.0)
        self.assertTrue(cfg.trending.require_safety)

    def _load(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as fh:
            fh.write(text)
        try:
            return load_config(fh.name)
        finally:
            os.unlink(fh.name)

    def test_live_mode_rejected(self):
        with self.assertRaises(ValueError):
            self._load('mode = "live"\n')

    def test_unknown_key_rejected(self):
        with self.assertRaises(ValueError):
            self._load("[risk]\nmax_postions = 3\n")


if __name__ == "__main__":
    unittest.main()
