"""Bill lookup and search via legislature.mi.gov HTML pages."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup, Tag

from .http import get_client

BASE = "https://www.legislature.mi.gov"

_BILL_OBJECT_RE = re.compile(
    r"^\s*(\d{4})-(HB|SB|HCR|SCR|HR|SR|HJR|SJR)-?(\d+)\s*$", re.IGNORECASE
)


@dataclass
class HistoryEntry:
    date: str
    journal: str
    action: str


@dataclass
class BillDocument:
    label: str
    url: str


@dataclass
class Bill:
    bill_id: str
    session: str
    chamber: str | None
    subject: str | None
    sponsors: list[str] = field(default_factory=list)
    committee: str | None = None
    last_action: str | None = None
    history: list[HistoryEntry] = field(default_factory=list)
    documents: list[BillDocument] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "bill_id": self.bill_id,
            "session": self.session,
            "chamber": self.chamber,
            "subject": self.subject,
            "sponsors": self.sponsors,
            "committee": self.committee,
            "last_action": self.last_action,
            "history": [h.__dict__ for h in self.history],
            "documents": [d.__dict__ for d in self.documents],
            "url": self.url,
        }


def normalize_bill_id(bill_id: str) -> str:
    """Normalize 'HB5711' / 'HB 5711' / '2026-HB-5711' to 'YYYY-TT-NNNN'."""
    m = _BILL_OBJECT_RE.match(bill_id.replace(" ", "-"))
    if not m:
        raise ValueError(
            f"Unrecognized bill id '{bill_id}'. "
            "Expected forms: '2026-HB-5711', 'HB 5711' (requires session), etc."
        )
    year, kind, num = m.groups()
    return f"{year}-{kind.upper()}-{int(num)}"


def bill_url(bill_id: str) -> str:
    normalized = normalize_bill_id(bill_id)
    return f"{BASE}/Bills/Bill?{urlencode({'ObjectName': normalized})}"


async def get_bill(bill_id: str) -> Bill:
    normalized = normalize_bill_id(bill_id)
    year, kind, num = normalized.split("-")
    url = bill_url(normalized)
    client = get_client()
    resp = await client.get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    chamber = "House" if kind.startswith("H") else "Senate"

    subject = _extract_subject(soup)
    sponsors = _extract_sponsors(soup)
    committee = _extract_committee(soup)
    history = _extract_history(soup)
    last_action = history[-1].action if history else None
    documents = _extract_documents(soup, url)

    return Bill(
        bill_id=normalized,
        session=_session_for_year(year),
        chamber=chamber,
        subject=subject,
        sponsors=sponsors,
        committee=committee,
        last_action=last_action,
        history=history,
        documents=documents,
        url=url,
    )


def _session_for_year(year: str) -> str:
    y = int(year)
    start = y if y % 2 == 1 else y - 1
    return f"{start}-{start + 1}"


def _extract_subject(soup: BeautifulSoup) -> str | None:
    # The subject is typically shown near the top in a prominent div or heading.
    # Look for text after "Subject" label, or h2/h3 beneath the bill number.
    for label in soup.find_all(string=re.compile(r"^\s*Subject\s*:?\s*$", re.I)):
        parent = label.parent
        if parent:
            sibling = parent.find_next_sibling()
            if sibling and sibling.get_text(strip=True):
                return sibling.get_text(" ", strip=True)
            # Or the text after the label in the same container.
            txt = parent.get_text(" ", strip=True)
            txt = re.sub(r"^\s*Subject\s*:?\s*", "", txt, flags=re.I)
            if txt:
                return txt
    # Fallback: first <h2> or <h3> containing a colon-style subject.
    for tag in soup.select("h1, h2, h3"):
        text = tag.get_text(" ", strip=True)
        if ":" in text and "Bill" not in text and len(text) > 15:
            return text
    return None


def _extract_sponsors(soup: BeautifulSoup) -> list[str]:
    names: list[str] = []
    for header in soup.find_all(
        string=re.compile(r"(Primary Sponsor|Sponsors?|Co[- ]?sponsors?)", re.I)
    ):
        container = header.find_parent(["section", "div", "li", "p"])
        if not container:
            continue
        for a in container.find_all("a"):
            txt = a.get_text(" ", strip=True)
            if txt and txt not in names and len(txt) < 80:
                names.append(txt)
        if names:
            break
    return names


def _extract_committee(soup: BeautifulSoup) -> str | None:
    # Committee is usually mentioned in the most-recent action like
    # "referred to Committee on Energy". Grab from history if present.
    text = soup.get_text(" ", strip=True)
    m = re.search(r"Committee on ([A-Z][A-Za-z, &/\-]+?)(?:\.|$|<|referred)", text)
    if m:
        return m.group(1).strip().rstrip(".")
    return None


def _extract_history(soup: BeautifulSoup) -> list[HistoryEntry]:
    entries: list[HistoryEntry] = []
    for table in soup.find_all("table"):
        headers = [
            th.get_text(" ", strip=True).lower() for th in table.find_all("th")
        ]
        if not headers:
            continue
        if any("date" in h for h in headers) and any(
            "action" in h for h in headers
        ):
            for row in table.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in row.find_all("td")]
                if len(cells) >= 3:
                    entries.append(
                        HistoryEntry(date=cells[0], journal=cells[1], action=cells[2])
                    )
                elif len(cells) == 2:
                    entries.append(
                        HistoryEntry(date=cells[0], journal="", action=cells[1])
                    )
            if entries:
                break
    return entries


def _extract_documents(soup: BeautifulSoup, base_url: str) -> list[BillDocument]:
    docs: list[BillDocument] = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/documents/" in href.lower() or href.lower().endswith((".pdf", ".htm", ".html")):
            label = a.get_text(" ", strip=True) or href.rsplit("/", 1)[-1]
            full = urljoin(base_url, href)
            if not any(d.url == full for d in docs):
                docs.append(BillDocument(label=label, url=full))
    return docs


# --- Search ---


@dataclass
class BillSearchResult:
    bill_id: str
    doc_type: str
    description: str
    last_action: str | None
    url: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__


async def search_bills(
    query: str | None = None,
    session: str = "2025-2026",
    doc_types: list[str] | None = None,
    limit: int = 50,
) -> list[BillSearchResult]:
    params: list[tuple[str, str]] = [("sessions", session)]
    if query:
        params.append(("keyword", query))
    for dt in doc_types or ["House Bill", "Senate Bill"]:
        params.append(("docTypes", dt))
    url = f"{BASE}/Search/ExecuteSearch?{urlencode(params)}"

    client = get_client()
    resp = await client.get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    results: list[BillSearchResult] = []
    for table in soup.find_all("table"):
        # Pick the table that has a "Document" header.
        headers = [
            th.get_text(" ", strip=True).lower() for th in table.find_all("th")
        ]
        if not any("document" in h for h in headers):
            continue
        for row in table.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 2:
                continue
            link = cells[0].find("a", href=True)
            if not link:
                continue
            bill_id = link.get_text(" ", strip=True)
            href = urljoin(BASE, link["href"])
            doc_type = cells[1].get_text(" ", strip=True) if len(cells) > 1 else ""
            description = (
                cells[2].get_text(" ", strip=True) if len(cells) > 2 else ""
            )
            last_action = (
                cells[3].get_text(" ", strip=True) if len(cells) > 3 else None
            )
            results.append(
                BillSearchResult(
                    bill_id=_clean_bill_id(bill_id),
                    doc_type=doc_type,
                    description=description,
                    last_action=last_action,
                    url=href,
                )
            )
            if len(results) >= limit:
                return results
        break
    return results


def _clean_bill_id(raw: str) -> str:
    # "HB 4001 of 2025" -> "2025-HB-4001"
    m = re.match(r"\s*([A-Z]{2,4})\s*0*(\d+)\s*of\s*(\d{4})", raw)
    if m:
        kind, num, year = m.groups()
        return f"{year}-{kind}-{num}"
    return raw.strip()


# --- Daily status ---


async def get_daily_bill_status() -> dict[str, list[dict[str, str]]]:
    """Return {section_name: [{bill_id, url, description}, ...]}."""
    url = f"{BASE}/Bills/DailyReport"
    client = get_client()
    resp = await client.get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    sections: dict[str, list[dict[str, str]]] = {}
    current: str | None = None
    # Collect anything that looks like a section header (h2/h3/h4 inside main).
    main = soup.find("main") or soup
    for el in main.find_all(["h2", "h3", "h4", "li", "p"]):
        name = el.name
        if name in ("h2", "h3", "h4"):
            title = el.get_text(" ", strip=True)
            if title and len(title) < 80:
                current = title
                sections.setdefault(current, [])
        elif current is not None:
            link = el.find("a", href=True)
            if not link:
                continue
            bill_id = _clean_bill_id(link.get_text(" ", strip=True))
            href = urljoin(BASE, link["href"])
            description = el.get_text(" ", strip=True)
            if description.startswith(link.get_text(" ", strip=True)):
                description = description[
                    len(link.get_text(" ", strip=True)) :
                ].strip(" -–:")
            sections[current].append(
                {"bill_id": bill_id, "url": href, "description": description}
            )
    # Drop empty sections.
    return {k: v for k, v in sections.items() if v}
