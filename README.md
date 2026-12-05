# Rodovnik

Builds a family tree from Slovenian Catholic parish registers on
[Matricula Online](https://data.matricula-online.eu/en/slovenia/). Test version, non-commercial.

> Status: milestone 1. Matricula metadata and the rodoslovje index client work.
> Page images are **not** fetched automatically: Matricula does not serve them to
> scripts, and permission has been requested. Until then, images are read from `cache/images/`.

## Layout
- `worker/matricula.py`: parishes, books by type/years, page lists, viewer links (1 req/s, cached in `cache/`)
- `worker/rodoslovje.py`: read-only client for the [Slovenian Genealogical Index](https://indeks.rodoslovje.si) (hints only, contributors credited)

## Setup (Windows)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -r worker\requirements.txt
cd worker
..\.venv\Scripts\python matricula.py find "Poženk"
..\.venv\Scripts\python matricula.py books https://data.matricula-online.eu/en/slovenia/ljubljana/cerklje-na-gorenjskem/ --kind baptism --from 1780 --to 1830
..\.venv\Scripts\python rodoslovje.py Globočnik --born 1780-1830
```
