"""
Multi-Source Suggestion & Autocomplete Engine
Local cache, Open Library, Google Books, and AniList GraphQL suggestions.
"""

import os
import json
import urllib.request
import urllib.parse
import difflib
import re
import unicodedata

CACHE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "suggestion_cache.json")


def normalize_query(s):
    if not s:
        return ""
    norm = unicodedata.normalize('NFKC', str(s))
    # Replace alternate Indic vowels and anusvara variations
    norm = norm.replace("ई", "इ").replace("ं", "न्")
    clean = re.sub(r'[^\w\s]', '', norm, flags=re.UNICODE).lower()
    # Also strip extra whitespace between words
    return re.sub(r'\s+', '', clean)


class SuggestionEngine:
    def __init__(self, cache_path=None):
        self.cache_path = cache_path or CACHE_PATH
        self.cache = self._load_cache()

    def _load_cache(self):
        if os.path.exists(self.cache_path):
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    return json.load(f).get("items", [])
            except Exception:
                pass
        return []

    def _save_cache(self):
        try:
            os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump({"items": self.cache}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _match_cache(self, query):
        matches = []
        q_norm = normalize_query(query)
        if not q_norm:
            return matches

        for item in self.cache:
            title = item.get("title", "")
            t_norm = normalize_query(title)
            alt_titles = item.get("alt_titles", [])

            score = 0
            if q_norm == t_norm:
                score = 100
            elif q_norm in t_norm or t_norm in q_norm:
                score = 88
            else:
                ratio = difflib.SequenceMatcher(None, q_norm, t_norm).ratio()
                if ratio > 0.6:
                    score = int(ratio * 85)

            for alt in alt_titles:
                a_norm = normalize_query(alt)
                if not a_norm:
                    continue
                if q_norm == a_norm:
                    score = max(score, 98)
                elif q_norm in a_norm or a_norm in q_norm:
                    score = max(score, 92)
                else:
                    alt_ratio = difflib.SequenceMatcher(None, q_norm, a_norm).ratio()
                    if alt_ratio > 0.6:
                        score = max(score, int(alt_ratio * 90))

            if score >= 60:
                matches.append({
                    "title": title,
                    "author": item.get("author", "Unknown"),
                    "source": "Local Cache",
                    "score": score,
                    "alt_titles": alt_titles
                })
        return matches

    def _fetch_openlibrary(self, query, limit=3):
        results = []
        try:
            encoded = urllib.parse.quote(query)
            url = f"https://openlibrary.org/search.json?q={encoded}&limit={limit}"
            req = urllib.request.Request(url, headers={"User-Agent": "Book-CLI/3.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                for doc in data.get("docs", []):
                    title = doc.get("title")
                    authors = doc.get("author_name", ["Unknown"])
                    if title:
                        results.append({
                            "title": title,
                            "author": authors[0] if authors else "Unknown",
                            "source": "Open Library",
                            "score": 75
                        })
        except Exception:
            pass
        return results

    def _fetch_google_books(self, query, limit=3):
        results = []
        try:
            encoded = urllib.parse.quote(f"intitle:{query}")
            url = f"https://www.googleapis.com/books/v1/volumes?q={encoded}&maxResults={limit}"
            req = urllib.request.Request(url, headers={"User-Agent": "Book-CLI/3.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                for item in data.get("items", []):
                    info = item.get("volumeInfo", {})
                    title = info.get("title")
                    authors = info.get("authors", ["Unknown"])
                    if title:
                        results.append({
                            "title": title,
                            "author": authors[0] if authors else "Unknown",
                            "source": "Google Books",
                            "score": 70
                        })
        except Exception:
            pass
        return results

    def _fetch_anilist(self, query, limit=3):
        results = []
        graphql = """
        query ($search: String) {
          Page(page: 1, perPage: 3) {
            media(search: $search, type: MANGA) {
              title {
                romaji
                english
                native
              }
              staff(perPage: 1) {
                nodes {
                  name { full }
                }
              }
              format
            }
          }
        }
        """
        try:
            payload = json.dumps({"query": graphql, "variables": {"search": query}}).encode("utf-8")
            req = urllib.request.Request(
                "https://graphql.anilist.co",
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "Book-CLI/3.0"}
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                for m in data.get("data", {}).get("Page", {}).get("media", []):
                    t = m.get("title", {})
                    eng = t.get("english")
                    romaji = t.get("romaji")
                    native = t.get("native")
                    staff = m.get("staff", {}).get("nodes", [])
                    author = staff[0].get("name", {}).get("full") if staff else "Unknown"
                    fmt = m.get("format", "MANGA").lower()

                    display_title = eng if eng else (romaji or native or "")
                    if display_title:
                        alt_str = f" ({romaji})" if romaji and romaji != display_title else ""
                        results.append({
                            "title": f"{display_title}{alt_str} [{fmt}]",
                            "author": author,
                            "source": "AniList (Manga/LN)",
                            "score": 78
                        })
        except Exception:
            pass
        return results

    def get_suggestions(self, query, limit=4):
        query = query.strip()
        if not query or len(query) < 2:
            return []

        all_suggestions = []
        cache_matches = self._match_cache(query)
        all_suggestions.extend(cache_matches)

        if len(all_suggestions) < limit:
            all_suggestions.extend(self._fetch_anilist(query, limit=2))
        if len(all_suggestions) < limit:
            all_suggestions.extend(self._fetch_openlibrary(query, limit=2))
        if len(all_suggestions) < limit:
            all_suggestions.extend(self._fetch_google_books(query, limit=2))

        seen = set()
        deduped = []
        for s in all_suggestions:
            clean = normalize_query(s["title"])
            if clean and clean not in seen:
                seen.add(clean)
                deduped.append(s)

        deduped.sort(key=lambda x: x.get("score", 0), reverse=True)
        return deduped[:limit]

    def record_confirmed_search(self, title, author=None, category="general"):
        if not title or len(title.strip()) < 2:
            return
        t_clean = title.strip()
        for item in self.cache:
            if item.get("title", "").lower() == t_clean.lower():
                item["hits"] = item.get("hits", 1) + 1
                self._save_cache()
                return

        self.cache.append({
            "title": t_clean,
            "alt_titles": [],
            "author": author or "Unknown",
            "category": category,
            "hits": 1
        })
        self._save_cache()
