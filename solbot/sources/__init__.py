"""Data sources. The engine only depends on the protocols below, so live APIs
and the offline simulator are interchangeable."""

from __future__ import annotations

from typing import Iterable, Protocol

from solbot.models import Quote, SafetyReport, TokenSnapshot


class MarketData(Protocol):
    def snapshots(self, mints: Iterable[str]) -> dict[str, TokenSnapshot]: ...

    def discover(self) -> list[str]: ...


class Quoter(Protocol):
    def quote(self, in_mint: str, out_mint: str, amount_raw: int, slippage_bps: int) -> Quote | None: ...

    def decimals(self, mints: Iterable[str]) -> dict[str, int]: ...


class SafetyChecker(Protocol):
    def check(self, mint: str) -> SafetyReport: ...
