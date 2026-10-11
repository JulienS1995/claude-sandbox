"""Jupiter free (lite) APIs: swap quotes, prices/decimals and trending tokens.
Docs: https://dev.jup.ag/docs"""

from __future__ import annotations

import logging
from typing import Any, Iterable

from solbot.models import Quote
from solbot.sources.http import HttpError, JsonClient

log = logging.getLogger(__name__)


def parse_quote(data: dict[str, Any], in_mint: str, out_mint: str) -> Quote | None:
    try:
        return Quote(
            in_mint=in_mint,
            out_mint=out_mint,
            in_amount=int(data["inAmount"]),
            out_amount=int(data["outAmount"]),
            # Jupiter reports impact as a fraction string, e.g. "0.0012" = 0.12%.
            price_impact_pct=abs(float(data.get("priceImpactPct") or 0.0)) * 100.0,
        )
    except (KeyError, TypeError, ValueError):
        return None


class Jupiter:
    def __init__(self, client: JsonClient | None = None, organic_score_min: float = 50.0):
        # The free tier is rate limited (~60 req/min), so space requests out.
        self.client = client or JsonClient("https://lite-api.jup.ag", min_interval=1.1)
        self.organic_score_min = organic_score_min

    def quote(self, in_mint: str, out_mint: str, amount_raw: int, slippage_bps: int) -> Quote | None:
        try:
            data = self.client.get("swap/v1/quote", {
                "inputMint": in_mint,
                "outputMint": out_mint,
                "amount": amount_raw,
                "slippageBps": slippage_bps,
            })
        except HttpError as exc:
            log.warning("jupiter quote failed: %s", exc)
            return None
        return parse_quote(data or {}, in_mint, out_mint)

    def decimals(self, mints: Iterable[str]) -> dict[str, int]:
        wanted = list(dict.fromkeys(mints))
        out: dict[str, int] = {}
        for i in range(0, len(wanted), 50):
            try:
                data = self.client.get("price/v3", {"ids": ",".join(wanted[i:i + 50])})
            except HttpError as exc:
                log.warning("jupiter price lookup failed: %s", exc)
                continue
            for mint, row in (data or {}).items():
                if isinstance(row, dict) and row.get("decimals") is not None:
                    out[mint] = int(row["decimals"])
        return out

    def discover(self) -> list[str]:
        """Top tokens by organic (non-wash) activity over the last hour."""
        try:
            rows = self.client.get("tokens/v2/toporganicscore/1h", {"limit": 50})
        except HttpError as exc:
            log.warning("jupiter discovery failed: %s", exc)
            return []
        mints = []
        for row in rows or []:
            audit = row.get("audit") or {}
            if audit.get("isSus"):
                continue
            if float(row.get("organicScore") or 0) < self.organic_score_min:
                continue
            if row.get("id"):
                mints.append(row["id"])
        return mints
