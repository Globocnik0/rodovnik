# Handoff (status as of 2026-12-23)

The full spec lives outside this repo (private prompt file). Summary of where things stand:

## Done
- Milestone 1: `worker/matricula.py` (metadata only) and `worker/rodoslovje.py` work.
- Parish index: `python matricula.py find <village>` builds `cache/parishes.json` the first time it runs (~12 min, 723 parishes).
- Benchmark 1b, round 1: 6 verified pages from 1877–1907, 49/53 fields correct (92 %). All 4 errors were marked "(?)": two mothers' maiden names, one margin death date, one illegible margin note. Runner: `worker/benchmark.py`. Its data in `work/benchmark/` is private and not in git.

## Decisions so far
- Images: Matricula refuses image requests from scripts (404/403). No workaround without permission; an email to ICARUS (info@icar-us.eu) was sent on 2026-12-05 and is waiting for a reply. If they allow it, fetch images with a headless browser (Playwright). Until then, images come only from `cache/images/` (`image_path()`).
- rodoslovje index (public MCP, no terms published): use now, hints only, credit contributors. `-matricula` contributors are transcribed register indexes with house numbers, which are the best hints.
- Worker runs on Windows natively (Python 3.12 venv, Task Scheduler).
- Repo is public (GitHub Pages). Never commit GEDCOM files, the prompt file, `work/` or `cache/`.

## Known issues
- Village → parish by distance is unreliable (Voglje is in Šenčur, but Trboje is closer; "Vrsno" is ambiguous). Plan: ask for village + municipality in the form, check the 2–3 nearest parishes, and confirm via rodoslovje `-matricula` records.
- Benchmark lacks older pages (1750–1850 Kurrent/Latin) and the parent-link test.

## Next
1. Milestone 2: `supabase/migration.sql` (tables, RLS, RPCs) and the admin CLI for codes.
2. Milestone 3: site (landing, wizard, result page with tree, GEDCOM export) on a fake result JSON, deployed via GitHub Actions to Pages.
3. Benchmark round 2 on older pages once the owner has verified ~15 entries.
