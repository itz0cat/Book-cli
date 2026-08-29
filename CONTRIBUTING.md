# Contributing to Book-CLI

Thank you for your interest in contributing to **Book-CLI**! We welcome bug reports, feature suggestions, and pull requests to expand our database of book sources and improve search accuracy.

---

## 🛠️ Adding New Book Sources

All search targets are cataloged in `sites.json`. To add a new source:

1. Open `sites.json`.
2. Add an entry using the following schema:
   ```json
   "example.org": {
     "name": "Example Digital Library",
     "category": "academic",
     "legitimate": true,
     "search_url": "https://example.org/search?q={query}",
     "home_url": "https://example.org",
     "type": "web"
   }
   ```
3. Use `{query}` as the placeholder for the URL-encoded search term.
4. Set `"legitimate": true` for official public libraries, publishers, and public domain repositories.
5. Set `"legitimate": false` for shadow libraries or unverified mirrors (which require opt-in).

---

## 🧪 Testing Locally

```bash
# Clone your fork
git clone https://github.com/itz0cat/Book-cli.git
cd Book-cli

# Install dependencies
pip install -r requirements.txt

# Run CLI test
python3 main.py "Test Title" --limit 5

# Run site database counter
python3 -c "import json; print(f'Total sources: {len(json.load(open(\"sites.json\")))}')"
```

---

## 📜 Pull Request Guidelines

* Keep changes focused and well-documented.
* Ensure no trailing whitespace or broken JSON syntax.
* Follow standard Python PEP 8 guidelines.
