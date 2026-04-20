"""Michigan Compiled Laws: chapter index, section fetch, search."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from .http import get_client

BASE = "https://www.legislature.mi.gov"


@dataclass
class MclChapter:
    number: str
    title: str
    url: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__


@dataclass
class MclSection:
    section: str
    heading: str | None
    text: str
    url: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__


async def list_chapters() -> list[MclChapter]:
    url = f"{BASE}/Laws/ChapterIndex"
    resp = await get_client().get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    by_number: dict[str, MclChapter] = {}
    for row in soup.find_all("tr"):
        link = row.find("a", href=lambda h: h and "objectName=mcl-chap" in h)
        if not link:
            continue
        m = re.search(r"mcl-chap(\d+[A-Za-z]?)", link["href"])
        if not m:
            continue
        number = m.group(1)
        cells = row.find_all("td")
        description = cells[1].get_text(" ", strip=True) if len(cells) >= 2 else ""
        title = description or link.get_text(" ", strip=True)
        if number not in by_number:
            by_number[number] = MclChapter(
                number=number,
                title=title,
                url=urljoin(BASE, link["href"]),
            )
    chapters = list(by_number.values())
    chapters.sort(key=lambda c: (int(re.match(r"\d+", c.number).group()), c.number))
    return chapters


async def get_section(section: str) -> MclSection:
    """Fetch a single MCL section. Accepts '750.520b' or 'mcl-750-520b'."""
    object_name = _section_object_name(section)
    url = f"{BASE}/Home/GetObject?{urlencode({'objectName': object_name})}"
    resp = await get_client().get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    heading_el = soup.find(["h1", "h2", "h3"])
    heading = heading_el.get_text(" ", strip=True) if heading_el else None

    body_el = soup.find("main") or soup.find("article") or soup.body or soup
    text = body_el.get_text("\n", strip=True) if body_el else ""

    return MclSection(
        section=_normalize_section_label(section),
        heading=heading,
        text=text,
        url=url,
    )


def _section_object_name(section: str) -> str:
    s = section.strip().lower().replace(" ", "")
    if s.startswith("mcl-"):
        return s
    s = s.replace(".", "-")
    return f"mcl-{s}"


def _normalize_section_label(section: str) -> str:
    s = section.strip().lower()
    if s.startswith("mcl-"):
        s = s[4:]
    return s.replace("-", ".")


async def search(
    keyword: str | None = None,
    section: str | None = None,
    chapter: str | None = None,
    limit: int = 50,
) -> list[dict[str, str]]:
    """Submit the MCL search form and scrape the result table."""
    params: list[tuple[str, str]] = []
    if keyword:
        params.append(("keyword", keyword))
    if section:
        params.append(("mclnumber", section))
    if chapter:
        params.append(("chapter", chapter))
    if not params:
        raise ValueError("Provide at least one of keyword / section / chapter.")

    url = f"{BASE}/Laws/MCLSearch?{urlencode(params)}"
    resp = await get_client().get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    results: list[dict[str, str]] = []
    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if not headers:
            continue
        if not any("section" in h or "mcl" in h for h in headers):
            continue
        for row in table.find_all("tr"):
            cells = row.find_all("td")
            if not cells:
                continue
            link = cells[0].find("a", href=True)
            section_num = (
                link.get_text(" ", strip=True)
                if link
                else cells[0].get_text(" ", strip=True)
            )
            href = urljoin(BASE, link["href"]) if link else ""
            description = (
                cells[1].get_text(" ", strip=True) if len(cells) > 1 else ""
            )
            results.append(
                {"section": section_num, "description": description, "url": href}
            )
            if len(results) >= limit:
                return results
        break
    return results
