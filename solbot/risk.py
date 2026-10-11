from __future__ import annotations

from solbot.config import RiskConfig, TierConfig


def position_size(equity: float, cash: float, tier: TierConfig, risk: RiskConfig) -> float:
    """USD to put into a new position.

    Sized so hitting the stop loses risk_per_trade_pct of equity, capped by the
    per-position limit and by cash left above the reserve. Returns 0 when the
    result is below the minimum trade size.
    """
    by_risk = equity * tier.risk_per_trade_pct / tier.stop_loss_pct
    by_cap = equity * tier.max_position_pct / 100.0
    spendable = cash - equity * risk.cash_reserve_pct / 100.0
    size = min(by_risk, by_cap, spendable)
    return size if size >= risk.min_trade_usd else 0.0


def entry_block_reason(equity: float, peak_equity: float, day_start_equity: float,
                       open_count: int, risk: RiskConfig) -> str | None:
    """Portfolio-level reasons to open nothing this cycle."""
    if peak_equity > 0 and (1 - equity / peak_equity) * 100 >= risk.max_drawdown_pct:
        return f"max drawdown {risk.max_drawdown_pct}% hit: trading halted"
    if day_start_equity > 0 and (1 - equity / day_start_equity) * 100 >= risk.daily_loss_limit_pct:
        return f"daily loss limit {risk.daily_loss_limit_pct}% hit"
    if open_count >= risk.max_positions:
        return "max positions open"
    return None
