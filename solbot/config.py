from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

# Liquid, established Solana tokens. Symbols are checked against live data at
# runtime; a mismatch is logged so a wrong mint never trades silently.
DEFAULT_CORE_TOKENS: dict[str, str] = {
    "So11111111111111111111111111111111111111112": "SOL",
    "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN": "JUP",
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": "Bonk",
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm": "$WIF",
    "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R": "RAY",
    "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3": "PYTH",
    "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL": "JTO",
    "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE": "ORCA",
    "85VBFQZC9TZkfaptBWjvUw7YbZjy52A6mjtPGjstQAmQ": "W",
    "rndrizKT3MK1iimdxRdWabcF7Zg7AR5T4nud4EkHBof": "RENDER",
    "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr": "POPCAT",
}


@dataclass
class TierConfig:
    """Filters and exit rules for one token tier."""

    min_liquidity_usd: float
    min_volume_h24_usd: float
    min_age_hours: float
    max_position_pct: float  # of equity
    risk_per_trade_pct: float  # equity lost if the stop is hit
    stop_loss_pct: float
    trail_arm_pct: float  # gain at which the trailing stop activates
    trail_pct: float  # distance of the trailing stop from the high
    take_profit_pct: float
    max_hold_hours: float
    time_stop_min_gain_pct: float  # exit at max_hold_hours unless up at least this much
    min_fdv_usd: float = 0.0
    require_safety: bool = False


@dataclass
class StrategyConfig:
    fast_ema: int = 15  # in ticks (poll intervals)
    slow_ema: int = 60
    min_change_h1_pct: float = 1.5
    max_change_h1_pct: float = 20.0  # skip parabolic moves
    max_change_m5_pct: float = 6.0
    min_volume_surge: float = 1.3  # h1 volume vs average hourly volume over 24h
    min_buy_sell_ratio: float = 1.05
    max_price_impact_pct: float = 1.0
    min_hold_minutes: float = 120.0  # before a trend-break exit may fire


@dataclass
class RiskConfig:
    max_positions: int = 4
    cash_reserve_pct: float = 10.0
    min_trade_usd: float = 5.0
    daily_loss_limit_pct: float = 6.0  # stop new entries for the UTC day
    max_drawdown_pct: float = 25.0  # halt all new entries until reset
    reentry_cooldown_hours: float = 6.0


@dataclass
class PaperConfig:
    starting_cash_usd: float = 100.0
    slippage_bps: int = 100  # max slippage passed to the quote request
    extra_slippage_bps: int = 30  # haircut on top of the quote for execution drift
    network_fee_sol: float = 0.00005  # base + priority fee per swap


@dataclass
class DiscoveryConfig:
    enabled: bool = True
    interval_minutes: float = 15.0
    max_trending: int = 20
    candidate_ttl_hours: float = 24.0
    safety_ttl_hours: float = 6.0
    max_rugcheck_score: float = 30.0  # RugCheck score_normalised; higher is riskier


@dataclass
class Config:
    mode: str = "paper"
    poll_seconds: float = 60.0
    db_path: str = "data/solbot.db"
    log_path: str = "logs/solbot.log"
    core_tokens: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_CORE_TOKENS))
    core: TierConfig = field(
        default_factory=lambda: TierConfig(
            min_liquidity_usd=1_000_000,
            min_volume_h24_usd=1_000_000,
            min_age_hours=0,
            max_position_pct=30.0,
            risk_per_trade_pct=2.0,
            stop_loss_pct=7.0,
            trail_arm_pct=5.0,
            trail_pct=7.0,
            take_profit_pct=25.0,
            max_hold_hours=72.0,
            time_stop_min_gain_pct=2.0,
        )
    )
    trending: TierConfig = field(
        default_factory=lambda: TierConfig(
            min_liquidity_usd=250_000,
            min_volume_h24_usd=500_000,
            min_age_hours=168,
            max_position_pct=15.0,
            risk_per_trade_pct=1.5,
            stop_loss_pct=10.0,
            trail_arm_pct=8.0,
            trail_pct=10.0,
            take_profit_pct=40.0,
            max_hold_hours=48.0,
            time_stop_min_gain_pct=3.0,
            min_fdv_usd=5_000_000,
            require_safety=True,
        )
    )
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    paper: PaperConfig = field(default_factory=PaperConfig)
    discovery: DiscoveryConfig = field(default_factory=DiscoveryConfig)


def _merge(obj: Any, data: dict[str, Any], path: str = "") -> None:
    known = {f.name: f for f in fields(obj)}
    for key, value in data.items():
        if key not in known:
            raise ValueError(f"unknown config key: {path}{key}")
        current = getattr(obj, key)
        if is_dataclass(current):
            if not isinstance(value, dict):
                raise ValueError(f"config section {path}{key} must be a table")
            _merge(current, value, f"{path}{key}.")
        else:
            setattr(obj, key, value)


def load_config(path: str | Path | None) -> Config:
    cfg = Config()
    if path is not None:
        with open(path, "rb") as fh:
            _merge(cfg, tomllib.load(fh))
    if cfg.mode != "paper":
        raise ValueError(
            f"mode={cfg.mode!r} is not supported yet: only 'paper' is implemented. "
            "Live trading will be added once paper results justify it."
        )
    if cfg.strategy.fast_ema >= cfg.strategy.slow_ema:
        raise ValueError("strategy.fast_ema must be smaller than strategy.slow_ema")
    return cfg
