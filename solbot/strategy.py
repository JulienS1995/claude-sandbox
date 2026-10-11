"""Trend-following momentum strategy.

Entry: the token is in an uptrend on our own tick history (price > slow EMA and
fast EMA > slow EMA), has positive but not parabolic 1h momentum, above-average
volume and more buys than sells.

Exit: hard stop, trailing stop once in profit, take profit, trend break, or a
time stop for positions that go nowhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from solbot.config import StrategyConfig, TierConfig
from solbot.models import TokenSnapshot
from solbot.store import Position


def ema(values: list[float], n: int) -> float:
    if not values:
        raise ValueError("ema of empty series")
    k = 2.0 / (n + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


@dataclass
class Signal:
    mint: str
    ok: bool
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)


def entry_signal(snap: TokenSnapshot, prices: list[float], cfg: StrategyConfig) -> Signal:
    fails: list[str] = []
    if len(prices) < cfg.slow_ema:
        return Signal(snap.mint, False, reasons=[f"warming up ({len(prices)}/{cfg.slow_ema} ticks)"])

    fast, slow = ema(prices, cfg.fast_ema), ema(prices, cfg.slow_ema)
    price = prices[-1]
    if not (price > slow and fast > slow):
        fails.append("no uptrend")
    if snap.change_h1 < cfg.min_change_h1_pct:
        fails.append(f"1h change {snap.change_h1:+.1f}% < {cfg.min_change_h1_pct}%")
    if snap.change_h1 > cfg.max_change_h1_pct:
        fails.append(f"1h change {snap.change_h1:+.1f}% too hot")
    if snap.change_m5 > cfg.max_change_m5_pct:
        fails.append(f"5m spike {snap.change_m5:+.1f}%")

    avg_hourly = snap.volume_h24 / 24.0 if snap.volume_h24 > 0 else 0.0
    surge = snap.volume_h1 / avg_hourly if avg_hourly > 0 else 0.0
    if surge < cfg.min_volume_surge:
        fails.append(f"volume surge {surge:.2f}x < {cfg.min_volume_surge}x")

    ratio = snap.buys_h1 / max(1, snap.sells_h1)
    if ratio < cfg.min_buy_sell_ratio:
        fails.append(f"buy/sell {ratio:.2f} < {cfg.min_buy_sell_ratio}")

    if fails:
        return Signal(snap.mint, False, reasons=fails)

    # Rank qualifying tokens: trend strength + momentum + volume + order flow.
    trend_gap = (fast / slow - 1) * 100
    score = trend_gap + snap.change_h1 * 0.5 + min(surge, 5.0) + min(ratio, 3.0)
    return Signal(snap.mint, True, score=score,
                  reasons=[f"trend +{trend_gap:.2f}%", f"1h {snap.change_h1:+.1f}%",
                           f"vol {surge:.1f}x", f"b/s {ratio:.2f}"])


def exit_reason(pos: Position, price: float, prices: list[float], now: float,
                tier: TierConfig, cfg: StrategyConfig) -> str | None:
    gain_pct = (price / pos.entry_price - 1) * 100
    high = max(pos.high_price, price)
    held_hours = (now - pos.entry_ts) / 3600.0

    if gain_pct <= -tier.stop_loss_pct:
        return f"stop loss ({gain_pct:+.1f}%)"
    if gain_pct >= tier.take_profit_pct:
        return f"take profit ({gain_pct:+.1f}%)"
    if (high / pos.entry_price - 1) * 100 >= tier.trail_arm_pct:
        drop = (1 - price / high) * 100
        if drop >= tier.trail_pct:
            return f"trailing stop ({drop:.1f}% off high, {gain_pct:+.1f}%)"
    if held_hours * 60 >= cfg.min_hold_minutes and len(prices) >= cfg.slow_ema:
        if ema(prices, cfg.fast_ema) < ema(prices, cfg.slow_ema) and price < ema(prices, cfg.slow_ema):
            return f"trend break ({gain_pct:+.1f}%)"
    if held_hours >= tier.max_hold_hours and gain_pct < tier.time_stop_min_gain_pct:
        return f"time stop ({gain_pct:+.1f}% after {held_hours:.0f}h)"
    return None
