"""Offline synthetic Solana market implementing the same interfaces as the live
sources. Used for tests and for exercising the bot end to end without network
access. Its results say nothing about real profitability: prices are random
walks with trending regimes."""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from solbot import SOL_MINT, USDC_MINT
from solbot.models import Quote, SafetyReport, TokenSnapshot

SIM_START_TS = 1_767_225_600.0  # 2026-01-01 00:00 UTC
AMM_FEE = 0.0025


@dataclass
class SimToken:
    mint: str
    symbol: str
    price: float
    liquidity: float
    daily_vol: float  # stdev of daily returns
    hourly_volume: float
    decimals: int
    age_days: float
    fdv: float
    trending: bool = False
    unsafe: bool = False
    rug_at_step: int | None = None
    regime: float = 0.0
    prices: deque = field(default_factory=lambda: deque(maxlen=1441))
    volumes: deque = field(default_factory=lambda: deque(maxlen=1440))


def default_tokens() -> list[SimToken]:
    return [
        SimToken(SOL_MINT, "SOL", 150.0, 50_000_000, 0.04, 20_000_000, 9, 900, 7e10),
        SimToken("SimCore1111111111111111111111111111111111111", "ALPHA", 0.80, 8_000_000, 0.06, 400_000, 6, 600, 8e8),
        SimToken("SimCore2222222222222222222222222222222222222", "BETA", 2.50, 5_000_000, 0.07, 300_000, 6, 500, 5e8),
        SimToken("SimCore3333333333333333333333333333333333333", "GAMMA", 0.00002, 3_000_000, 0.09, 250_000, 5, 400, 2e9),
        SimToken("SimTrend111111111111111111111111111111111111", "HYPE", 0.05, 900_000, 0.15, 120_000, 6, 30, 5e7, trending=True),
        SimToken("SimTrend222222222222222222222222222222222222", "MOON", 0.003, 600_000, 0.18, 90_000, 6, 12, 3e7,
                 trending=True, rug_at_step=3000),
        SimToken("SimTrend333333333333333333333333333333333333", "SCAM", 0.01, 700_000, 0.20, 100_000, 6, 20, 1e7,
                 trending=True, unsafe=True),
        SimToken("SimTrend444444444444444444444444444444444444", "NEWB", 0.001, 400_000, 0.20, 80_000, 6, 2, 8e6,
                 trending=True),
    ]


class SimMarket:
    """Implements MarketData, Quoter and SafetyChecker."""

    def __init__(self, seed: int = 7, step_seconds: float = 60.0, tokens: list[SimToken] | None = None,
                 start_ts: float = SIM_START_TS):
        self.rng = random.Random(seed)
        self.step_seconds = step_seconds
        self.tokens = {t.mint: t for t in (tokens or default_tokens())}
        self.now = start_ts
        self.step_no = 0
        self.steps_per_hour = max(1, round(3600 / step_seconds))
        # Pre-fill a day of history so 1h/24h stats exist from the start.
        for _ in range(self.steps_per_hour * 24):
            self._move()

    @property
    def core_tokens(self) -> dict[str, str]:
        return {m: t.symbol for m, t in self.tokens.items() if not t.trending}

    def _move(self) -> None:
        dt_days = self.step_seconds / 86400
        for t in self.tokens.values():
            if self.rng.random() < self.step_seconds / (6 * 3600):  # regime changes every ~6h
                t.regime = self.rng.choice([-1.0, 0.0, 0.0, 1.0]) * t.daily_vol * 1.5
            sigma = t.daily_vol * math.sqrt(dt_days)
            ret = t.regime * dt_days + self.rng.gauss(0, sigma)
            t.price *= math.exp(ret)
            if t.rug_at_step is not None and self.step_no == t.rug_at_step:
                t.price *= 0.1
                t.liquidity *= 0.05
            base = t.hourly_volume / self.steps_per_hour
            activity = 1 + abs(ret) / max(sigma, 1e-12) * 0.5 + max(0.0, t.regime) / max(t.daily_vol, 1e-12)
            t.volumes.append(base * activity * self.rng.uniform(0.7, 1.3))
            t.prices.append(t.price)
        self.step_no += 1

    def advance(self) -> None:
        self._move()
        self.now += self.step_seconds

    def _change(self, t: SimToken, steps: int) -> float:
        if len(t.prices) <= steps:
            return 0.0
        return (t.prices[-1] / t.prices[-1 - steps] - 1) * 100

    def snapshot(self, t: SimToken) -> TokenSnapshot:
        h = self.steps_per_hour
        vol_h1 = sum(list(t.volumes)[-h:])
        vol_h24 = sum(t.volumes)
        change_h1 = self._change(t, h)
        buys = int(100 * max(0.2, 1 + change_h1 / 10) * self.rng.uniform(0.9, 1.1))
        return TokenSnapshot(
            mint=t.mint, symbol=t.symbol, price_usd=t.price, liquidity_usd=t.liquidity,
            volume_h1=vol_h1, volume_h24=vol_h24,
            change_m5=self._change(t, max(1, h // 12)), change_h1=change_h1,
            change_h6=self._change(t, h * 6), change_h24=self._change(t, h * 24),
            buys_h1=buys, sells_h1=100,
            pair_created_ms=int((self.now - t.age_days * 86400) * 1000), fdv=t.fdv,
        )

    # MarketData
    def snapshots(self, mints: Iterable[str]) -> dict[str, TokenSnapshot]:
        return {m: self.snapshot(self.tokens[m]) for m in mints if m in self.tokens}

    def discover(self) -> list[str]:
        return [m for m, t in self.tokens.items() if t.trending]

    # Quoter: constant-product AMM approximation, impact ~ 2 * trade / liquidity.
    def quote(self, in_mint: str, out_mint: str, amount_raw: int, slippage_bps: int) -> Quote | None:
        if in_mint == USDC_MINT and out_mint in self.tokens:
            t = self.tokens[out_mint]
            usd = amount_raw / 1e6
            impact = 2 * usd / t.liquidity
            out = usd * (1 - AMM_FEE) * (1 - impact) / t.price * 10 ** t.decimals
            return Quote(in_mint, out_mint, amount_raw, int(out), impact * 100)
        if out_mint == USDC_MINT and in_mint in self.tokens:
            t = self.tokens[in_mint]
            usd = amount_raw / 10 ** t.decimals * t.price
            impact = min(0.99, 2 * usd / t.liquidity)
            out = usd * (1 - AMM_FEE) * (1 - impact) * 1e6
            return Quote(in_mint, out_mint, amount_raw, int(out), impact * 100)
        return None

    def decimals(self, mints: Iterable[str]) -> dict[str, int]:
        return {m: self.tokens[m].decimals for m in mints if m in self.tokens}

    # SafetyChecker
    def check(self, mint: str) -> SafetyReport:
        t = self.tokens.get(mint)
        if t is None or t.unsafe:
            return SafetyReport(mint, False, ["danger: Mint authority still enabled"], 80.0)
        return SafetyReport(mint, True, [], 5.0)
