from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

log = logging.getLogger(__name__)


class HttpError(RuntimeError):
    pass


class JsonClient:
    """Minimal JSON GET client with retries and a per-client request spacing."""

    def __init__(self, base_url: str, min_interval: float = 0.25, timeout: float = 15.0,
                 retries: int = 3, headers: dict[str, str] | None = None):
        self.base_url = base_url.rstrip("/")
        self.min_interval = min_interval
        self.timeout = timeout
        self.retries = retries
        self.headers = {"User-Agent": "solbot/0.1", "Accept": "application/json", **(headers or {})}
        self._last = 0.0

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        delay = 1.0
        for attempt in range(self.retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                retryable = exc.code == 429 or exc.code >= 500
                if not retryable or attempt == self.retries:
                    raise HttpError(f"GET {url} -> HTTP {exc.code}") from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == self.retries:
                    raise HttpError(f"GET {url} failed: {exc}") from exc
            log.debug("retrying %s in %.1fs", url, delay)
            time.sleep(delay)
            delay *= 2
        raise HttpError(f"GET {url} failed")  # unreachable
