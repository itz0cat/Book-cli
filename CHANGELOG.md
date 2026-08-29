# Changelog

All notable changes to **Book-CLI** are documented in this file.

## [5.0.0] - 2026-08-29
### Added
- **Built-in Terminal Reader (`core/reader.py`)**:
  - Support for reading EPUB, PDF, TXT, and Markdown files in the terminal.
  - Reading state persistence in `~/.book-cli/reading_state.json` (remembers position per file).
  - Table of Contents navigation, bookmarks, and in-text substring search.
  - Page copy to clipboard via `termux-clipboard-set` or `xclip`.
  - `book --read <file>` and `book --library` commands.
- **Reading & Search History**:
  - Persistent activity log stored in `~/.book-cli/history.json`.
  - `[4] Repeat Last Search` quick menu option.
  - `[3] Reading History` view in menu.
- **Pagination**:
  - Paginated search results view (5 results per page) with `[n]ext`, `[p]rev`, `[d]ownload`, and `[r]ead` actions.
- **Setup Wizard (`book --setup`)**:
  - Interactive configuration wizard to set concurrency, export formats, plain mode, and shadow libraries.
- **New CLI Flags**:
  - `--json-only` for piping raw JSON output.
  - `--explain-confidence` to inspect confidence scoring breakdowns.
  - `--author-only` for catalog browsing by author.
  - `--best-first` and `--best-last` ordering controls.

### Fixed
- **Unicode-Safe Confidence Scoring**:
  - Fixed bug where non-Latin scripts (Devanagari, CJK, Cyrillic, Arabic) were stripped by ASCII-only regex and scored flat 25%.
- **Screen Clearing**:
  - Added clean screen clearing between interactive menu loops and back-navigation.
- **Result Ordering**:
  - Default `best_last` ordering on terminal displays so the top match is visible immediately above the prompt without scrolling.

---

## [4.0.0] - 2026-08-29
### Added
- **Database Scale to 1000+ Sources**:
  - Expanded `sites.json` from 738 to 1,026 verified unique sources.
  - Added Cookbooks, Travel guides, History & Genealogy, Sci-Fi/Fantasy, Horror, Romance, Screenplays, Sheet Music, Educational OER, Think Tanks, Health, Law, and Regional languages.
- **Async Concurrency (`asyncio` + `aiohttp`)**:
  - Replaced sequential querying with bounded async requests (`max_concurrent: 40`).
  - Added `per_site_timeout_seconds` and `total_search_timeout_seconds`.

---

## [3.0.0] - 2026-08-29
### Added
- Multi-source autocomplete & suggestion engine (`core/suggest.py`).
- AniList GraphQL and MangaDex API search integrations.
- Noise-free search fallbacks separation.

---

## [2.0.0] - 2026-08-29
### Added
- Expanded sites database from 100 to 700+ repositories.
- HTTP Range streaming resumable downloader (`core/downloader.py`).
- Multi-format exporter (`JSON`, `CSV`, `Markdown`, `HTML`).

---

## [1.0.0] - 2026-08-29
### Added
- Initial release of Book-CLI with Internet Archive, Open Library, Google Books, and Gutendex aggregators.
