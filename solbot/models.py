from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TokenSnapshot:
    """Market state for one token, taken from its most liquid Solana pair."""

    mint: str
    symbol: str
    price_usd: float
    liquidity_usd: float
    volume_h1: float
    volume_h24: float
    change_m5: float
    change_h1: float
    change_h6: float
    change_h24: float
    buys_h1: int
    sells_h1: int
    pair_created_ms: Optional[int] = None
    fdv: Optional[float] = None
    pair_address: str = ""
    dex_id: str = ""

    def age_hours(self, now: float) -> Optional[float]:
        if not self.pair_created_ms:
            return None
        return max(0.0, (now - self.pair_created_ms / 1000.0) / 3600.0)


@dataclass
class Quote:
    in_mint: str
    out_mint: str
    in_amount: int
    out_amount: int
    price_impact_pct: float  # percent, e.g. 0.35 means 0.35%


@dataclass
class SafetyReport:
    mint: str
    ok: bool
    reasons: list[str] = field(default_factory=list)
    score: Optional[float] = None


@dataclass
class Fill:
    side: str  # "buy" | "sell"
    mint: str
    qty_raw: int
    usd: float  # USDC spent (buy) or received (sell), before network fee
    fee_usd: float  # network + priority fee
    price_impact_pct: float
    fill_price: float  # effective USD per whole token
