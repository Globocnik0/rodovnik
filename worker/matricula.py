"""Polite read-only helper for Slovenian parish registers on Matricula Online.

Metadata (parishes, books, page lists, viewer links) is fetched with plain HTTP,
at most one request per second, and cached on disk. Page *images* are not
downloaded: Matricula does not serve them to scripts, and we have no permission
to work around that. Images are read from cache/images/ where they can be placed
by hand (see `image_path`).

CLI:
  python matricula.py parishes [ljubljana|maribor|koper]
  python matricula.py find <village>
  python matricula.py books <parish-url> [--kind baptism] [--from 1780] [--to 1800]
  python matricula.py pages <book-url>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://data.matricula-online.eu"
SECTIONS = ("ljubljana", "maribor", "koper")
USER_AGENT = "rodovnik/0.1 (non-commercial family research; contact via github.com/Globocnik0)"
CACHE = Path(__file__).resolve().parent.parent / "cache"

# Register type text (Slovenian / German) -> kind
KINDS = [
    ("baptism", ("krst", "tauf")),
    ("marriage", ("poro", "trau")),
    ("death", ("mrli", "sterbe", "tot")),
    ("status_animarum", ("status animarum", "stanje du", "seelen")),
]


@dataclass
class Parish:
    section: str
    slug: str
    name: str
    url: str
    lat: float | None = None
    lon: float | None = None


@dataclass
class Book:
    parish_url: str
    signature: str
    type: str          # raw register type as shown on Matricula
    kind: str          # baptism / marriage / death / status_animarum / other
    is_index: bool
    year_from: int | None
    year_to: int | None
    url: str


@dataclass
class Page:
    book_url: str
    number: int        # 1-based position in the viewer
    label: str         # page label shown by Matricula
    viewer_url: str


class ImageNotAvailable(Exception):
    """Raised when a page image is not in the local cache."""


class Matricula:
    def __init__(self, cache: Path = CACHE, delay: float = 1.0):
        self.cache = cache
        self.delay = delay
        self._last = 0.0
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT

    # ---- HTTP with disk cache and rate limit -------------------------------
    def _get(self, url: str, host_delay: float | None = None) -> str:
        key = hashlib.sha1(url.encode()).hexdigest()
        path = self.cache / "http" / key[:2] / f"{key}.html"
        if path.exists():
            return path.read_text(encoding="utf-8")
        wait = (host_delay or self.delay) - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        resp = self.session.get(url, timeout=30)
        self._last = time.monotonic()
        resp.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(resp.text, encoding="utf-8")
        return resp.text

    # ---- parishes ----------------------------------------------------------
    def parishes(self, section: str) -> list[Parish]:
        soup = BeautifulSoup(self._get(f"{BASE}/en/slovenia/{section}/"), "html.parser")
        out = []
        for a in soup.select("a.list-group-item[href]"):
            m = re.fullmatch(rf"/en/slovenia/{section}/([^/]+)/", a["href"])
            if m:
                out.append(Parish(section, m.group(1), a.get_text(strip=True), BASE + a["href"]))
        return out

    def parish_coords(self, parish: Parish) -> Parish:
        m = re.search(r"POINT \(([\d.]+) ([\d.]+)\)", self._get(parish.url))
        if m:
            parish.lon, parish.lat = float(m.group(1)), float(m.group(2))
        return parish

    def parish_index(self) -> list[Parish]:
        """All Slovenian parishes with coordinates (first build: ~720 requests, ~12 min)."""
        index = self.cache / "parishes.json"
        if index.exists():
            return [Parish(**p) for p in json.loads(index.read_text(encoding="utf-8"))]
        all_ = [self.parish_coords(p) for s in SECTIONS for p in self.parishes(s)]
        index.write_text(json.dumps([asdict(p) for p in all_], ensure_ascii=False, indent=1), encoding="utf-8")
        return all_

    def geocode(self, village: str) -> tuple[float, float] | None:
        """Village -> (lat, lon) via OpenStreetMap Nominatim, limited to Slovenia."""
        url = ("https://nominatim.openstreetmap.org/search?format=json&countrycodes=si&limit=1&q="
               + requests.utils.quote(village))
        hits = json.loads(self._get(url))
        return (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None

    def find_parishes(self, village: str, k: int = 5, max_km: float = 15) -> list[tuple[Parish, float]]:
        """Candidate parishes for a village: exact name match first, then nearest by distance."""
        parishes = self.parish_index()
        here = self.geocode(village)
        scored = []
        for p in parishes:
            d = _km(here, (p.lat, p.lon)) if here and p.lat else math.inf
            if p.name.lower() == village.lower() or p.slug == _slug(village):
                d = min(d, 0.0)
            if d <= max_km:
                scored.append((p, round(d, 1)))
        return sorted(scored, key=lambda x: x[1])[:k]

    # ---- books and pages ---------------------------------------------------
    def books(self, parish_url: str, kind: str | None = None,
              year_from: int | None = None, year_to: int | None = None) -> list[Book]:
        soup = BeautifulSoup(self._get(parish_url), "html.parser")
        out = []
        for tr in soup.select("tr"):
            tds = tr.find_all("td", recursive=False)
            link = tds[0].select_one('a[href^="/en/"]') if len(tds) == 4 else None
            if not link:
                continue
            href = link["href"]
            years = [int(y) for y in re.findall(r"\d{4}", tds[3].get_text())]
            type_ = tds[2].get_text(" ", strip=True)
            out.append(Book(parish_url, tds[1].get_text(strip=True), type_, _kind(type_),
                            "index" in type_.lower(), years[0] if years else None,
                            years[-1] if years else None, BASE + href))
        if kind:
            out = [b for b in out if b.kind == kind]
        if year_from or year_to:
            lo, hi = year_from or 0, year_to or 9999
            out = [b for b in out if (b.year_to or 9999) >= lo and (b.year_from or 0) <= hi]
        return out

    def pages(self, book_url: str) -> list[Page]:
        html = self._get(book_url)
        m = re.search(r'"labels":\s*(\[.*?\])', html, re.S)
        labels = json.loads(m.group(1)) if m else []
        return [Page(book_url, i + 1, lab, viewer_link(book_url, i + 1)) for i, lab in enumerate(labels)]

    # ---- images (local only) -----------------------------------------------
    def image(self, page: Page) -> Path:
        for p in image_path(page.book_url, page.number).parent.glob(f"{page.number:04d}.*"):
            return p
        raise ImageNotAvailable(f"Page not in cache. Open {page.viewer_url} and save it as "
                                f"{image_path(page.book_url, page.number)}")


def viewer_link(book_url: str, page: int) -> str:
    """Stable link to one page in the Matricula viewer (for humans)."""
    return f"{book_url}?pg={page}"


def image_path(book_url: str, page: int, ext: str = "jpg") -> Path:
    """Where a page image for this book/page is expected in the cache."""
    parts = book_url.rstrip("/").split("/")[-3:]   # section/parish/signature
    return CACHE / "images" / Path(*parts) / f"{page:04d}.{ext}"


def _kind(type_: str) -> str:
    t = type_.lower()
    return next((k for k, keys in KINDS if any(x in t for x in keys)), "other")


def _slug(s: str) -> str:
    s = s.lower().translate(str.maketrans("čšžćđ", "cszcd"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _km(a, b) -> float:
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["parishes", "find", "books", "pages"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--kind")
    ap.add_argument("--from", dest="year_from", type=int)
    ap.add_argument("--to", dest="year_to", type=int)
    a = ap.parse_args()
    m = Matricula()
    if a.cmd == "parishes":
        for p in m.parishes(a.arg or "ljubljana"):
            print(f"{p.name:30} {p.url}")
    elif a.cmd == "find":
        for p, d in m.find_parishes(a.arg):
            print(f"{d:5.1f} km  {p.name:30} {p.url}")
    elif a.cmd == "books":
        for b in m.books(a.arg, a.kind, a.year_from, a.year_to):
            print(f"{b.signature:8} {b.kind:16} {'index' if b.is_index else '     '} "
                  f"{b.year_from}-{b.year_to}  {b.url}")
    elif a.cmd == "pages":
        pages = m.pages(a.arg)
        print(f"{len(pages)} pages; first: {pages[0].viewer_url if pages else '-'}")
        for p in pages[:5]:
            print(f"  {p.number:4} label={p.label!r:8} {p.viewer_url}")


if __name__ == "__main__":
    main()
