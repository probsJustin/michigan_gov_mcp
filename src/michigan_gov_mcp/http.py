"""Shared async HTTP client for all scrapers / API calls."""

from __future__ import annotations

import httpx

_USER_AGENT = (
    "michigan-gov-mcp/0.1 (+https://github.com/probsJustin/michigan_gov_mcp) "
    "httpx"
)

_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            headers={"User-Agent": _USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=True,
        )
    return _client


async def aclose() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None
