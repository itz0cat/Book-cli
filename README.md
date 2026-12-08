<div align="center">

# 📚 Book-CLI
### Multi-Source Book Search & Built-in Terminal Reader

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows%20WSL%20%7C%20Termux-brightgreen.svg)]()
[![Sources Indexed](https://img.shields.io/badge/sources-1000%2B%20Indexed-purple.svg)]()

*A fast, concurrent command-line tool to search, find, and download books, research papers, light novels, manga, and public domain texts across **1,000+ digital libraries and repositories**, featuring a built-in terminal EPUB/PDF reader.*

</div>

---

## 📸 Screenshots

![book-cli real search output including Indic Devanagari query](docs/screenshots/book-cli-search.png)

![book-cli live search animation](docs/screenshots/book-cli-search.gif)

## 🌟 Features

* **1,000+ Digital Sources**: Searches open APIs and digital archives concurrently (Internet Archive, Open Library, Project Gutenberg, Google Books, Semantic Scholar, CrossRef, AniList, MangaDex, university repositories, and national libraries).
* **High-Speed Async Concurrency**: Built with `asyncio` and `aiohttp` using bounded semaphores to scan sources in seconds without overwhelming system resources.
* **📖 Built-in Terminal Reader**: Read downloaded EPUB, PDF, and TXT files directly in your terminal with table of contents navigation, bookmarks, progress saving, and text search (inspired by `epr` and `lue`).
* **Smart Suggestions**: Autocomplete and type-ahead suggestions using local caching, Open Library, Google Books, and AniList GraphQL.
* **Unicode-Safe Match Scoring**: Preserves Devanagari, Japanese (Kanji/Kana), Chinese, Korean, Cyrillic, and Arabic scripts for accurate multilingual confidence scoring.
* **Resumable Downloads**: Stream book files directly to disk with HTTP `Range` resume support.
* **Multi-Format Export**: Save searches automatically in `JSON`, `CSV`, `Markdown`, or dark-mode `HTML`.
* **Clean Terminal UI**: Paginated card output with screen clearing, customizable ordering (`best_last` / `best_first`), and `--plain` / `--json-only` modes.

---

## 💻 Installation

### Option 1: Install with `pip` (Recommended)

```bash
pip install git+https://github.com/itz0cat/Book-cli.git
```

---

### Option 2: Clone and Install Manually

```bash
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -r requirements.txt
sudo ./install.sh
```

---

### Option 3: Platform Specific Instructions

<details>
<summary><b>🐧 Debian / Ubuntu / Linux Mint / Kali</b></summary>

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-rich git
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -e .
```
</details>

<details>
<summary><b>🐧 Arch Linux / Manjaro</b></summary>

```bash
sudo pacman -Syu python python-pip python-rich git
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -e . --break-system-packages
```
</details>

<details>
<summary><b>🐧 Fedora / RHEL</b></summary>

```bash
sudo dnf install -y python3 python3-pip python3-rich git
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -e .
```
</details>

<details>
<summary><b>🍎 macOS (Homebrew)</b></summary>

```bash
brew install python git
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip3 install -e .
```
</details>

<details>
<summary><b>🪟 Windows (WSL / PowerShell)</b></summary>

**Using WSL (Recommended):**
```bash
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -r requirements.txt
python3 main.py
```

**Using PowerShell:**
```powershell
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
pip install -r requirements.txt
python main.py
```
</details>

<details>
<summary><b>📱 Termux (Android)</b></summary>

```bash
pkg update && pkg install -y python git
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli
./install.sh
```
</details>

---

## 🚀 Usage

### 1. Interactive Menu
Launch the interactive menu:
```bash
book
```

---

### 2. Command-Line Search

```bash
# Basic search
book "Clean Code"

# Search with author filter
book "The Pragmatic Programmer" --author "David Thomas"

# Search by author catalog directly
book --author-only "Isaac Asimov"

# Search Manga / Light Novels
book "Your Name"
book "Solo Leveling"

# Search Indian / Traditional texts (Unicode-safe)
book "Maha Indrajal"
book "Bhagavad Gita"
```

---

### 3. Built-in Terminal Reader

```bash
# Open an EPUB or PDF directly
book --read downloads/Clean_Code.pdf

# Resume last read book session
book --read

# View downloaded books library & progress
book --library
```

**Reader Keybindings:**
* `Space` / `Enter` / `n`: Next page
* `p` / `b`: Previous page
* `g <page>`: Jump to page number
* `t`: Table of Contents
* `b`: Add bookmark
* `B`: View saved bookmarks
* `/`: Search text within book
* `c`: Copy current page to clipboard
* `q`: Quit and save reading progress

---

### 4. Direct Downloading & Piping

```bash
# Download result #1 directly
book "Clean Code" --download 1

# Export to Markdown or HTML
book "Machine Learning" --format md
book "Data Structures" --format html -o results/dsa.html

# Raw JSON output for shell pipes / scripts
book "Dune" --json-only | jq .
```

---

## ⚙️ CLI Reference

| Option | Flag | Description |
| :--- | :--- | :--- |
| `query` | — | Book title or search keywords |
| `--author` | `-a` | Filter / boost score by author name |
| `--author-only` | — | Search catalog by author name |
| `--download` | `-d` | Download result by index (e.g. `-d 1`) |
| `--read` | — | Open a book in the terminal reader |
| `--library` | — | View downloaded books and progress |
| `--setup` | — | Launch interactive configuration wizard |
| `--format` | `-f` | Export format: `json`, `csv`, `md`, `html` |
| `--output` | `-o` | Custom export output filepath |
| `--reload` | `-r` | Reload a saved JSON search file |
| `--explain-confidence` | — | Print breakdown of match scoring |
| `--json-only` | — | Output raw JSON only |
| `--plain` | — | Plain text mode (no colors or rich formatting) |
| `--best-first` | — | Show highest match first |
| `--best-last` | — | Show highest match last (default on mobile) |
| `--no-suggestions` | — | Disable type-ahead search suggestions |
| `--show-all-sources` | — | Show all fallback manual search links |
| `--include-shadow-libraries` | — | Include shadow libraries & mirrors (opt-in) |
| `--interactive` | `-i` | Launch interactive menu |

---

## 🌐 Indexed Sources (1,000+)

Check total configured sources:
```bash
python3 -c "import json; print(f'Total sources: {len(json.load(open(\"sites.json\")))}')"
```

* **General & Archival**: Internet Archive, Open Library, Project Gutenberg, Google Books, Standard Ebooks, HathiTrust, Library of Congress, Wikisource, Gallica BnF, etc.
* **Academic & Research**: Semantic Scholar, arXiv, CrossRef, PubMed Central, JSTOR, DOAB, OAPEN, CORE, SSRN, ResearchGate, etc.
* **Cookbooks & Food**: Epicurious, Food & Wine, Cookbook Archive, Feeding America (MSU), America's Test Kitchen, Bawarchi, Tarla Dalal, etc.
* **Travel & Guidebooks**: Lonely Planet, Rough Guides, Fodor's, Frommer's, World Travel Guide, Bradt, Rick Steves, Moon, etc.
* **History & Genealogy**: FamilySearch, Ancestry, Findmypast, GenealogyBank, Fold3, British History Online, Old Bailey Proceedings, etc.
* **Sci-Fi, Fantasy & Horror**: Tor/Reactor, Gollancz, Baen Ebooks, SFWA, Angry Robot, Orbit, Weird Tales, PulpGen, Cemetery Dance, etc.
* **Manga & Light Novels**: AniList, MangaDex, Novel Updates, Wuxiaworld, Light Novel Pub, Read Light Novel, etc.
* **Screenplays & Scripts**: Script Slug, SimplyScripts, The Daily Script, IMSDb, Weekly Script, etc.
* **Sheet Music & Theory**: IMSLP Petrucci Music Library, Musopen, 8notes, Free-Scores, Musescore, etc.
* **Open Educational Resources**: OpenStax, CK-12, Saylor Academy, MERLOT, OER Commons, LibreTexts, MIT OpenCourseWare, etc.
* **Think Tanks & Policy**: Brookings Institution, RAND Corporation, Cato Institute, Heritage Foundation, CFR, Chatham House, Carnegie, etc.
* **Medical & Health**: NCBI Bookshelf (NIH), MedlinePlus, Cochrane Library, National Academies Press (NAP), Merck Manuals, WHO IRIS, etc.
* **Law & Legal**: Cornell LII, Casebriefs, Oyez, Quimbee, H2O Open Casebooks (Harvard Law), CALI eLangdell, etc.
* **Philosophy**: Stanford Encyclopedia of Philosophy (SEP), IEP, Early Modern Texts, Marxists Internet Archive, Anarchist Library, etc.
* **Regional Languages**: Hindi, Sanskrit, Spanish, Portuguese, French, German, Italian, Chinese, Japanese, Korean, Arabic, Urdu, Bengali, Tamil, Turkish, Polish, Dutch, Persian, Russian, Hebrew, Vietnamese, and African literature archives.
* **University Libraries**: Stanford, Berkeley, Princeton, Cornell, Columbia, Oxford, Cambridge, Tokyo, Tsinghua, Seoul National, Cairo, Cape Town, Sydney, Melbourne, and 200+ global university archives.

---

## ⚖️ Legal Disclaimer

Book-CLI is developed for educational, academic research, and metadata indexing purposes. Unofficial shadow libraries are disabled by default. Users are responsible for complying with local copyright laws.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
