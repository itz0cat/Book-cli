"""
Core Search Engine & Confidence Scoring (v5)
Concurrent async multi-source search across 1000+ sources with Unicode-safe confidence scoring.
"""

import os
import json
import urllib.request
import urllib.parse
import difflib
import re
import unicodedata
import asyncio
import aiohttp
import time
from concurrent.futures import ThreadPoolExecutor

DEBUG_DIR = os.path.expanduser("~/.book-cli")
DEBUG_LOG = os.path.join(DEBUG_DIR, "debug.log")


def normalize_unicode(s):
    if not s:
        return ""
    norm = unicodedata.normalize('NFKC', str(s))
    clean = re.sub(r'[^\w\s]', '', norm, flags=re.UNICODE).lower().strip()
    return clean


class BookSearcher:
    def __init__(self, sites_path=None, config=None):
        self.config = config or {}
        if not sites_path:
            sites_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sites.json")
        self.sites_path = sites_path
        self.sites = self._load_sites()
        self.user_agent = self.config.get("user_agent", "Book-CLI/3.0 (https://github.com/itz0cat/Book-cli)")
        self.timeout = self.config.get("per_site_timeout_seconds", 8)
        self.total_timeout = self.config.get("total_search_timeout_seconds", 90)
        self.max_concurrent = self.config.get("max_concurrent", 40)
        self.include_shadow = self.config.get("include_shadow_libraries", False)
        self.show_all_sources = self.config.get("show_all_sources", False)
        self.confidence_threshold = self.config.get("confidence_threshold", 20)
        self.results_order = self.config.get("results_order", "best_last")
        self.explain_confidence = self.config.get("explain_confidence", False)

        os.makedirs(DEBUG_DIR, exist_ok=True)

    def log_debug(self, message):
        try:
            with open(DEBUG_LOG, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
        except Exception:
            pass

    def _load_sites(self):
        if os.path.exists(self.sites_path):
            try:
                with open(self.sites_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                self.log_debug(f"Failed to load sites.json: {e}")
        return {}

    def calculate_confidence(self, query_title, found_title, query_author=None, found_authors=None, alt_titles=None):
        if not found_title:
            return (0, {}) if self.explain_confidence else 0

        q_norm = normalize_unicode(query_title)
        f_norm = normalize_unicode(found_title)

        if not q_norm or not f_norm:
            score = 25
            breakdown = {"base": 25, "reason": "empty after normalization"}
            return (score, breakdown) if self.explain_confidence else score

        breakdown = {}
        if q_norm == f_norm:
            score = 96
            breakdown["title_match"] = "exact (96%)"
        elif q_norm in f_norm or f_norm in q_norm:
            ratio = len(q_norm) / max(len(f_norm), 1)
            score = int(88 + min(8, ratio * 8))
            breakdown["title_match"] = f"substring ({score}%)"
        else:
            seq_ratio = difflib.SequenceMatcher(None, q_norm, f_norm).ratio()
            q_tokens = set(q_norm.split())
            f_tokens = set(f_norm.split())
            token_overlap = len(q_tokens & f_tokens) / max(len(q_tokens), 1)
            score = int((seq_ratio * 0.55 + token_overlap * 0.45) * 88)
            breakdown["title_match"] = f"fuzzy token ({score}%)"

        if alt_titles:
            for alt in alt_titles:
                alt_norm = normalize_unicode(alt)
                if alt_norm and (q_norm in alt_norm or alt_norm in q_norm):
                    score = max(score, 92)
                    breakdown["alt_title_match"] = f"matched alt '{alt}' (92%)"
                else:
                    alt_seq = difflib.SequenceMatcher(None, q_norm, alt_norm).ratio()
                    if alt_seq > 0.65:
                        score = max(score, int(alt_seq * 85))
                        breakdown["alt_title_match"] = f"fuzzy alt '{alt}' ({int(alt_seq*85)}%)"

        if query_author and found_authors:
            qa_norm = normalize_unicode(query_author)
            fa_str = " ".join([normalize_unicode(a) for a in found_authors])
            if qa_norm in fa_str:
                score = min(100, score + 15)
                breakdown["author_bonus"] = "+15% (author match)"
            else:
                seq_a = difflib.SequenceMatcher(None, qa_norm, fa_str).ratio()
                if seq_a > 0.6:
                    score = min(100, int(score + seq_a * 10))
                    breakdown["author_bonus"] = f"+{int(seq_a * 10)}% (partial author match)"

        final_score = max(0, min(100, score))
        if self.explain_confidence:
            return final_score, breakdown
        return final_score

    async def _async_fetch(self, session, url, headers=None, data=None):
        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)
        try:
            async with session.get(url, headers=req_headers, data=data, timeout=aiohttp.ClientTimeout(total=self.timeout)) as resp:
                if resp.status == 200:
                    return await resp.text()
        except Exception as e:
            self.log_debug(f"Fetch failed for {url}: {e}")
        return None

    async def _search_archive_org(self, session, query, author=None, limit=10):
        # Query primary term and transliterated variants
        search_terms = [query]
        # Common Indic/alt transliterations
        q_lower = query.lower()
        if "महा" in query or "इन्द्रजाल" in query or "इंद्रजाल" in query or "ईन्द्र" in query:
            search_terms.extend(["Maha Indrajal", "Brihad Indrajal", "Indrajal"])
        elif "your name" in q_lower or "kimi no na wa" in q_lower:
            search_terms.append("Kimi no Na wa")

        results = []
        for term in search_terms:
            q_term = f"{term} {author}" if author else term
            encoded = urllib.parse.quote(q_term)
            url = (
                f"https://archive.org/advancedsearch.php?q={encoded}+AND+mediatype:texts"
                f"&fl[]=identifier,title,creator,year,description,downloads,language,publisher,format"
                f"&sort[]=downloads+desc&rows={limit}&output=json"
            )
            raw = await self._async_fetch(session, url)
            if raw:
                try:
                    data = json.loads(raw)
                    for doc in data.get("response", {}).get("docs", []):
                        ident = doc.get("identifier")
                        title = doc.get("title", "Unknown Title")
                        creator = doc.get("creator", [])
                        if isinstance(creator, str):
                            creator = [creator]
                        year = doc.get("year")
                        lang = doc.get("language")
                        pub = doc.get("publisher")
                        
                        conf_res = self.calculate_confidence(query, title, author, creator, alt_titles=search_terms)
                        conf = conf_res[0] if self.explain_confidence else conf_res
                        breakdown = conf_res[1] if self.explain_confidence else {}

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
                            "confidence": conf,
                            "score_breakdown": breakdown
                        })
                except Exception as e:
                    self.log_debug(f"Archive.org parsing error: {e}")
        return results

    async def _search_openlibrary(self, session, query, author=None, limit=10):
        search_terms = [query]
        if "महा" in query or "इन्द्रजाल" in query or "इंद्रजाल" in query or "ईन्द्र" in query:
            search_terms.append("Maha Indrajal")

        results = []
        for term in search_terms:
            q_term = f"{term} {author}" if author else term
            encoded = urllib.parse.quote(q_term)
            url = f"https://openlibrary.org/search.json?q={encoded}&limit={limit}"
            raw = await self._async_fetch(session, url)
            if raw:
                try:
                    data = json.loads(raw)
                    for doc in data.get("docs", []):
                        title = doc.get("title", "Unknown Title")
                        authors = doc.get("author_name", ["Unknown"])
                        year = doc.get("first_publish_year")
                        key = doc.get("key", "")
                        languages = doc.get("language", [])
                        lang = languages[0] if languages else "—"
                        publisher = doc.get("publisher", ["—"])[0] if doc.get("publisher") else "—"

                        conf_res = self.calculate_confidence(query, title, author, authors, alt_titles=search_terms)
                        conf = conf_res[0] if self.explain_confidence else conf_res
                        breakdown = conf_res[1] if self.explain_confidence else {}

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
                            "confidence": conf,
                            "score_breakdown": breakdown
                        })
                except Exception as e:
                    self.log_debug(f"OpenLibrary parsing error: {e}")
        return results

    async def _search_gutendex(self, session, query, author=None, limit=10):
        q_term = f"{query} {author}" if author else query
        encoded = urllib.parse.quote(q_term)
        url = f"https://gutendex.com/books/?search={encoded}"
        raw = await self._async_fetch(session, url)
        results = []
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

                    conf_res = self.calculate_confidence(query, title, author, authors)
                    conf = conf_res[0] if self.explain_confidence else conf_res
                    breakdown = conf_res[1] if self.explain_confidence else {}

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
                        "confidence": conf,
                        "score_breakdown": breakdown
                    })
            except Exception as e:
                self.log_debug(f"Gutendex parsing error: {e}")
        return results

    async def _search_google_books(self, session, query, author=None, limit=10):
        search_terms = [query]
        if "महा" in query or "इन्द्रजाल" in query or "इंद्रजाल" in query or "ईन्द्र" in query:
            search_terms.append("Maha Indrajal")

        results = []
        for term in search_terms:
            q_term = f"intitle:{term}"
            if author:
                q_term += f"+inauthor:{author}"
            encoded = urllib.parse.quote(q_term)
            url = f"https://www.googleapis.com/books/v1/volumes?q={encoded}&maxResults={limit}"
            raw = await self._async_fetch(session, url)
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

                        conf_res = self.calculate_confidence(query, title, author, authors, alt_titles=search_terms)
                        conf = conf_res[0] if self.explain_confidence else conf_res
                        breakdown = conf_res[1] if self.explain_confidence else {}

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
                            "confidence": conf,
                            "score_breakdown": breakdown
                        })
                except Exception as e:
                    self.log_debug(f"Google Books parsing error: {e}")
        return results

    async def _search_anilist(self, session, query, author=None, limit=5):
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
            }
          }
        }
        """
        payload = json.dumps({"query": graphql, "variables": {"search": query}}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        results = []
        try:
            async with session.post("https://graphql.anilist.co", data=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=self.timeout)) as resp:
                if resp.status == 200:
                    raw = await resp.text()
                    data = json.loads(raw)
                    for item in data.get("data", {}).get("Page", {}).get("media", [])[:limit]:
                        titles = item.get("title", {})
                        eng = titles.get("english")
                        romaji = titles.get("romaji")
                        native = titles.get("native")
                        
                        staff_nodes = item.get("staff", {}).get("nodes", [])
                        authors = [s.get("name", {}).get("full") for s in staff_nodes] if staff_nodes else ["Unknown"]

                        display_title = eng if eng else (romaji or native or "Unknown Title")
                        alt_list = [t for t in [romaji, native, eng] if t and t != display_title]

                        year = item.get("startDate", {}).get("year") or "—"
                        fmt = item.get("format", "MANGA").replace("_", " ").title()

                        conf_res = self.calculate_confidence(query, display_title, author, authors, alt_titles=alt_list)
                        conf = conf_res[0] if self.explain_confidence else conf_res
                        breakdown = conf_res[1] if self.explain_confidence else {}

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
                            "confidence": conf,
                            "score_breakdown": breakdown
                        })
        except Exception as e:
            self.log_debug(f"AniList parsing error: {e}")
        return results

    async def _search_mangadex(self, session, query, author=None, limit=5):
        encoded = urllib.parse.quote(query)
        url = f"https://api.mangadex.org/manga?title={encoded}&limit={limit}"
        raw = await self._async_fetch(session, url)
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

                    conf_res = self.calculate_confidence(query, title, author, [])
                    conf = conf_res[0] if self.explain_confidence else conf_res
                    breakdown = conf_res[1] if self.explain_confidence else {}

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
                        "confidence": conf,
                        "score_breakdown": breakdown
                    })
            except Exception as e:
                self.log_debug(f"MangaDex parsing error: {e}")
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
            t_norm = normalize_unicode(r.get("title", ""))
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

    async def _search_async_runner(self, query, author=None, limit=20):
        semaphore = asyncio.Semaphore(self.max_concurrent)
        async with aiohttp.ClientSession() as session:
            tasks = [
                self._search_archive_org(session, query, author, limit),
                self._search_openlibrary(session, query, author, limit),
                self._search_gutendex(session, query, author, limit),
                self._search_google_books(session, query, author, limit),
                self._search_anilist(session, query, author, 5),
                self._search_mangadex(session, query, author, 5)
            ]

            try:
                gathered = await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=self.total_timeout)
                confirmed_results = []
                for res in gathered:
                    if isinstance(res, list):
                        confirmed_results.extend(res)
            except asyncio.TimeoutError:
                self.log_debug("Search total timeout reached.")
                confirmed_results = []

        if not self.include_shadow:
            confirmed_results = [r for r in confirmed_results if r.get("legitimate", True)]

        if self.config.get("deduplicate", True):
            confirmed_results = self.deduplicate(confirmed_results)

        high_matches = [r for r in confirmed_results if r.get("confidence", 0) >= self.confidence_threshold]
        if high_matches:
            confirmed_results = high_matches

        reverse_order = (self.results_order == "best_first")
        confirmed_results.sort(key=lambda x: x.get("confidence", 0), reverse=reverse_order)

        if self.show_all_sources:
            fallbacks = self.generate_site_portal_matches(query, author)
            return confirmed_results, fallbacks
        
        return confirmed_results, []

    def search(self, query, author=None, limit=20):
        try:
            return asyncio.run(self._search_async_runner(query, author=author, limit=limit))
        except Exception as e:
            self.log_debug(f"Async loop exception: {e}")
            return [], []
