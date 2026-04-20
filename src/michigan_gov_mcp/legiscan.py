"""LegiScan API client. Enabled when LEGISCAN_API_KEY is set in the environment.

Docs: https://legiscan.com/legiscan
"""

from __future__ import annotations

import os
from typing import Any

from .http import get_client

BASE = "https://api.legiscan.com/"


class LegiScanError(RuntimeError):
    pass


class LegiScanUnavailable(LegiScanError):
    """Raised when no LEGISCAN_API_KEY is configured."""


def _api_key() -> str:
    key = os.environ.get("LEGISCAN_API_KEY")
    if not key:
        raise LegiScanUnavailable(
            "LEGISCAN_API_KEY is not set. Set it to enable LegiScan-backed tools."
        )
    return key


def available() -> bool:
    return bool(os.environ.get("LEGISCAN_API_KEY"))


async def call(op: str, **params: Any) -> dict[str, Any]:
    q: dict[str, Any] = {"key": _api_key(), "op": op}
    q.update({k: v for k, v in params.items() if v is not None})
    resp = await get_client().get(BASE, params=q)
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "OK":
        raise LegiScanError(f"LegiScan {op} failed: {data.get('alert') or data}")
    return data


async def get_session_list(state: str = "MI") -> list[dict[str, Any]]:
    data = await call("getSessionList", state=state)
    return data.get("sessions", [])


async def current_session_id(state: str = "MI") -> int:
    sessions = await get_session_list(state)
    # LegiScan marks the active session with year_end in the future and
    # sometimes sets "sine_die" = 0.
    for s in sessions:
        if not s.get("sine_die"):
            return int(s["session_id"])
    if sessions:
        return int(sessions[0]["session_id"])
    raise LegiScanError("No Michigan sessions returned by LegiScan.")


async def get_bill(bill_id: str, state: str = "MI") -> dict[str, Any]:
    """bill_id like 'HB5711' or '2026-HB-5711'."""
    ident = bill_id.split("-", 1)[-1] if bill_id.count("-") >= 2 else bill_id
    ident = ident.replace("-", "").replace(" ", "")
    data = await call("getBill", state=state, bill=ident)
    return data.get("bill", {})


async def get_roll_call(roll_call_id: int) -> dict[str, Any]:
    data = await call("getRollCall", id=roll_call_id)
    return data.get("roll_call", {})


async def get_session_people(session_id: int | None = None) -> list[dict[str, Any]]:
    if session_id is None:
        session_id = await current_session_id()
    data = await call("getSessionPeople", id=session_id)
    return data.get("sessionpeople", {}).get("people", [])


async def get_person(people_id: int) -> dict[str, Any]:
    data = await call("getPerson", id=people_id)
    return data.get("person", {})


async def get_master_list(session_id: int | None = None) -> dict[str, Any]:
    if session_id is None:
        session_id = await current_session_id()
    data = await call("getMasterList", id=session_id)
    return data.get("masterlist", {})


async def search_bills(
    query: str, state: str = "MI", page: int = 1
) -> dict[str, Any]:
    data = await call("getSearch", state=state, query=query, page=page)
    return data.get("searchresult", {})
