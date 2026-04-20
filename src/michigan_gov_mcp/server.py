"""MCP server exposing Michigan Legislature and MCL tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from . import bills as bills_mod
from . import legiscan as legiscan_mod
from . import mcl as mcl_mod
from .http import aclose

mcp = FastMCP(
    "michigan-gov",
    instructions=(
        "Tools for the Michigan Legislature (bills, roll calls, legislators, "
        "committees) and the Michigan Compiled Laws. All tools scrape "
        "legislature.mi.gov by default; when LEGISCAN_API_KEY is set, "
        "roll-call and legislator tools use the richer LegiScan API."
    ),
)


# --- Bills ---


@mcp.tool()
async def get_bill(bill_id: str) -> dict[str, Any]:
    """Get a Michigan bill by id.

    bill_id accepts: '2026-HB-5711', 'HB5711' (only when a year prefix can be
    inferred — otherwise include the year), 'SB 123 of 2025'.
    """
    return (await bills_mod.get_bill(bill_id)).to_dict()


@mcp.tool()
async def search_bills(
    query: str | None = None,
    session: str = "2025-2026",
    doc_types: list[str] | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Search bills on legislature.mi.gov.

    doc_types defaults to ['House Bill', 'Senate Bill']. Other values
    include 'House Resolution', 'Senate Resolution', 'House Joint Resolution'.
    session is a two-year window like '2025-2026'.
    """
    results = await bills_mod.search_bills(
        query=query, session=session, doc_types=doc_types, limit=limit
    )
    return [r.to_dict() for r in results]


@mcp.tool()
async def get_daily_bill_status() -> dict[str, list[dict[str, str]]]:
    """Fetch today's Daily Bill Status Report (introduced / passed / enrolled / adopted)."""
    return await bills_mod.get_daily_bill_status()


# --- Roll calls ---


@mcp.tool()
async def get_roll_call(roll_call_id: int) -> dict[str, Any]:
    """Fetch a roll-call vote by LegiScan roll_call_id. Requires LEGISCAN_API_KEY."""
    return await legiscan_mod.get_roll_call(roll_call_id)


# --- Legislators & committees ---


@mcp.tool()
async def list_legislators(
    chamber: str | None = None, session_id: int | None = None
) -> list[dict[str, Any]]:
    """List Michigan legislators for a session (default: current).

    chamber: 'house' or 'senate' (case-insensitive) to filter. Requires LEGISCAN_API_KEY.
    """
    people = await legiscan_mod.get_session_people(session_id=session_id)
    if chamber:
        want = chamber.strip().lower()
        key = "H" if want.startswith("h") else "S"
        people = [p for p in people if (p.get("role") or "").upper().startswith(key)]
    return people


@mcp.tool()
async def get_legislator(people_id: int) -> dict[str, Any]:
    """Fetch detailed legislator info (sponsorships, committee assignments). Requires LEGISCAN_API_KEY."""
    return await legiscan_mod.get_person(people_id)


@mcp.tool()
async def list_committees(
    chamber: str | None = None, session_id: int | None = None
) -> list[dict[str, Any]]:
    """List committees for the current Michigan session.

    Derived from LegiScan's getMasterList committees when available.
    Requires LEGISCAN_API_KEY.
    """
    data = await legiscan_mod.get_master_list(session_id=session_id)
    # masterlist is keyed 0..N with bill-like entries; committees aren't exposed
    # directly. Fall back to distinct committee names pulled from bill entries.
    committees: dict[str, dict[str, Any]] = {}
    for k, v in data.items():
        if not isinstance(v, dict):
            continue
        committee = v.get("committee")
        if isinstance(committee, dict) and committee.get("name"):
            key = f"{committee.get('chamber') or ''}:{committee['name']}"
            committees.setdefault(
                key,
                {
                    "id": committee.get("committee_id"),
                    "chamber": committee.get("chamber"),
                    "name": committee["name"],
                },
            )
    result = list(committees.values())
    if chamber:
        want = chamber.strip().lower()
        key = "H" if want.startswith("h") else "S"
        result = [c for c in result if (c.get("chamber") or "").upper().startswith(key)]
    return result


# --- MCL ---


@mcp.tool()
async def list_mcl_chapters() -> list[dict[str, Any]]:
    """List all Michigan Compiled Laws chapters."""
    chapters = await mcl_mod.list_chapters()
    return [c.to_dict() for c in chapters]


@mcp.tool()
async def get_mcl_section(section: str) -> dict[str, Any]:
    """Fetch a Michigan Compiled Laws section.

    section accepts dotted form ('750.520b') or the object form ('mcl-750-520b').
    """
    return (await mcl_mod.get_section(section)).to_dict()


@mcp.tool()
async def search_mcl(
    keyword: str | None = None,
    section: str | None = None,
    chapter: str | None = None,
    limit: int = 50,
) -> list[dict[str, str]]:
    """Search Michigan Compiled Laws. Provide at least one of keyword/section/chapter."""
    return await mcl_mod.search(
        keyword=keyword, section=section, chapter=chapter, limit=limit
    )


# --- Entrypoint ---


def main() -> None:
    try:
        mcp.run()
    finally:
        import asyncio

        try:
            asyncio.run(aclose())
        except RuntimeError:
            pass


if __name__ == "__main__":
    main()
