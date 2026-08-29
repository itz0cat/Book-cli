"""
Core Downloader Engine with Resume Support & Mobile Progress Bars
Streams downloads to disk in chunks, handles connection drops, and supports partial resumption.
"""

import os
import sys
import urllib.request
import urllib.parse
import time

try:
    from rich.progress import Progress, BarColumn, DownloadColumn, TransferSpeedColumn, TimeRemainingColumn, TextColumn
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class BookDownloader:
    def __init__(self, download_dir="downloads", plain_mode=False, user_agent=None):
        self.download_dir = download_dir
        self.plain_mode = plain_mode or not RICH_AVAILABLE
        self.user_agent = user_agent or "Mozilla/5.0 (Linux; Android 10; Mobile) Book-OSINT/1.0"
        os.makedirs(self.download_dir, exist_ok=True)

    def _sanitize_filename(self, filename):
        clean = "".join(c for c in filename if c.isalnum() or c in (" ", ".", "_", "-")).rstrip()
        return clean or "downloaded_book.pdf"

    def download(self, url, filename=None, custom_dir=None):
        """
        Downloads a file with HTTP Range resume support and single-line mobile-friendly progress.
        """
        target_dir = custom_dir or self.download_dir
        os.makedirs(target_dir, exist_ok=True)

        if not filename:
            parsed = urllib.parse.urlparse(url)
            filename = os.path.basename(urllib.parse.unquote(parsed.path))
            if not filename or '.' not in filename:
                filename = "book_download.pdf"
        
        filename = self._sanitize_filename(filename)
        target_path = os.path.join(target_dir, filename)

        # Check existing file size for resume
        initial_bytes = 0
        if os.path.exists(target_path):
            initial_bytes = os.path.getsize(target_path)

        headers = {"User-Agent": self.user_agent}
        if initial_bytes > 0:
            headers["Range"] = f"bytes={initial_bytes}-"

        req = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                status_code = getattr(response, "status", 200)
                content_len = response.headers.get("Content-Length")
                
                # Check if server supports resume (206 Partial Content)
                if initial_bytes > 0 and status_code == 206:
                    total_bytes = initial_bytes + int(content_len) if content_len else None
                    write_mode = "ab"
                    print(f"[+] Resuming download from {initial_bytes / (1024*1024):.2f} MB...")
                else:
                    total_bytes = int(content_len) if content_len else None
                    initial_bytes = 0
                    write_mode = "wb"

                chunk_size = 64 * 1024
                downloaded = initial_bytes

                if not self.plain_mode and RICH_AVAILABLE:
                    # Rich single line progress
                    with Progress(
                        TextColumn("[bold blue]{task.fields[filename]}"),
                        BarColumn(bar_width=15),
                        DownloadColumn(),
                        TransferSpeedColumn(),
                        TimeRemainingColumn(),
                    ) as progress:
                        task_id = progress.add_task(
                            "download",
                            filename=filename[:18] + ("..." if len(filename) > 18 else ""),
                            total=total_bytes,
                            completed=downloaded
                        )
                        with open(target_path, write_mode) as f:
                            while True:
                                chunk = response.read(chunk_size)
                                if not chunk:
                                    break
                                f.write(chunk)
                                downloaded += len(chunk)
                                progress.update(task_id, completed=downloaded)
                else:
                    # Fallback clean single-line progress for narrow screens
                    print(f"[+] Downloading: {filename}")
                    with open(target_path, write_mode) as f:
                        while True:
                            chunk = response.read(chunk_size)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_bytes:
                                pct = int(downloaded * 100 / total_bytes)
                                d_mb = downloaded / (1024 * 1024)
                                t_mb = total_bytes / (1024 * 1024)
                                sys.stdout.write(f"\r  -> Progress: {pct}% [{d_mb:.2f} MB / {t_mb:.2f} MB]")
                            else:
                                d_mb = downloaded / (1024 * 1024)
                                sys.stdout.write(f"\r  -> Downloaded: {d_mb:.2f} MB")
                            sys.stdout.flush()
                    print()

                print(f"[✔] Download finished: {target_path}")
                return target_path

        except urllib.error.HTTPError as e:
            if e.code == 416 and initial_bytes > 0:
                print(f"[✔] File already fully downloaded: {target_path}")
                return target_path
            print(f"[!] HTTP Error {e.code}: {e.reason}")
            return None
        except Exception as e:
            print(f"[!] Download failed: {e}")
            return None
