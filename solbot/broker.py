"""Order execution. PaperBroker fills at real Jupiter quote amounts (so AMM fees
and price impact are included), then applies an extra slippage haircut and the
network fee. No transaction is ever signed or sent."""

from __future__ import annotations

import logging

from solbot import USDC_DECIMALS, USDC_MINT
from solbot.config import PaperConfig
from solbot.models import Fill
from solbot.sources import Quoter

log = logging.getLogger(__name__)


class PaperBroker:
    mode = "paper"

    def __init__(self, quoter: Quoter, cfg: PaperConfig, max_price_impact_pct: float):
        self.quoter = quoter
        self.cfg = cfg
        self.max_price_impact_pct = max_price_impact_pct

    def _haircut(self, raw: int) -> int:
        return int(raw * (1 - self.cfg.extra_slippage_bps / 10_000))

    def network_fee_usd(self, sol_price: float) -> float:
        return self.cfg.network_fee_sol * sol_price

    def buy(self, mint: str, decimals: int, usd: float, sol_price: float) -> Fill | None:
        in_raw = int(usd * 10 ** USDC_DECIMALS)
        q = self.quoter.quote(USDC_MINT, mint, in_raw, self.cfg.slippage_bps)
        if q is None or q.out_amount <= 0:
            log.info("buy %s skipped: no quote", mint)
            return None
        if q.price_impact_pct > self.max_price_impact_pct:
            log.info("buy %s skipped: price impact %.2f%% > %.2f%%", mint, q.price_impact_pct,
                     self.max_price_impact_pct)
            return None
        qty_raw = self._haircut(q.out_amount)
        return Fill("buy", mint, qty_raw, usd, self.network_fee_usd(sol_price), q.price_impact_pct,
                    fill_price=usd / (qty_raw / 10 ** decimals))

    def sell(self, mint: str, decimals: int, qty_raw: int, sol_price: float) -> Fill | None:
        q = self.quoter.quote(mint, USDC_MINT, qty_raw, self.cfg.slippage_bps)
        if q is None or q.out_amount <= 0:
            log.warning("sell %s failed: no quote (no route or liquidity gone)", mint)
            return None
        usd = self._haircut(q.out_amount) / 10 ** USDC_DECIMALS
        return Fill("sell", mint, qty_raw, usd, self.network_fee_usd(sol_price), q.price_impact_pct,
                    fill_price=usd / (qty_raw / 10 ** decimals))
