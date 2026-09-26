import unittest

from solbot.config import Config
from solbot.models import TokenSnapshot
from solbot.risk import entry_block_reason, position_size
from solbot.store import Position
from solbot.strategy import ema, entry_signal, exit_reason

CFG = Config()


def snap(**kw):
    base = dict(mint="m", symbol="T", price_usd=1.0, liquidity_usd=2e6, volume_h1=80_000,
                volume_h24=1_200_000, change_m5=0.3, change_h1=3.0, change_h6=5.0, change_h24=8.0,
                buys_h1=150, sells_h1=100)
    base.update(kw)
    return TokenSnapshot(**base)


def rising(n=80, start=1.0, step=0.002):
    return [start * (1 + step) ** i for i in range(n)]


def position(entry=1.0, high=None, entry_ts=0.0):
    return Position(id=1, mint="m", symbol="T", tier="core", qty_raw=10_000_000, decimals=6,
                    cost_usd=10.0, entry_price=entry, entry_ts=entry_ts,
                    high_price=high or entry, last_price=entry)


class StrategyTest(unittest.TestCase):
    def test_ema_constant(self):
        self.assertAlmostEqual(ema([2.0] * 10, 5), 2.0)

    def test_warmup_blocks_entry(self):
        sig = entry_signal(snap(), rising(10), CFG.strategy)
        self.assertFalse(sig.ok)
        self.assertIn("warming up", sig.reasons[0])

    def test_uptrend_with_momentum_enters(self):
        sig = entry_signal(snap(), rising(), CFG.strategy)
        self.assertTrue(sig.ok, sig.reasons)
        self.assertGreater(sig.score, 0)

    def test_downtrend_rejected(self):
        self.assertFalse(entry_signal(snap(), rising(step=-0.002), CFG.strategy).ok)

    def test_parabolic_rejected(self):
        self.assertFalse(entry_signal(snap(change_h1=35.0), rising(), CFG.strategy).ok)

    def test_weak_volume_rejected(self):
        self.assertFalse(entry_signal(snap(volume_h1=10_000), rising(), CFG.strategy).ok)

    def test_stop_loss(self):
        r = exit_reason(position(), 0.92, rising(), 60, CFG.core, CFG.strategy)
        self.assertTrue(r.startswith("stop loss"))

    def test_take_profit(self):
        r = exit_reason(position(), 1.30, rising(), 60, CFG.core, CFG.strategy)
        self.assertTrue(r.startswith("take profit"))

    def test_trailing_stop_after_arming(self):
        # Up 10% (armed at 5%), now 8% off the high -> trailing exit even though still in profit.
        r = exit_reason(position(high=1.10), 1.012, rising(), 60, CFG.core, CFG.strategy)
        self.assertTrue(r.startswith("trailing stop"))

    def test_trailing_not_armed(self):
        self.assertIsNone(exit_reason(position(high=1.03), 0.97, rising(), 60, CFG.core, CFG.strategy))

    def test_trend_break_respects_min_hold(self):
        falling = rising(step=-0.002)
        pos = position(entry=falling[-1])
        self.assertIsNone(exit_reason(pos, falling[-1], falling, 60, CFG.core, CFG.strategy))
        r = exit_reason(pos, falling[-1], falling, 3 * 3600, CFG.core, CFG.strategy)
        self.assertTrue(r.startswith("trend break"))

    def test_time_stop(self):
        r = exit_reason(position(), 1.01, rising(), 73 * 3600, CFG.core, CFG.strategy)
        self.assertTrue(r.startswith("time stop"))


class RiskTest(unittest.TestCase):
    def test_size_limited_by_risk(self):
        # 2% risk / 7% stop = 28.6% of equity, under the 30% cap.
        self.assertAlmostEqual(position_size(100, 100, CFG.core, CFG.risk), 100 * 2 / 7)

    def test_size_limited_by_cap(self):
        self.assertAlmostEqual(position_size(100, 100, CFG.trending, CFG.risk), 15.0)

    def test_size_respects_cash_reserve_and_minimum(self):
        self.assertAlmostEqual(position_size(100, 25, CFG.core, CFG.risk), 15.0)
        self.assertEqual(position_size(100, 14, CFG.core, CFG.risk), 0.0)

    def test_blocks(self):
        r = CFG.risk
        self.assertIsNone(entry_block_reason(100, 100, 100, 0, r))
        self.assertIn("drawdown", entry_block_reason(74, 100, 74, 0, r))
        self.assertIn("daily", entry_block_reason(93, 100, 100, 0, r))
        self.assertIn("max positions", entry_block_reason(100, 100, 100, 4, r))


if __name__ == "__main__":
    unittest.main()
