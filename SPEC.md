# Project: Slovenian family-tree search website (test version)

## Context
I want to build a small web service that automatically builds a person's family tree from Slovenian Catholic parish registers on Matricula (https://data.matricula-online.eu/en/slovenia/). This first version is **non-commercial**: only family members test it, using one-time access codes that I hand out. There are **no payments** yet, but keep the structure clean so Stripe can be added later.

I'm an ML engineer (Python is my main language). Keep the codebase small and tidy: few files, no clutter, no unused boilerplate.

## How to work with me
- **Before you start,** ask me everything that's unclear or where my preference matters (for example my laptop's OS, my GitHub username, design choices, library choices). Batch the questions; don't ask one at a time.
- **While building,** stop and ask me whenever you hit a decision with real trade-offs, or find that something in this spec doesn't work as described (e.g. Matricula behaves differently than assumed). Don't silently work around it.
- Build in the milestones below and stop after each one, so I can test it and give feedback.

## Architecture
1. **Frontend: static site on GitHub Pages.** Plain HTML/CSS/JS or a small static generator. No server-side code. Deploy with GitHub Actions. All user-facing text is in **Slovenian**. Keep all strings in one translation file, so English (for the diaspora) can be added later without code changes.
2. **Supabase (free tier) as database and mailbox** between the site and my laptop. The site talks to it with the public anon key, only through Postgres RPC functions protected by Row Level Security. The site never reads or writes tables directly.
3. **Worker on my laptop:** a Python script that polls Supabase about once a minute for queued requests and processes **one at a time**. My laptop doesn't need to be reachable from the internet. For each request it runs **Claude Code in headless mode (`claude -p`)** on my own Claude subscription, which does the research. The worker then validates the result and uploads it.
4. **Email notification:** the worker sends emails through SMTP (credentials in `.env`). A Gmail account with an app password is fine for testing.

**My laptop is slow, so keep it light:** no browser automation and no Chrome. Fetch Matricula pages and images with plain Python HTTP requests, and process one request at a time. Claude Code runs in the terminal; the model itself runs on Anthropic's side.

## Personal data (GDPR basics)
- Create the Supabase project in an **EU region**.
- Collect only what's needed: the email address, the ancestor details, and the relationship to the user. **Don't ask for the names of living people.**
- Add a short privacy notice in Slovenian covering what is stored, why, for how long, and how to request deletion.
- Automatically delete a request's email address **30 days** after the tree is delivered. The admin CLI also gets a command that deletes a request completely.
- Delete the worker's local working files for a request (cache excepted) once it is done. Never log email addresses.

Secrets go in a local `.env` that is git-ignored: the Supabase service-role key, SMTP credentials, etc. Only the anon key and the project URL may appear in the frontend.

## Database (Supabase)
- `access_codes`: code, created_at, used_at, request_id. Codes are one-time use.
- `requests`:
  - id
  - secret `token`: a long random value that is used in the result URL
  - status: `queued` / `running` / `needs_input` / `waiting_limit` / `rejected` / `done` / `failed`
  - input fields
  - email
  - progress messages (generation by generation)
  - open questions and answers
  - result JSON
  - timestamps
- RPC `submit_request(code, …fields)` (SECURITY DEFINER): checks the code and consumes it **atomically**, creates the request, and returns the token. Invalid or used code → a clear error message in Slovenian.
- RPC `get_request(token)`: returns status, progress, open questions and result for that token only.
- RPC `answer_question(token, question_id, answer)`: stores the user's answer.
- Give me a single SQL migration file to paste into the Supabase SQL editor.

## Website pages (Slovenian)
1. **Landing page.** What the service does and how it works. It must also explain that the user should enter their **oldest known ancestor**. There's no fixed year limit: the scope check verifies that the relevant book is online. Matricula hides individual pages (e.g. index pages) that contain entries younger than about 100 years. Coverage differs by region: the Ljubljana and Maribor archdioceses are well covered, the Koper diocese (Primorska) only partly. Briefly describe how to get those details at the *upravna enota*: extracts from the civil register, written consent for living people, and close family for deceased people. Add a short privacy note.
2. **Request form, as a short step-by-step wizard** (3–4 steps, a progress indicator, the ability to go back, clean and serious design, not chatbot-like):
   - **Step 1:** the one-time code.
   - **Step 2: the oldest known ancestor.**
     - Required: first name, surname, approximate birth year (or range), village.
     - Optional: house name/number, parish, parents' names if known.
   - **Step 3:**
     - the ancestor's relationship to the user (dropdown: oče/mati, dedek/babica, praded/prababica, prapraded/praprababica, drugo)
     - an optional free-text field "Kaj še veste?" (what else do you know), which the AI search reads as hints
   - **Step 4:** contact email, a consent checkbox, and a summary to confirm.

   After submitting, redirect to the result page.
3. **Result page** (`/r/?t=<token>`). The page is the main channel to the user; email only notifies.
   - **Persistence:**
     - The user can leave and come back at any time. Show a clear note: "Shranite to povezavo" (save this link), with a copy button. The link is also emailed right after submitting.
     - Everything is stored in Supabase, so nothing depends on the page staying open.
   - **While the search runs:** show the status and the live progress messages (poll every ~20 s).
   - **Questions to the user:**
     - If the search hits ambiguity (e.g. two candidates with the same name), the page shows "Vprašanje za vas" with the options (plus "ne vem" and an optional comment), and the user answers there. Answers can't be changed once sent.
     - The worker emails the user when a question appears.
     - If it isn't answered within 7 days, send one reminder. After 14 days, continue with the most likely option, marked as low confidence.
     - Meanwhile the search continues on the other branches; only the affected branch waits.
   - **When it's done:** an **interactive pedigree tree**.
     - "Vi" (the user) at the bottom, connected to the starting ancestor through the stated relationship (the generations in between are shown as placeholders, without names). Older generations above.
     - Zoom and pan, mobile-friendly.
     - Clicking a person opens a panel with their name, birth/baptism, marriage and death dates and places, house name/number, and **links to the exact Matricula page(s)** used as sources.
     - Show the **confidence of each person/link** (visible but subtle, e.g. a coloured dot with a legend: zanesljivo / verjetno / negotovo), plus a short explanation of why in the person panel.
     - Use a lightweight library (e.g. D3 or family-chart).
     - Do **not** copy Matricula images onto the site: their licence is CC BY-NC-ND, so link to them only.
   - **Export:** a "Prenesi GEDCOM" button producing **GEDCOM 5.5.1, UTF-8**, so it imports into Ancestry, MyHeritage, FamilySearch and Gramps.
     - Include the events, places and family links.
     - Include each Matricula link as a source citation (SOUR/PAGE/NOTE), and the confidence as a note.
     - Validate the export with a GEDCOM validator or an import test (e.g. into Gramps), and tell me how you tested it.

## The search (worker + Claude Code)
**Milestone A (do this first):** inspect how Matricula is structured. I mean the parish pages, the book lists with register type and date ranges, the viewer, and how page images can be fetched. Then write a Python helper module `matricula.py`:
- find the parish/parishes for a village
- list books by type (baptism/marriage/death/status animarum) and year range
- fetch specific page images to a local cache (`cache/`)
- return a stable link to each page in the viewer

Be polite: about 1 request per second, cache everything, and identify with a sensible user agent. Test it on one Gorenjska parish and show me the results. Before writing it, check whether an open-source Matricula MCP server or client already exists (one called `matricula-mcp` was reported), and reuse it if it's sound. If not, write your own.

**Accuracy benchmark (decision gate, before building the full search).** Reading errors compound: one wrong parent-child link ruins every generation above it, and an LLM can misread a name into a plausible but wrong one without any visible sign. So measure first:
- I'll give you part of my own family tree, already verified manually, as ground truth: names, dates, and the Matricula pages for about 20–30 entries.
- Have Claude read those pages cold. Measure accuracy on the fields that matter: given name, surname, date, house number/name, village, and parents' names.
- Then run the search procedure for 2–3 generations from one of my ancestors, and measure the share of correct parent-child links.
- Report the results to me, with typical error types. We then decide together whether the automatic mode is good enough, or whether review mode (below) should be the default.
- Also suggest whether a dedicated handwriting model (e.g. Transkribus) would be worth testing alongside it.

**Slovenian Genealogical Index (indeks.rodoslovje.si).** The Slovenian Genealogical Society runs an index of family trees contributed by genealogists, plus transcribed records, with a read-only MCP connector at `indeks-api.rodoslovje.si/mcp`.
- First check its terms of use (and its GitHub repo) and tell me whether automated use is allowed. If it's unclear, ask me before using it.
- If it's allowed, the search should check the index first for each person, and use matches only as **hints** (e.g. a likely birth year or parents' names). Every person must still be confirmed in the Matricula source before being marked as confident.
- Mention in the person panel when the index was used, and credit the contributing genealogist.

**Scope check before any AI is used (plain Python, no Claude).** When the worker claims a request:
- Use Matricula metadata to find the parish(es) for the village and the books covering the birth-year range.
- Estimate how many pages would have to be searched to find the starting ancestor's baptism: books × years × page counts. Prefer name indexes where they exist, because they cut the estimate a lot.
- **Refuse** the request (status `rejected`, with a friendly Slovenian explanation saying what to add) if any of these hold:
  - the village can't be matched to a parish
  - the birth range is wider than 10 years
  - the place is a large town parish (e.g. Ljubljana city parishes) and there is no house number or parents' names
  - the estimated pages exceed a configurable limit (default 150)
  - the relevant books aren't online. In that case suggest entering that person's parents instead, if known.
- A rejected request gives the code back, so the user can try again with better details.

**Search procedure** (written as the prompt the worker passes to `claude -p`, together with the request data):
- Start from the given ancestor (generation 0) and go **3 generations up** (parents, grandparents, great-grandparents; up to 14 ancestors). Make the depth a config setting. Work **breadth-first**: finish each generation before moving up.
- Use the user's free-text hints, but treat them as unverified.
- For each person, find the baptism, marriage and death entries where possible. Work the way a genealogist would:
  - the marriage entry gives the age and the parents, so you know the baptism year
  - house numbers and house names connect entries
  - use name indexes in the books when they exist
  - death books give the age at death
- Use `matricula.py` through Bash to fetch only the pages needed, and read the images with the Read tool. Entries are handwritten Latin/German/Slovenian, often in Kurrent script.
- For each person, record the transcription of each relevant entry **plus a plain Slovenian translation/explanation** (users can't read Latin or Kurrent, so a bare link proves nothing to them), the source page links, a confidence level (high/medium/low) and a one-sentence reason. Confidence and translations are shown to the user.
- **Confidence rules:**
  - "High" requires the link to be supported by at least two consistent pieces of evidence: e.g. the marriage entry names the parents *and* the baptism date matches the stated age, or the house number matches across records.
  - A single record with no cross-check is at most "medium".
  - Any conflict (age, names, house) means "low", with the conflict explained.
- **Review mode** (config flag `REVIEW_BEFORE_PUBLISH`, default off): when on, finished trees wait for my approval in the admin CLI. The CLI shows each low/medium link with its transcription and source link, lets me fix or cut a branch, then publishes.
- **When a choice is genuinely ambiguous** and the user might know the answer (e.g. two candidates), write a question with options to the questions file. The worker publishes it and pauses that branch. Ask at most 3 questions per request, and keep them short and plain for non-experts.
- Limits: a maximum number of pages per person and an overall turn budget. If a line can't be found, mark it as "not found" and continue with the others.
- Append progress lines (e.g. "Generacija 2: najdenih 3 od 4") to a progress file. The worker uploads these.
- The final output is **JSON following a defined schema** (persons, parent links, events, sources, confidence). The worker validates it against the schema before uploading. GEDCOM is generated from this JSON.

**Worker behaviour:**
- Poll, claim a request (`running`), run `claude -p` with the restricted tools it needs, stream progress, publish questions (`needs_input`, with an email to the user), resume when answers arrive, validate, upload the result, send the email with the result link, and mark the request `done`.
- If Claude usage limits are hit, set `waiting_limit` and retry later without losing work. Resume from the cache and the partial results.
- On other errors, set `failed`, record an error message, and email me.
- Log to one rotating log file. Provide a simple way to run it in the background on my laptop.

## Admin CLI (Python)
- generate N one-time codes and print them
- list requests with their status
- re-run or reset a request
- delete a request completely

## Milestones (stop after each and ask for feedback)
1. `matricula.py` plus a test on one parish (Milestone A above), plus a check of the rodoslovje index terms and MCP connector.
1b. **Accuracy benchmark on my verified tree. Stop and discuss the results with me before going further.**
2. Supabase SQL migration, RPCs and the admin CLI for codes.
3. Website: landing page, wizard form and result page (including questions and the GEDCOM export), using a **fake result JSON** so I can test the tree UI before the real search works. Deployed to GitHub Pages.
4. Worker with a dry-run mode (fake agent, including a fake question), then the real `claude -p` search.
5. End-to-end test with one real request from me.

## Deliverables
- A clean repo: `site/`, `worker/`, `supabase/migration.sql`, `README.md`.
- A README with exact setup steps: creating the Supabase project, running the migration, setting up `.env`, enabling GitHub Pages, starting the worker, and generating codes.
