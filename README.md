# michigan-gov-mcp

An [MCP](https://modelcontextprotocol.io) server that exposes Michigan
Legislature bills, roll calls, legislators, committees, and the Michigan
Compiled Laws (MCL) to Claude and other MCP clients.

Data sources:

- **legislature.mi.gov** — scraped directly; no credentials needed.
- **LegiScan API** (optional) — richer structured data for bills,
  roll-call votes, legislators and committees. Enabled when
  `LEGISCAN_API_KEY` is set. Get a free key at
  <https://legiscan.com/legiscan>.

## Tools

| Tool | Source | Description |
| --- | --- | --- |
| `get_bill(bill_id)` | scrape | Fetch a bill by id (e.g. `2026-HB-5711`). |
| `search_bills(query, session, doc_types, limit)` | scrape | Keyword search. |
| `get_daily_bill_status()` | scrape | Today's Daily Bill Status Report. |
| `get_roll_call(roll_call_id)` | LegiScan | Roll-call vote details. |
| `list_legislators(chamber, session_id)` | LegiScan | Current legislators. |
| `get_legislator(people_id)` | LegiScan | Single legislator (sponsorships, committees). |
| `list_committees(chamber, session_id)` | LegiScan | Committees in the session. |
| `list_mcl_chapters()` | scrape | All MCL chapters. |
| `get_mcl_section(section)` | scrape | Full text of a section (e.g. `750.520b`). |
| `search_mcl(keyword, section, chapter, limit)` | scrape | Search MCL. |

## Install

```bash
pip install -e .
# or with uv
uv pip install -e .
```

## Run

```bash
# stdio transport (default; used by Claude Desktop / Claude Code)
michigan-gov-mcp

# With LegiScan enabled
LEGISCAN_API_KEY=your_key michigan-gov-mcp
```

## Wire into Claude Code

Add to `~/.claude/mcp_servers.json` (or via `claude mcp add`):

```json
{
  "mcpServers": {
    "michigan-gov": {
      "command": "michigan-gov-mcp",
      "env": { "LEGISCAN_API_KEY": "your_key_here" }
    }
  }
}
```

## Test

```bash
pip install -e ".[dev]"
pytest
```

## Notes

- `legislature.mi.gov` does not publish a public API, so the scraper
  parses HTML. It will need maintenance if the site's markup changes.
- Bill ids are normalized to `YYYY-CHAMBER-NUMBER` (e.g. `2026-HB-5711`).
  Accepted inputs include `2026-HB-5711`, `2026-hb-5711`, `SB 42 of 2025`.
- Tools that require LegiScan raise a clear error if `LEGISCAN_API_KEY`
  is missing.
