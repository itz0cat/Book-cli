"""
Resumable Streaming Downloader
Supports HTTP Range header resume, single-line progress, and Archive.org dynamic PDF resolution.
"""

import os
import sys
import urllib.request
import urllib.parse
import json
import re

try:
    from rich.progress import Progress, BarColumn, DownloadColumn, TransferSpeedColumn, TimeRemainingColumn
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class BookDownloader:
    def __init__(self, download_dir="downloads", plain_mode=False, user_agent=None):
        self.download_dir = download_dir
        self.plain_mode = plain_mode or not RICH_AVAILABLE
        self.user_agent = user_agent or "Book-CLI/3.0 (https://github.com/itz0cat/Book-cli)"
        os.makedirs(self.download_dir, exist_ok=True)

    def _sanitize_filename(self, filename):
        clean = re.sub(r'[\\/*?:"<>|]', "", filename)
        clean = clean.replace(" ", "_").strip()
        return clean if clean else "downloaded_book.pdf"

    def _resolve_archive_org_pdf(self, url):
        """Resolves the actual PDF filename from Archive.org metadata API if direct download 404s."""
        m = re.search(r'archive\.org/(?:download|details)/([^/]+)', url)
        if not m:
            return None
        ident = m.group(1)
        meta_url = f"https://archive.org/metadata/{ident}/files"
        try:
            req = urllib.request.Request(meta_url, headers={"User-Agent": self.user_agent})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                files = data.get("result", [])
                for f in files:
                    name = f.get("name", "")
                    if name.lower().endswith(".pdf"):
                        enc_name = urllib.parse.quote(name)
                        return f"https://archive.org/download/{ident}/{enc_name}"
        except Exception:
            pass
        return None

    def download(self, url, filename=None):
        if not filename:
            filename = os.path.basename(urllib.parse.urlparse(url).path) or "downloaded_book.pdf"
        
        filename = self._sanitize_filename(filename)
        dest_path = os.path.join(self.download_dir, filename)

        resolved_url = url
        downloaded_bytes = 0
        if os.path.exists(dest_path):
            downloaded_bytes = os.path.getsize(dest_path)

        headers = {"User-Agent": self.user_agent}
        if downloaded_bytes > 0:
            headers["Range"] = f"bytes={downloaded_bytes}-"

        req = urllib.request.Request(resolved_url, headers=headers)
        
        try:
            resp = urllib.request.urlopen(req, timeout=15)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403) and "archive.org" in resolved_url:
                real_url = self._resolve_archive_org_pdf(resolved_url)
                if real_url and real_url != resolved_url:
                    resolved_url = real_url
                    req = urllib.request.Request(resolved_url, headers=headers)
                    try:
                        resp = urllib.request.urlopen(req, timeout=15)
                    except Exception as e2:
                        print(f"[!] Download failed: {e2}")
                        return None
                else:
                    print(f"[!] HTTP Error {e.code}: {e.reason}")
                    return None
            else:
                print(f"[!] HTTP Error {e.code}: {e.reason}")
                return None
        except Exception as e:
            print(f"[!] Download error: {e}")
            return None

        total_bytes = resp.headers.get("Content-Length")
        if total_bytes:
            total_bytes = int(total_bytes) + (downloaded_bytes if resp.status == 206 else 0)
        else:
            total_bytes = None

        mode = "ab" if (resp.status == 206 and downloaded_bytes > 0) else "wb"
        if mode == "wb":
            downloaded_bytes = 0

        print(f"\n[+] Downloading: {filename}")
        print(f"    Source URL:  {resolved_url}")

        if not self.plain_mode and RICH_AVAILABLE:
            with Progress(
                "[progress.description]{task.description}",
                BarColumn(),
                "[progress.percentage]{task.percentage:>3.0f}%",
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn()
            ) as progress:
                task = progress.add_task("Downloading", total=total_bytes, completed=downloaded_bytes)
                with open(dest_path, mode) as f:
                    while True:
                        chunk = resp.read(64 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        progress.update(task, advance=len(chunk))
        else:
            with open(dest_path, mode) as f:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded_bytes += len(chunk)
                    if total_bytes:
                        pct = (downloaded_bytes / total_bytes) * 100
                        sys.stdout.write(f"\rDownloading: {pct:5.1f}% ({downloaded_bytes // 1024} KB / {total_bytes // 1024} KB)")
                    else:
                        sys.stdout.write(f"\rDownloaded: {downloaded_bytes // 1024} KB")
                    sys.stdout.flush()
            print()

        print(f"[✔] Download finished: {dest_path}")
        return dest_path
