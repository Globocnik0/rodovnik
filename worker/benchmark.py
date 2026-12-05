"""Accuracy benchmark: Claude reads register pages cold via `claude -p`.

Expects work/benchmark/pages/<id>.jpg and work/benchmark/truth.json
({id: {"book": "...", "entry": {...}}}). Only the book description goes into the
prompt; the expected entry never does. Raw readings go to work/benchmark/out/.

  python benchmark.py [--model opus] [ids...]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "work" / "benchmark"

PROMPT = """You are transcribing a handwritten Catholic parish register page from Slovenia
(Latin, German or Slovenian, possibly Kurrent script). Register: {book}.

Read the image file {image} with the Read tool. Transcribe EVERY entry on the page.
For each entry give, where present: date (ISO, use the event date: baptism/birth or
marriage), names (child or groom/bride), sex, house number and village, ages,
father, mother (with maiden name), parents' occupations or house status,
grandparents, witnesses/godparents, and any margin notes (later marriage/death notes).
Copy names as written, then give the modern Slovenian form in brackets if you know it.
Mark uncertain readings with (?). Do not guess to fill gaps.

Answer with JSON only: {{"entries": [{{...}}, ...]}}"""


def read_page(pid: str, book: str, model: str | None) -> str:
    image = ROOT / "pages" / f"{pid}.jpg"
    cmd = ["claude", "-p", PROMPT.format(book=book, image=image.as_posix()),
           "--allowedTools", "Read", "--output-format", "text"]
    if model:
        cmd += ["--model", model]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=900)
    if res.returncode:
        raise RuntimeError(res.stderr[-2000:])
    return res.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--model")
    a = ap.parse_args()
    truth = json.loads((ROOT / "truth.json").read_text(encoding="utf-8"))
    out = ROOT / "out" / (a.model or "default")
    out.mkdir(parents=True, exist_ok=True)
    for pid in a.ids or truth:
        print(f"reading {pid} ...", flush=True)
        try:
            (out / f"{pid}.txt").write_text(read_page(pid, truth[pid]["book"], a.model), encoding="utf-8")
        except Exception as e:   # keep going; report at the end
            print(f"  {pid} failed: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
