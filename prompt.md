# Project: Book — Scale to 1000+ Sources + Concurrent Search (v4)

## Overview

Two changes to the existing **Book-cli** project:

1. **Expand `sites.json` from 700+ to 1000+ unique sources.**
2. **Make the search concurrent** so scanning 1000+ sites doesn't take
   forever on a phone connection — use async/threaded requests instead of
   sequential ones, with sane limits so it doesn't overwhelm the device or
   get rate-limited/blocked by sites.

---

## Part 1 — Expand to 1000+ Sources

Add ~300+ more entries on top of the current 700+, filling gaps in
existing categories and adding a few new ones. Follow the same
`sites.json` schema and dedup rules already established (normalize domain,
no duplicate keys, `legitimate: true/false` flag, category tag).

### New categories to add

**University & National Digital Libraries** (expand beyond the few already listed)
Examples to include: Stanford, Berkeley, Princeton, Cornell, Columbia, UCL,
Edinburgh, Toronto, McGill, ANU, Tokyo, Delhi University, Peking University,
Tsinghua, Seoul National, Cairo University, University of Cape Town,
Bibliothèque nationale de France (dup-check w/ Gallica), Deutsche
Nationalbibliothek, National Library of Australia (dup-check w/ Trove),
National Diet Library (Japan), National Library of Korea, National Library
of China, DPLA (Digital Public Library of America)

**Cookbook / Food Writing**
epicurious.com (recipes+books), foodandwine.com, cookbookarchive.org,
feedingamerica.lib.msu.edu, food52.com (books section), americastestkitchen.com

**Travel Writing / Guidebooks**
lonelyplanet.com, roughguides.com, fodors.com, frommers.com,
worldtravelguide.net

**History / Genealogy**
familysearch.org, ancestry.com (metadata/records), findmypast.com,
genealogybank.com, fold3.com, britishhistory.ac.uk, oldbaileyonline.org

**Science Fiction / Fantasy Specific**
tor.com, gollancz.co.uk, baen.com, sfwa.org (metadata), tor-forge.com,
angryrobotbooks.com, orbitbooks.net

**Horror / Pulp**
weirdtales.net, pulpgen.com, pulpint.com, darkfuse.com

**Romance**
harlequin.com, avonbooks.com, entangledpublishing.com, ripublishing.com

**Cookbooks continued / Regional cuisine texts**
bawarchi.com (Indian recipes/books), vegrecipesofindia.com (books section)

**Screenplays / Scripts**
scriptslug.com, simplyscripts.com, dailyscript.com, imsdb.com, weeklyscript.com

**Sheet Music / Music Theory Books** (adjacent to books, often bundled)
imslp.org, musopen.org, 8notes.com, free-scores.com

**Test Prep / Educational**
khanacademy.org (resources), openstax.org, ck12.org, saylor.org,
merlot.org, oercommons.org, libretexts.org

**Government Reports / Think Tanks**
brookings.edu, rand.org, cato.org, heritage.org, cfr.org, chathamhouse.org,
carnegieendowment.org

**Medical / Health Texts**
ncbi.nlm.nih.gov/books (NCBI Bookshelf), pubmed.ncbi.nlm.nih.gov (metadata),
medlineplus.gov, cochranelibrary.com, who.int (dup-check), nap.edu
(National Academies Press — fully free PDFs)

**Law School / Legal Texts**
casebriefs.com, oyez.org, law.cornell.edu (LII), justia.com (dup-check),
findlaw.com (dup-check)

**Philosophy Specific**
plato.stanford.edu (Stanford Encyclopedia — not books but heavily
book-adjacent reference), earlymoderntexts.com, marxists.org (archive),
existentialcomics.com (adjacent, low priority)

**Additional Regional — African languages**
africanbookscollective.com, bookshy.co (African lit metadata),
kenyabooks.com, nigeriabooks.com

**Additional Regional — Southeast Asian**
scribd.com (dup-check), fixi.my (Malay), goodnovel.com (dup-check),
thairath.co.th (books section), wattpad.com (dup-check, huge SEA userbase)

**Additional Regional — Hebrew**
benyehuda.org (Hebrew public domain texts), hebrewbooks.org, nli.org.il
(National Library of Israel)

**Additional Regional — Vietnamese**
sachvui.com, vnthuquan.net, tve-4u.org

**Newsletter / Substack-style long-form (book-length serialized nonfiction)**
substack.com (search), medium.com (long-read books/series)

---

## Part 2 — Concurrent Search Implementation

### Problem
Sequentially checking 1000+ sites one at a time is far too slow, especially
over mobile data. Need concurrent requests, but must avoid:
- Overwhelming the phone's CPU/RAM (Termux devices are often 2-4GB RAM)
- Getting IP-banned/rate-limited by aggressive sites
- Silent hangs on slow/dead domains blocking the whole batch

### Required approach: `asyncio` + `aiohttp` (already a dependency)

The project already uses `aiohttp` (per Book-cli's requirements). Use
`asyncio.gather` with a **bounded semaphore** to cap concurrency — this is
the same pattern already proven in `aliens_eye` (our other project), reuse
that approach here rather than introducing threads separately.

```python
import asyncio
import aiohttp

MAX_CONCURRENT = 40  # tune based on device — configurable in config.json

async def search_site(session, semaphore, site_name, site_config, query):
    async with semaphore:
        try:
            async with session.get(
                site_config["search_url"].format(query=query),
                timeout=aiohttp.ClientTimeout(total=8),
            ) as resp:
                return await parse_result(site_name, resp)
        except (asyncio.TimeoutError, aiohttp.ClientError):
            return None  # skip dead/slow sites silently, don't block others

async def search_all(sites: dict, query: str):
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    async with aiohttp.ClientSession() as session:
        tasks = [
            search_site(session, semaphore, name, cfg, query)
            for name, cfg in sites.items()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=False)
    return [r for r in results if r is not None]
```

### Why `asyncio` over `threading`/`multiprocessing` here
- Network-bound work (waiting on HTTP responses) is what asyncio is built
  for — no GIL contention, much lower memory overhead than 1000 OS threads,
  which would likely crash a 2-4GB RAM phone.
- `aiohttp` is already a project dependency (used in `aliens_eye` too, per
  our earlier work) — no new dependency needed.
- If the agent strongly prefers a thread pool instead
  (`concurrent.futures.ThreadPoolExecutor`), that's acceptable as a
  fallback, but cap workers to **≤50** and note the higher memory cost in
  a code comment — asyncio is still the better default here.

### Required config additions (`config.json` / `config.example.json`)
```json
{
  "max_concurrent": 40,
  "per_site_timeout_seconds": 8,
  "total_search_timeout_seconds": 90
}
```
- `max_concurrent`: bounded semaphore limit (default 40, lower for
  weaker devices — document this in README as tunable for Termux users)
- `per_site_timeout_seconds`: kill a single slow request without blocking
  the rest of the batch
- `total_search_timeout_seconds`: hard ceiling on the whole search — if
  exceeded, return whatever results have completed so far rather than
  hanging indefinitely (use `asyncio.wait_for` around the whole `gather`)

### Progress display while concurrent search runs
Reuse the existing `rich.progress` bar pattern (already specified in the
original mobile-UI prompt) — show live "X/1000 sites checked, Y found" so
the user isn't staring at a blank screen during the ~90 second window.

### Rate-limit courtesy
- Respect a small per-domain delay if hitting the same domain's multiple
  subpaths (rare here since it's 1 request per site, but check for
  duplicate base-domains in `sites.json` and stagger those specifically)
- Add a descriptive `User-Agent` header identifying the tool (not a
  browser-spoofing one) — same practice as any well-behaved scanner

---

## Deliverables Checklist (v4)

- [ ] `sites.json` expanded to 1000+ unique deduplicated entries
- [ ] `core/searcher.py` rewritten to use `asyncio.gather` +
      `Semaphore(max_concurrent)` pattern shown above
- [ ] `config.json` / `config.example.json` updated with
      `max_concurrent`, `per_site_timeout_seconds`,
      `total_search_timeout_seconds`
- [ ] Live progress bar during concurrent search (reuse existing
      `rich.progress` component)
- [ ] Hard total-timeout wrapper so search always returns within
      `total_search_timeout_seconds` even if some sites hang
- [ ] README updated: note the 1000+ source count, explain
      `max_concurrent` is tunable for lower-RAM devices (Termux/mobile),
      and update the sources-count verification snippet
- [ ] Quick benchmark note in README: rough before/after search time
      (sequential vs concurrent) so users know what to expect


# Project: Book-CLI — Bugfixes + UI/UX Overhaul + Built-in Reader (v5)

## Confirmed Root-Cause Bugs (fix first, before anything else)

1. **`calculate_confidence()` in `core/searcher.py`** strips all non-ASCII
   characters via `re.sub(r'[^a-zA-Z0-9\s]', '', ...)`, which reduces any
   CJK/Cyrillic/Devanagari/Arabic title to an empty string, triggering the
   `return 25` empty-title fallback regardless of actual match quality.
   **Fix:** use Unicode-aware normalization (`unicodedata.normalize`, don't
   strip non-Latin scripts) and only fall back to the `alt_titles`/romaji
   comparison path when the found title's script differs from the query's
   script — never collapse the found title to empty and silently return a
   flat score.
2. **No screen-clear between interactive menu loops** in `main.py`'s
   `interactive_menu()`. Add a `console.clear()` method to `BookConsole`
   (using `rich.console.Console.clear()` or `os.system('cls' if os.name ==
   'nt' else 'clear')` in plain mode) and call it at the top of each loop
   iteration, and after returning from a search back to the menu.
3. **Result display order** — currently `confirmed_results.sort(...,
   reverse=True)` puts the best match first, but on a scrolling phone
   terminal the user has to scroll UP to see it after the list prints. Add
   a `--best-last` / config option `results_order: "best_first" |
   "best_last"` (default `best_last` for interactive/mobile mode) so the
   top match is the last thing printed and visible without scrolling.

---

## Part A — Book-CLI Fixes & Features (20+ points)

1. Fix the CJK/non-Latin confidence scoring bug above (see root-cause #1)
2. Add `console.clear()` calls between menu screens (root-cause #2)
3. Add `best_last` display ordering option (root-cause #3)
4. Add a **persistent reading-history log** (`~/.book-cli/history.json`) —
   every confirmed download or "read online" click gets logged with
   timestamp, so `[2] Reload Past Search` can also show "Recently opened"
   separately from raw saved-search JSON dumps
5. **Deduplicate `[2] Reload Past Search` file list** — currently lists
   every saved JSON by raw filename; show query + date instead
   (`"Your Name Kimi no Na wa" — Aug 29, 2026` rather than the full
   timestamped filename)
6. Add a **search history quick-repeat**: `[4] Repeat Last Search` on the
   main menu
7. Add **pagination** for result lists — don't dump 16+ cards to the
   screen at once on mobile; show 5 at a time with `[n]ext / [p]rev`
8. Add a **"jump to result #"** shortcut instead of always scrolling
9. Fix `main.py`'s single-source-of-truth issue: `interactive_menu()` and
   CLI-arg mode (`main()`) duplicate almost identical result-printing
   logic — refactor into one shared `display_results()` function to avoid
   drift between the two paths
10. Add **retry-with-backoff** for flaky sites in `searcher.py` (currently
    any exception in `_make_request` silently returns `None` with zero
    retry)
11. Add a **"why this score?" debug flag** (`--explain-confidence`) that
    prints which factors (title match, author match, alt-title match)
    contributed to each result's score — useful for users who don't trust
    a low/high score
12. Cache **suggestion API responses** to disk (not just in-memory session
    cache) so repeat searches for common titles don't re-hit AniList/Open
    Library every time — respects the "mobile data awareness" goal from
    earlier prompts
13. Add a **"favorite / bookmark" system** — mark specific results to
    revisit without re-searching, stored separately from search history
14. Add **partial/streaming card rendering** — currently all results wait
    for `search()` to fully finish before any card prints; stream cards to
    the screen as each source resolves (matches the "AI-generated feel"
    complaint below — real polished CLIs show live progress, not a dead
    screen then a wall of text)
15. Improve **error messaging** — silent `except Exception: pass` blocks
    throughout `searcher.py` should at minimum log to a debug file
    (`~/.book-cli/debug.log`) so failures are diagnosable, without
    cluttering the user-facing output
16. Add a **`--json-only` flag** for scripting/piping (distinct from
    `--plain`, which still prints rich-less human text — this one emits
    raw JSON to stdout and nothing else)
17. Validate `sites.json` on startup — warn (not crash) if a `search_url`
    is malformed or a required key is missing, rather than failing silently
    mid-search
18. Add **author-only search mode** (`--author-only "Name"`) to browse an
    author's full catalog rather than requiring a title guess
18b. Add **series/collection detection** — if AniList/Open Library
    indicates a result is part of a series, offer "show other books in
    this series" as a follow-up option
19. Add a **config wizard** on first run (`book --setup`) instead of
    requiring manual `config.json` editing — asks max_concurrent,
    default format, plain vs rich, shadow libraries on/off
20. Add **update-check** — on startup (rate-limited to once/day), check
    GitHub releases for a newer version and print a one-line notice if
    available (non-blocking, never forces update)
21. Improve download filenames — currently `f"{title}.pdf"` can break on
    titles with `/`, `:`, or other filesystem-illegal characters; sanitize
    filenames properly
22. Add **checksum/size display before download confirmation** where the
    source provides `Content-Length`, so users know what they're about to
    pull down on mobile data

---

## Part B — Built-in Reader Feature (20+ points)

Researched existing terminal ebook readers for reference (cite these as
prior art in code comments where patterns are borrowed):
- **`epy`/`epr`** (wustho) — the most established CLI EPUB reader pattern:
  reading-progress percentage, bookmarks, external dictionary integration,
  table-of-contents navigation, remembers last-read file & position per
  book. This is the closest architectural match to what Book-CLI should
  build toward.
- **`lue`** (superstarryeyes) — terminal reader with TTS (Edge TTS /
  Kokoro), supports EPUB/PDF/DOCX/HTML/RTF/TXT/MD, PDF header/footer
  filtering. Good reference for the optional TTS extra.
- **`termpdf.py`** — graphical PDF/EPUB reader inside Kitty terminal
  (image-capable terminals only) — reference for an optional "rich
  terminal" rendering mode, not a baseline requirement since not all
  terminals (including most Termux setups) support inline images.

### Reader feature points

1. New module `core/reader.py` — opens a downloaded EPUB/PDF/TXT directly
   from the CLI: `book --read downloads/<file>.epub`
2. Support **EPUB** first (most common download format from Book-CLI's
   sources) using `ebooklib` + `beautifulsoup4` (already lightweight,
   no new heavy deps)
3. Support **PDF** text extraction via `pymupdf` (fitz) — already common
   in this ecosystem, fast, works well for text-based PDFs
4. Support **plain TXT/MD** trivially (no parsing needed)
5. **Paginated terminal display** — render N lines per screen based on
   `shutil.get_terminal_size()`, critical for phone-width terminals
6. **Reading progress persistence** — save `{"file": ..., "position":
   ..., "percent": ...}` per book to `~/.book-cli/reading_state.json`, so
   `book --read` with no args resumes the last book (matches `epr`'s
   "remembers last read file" behavior)
7. **Table of contents navigation** — parse EPUB's nav/spine, let user
   jump to chapter via `[t]oc` command mid-read
8. **Bookmarks** — `[b]` to bookmark current position, `[B]` to list/jump
   to saved bookmarks
9. **Simple keybindings**: space/enter = next page, `b` = back a page,
   `t` = table of contents, `q` = quit and save position, `/` = search
   within book text
10. **Search-within-book** — basic substring search across extracted
    text, jump to first/next match
11. **Font-independent text wrapping** — use `textwrap` respecting
    terminal width dynamically (recalculates if terminal is resized
    mid-read, relevant since rotating a phone changes width)
12. **Optional TTS extra** (`pip install "book-cli[tts]"`) — wraps
    `edge-tts` (free, no API key, used by `lue`) to read the current page
    aloud; must be fully optional, never a hard dependency (mobile
    data/CPU cost)
13. **Dark/light terminal-aware rendering** — detect terminal background
    if possible, or offer `--reader-theme dark|light` config
14. **"Continue where downloaded" shortcut** — after a successful
    download in the main search flow, offer `[r]ead now` as an inline
    option instead of requiring a separate command
15. **Chapter/section progress indicator** — show "Chapter 3 of 12 — 34%"
    in the status line while reading, not just raw byte offset
16. **Export current page as image/text snippet** — quick `[c]opy` to
    grab current visible text to clipboard (via `termux-clipboard-set` on
    Termux specifically, since that's the target platform — check for the
    binary and fall back gracefully if unavailable)
17. **Multi-book library view** — `book --library` lists all downloaded
    books with progress %, not just the raw `downloads/` file listing
18. **Corrupt/unsupported file handling** — graceful error if a PDF is
    scanned-image-only (no extractable text) rather than showing a blank
    reader; suggest OCR as a future extra rather than crashing
19. **Reading stats** (optional, opt-in) — pages read, books finished,
    stored locally only, never transmitted — small motivational touch,
    similar to how e-reader apps show streaks
20. **Manga/image-based reading mode** — for MangaDex results
    specifically, a basic image-sequence viewer is out of scope for a
    pure terminal (most terminals can't render images), so instead:
    detect manga results and offer `[o]pen in browser` via `termux-open`
    rather than pretending to support in-terminal manga reading
21. Keep the reader **fully optional at the dependency level** —
    `ebooklib`/`pymupdf` go under a `book-cli[reader]` extra, not the
    core install, so users who only want search/download keep a lighter
    install footprint (consistent with the project's existing
    optional-extras pattern for TTS/tui-style features)

---

## Part C — "Doesn't Look AI-Generated" UI/UX Pass

The current UI (ASCII banner, "✨ AI-POWERED" style flourish inherited
from the aliens_eye template, heavy emoji density, generic panel borders)
reads as templated. Concrete changes:

1. **Drop the emoji-per-line density** — keep at most 1-2 meaningful icons
   total (e.g. a small logo mark), not one per menu item/label
2. **Custom, minimal ASCII wordmark** instead of a generic "AI-POWERED"
   banner block — something distinctive and small, shown once at launch,
   not repeated every screen (ties into the clear-screen fix — repeated
   banners are part of why it feels cluttered/spammy)
3. **Consistent, restrained color palette** — pick 2-3 accent colors max
   (e.g. one for confidence-high, one for links, one for dim/secondary
   text) instead of rainbow-per-field coloring
4. **Real terminal conventions** — borrow from tools like `bat`, `exa`,
   `ranger`: subtle borders, no redundant labels ("Read Online:" next to
   an obviously-a-URL string can just be an icon or dim prefix)
5. **Shorter, human-written copy** — replace generic phrasing ("Multi-
   Source Search Tool") with something that sounds like a real maintainer
   wrote it, not a feature-list generator
6. **Remove filler confirmations** — no "Settings updated." after every
   trivial toggle; the UI state change itself is confirmation enough
7. **Real README screenshots/GIF**, not just a features bullet list (also
   raised in the earlier GitHub-suggestions pass — still outstanding)
8. **More deliberate menu structure** — group related options visually
   (e.g. a divider between "search" actions and "library/settings"
   actions) instead of one flat numbered list

---

## Deliverables Checklist (v5)

- [ ] Root-cause bug #1 fixed (Unicode-safe confidence scoring)
- [ ] Root-cause bug #2 fixed (screen clearing between menu loops)
- [ ] Root-cause bug #3 fixed (`best_last` display ordering, default on)
- [ ] All Part A points implemented or explicitly deferred with a reason
      noted in `CHANGELOG.md`
- [ ] `core/reader.py` implemented per Part B, EPUB/PDF/TXT support,
      reading-state persistence, TOC, bookmarks, optional TTS extra
- [ ] UI pass per Part C applied across `utils/console.py` and `main.py`
- [ ] `CHANGELOG.md` entry summarizing this pass (helps toward a real
      v1.0.0 tagged release, per earlier GitHub suggestions)
- [ ] Re-verify `sites.json` count and confidence-scoring self-test after
      changes (quick regression check: search a known non-Latin title and
      confirm it no longer flatlines at 25%)

