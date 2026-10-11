from __future__ import annotations

from typing import Iterable

from solbot.config import Config
from solbot.models import TokenSnapshot
from solbot.sources.dexscreener import DexScreener
from solbot.sources.jupiter import Jupiter
from solbot.sources.rugcheck import RugCheck


class LiveMarket:
    """DexScreener for market stats, Jupiter + DexScreener for discovery."""

    def __init__(self, dex: DexScreener, jup: Jupiter):
        self.dex = dex
        self.jup = jup

    def snapshots(self, mints: Iterable[str]) -> dict[str, TokenSnapshot]:
        return self.dex.snapshots(mints)

    def discover(self) -> list[str]:
        return list(dict.fromkeys(self.jup.discover() + self.dex.discover()))


def build_live_sources(cfg: Config) -> tuple[LiveMarket, Jupiter, RugCheck]:
    jup = Jupiter()
    return LiveMarket(DexScreener(), jup), jup, RugCheck(cfg.discovery.max_rugcheck_score)
