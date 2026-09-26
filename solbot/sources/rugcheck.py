"""RugCheck token safety summaries. Docs: https://api.rugcheck.xyz/swagger/index.html"""

from __future__ import annotations

import logging
from typing import Any

from solbot.models import SafetyReport
from solbot.sources.http import HttpError, JsonClient

log = logging.getLogger(__name__)


def parse_summary(mint: str, data: dict[str, Any], max_score: float) -> SafetyReport:
    reasons: list[str] = []
    for risk in data.get("risks") or []:
        if str(risk.get("level", "")).lower() == "danger":
            reasons.append(f"danger: {risk.get('name', 'unknown risk')}")
    score = data.get("score_normalised")
    if score is not None and float(score) > max_score:
        reasons.append(f"risk score {float(score):.0f} > {max_score:.0f}")
    return SafetyReport(mint=mint, ok=not reasons, reasons=reasons,
                        score=float(score) if score is not None else None)


class RugCheck:
    def __init__(self, max_score: float, client: JsonClient | None = None):
        self.client = client or JsonClient("https://api.rugcheck.xyz", min_interval=1.1)
        self.max_score = max_score

    def check(self, mint: str) -> SafetyReport:
        try:
            data = self.client.get(f"v1/tokens/{mint}/report/summary")
        except HttpError as exc:
            # Fail closed: an unchecked token is treated as unsafe.
            return SafetyReport(mint=mint, ok=False, reasons=[f"safety check unavailable: {exc}"])
        return parse_summary(mint, data or {}, self.max_score)
