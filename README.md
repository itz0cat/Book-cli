<div align="center">

# 📚 Book-CLI
### Multi-Source Book & Document Search Tool

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows%20WSL-brightgreen.svg)]()
[![Sources Indexed](https://img.shields.io/badge/sources-700%2B%20Indexed-purple.svg)]()

*A fast command-line tool to search, find, and download books, research papers, light novels, manga, and public domain texts across **700+ digital libraries and repositories**.*

</div>

---

## 🌟 Features

* **Multi-Source Search**: Aggregates results across open APIs and catalogs (Internet Archive, Open Library, Project Gutenberg, Google Books, Semantic Scholar, CrossRef, AniList, MangaDex, and global library repositories).
* **Smart Suggestions**: Autocomplete and type-ahead suggestions using local caching, Open Library, Google Books, and AniList GraphQL.
* **Confidence Scoring**: Fuzzy title matching and author cross-referencing to rank the most relevant editions first.
* **Resumable Downloads**: Stream book files directly to disk with HTTP `Range` resume support.
* **Export Options**: Save searches automatically in `JSON`, `CSV`, `Markdown`, or responsive dark-mode `HTML`.
* **Clean Terminal UI**: Formatted card output with a `--plain` mode for scripting and pipelines.

---

## 💻 Installation

### Option 1: Install with `pip` (Recommended)

```bash
pip install git+https://github.com/itz0cat/Book-cli.git
```

Or using `pipx`:
```bash
pipx install git+https://github.com/itz0cat/Book-cli.git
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
<summary><b>🐧 Debian / Ubuntu / Linux Mint</b></summary>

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
<summary><b>🐳 Docker</b></summary>

```bash
docker build -t book-cli https://github.com/itz0cat/Book-cli.git
docker run -it --rm -v $(pwd)/downloads:/app/downloads book-cli "Clean Code"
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

# Limit result count
book "Artificial Intelligence" --limit 10

# Search manga / light novels
book "Your Name"
book "Solo Leveling"
```

---

### 3. Direct Downloading
Download a matched PDF directly into `downloads/`:
```bash
book "Clean Code" --download 1
```

---

### 4. Output Formats (`json`, `csv`, `md`, `html`)

```bash
# Export to Markdown
book "Machine Learning" --format md

# Export to HTML
book "Data Structures" --format html -o results/dsa.html

# Export to CSV
book "Cybersecurity" --format csv
```

---

### 5. Plain Text / Scripting Mode
```bash
# Clean unformatted output for scripts or pipes
book "Dune" --plain > results.txt
```

---

### 6. Reloading Past Searches
```bash
book --reload results/clean_code_20260829_155135.json
```

---

## ⚙️ CLI Reference

| Option | Flag | Description |
| :--- | :--- | :--- |
| `query` | — | Book title or search keywords |
| `--author` | `-a` | Filter / boost score by author name |
| `--download` | `-d` | Download result by index (e.g. `-d 1`) |
| `--format` | `-f` | Export format: `json`, `csv`, `md`, `html` |
| `--output` | `-o` | Custom export output filepath |
| `--reload` | `-r` | Reload a saved JSON search file |
| `--limit` | `-l` | Maximum number of results to fetch (default: 15) |
| `--plain` | — | Plain text mode (no colors or rich formatting) |
| `--no-suggestions` | — | Disable type-ahead search suggestions |
| `--show-all-sources` | — | Show all fallback manual search links |
| `--include-shadow-libraries` | — | Include shadow libraries & mirrors (opt-in) |
| `--interactive` | `-i` | Launch interactive menu |

---

## 🌐 Indexed Sources (700+)

Check total configured sources:
```bash
python3 -c "import json; print(f'Total sources: {len(json.load(open(\"sites.json\")))}')"
```

* **General & Archival**: Internet Archive, Open Library, Project Gutenberg, Google Books, Standard Ebooks, HathiTrust, Library of Congress, Wikisource, Gallica BnF, etc.
* **Academic & Research**: Semantic Scholar, arXiv, CrossRef, PubMed Central, JSTOR, DOAB, OAPEN, CORE, SSRN, ResearchGate, etc.
* **Fiction & Novels**: Feedbooks, ManyBooks, EpubBooks, Smashwords, Planet eBook, Global Grey Ebooks, Royal Road, Wattpad, etc.
* **Manga & Light Novels**: AniList, MangaDex, Novel Updates, Wuxiaworld, Light Novel Pub, Read Light Novel, etc.
* **Audiobooks**: LibriVox, Audible, Audiobooks.com, Loyal Books, LearnOutLoud, Open Culture, Storynory, etc.
* **Technical & Programming**: O'Reilly, Manning, Packt, No Starch Press, Pragmatic Bookshelf, Apress, etc.
* **Regional Languages**: Hindi, Sanskrit, Spanish, Portuguese, French, German, Italian, Chinese, Japanese, Korean, Arabic, Urdu, Bengali, Tamil, Turkish, Polish, Dutch, Persian, Russian, etc.
* **University Libraries**: Oxford, Cambridge, Harvard, MIT, Yale, Chicago, and global national digital libraries.

---

## ⚖️ Legal Disclaimer

Book-CLI is developed for educational, academic research, and metadata indexing purposes. Unofficial shadow libraries are disabled by default. Users are responsible for complying with local copyright laws.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
