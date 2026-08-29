"""
Core Search Engine & Confidence Scoring
Multi-source search aggregator querying digital archives, libraries, and open APIs.
"""

import os
import json
import urllib.request
import urllib.parse
import difflib
import re
from concurrent.futures import ThreadPoolExecutor, as_completed


class BookSearcher:
    def __init__(self, sites_path=None, config=None):
        self.config = config or {}
        if not sites_path:
            sites_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sites.json")
        self.sites_path = sites_path
        self.sites = self._load_sites()
        self.user_agent = self.config.get("user_agent", "Book-CLI/3.0 (https://github.com/itz0cat/Book-cli)")
        self.timeout = self.config.get("timeout", 10)
        self.include_shadow = self.config.get("include_shadow_libraries", False)
        self.show_all_sources = self.config.get("show_all_sources", False)
        self.confidence_threshold = self.config.get("confidence_threshold", 20)

    def _load_sites(self):
        if os.path.exists(self.sites_path):
            try:
                with open(self.sites_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _make_request(self, url, headers=None, data=None):
        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(url, headers=req_headers, data=data)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception:
            return None

    def calculate_confidence(self, query_title, found_title, query_author=None, found_authors=None, alt_titles=None):
        if not found_title:
            return 0

        q_norm = re.sub(r'[^a-zA-Z0-9\s]', '', query_title.lower()).strip()
        f_norm = re.sub(r'[^a-zA-Z0-9\s]', '', found_title.lower()).strip()

        if not q_norm or not f_norm:
            return 25

        if q_norm == f_norm:
            score = 96
        elif q_norm in f_norm or f_norm in q_norm:
            ratio = len(q_norm) / max(len(f_norm), 1)
            score = int(75 + min(20, ratio * 20))
        else:
            seq_ratio = difflib.SequenceMatcher(None, q_norm, f_norm).ratio()
            q_tokens = set(q_norm.split())
            f_tokens = set(f_norm.split())
            token_overlap = len(q_tokens & f_tokens) / max(len(q_tokens), 1)
            score = int((seq_ratio * 0.55 + token_overlap * 0.45) * 88)

        if alt_titles:
            for alt in alt_titles:
                alt_norm = re.sub(r'[^a-zA-Z0-9\s]', '', str(alt).lower()).strip()
                if q_norm in alt_norm or alt_norm in q_norm:
                    score = max(score, 90)
                else:
                    alt_seq = difflib.SequenceMatcher(None, q_norm, alt_norm).ratio()
                    if alt_seq > 0.65:
                        score = max(score, int(alt_seq * 85))

        if query_author and found_authors:
            qa_norm = query_author.lower().strip()
            fa_str = " ".join([str(a).lower() for a in found_authors])
            if qa_norm in fa_str:
                score = min(100, score + 15)
            else:
                seq_a = difflib.SequenceMatcher(None, qa_norm, fa_str).ratio()
                if seq_a > 0.6:
                    score = min(100, int(score + seq_a * 10))

        return max(0, min(100, score))

    def search_archive_org(self, query, author=None, limit=10):
        results = []
        q_term = f"{query} {author}" if author else query
        encoded = urllib.parse.quote(q_term)
        url = (
            f"https://archive.org/advancedsearch.php?q={encoded}+AND+mediatype:texts"
            f"&fl[]=identifier,title,creator,year,description,downloads,language,publisher,format"
            f"&sort[]=downloads+desc&rows={limit}&output=json"
        )
        raw = self._make_request(url)
        if raw:
            try:
                data = json.loads(raw)
                docs = data.get("response", {}).get("docs", [])
                for doc in docs:
                    ident = doc.get("identifier")
                    title = doc.get("title", "Unknown Title")
                    creator = doc.get("creator", [])
                    if isinstance(creator, str):
                        creator = [creator]
                    year = doc.get("year")
                    lang = doc.get("language")
                    pub = doc.get("publisher")
                    
                    conf = self.calculate_confidence(query, title, author, creator)
                    read_url = f"https://archive.org/details/{ident}"
                    dl_url = f"https://archive.org/download/{ident}/{ident}.pdf"

                    results.append({
                        "title": title,
                        "authors": creator if creator else ["Unknown"],
                        "source_name": "Internet Archive",
                        "source_category": "archival",
                        "legitimate": True,
                        "year": year,
                        "language": lang,
                        "publisher": pub,
                        "format": "PDF / Text / EPUB",
                        "read_online_url": read_url,
                        "download_url": dl_url,
                        "identifier": ident,
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def search_openlibrary(self, query, author=None, limit=10):
        results = []
        q_term = f"{query} {author}" if author else query
        encoded = urllib.parse.quote(q_term)
        url = f"https://openlibrary.org/search.json?q={encoded}&limit={limit}"
        raw = self._make_request(url)
        if raw:
            try:
                data = json.loads(raw)
                docs = data.get("docs", [])
                for doc in docs:
                    title = doc.get("title", "Unknown Title")
                    authors = doc.get("author_name", ["Unknown"])
                    year = doc.get("first_publish_year")
                    key = doc.get("key", "")
                    languages = doc.get("language", [])
                    lang = languages[0] if languages else "—"
                    publisher = doc.get("publisher", ["—"])[0] if doc.get("publisher") else "—"

                    conf = self.calculate_confidence(query, title, author, authors)
                    read_url = f"https://openlibrary.org{key}" if key else "https://openlibrary.org"

                    results.append({
                        "title": title,
                        "authors": authors,
                        "source_name": "Open Library",
                        "source_category": "archival",
                        "legitimate": True,
                        "year": year,
                        "language": lang,
                        "publisher": publisher,
                        "format": "Metadata / eBook",
                        "read_online_url": read_url,
                        "download_url": None,
                        "identifier": key,
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def search_gutendex(self, query, author=None, limit=10):
        results = []
        q_term = f"{query} {author}" if author else query
        encoded = urllib.parse.quote(q_term)
        url = f"https://gutendex.com/books/?search={encoded}"
        raw = self._make_request(url)
        if raw:
            try:
                data = json.loads(raw)
                for item in data.get("results", [])[:limit]:
                    title = item.get("title", "Unknown Title")
                    authors = [a.get("name", "Unknown") for a in item.get("authors", [])]
                    formats = item.get("formats", {})
                    
                    epub_url = formats.get("application/epub+zip")
                    html_url = formats.get("text/html") or formats.get("text/html; charset=utf-8")
                    pdf_url = formats.get("application/pdf")
                    txt_url = formats.get("text/plain; charset=utf-8")

                    dl_url = epub_url or pdf_url or txt_url
                    read_url = html_url or f"https://www.gutenberg.org/ebooks/{item.get('id')}"

                    conf = self.calculate_confidence(query, title, author, authors)

                    results.append({
                        "title": title,
                        "authors": authors if authors else ["Public Domain"],
                        "source_name": "Project Gutenberg",
                        "source_category": "archival",
                        "legitimate": True,
                        "year": "Public Domain",
                        "language": ", ".join(item.get("languages", ["en"])),
                        "publisher": "Project Gutenberg",
                        "format": "EPUB / HTML / TXT",
                        "read_online_url": read_url,
                        "download_url": dl_url,
                        "identifier": str(item.get("id")),
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def search_google_books(self, query, author=None, limit=10):
        results = []
        q_term = f"intitle:{query}"
        if author:
            q_term += f"+inauthor:{author}"
        encoded = urllib.parse.quote(q_term)
        url = f"https://www.googleapis.com/books/v1/volumes?q={encoded}&maxResults={limit}"
        raw = self._make_request(url)
        if raw:
            try:
                data = json.loads(raw)
                for item in data.get("items", []):
                    info = item.get("volumeInfo", {})
                    title = info.get("title", "Unknown Title")
                    authors = info.get("authors", ["Unknown"])
                    year = info.get("publishedDate", "—")[:4] if info.get("publishedDate") else "—"
                    lang = info.get("language", "—")
                    publisher = info.get("publisher", "—")
                    pages = info.get("pageCount")
                    read_url = info.get("previewLink") or info.get("infoLink")
                    
                    access = item.get("accessInfo", {})
                    pdf_info = access.get("pdf", {})
                    epub_info = access.get("epub", {})
                    dl_url = pdf_info.get("downloadLink") or epub_info.get("downloadLink")

                    conf = self.calculate_confidence(query, title, author, authors)

                    results.append({
                        "title": title,
                        "authors": authors,
                        "source_name": "Google Books",
                        "source_category": "archival",
                        "legitimate": True,
                        "year": year,
                        "language": lang,
                        "publisher": publisher,
                        "pages": pages,
                        "format": "Google Books Reader / PDF",
                        "read_online_url": read_url,
                        "download_url": dl_url,
                        "identifier": item.get("id"),
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def search_anilist(self, query, author=None, limit=5):
        graphql = """
        query ($search: String) {
          Page(page: 1, perPage: 5) {
            media(search: $search, type: MANGA) {
              id
              title {
                romaji
                english
                native
              }
              staff(perPage: 2) {
                nodes {
                  name { full }
                }
              }
              startDate { year }
              format
              siteUrl
              description
            }
          }
        }
        """
        payload = json.dumps({"query": graphql, "variables": {"search": query}}).encode("utf-8")
        raw = self._make_request("https://graphql.anilist.co", headers={"Content-Type": "application/json"}, data=payload)
        results = []
        if raw:
            try:
                data = json.loads(raw)
                for item in data.get("data", {}).get("Page", {}).get("media", [])[:limit]:
                    titles = item.get("title", {})
                    eng = titles.get("english")
                    romaji = titles.get("romaji")
                    native = titles.get("native")
                    
                    staff_nodes = item.get("staff", {}).get("nodes", [])
                    authors = [s.get("name", {}).get("full") for s in staff_nodes] if staff_nodes else ["Unknown"]

                    display_title = eng if eng else (romaji or "Unknown Title")
                    alt_list = [t for t in [romaji, native, eng] if t and t != display_title]

                    year = item.get("startDate", {}).get("year") or "—"
                    fmt = item.get("format", "MANGA").replace("_", " ").title()

                    conf = self.calculate_confidence(query, display_title, author, authors, alt_titles=alt_list)

                    results.append({
                        "title": f"{display_title} [{fmt}]",
                        "authors": authors,
                        "source_name": "AniList",
                        "source_category": "anime & light novels",
                        "legitimate": True,
                        "year": str(year),
                        "language": "Japanese / English",
                        "publisher": "AniList",
                        "format": f"Catalog ({fmt})",
                        "read_online_url": item.get("siteUrl"),
                        "download_url": None,
                        "identifier": str(item.get("id")),
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def search_mangadex(self, query, author=None, limit=5):
        encoded = urllib.parse.quote(query)
        url = f"https://api.mangadex.org/manga?title={encoded}&limit={limit}"
        raw = self._make_request(url)
        results = []
        if raw:
            try:
                data = json.loads(raw)
                for m in data.get("data", []):
                    attr = m.get("attributes", {})
                    title_dict = attr.get("title", {})
                    title = title_dict.get("en") or list(title_dict.values())[0] if title_dict else "Unknown Manga"
                    year = attr.get("year") or "—"
                    m_id = m.get("id")

                    conf = self.calculate_confidence(query, title, author, [])
                    results.append({
                        "title": f"{title} [Manga]",
                        "authors": ["MangaDex Author/Artist"],
                        "source_name": "MangaDex",
                        "source_category": "comics & manga",
                        "legitimate": True,
                        "year": str(year),
                        "language": "Multi",
                        "publisher": "MangaDex",
                        "format": "Online Reader",
                        "read_online_url": f"https://mangadex.org/title/{m_id}",
                        "download_url": None,
                        "identifier": m_id,
                        "confidence": conf
                    })
            except Exception:
                pass
        return results

    def generate_site_portal_matches(self, query, author=None):
        fallbacks = []
        q_str = f"{query} {author}".strip() if author else query
        enc_query = urllib.parse.quote(q_str)

        for site_key, meta in self.sites.items():
            if meta.get("type") == "api":
                continue
            
            is_legit = meta.get("legitimate", True)
            if not is_legit and not self.include_shadow:
                continue

            search_url = meta.get("search_url", "").replace("{query}", enc_query)
            site_name = meta.get("name", site_key)
            category = meta.get("category", "general")

            fallbacks.append({
                "title": f"Search '{query}' on {site_name}",
                "authors": [author] if author else ["Various"],
                "source_name": site_name,
                "source_category": category,
                "legitimate": is_legit,
                "year": "—",
                "language": "Multi",
                "publisher": site_name,
                "format": "Catalog / Search Query",
                "read_online_url": search_url,
                "download_url": None,
                "identifier": site_key,
                "confidence": 40,
                "is_search_fallback": True
            })
        return fallbacks

    def deduplicate(self, results):
        seen = {}
        unique = []
        for r in results:
            t_norm = re.sub(r'[^a-zA-Z0-9]', '', r.get("title", "").lower())
            if not t_norm:
                unique.append(r)
                continue
            
            if t_norm not in seen:
                seen[t_norm] = r
                unique.append(r)
            else:
                existing = seen[t_norm]
                if not existing.get("download_url") and r.get("download_url"):
                    existing["download_url"] = r["download_url"]
                if not existing.get("read_online_url") and r.get("read_online_url"):
                    existing["read_online_url"] = r["read_online_url"]
        return unique

    def search(self, query, author=None, limit=20):
        confirmed_results = []
        tasks = [
            (self.search_archive_org, (query, author, limit)),
            (self.search_openlibrary, (query, author, limit)),
            (self.search_gutendex, (query, author, limit)),
            (self.search_google_books, (query, author, limit)),
            (self.search_anilist, (query, author, 5)),
            (self.search_mangadex, (query, author, 5))
        ]

        with ThreadPoolExecutor(max_workers=6) as executor:
            future_to_search = {executor.submit(func, *args): func.__name__ for func, args in tasks}
            for future in as_completed(future_to_search):
                try:
                    res = future.result()
                    confirmed_results.extend(res)
                except Exception:
                    pass

        if not self.include_shadow:
            confirmed_results = [r for r in confirmed_results if r.get("legitimate", True)]

        if self.config.get("deduplicate", True):
            confirmed_results = self.deduplicate(confirmed_results)

        # Filter by confidence threshold if top matches exist
        high_matches = [r for r in confirmed_results if r.get("confidence", 0) >= self.confidence_threshold]
        if high_matches:
            confirmed_results = high_matches

        confirmed_results.sort(key=lambda x: x.get("confidence", 0), reverse=True)

        fallbacks = self.generate_site_portal_matches(query, author)

        if self.show_all_sources or len(confirmed_results) == 0:
            return confirmed_results, fallbacks
        
        return confirmed_results, []
