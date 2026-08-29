"""
Search Autocomplete & Suggestion Engine (v3)
Fetches and aggregates title suggestions from Local Cache, Open Library, Google Books, and AniList GraphQL.
"""

import os
import json
import urllib.request
import urllib.parse
import difflib
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(BASE_DIR, "data", "suggestion_cache.json")


class SuggestionEngine:
    def __init__(self, cache_file=None, timeout=5):
        self.cache_file = cache_file or CACHE_PATH
        self.timeout = timeout
        self.session_cache = {}
        self.local_items = self._load_cache()

    def _load_cache(self):
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("items", [])
            except Exception:
                pass
        return []

    def _save_cache(self):
        os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
        try:
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump({"items": self.local_items}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def record_confirmed_search(self, title, author=None, category=None):
        """Records a successful search into the local suggestion cache for future offline suggestions."""
        if not title or len(title.strip()) < 2:
            return

        clean_title = title.strip()
        found = False
        for item in self.local_items:
            if item.get("title", "").lower() == clean_title.lower():
                item["hits"] = item.get("hits", 1) + 1
                if author and not item.get("author"):
                    item["author"] = author
                found = True
                break

        if not found:
            self.local_items.append({
                "title": clean_title,
                "alt_titles": [],
                "author": author or "Unknown",
                "category": category or "general",
                "hits": 1
            })

        self._save_cache()

    def _query_local_cache(self, query):
        q_norm = query.lower().strip()
        matches = []
        for item in self.local_items:
            title = item.get("title", "")
            t_norm = title.lower()
            author = item.get("author", "Unknown")
            alts = item.get("alt_titles", [])
            hits = item.get("hits", 1)

            # Prefix match
            score = 0
            if t_norm.startswith(q_norm):
                score = 95 + min(hits, 5)
            elif q_norm in t_norm:
                score = 80 + min(hits, 5)
            else:
                # Check alternative names
                alt_matched = False
                for a in alts:
                    if q_norm in a.lower():
                        score = 85 + min(hits, 5)
                        alt_matched = True
                        break
                if not alt_matched:
                    # Fuzzy match
                    ratio = difflib.SequenceMatcher(None, q_norm, t_norm).ratio()
                    if ratio > 0.6:
                        score = int(ratio * 75) + min(hits, 5)

            if score > 50:
                matches.append({
                    "title": title,
                    "author": author,
                    "alt": ", ".join(alts) if alts else "",
                    "source": "Local Cache",
                    "score": score
                })
        return matches

    def _query_openlibrary(self, query):
        encoded = urllib.parse.quote(query)
        url = f"https://openlibrary.org/search.json?q={encoded}&limit=5"
        req = urllib.request.Request(url, headers={"User-Agent": "Book-OSINT/1.0"})
        suggestions = []
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for doc in data.get("docs", [])[:5]:
                    title = doc.get("title")
                    authors = doc.get("author_name", [])
                    author_str = authors[0] if authors else "Unknown"
                    if title:
                        ratio = difflib.SequenceMatcher(None, query.lower(), title.lower()).ratio()
                        suggestions.append({
                            "title": title,
                            "author": author_str,
                            "alt": "",
                            "source": "Open Library",
                            "score": int(ratio * 80)
                        })
        except Exception:
            pass
        return suggestions

    def _query_google_books(self, query):
        encoded = urllib.parse.quote(query)
        url = f"https://www.googleapis.com/books/v1/volumes?q={encoded}&maxResults=5"
        req = urllib.request.Request(url, headers={"User-Agent": "Book-OSINT/1.0"})
        suggestions = []
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("items", [])[:5]:
                    info = item.get("volumeInfo", {})
                    title = info.get("title")
                    authors = info.get("authors", [])
                    author_str = authors[0] if authors else "Unknown"
                    if title:
                        ratio = difflib.SequenceMatcher(None, query.lower(), title.lower()).ratio()
                        suggestions.append({
                            "title": title,
                            "author": author_str,
                            "alt": "",
                            "source": "Google Books",
                            "score": int(ratio * 80)
                        })
        except Exception:
            pass
        return suggestions

    def _query_anilist(self, query):
        """Query AniList GraphQL API for light novels, manga, and alternate cross-referenced titles."""
        graphql_query = """
        query ($search: String) {
          Page(page: 1, perPage: 5) {
            media(search: $search, type: MANGA) {
              title {
                romaji
                english
                native
              }
              staff(perPage: 1) {
                nodes {
                  name {
                    full
                  }
                }
              }
              format
            }
          }
        }
        """
        payload = json.dumps({"query": graphql_query, "variables": {"search": query}}).encode("utf-8")
        req = urllib.request.Request(
            "https://graphql.anilist.co",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Book-OSINT/1.0"}
        )
        suggestions = []
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                media_list = data.get("data", {}).get("Page", {}).get("media", [])
                for m in media_list:
                    titles = m.get("title", {})
                    eng = titles.get("english")
                    romaji = titles.get("romaji")
                    native = titles.get("native")
                    fmt = m.get("format", "MANGA").lower().replace("_", " ")

                    # Author/Staff
                    staff_nodes = m.get("staff", {}).get("nodes", [])
                    author = staff_nodes[0].get("name", {}).get("full") if staff_nodes else "Various"

                    # Primary title display
                    if eng and romaji and eng.lower() != romaji.lower():
                        display_title = f"{eng} ({romaji})"
                        alt_str = native or ""
                    elif eng:
                        display_title = eng
                        alt_str = romaji or native or ""
                    else:
                        display_title = romaji or native or "Unknown Title"
                        alt_str = native or ""

                    ratio = difflib.SequenceMatcher(None, query.lower(), (eng or romaji or "").lower()).ratio()
                    suggestions.append({
                        "title": f"{display_title} [{fmt}]",
                        "author": author,
                        "alt": alt_str,
                        "source": "AniList (Manga/LN)",
                        "score": int(ratio * 90) + 10
                    })
        except Exception:
            pass
        return suggestions

    def get_suggestions(self, query, limit=5):
        """
        Returns ranked and deduplicated suggestions across local cache and external APIs.
        """
        clean_q = query.strip()
        if len(clean_q) < 2:
            return []

        if clean_q.lower() in self.session_cache:
            return self.session_cache[clean_q.lower()]

        all_suggestions = []
        # 1. Local Cache first (instant)
        local_results = self._query_local_cache(clean_q)
        all_suggestions.extend(local_results)

        # 2. Parallel fetch from Open Library, Google Books, and AniList
        tasks = [
            self._query_openlibrary,
            self._query_google_books,
            self._query_anilist
        ]

        with ThreadPoolExecutor(max_workers=3) as executor:
            future_to_func = {executor.submit(func, clean_q): func.__name__ for func in tasks}
            for future in as_completed(future_to_func):
                try:
                    res = future.result()
                    all_suggestions.extend(res)
                except Exception:
                    pass

        # Deduplicate by normalized title
        seen = set()
        deduped = []
        for s in all_suggestions:
            norm_t = re.sub(r'[^a-zA-Z0-9]', '', s["title"].lower())
            if norm_t and norm_t not in seen:
                seen.add(norm_t)
                deduped.append(s)

        # Sort by match score descending
        deduped.sort(key=lambda x: x.get("score", 0), reverse=True)
        final_list = deduped[:limit]

        self.session_cache[clean_q.lower()] = final_list
        return final_list
