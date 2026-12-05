"""Read-only client for the Slovenian Genealogical Index (indeks.rodoslovje.si).

Results are hints only: every person must still be confirmed in a Matricula
source. Each hit keeps its contributor so the site can credit the genealogist.

CLI:  python rodoslovje.py <surname> [given name] [--born 1780-1800] [--place Cerklje]
"""
from __future__ import annotations

import argparse
import json
import time

import requests

MCP_URL = "https://indeks-api.rodoslovje.si/mcp"
USER_AGENT = "rodovnik/0.1 (non-commercial family research; contact via github.com/Globocnik0)"
_last = 0.0


def call(tool: str, **arguments) -> dict:
    """Call one MCP tool (stateless JSON-RPC over HTTP), at most one call per second."""
    global _last
    time.sleep(max(0.0, 1.0 - (time.monotonic() - _last)))
    resp = requests.post(
        MCP_URL, timeout=60,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
              "params": {"name": tool, "arguments": {k: v for k, v in arguments.items() if v is not None}}},
    )
    _last = time.monotonic()
    resp.raise_for_status()
    body = resp.text
    if body.startswith("event:") or body.startswith("data:"):   # SSE framing
        body = next(line[5:] for line in body.splitlines() if line.startswith("data:"))
    msg = json.loads(body)
    if "error" in msg:
        raise RuntimeError(msg["error"])
    return json.loads(msg["result"]["content"][0]["text"])


def search_persons(surname: str, name: str | None = None, birth_from: int | None = None,
                   birth_to: int | None = None, place: str | None = None, limit: int = 50) -> list[dict]:
    res = call("search_persons", surname=surname, name=name, place_of_birth=place,
               birth_from=str(birth_from) if birth_from else None,
               birth_to=str(birth_to) if birth_to else None, limit=limit)
    return res.get("persons", [])


def get_person(contributor: str, ext_id: str) -> dict:
    return call("get_person", contributor=contributor, ext_id=ext_id)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("surname")
    ap.add_argument("name", nargs="?")
    ap.add_argument("--born", help="year range, e.g. 1780-1800")
    ap.add_argument("--place")
    a = ap.parse_args()
    lo, hi = (int(x) for x in a.born.split("-")) if a.born else (None, None)
    for p in search_persons(a.surname, a.name, lo, hi, a.place):
        parents = ", ".join(f"{q.get('name', '')} {q.get('surname', '')}".strip() for q in p.get("parents_list", []))
        print(f"{p.get('name')} {p.get('surname')} *{p.get('date_of_birth', '?')} "
              f"{p.get('place_of_birth', '')} | parents: {parents or '-'} | by {p['contributor']}")


if __name__ == "__main__":
    main()
