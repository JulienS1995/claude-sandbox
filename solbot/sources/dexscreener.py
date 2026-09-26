"""DexScreener public API (no key). Docs: https://docs.dexscreener.com/api/reference"""

from __future__ import annotations

import logging
from typing import Any, Iterable

from solbot.models import TokenSnapshot
from solbot.sources.http import HttpError, JsonClient

log = logging.getLogger(__name__)

ACCEPTED_QUOTES = {"SOL", "WSOL", "USDC", "USDT"}
BATCH = 30  # max addresses per /tokens/v1 request


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_pair(pair: dict[str, Any]) -> TokenSnapshot | None:
    base = pair.get("baseToken") or {}
    price = _f(pair.get("priceUsd"))
    if not base.get("address") or price <= 0:
        return None
    vol = pair.get("volume") or {}
    chg = pair.get("priceChange") or {}
    h1 = (pair.get("txns") or {}).get("h1") or {}
    return TokenSnapshot(
        mint=base["address"],
        symbol=base.get("symbol", "?"),
        price_usd=price,
        liquidity_usd=_f((pair.get("liquidity") or {}).get("usd")),
        volume_h1=_f(vol.get("h1")),
        volume_h24=_f(vol.get("h24")),
        change_m5=_f(chg.get("m5")),
        change_h1=_f(chg.get("h1")),
        change_h6=_f(chg.get("h6")),
        change_h24=_f(chg.get("h24")),
        buys_h1=int(_f(h1.get("buys"))),
        sells_h1=int(_f(h1.get("sells"))),
        pair_created_ms=int(pair["pairCreatedAt"]) if pair.get("pairCreatedAt") else None,
        fdv=_f(pair.get("fdv")) or None,
        pair_address=pair.get("pairAddress", ""),
        dex_id=pair.get("dexId", ""),
    )


def best_pairs(pairs: list[dict[str, Any]], wanted: set[str]) -> dict[str, TokenSnapshot]:
    """Keep the most liquid SOL/USDC/USDT-quoted Solana pair for each wanted mint."""
    best: dict[str, TokenSnapshot] = {}
    for pair in pairs:
        if pair.get("chainId") != "solana":
            continue
        quote_sym = ((pair.get("quoteToken") or {}).get("symbol") or "").upper()
        if quote_sym not in ACCEPTED_QUOTES:
            continue
        snap = parse_pair(pair)
        if snap is None or snap.mint not in wanted:
            continue
        if snap.mint not in best or snap.liquidity_usd > best[snap.mint].liquidity_usd:
            best[snap.mint] = snap
    return best


class DexScreener:
    def __init__(self, client: JsonClient | None = None):
        # Token endpoints allow ~300 req/min; boosts ~60 req/min.
        self.client = client or JsonClient("https://api.dexscreener.com", min_interval=1.1)

    def snapshots(self, mints: Iterable[str]) -> dict[str, TokenSnapshot]:
        wanted = list(dict.fromkeys(mints))
        out: dict[str, TokenSnapshot] = {}
        for i in range(0, len(wanted), BATCH):
            chunk = wanted[i:i + BATCH]
            try:
                pairs = self.client.get(f"tokens/v1/solana/{','.join(chunk)}")
            except HttpError as exc:
                log.warning("dexscreener snapshot batch failed: %s", exc)
                continue
            if isinstance(pairs, dict):  # older response shape: {"pairs": [...]}
                pairs = pairs.get("pairs") or []
            out.update(best_pairs(pairs or [], set(chunk)))
        return out

    def discover(self) -> list[str]:
        """Boosted tokens (paid promotion, so they must pass strict filters)."""
        mints: list[str] = []
        for path in ("token-boosts/top/v1", "token-boosts/latest/v1"):
            try:
                rows = self.client.get(path)
            except HttpError as exc:
                log.warning("dexscreener discovery failed: %s", exc)
                continue
            for row in rows or []:
                if row.get("chainId") == "solana" and row.get("tokenAddress"):
                    mints.append(row["tokenAddress"])
        return list(dict.fromkeys(mints))
