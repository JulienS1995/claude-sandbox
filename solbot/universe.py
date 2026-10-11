"""Which tokens the bot is allowed to trade: a fixed core list plus trending
tokens found by discovery, each tier with its own liquidity/age/safety filters."""

from __future__ import annotations

import json
import logging

from solbot import SOL_MINT, USDC_MINT
from solbot.config import Config, TierConfig
from solbot.models import TokenSnapshot
from solbot.sources import MarketData, SafetyChecker
from solbot.store import Store

log = logging.getLogger(__name__)

EXCLUDED = {USDC_MINT, "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}  # stablecoins


class Universe:
    def __init__(self, cfg: Config, store: Store, market: MarketData, safety: SafetyChecker):
        self.cfg = cfg
        self.store = store
        self.market = market
        self.safety = safety
        self._symbol_warned: set[str] = set()

    def core_mints(self) -> list[str]:
        return list(self.cfg.core_tokens)

    def trending_mints(self, now: float) -> list[str]:
        if not self.cfg.discovery.enabled:
            return []
        since = now - self.cfg.discovery.candidate_ttl_hours * 3600
        core = set(self.cfg.core_tokens)
        return [m for m in self.store.trending_tokens(since) if m not in core][: self.cfg.discovery.max_trending]

    def tier(self, name: str) -> TierConfig:
        return self.cfg.core if name == "core" else self.cfg.trending

    def tier_name(self, mint: str) -> str:
        return "core" if mint in self.cfg.core_tokens else "trending"

    def refresh(self, now: float) -> int:
        if not self.cfg.discovery.enabled:
            return 0
        found = [m for m in self.market.discover()
                 if m not in self.cfg.core_tokens and m not in EXCLUDED]
        for mint in found:
            self.store.upsert_token(mint, tier="trending", discovered_at=now)
        log.info("discovery: %d trending candidates", len(found))
        return len(found)

    def check_symbol(self, snap: TokenSnapshot) -> None:
        expected = self.cfg.core_tokens.get(snap.mint)
        if expected and snap.mint not in self._symbol_warned:
            if expected.lstrip("$").lower() != snap.symbol.lstrip("$").lower():
                log.warning("core token %s: expected symbol %s, market reports %s",
                            snap.mint, expected, snap.symbol)
                self._symbol_warned.add(snap.mint)

    def safety_ok(self, mint: str, now: float) -> tuple[bool, list[str]]:
        row = self.store.get_safety(mint)
        if row and now - row["checked_at"] < self.cfg.discovery.safety_ttl_hours * 3600:
            return bool(row["ok"]), json.loads(row["reasons"] or "[]")
        report = self.safety.check(mint)
        self.store.set_safety(mint, report.ok, report.reasons, report.score, now)
        return report.ok, report.reasons

    def filter_failures(self, snap: TokenSnapshot, tier_name: str, now: float) -> list[str]:
        """Empty list means the token is tradable in its tier."""
        if snap.mint in EXCLUDED:
            return ["stablecoin"]
        tier = self.tier(tier_name)
        fails = []
        if snap.liquidity_usd < tier.min_liquidity_usd:
            fails.append(f"liquidity ${snap.liquidity_usd:,.0f} < ${tier.min_liquidity_usd:,.0f}")
        if snap.volume_h24 < tier.min_volume_h24_usd:
            fails.append(f"24h volume ${snap.volume_h24:,.0f} < ${tier.min_volume_h24_usd:,.0f}")
        if tier.min_age_hours > 0:
            age = snap.age_hours(now)
            if age is None or age < tier.min_age_hours:
                fails.append(f"pair age {'unknown' if age is None else f'{age:.0f}h'} < {tier.min_age_hours:.0f}h")
        if tier.min_fdv_usd > 0 and (snap.fdv or 0) < tier.min_fdv_usd:
            fails.append(f"fdv ${snap.fdv or 0:,.0f} < ${tier.min_fdv_usd:,.0f}")
        # Only spend a safety API call on tokens that pass the cheap filters.
        if not fails and tier.require_safety and snap.mint != SOL_MINT:
            ok, reasons = self.safety_ok(snap.mint, now)
            if not ok:
                fails.extend(reasons or ["failed safety check"])
        return fails
