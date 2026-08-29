"""
Core Terminal Book Reader (EPUB, PDF, TXT, MD)
Prior art: Inspired by epy/epr (wustho) and lue (superstarryeyes).
Supports text extraction, dynamic wrapping, bookmarking, TOC navigation, and reading state persistence.
"""

import os
import sys
import json
import shutil
import textwrap
import re
import zipfile
import subprocess

try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_DIR = os.path.expanduser("~/.book-cli")
STATE_FILE = os.path.join(STATE_DIR, "reading_state.json")
HISTORY_FILE = os.path.join(STATE_DIR, "history.json")


class TerminalReader:
    def __init__(self, filepath=None):
        os.makedirs(STATE_DIR, exist_ok=True)
        self.state_data = self._load_state()
        
        if not filepath:
            filepath = self.state_data.get("last_opened_file")
            if not filepath or not os.path.exists(filepath):
                raise FileNotFoundError("No active reading session found. Specify a file: book --read <file>")

        self.filepath = os.path.abspath(filepath)
        if not os.path.exists(self.filepath):
            raise FileNotFoundError(f"File not found: {self.filepath}")

        self.title = os.path.basename(self.filepath)
        self.pages = []
        self.toc = []
        self.bookmarks = self.state_data.get("bookmarks", {}).get(self.filepath, [])
        self.current_page = 0
        
        self._load_document()

        # Restore saved position
        saved_pos = self.state_data.get("positions", {}).get(self.filepath, 0)
        if 0 <= saved_pos < len(self.pages):
            self.current_page = saved_pos

    def _load_state(self):
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"last_opened_file": None, "positions": {}, "bookmarks": {}, "stats": {"pages_read": 0, "books_finished": 0}}

    def _save_state(self):
        self.state_data["last_opened_file"] = self.filepath
        if "positions" not in self.state_data:
            self.state_data["positions"] = {}
        self.state_data["positions"][self.filepath] = self.current_page
        
        if "bookmarks" not in self.state_data:
            self.state_data["bookmarks"] = {}
        self.state_data["bookmarks"][self.filepath] = self.bookmarks

        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.state_data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _load_document(self):
        ext = os.path.splitext(self.filepath)[1].lower()
        if ext == ".pdf":
            self._load_pdf()
        elif ext == ".epub":
            self._load_epub()
        else:
            self._load_text()

        if not self.pages:
            self.pages = ["[Document contains no extractable text or is empty]"]

    def _load_pdf(self):
        if not PYPDF_AVAILABLE:
            self.pages = ["[pypdf not installed. Run: pip install pypdf]"]
            return
        try:
            reader = PdfReader(self.filepath)
            for p_num, page in enumerate(reader.pages):
                txt = page.extract_text()
                if txt and txt.strip():
                    self.pages.append(txt.strip())
                else:
                    self.pages.append(f"[Page {p_num+1}: Scanned image or non-extractable text]")
        except Exception as e:
            self.pages = [f"[Error reading PDF: {e}]"]

    def _load_epub(self):
        """Extracts EPUB chapters via zipfile and HTML parser."""
        try:
            with zipfile.ZipFile(self.filepath, 'r') as z:
                html_files = [f for f in z.namelist() if f.endswith(('.xhtml', '.html', '.htm'))]
                html_files.sort()
                
                for f_name in html_files:
                    content = z.read(f_name).decode('utf-8', errors='ignore')
                    if BS4_AVAILABLE:
                        soup = BeautifulSoup(content, 'html.parser')
                        for tag in soup(['script', 'style', 'head']):
                            tag.decompose()
                        text = soup.get_text(separator="\n").strip()
                    else:
                        text = re.sub(r'<[^>]+>', '', content).strip()

                    if text:
                        # Chunk large chapters into terminal readable pages
                        lines = text.split("\n")
                        chunk_size = 35
                        for i in range(0, len(lines), chunk_size):
                            chunk_text = "\n".join(lines[i:i+chunk_size]).strip()
                            if chunk_text:
                                self.pages.append(chunk_text)
                                if i == 0:
                                    self.toc.append({"title": lines[0][:40], "page": len(self.pages)-1})
        except Exception as e:
            self.pages = [f"[Error reading EPUB: {e}]"]

    def _load_text(self):
        try:
            with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            lines = content.splitlines()
            chunk_size = 35
            for i in range(0, len(lines), chunk_size):
                chunk = "\n".join(lines[i:i+chunk_size])
                if chunk.strip():
                    self.pages.append(chunk)
        except Exception as e:
            self.pages = [f"[Error reading text file: {e}]"]

    def copy_to_clipboard(self, text):
        """Copies text to clipboard using termux-clipboard-set or xclip."""
        if shutil.which("termux-clipboard-set"):
            try:
                p = subprocess.Popen(["termux-clipboard-set"], stdin=subprocess.PIPE)
                p.communicate(input=text.encode('utf-8'))
                return True
            except Exception:
                pass
        elif shutil.which("xclip"):
            try:
                p = subprocess.Popen(["xclip", "-selection", "clipboard"], stdin=subprocess.PIPE)
                p.communicate(input=text.encode('utf-8'))
                return True
            except Exception:
                pass
        return False

    def render(self):
        """Main interactive reading loop."""
        total_p = len(self.pages)

        while True:
            cols, rows = shutil.get_terminal_size((80, 24))
            # Screen clear
            os.system('cls' if os.name == 'nt' else 'clear')
            
            percent = int(((self.current_page + 1) / total_p) * 100)
            header = f" {self.title[:35]} | Page {self.current_page + 1}/{total_p} ({percent}%) "
            print(f"{header:-^{cols}}")

            raw_text = self.pages[self.current_page]
            wrapped_lines = []
            for para in raw_text.splitlines():
                if para.strip():
                    wrapped_lines.extend(textwrap.wrap(para, width=min(cols - 2, 78)))
                else:
                    wrapped_lines.append("")

            # Display lines fitting terminal height
            max_lines = max(5, rows - 5)
            for line in wrapped_lines[:max_lines]:
                print(line)

            footer = f" [n]ext [p]rev [g]oto [t]oc [b]ookmark [/]search [c]opy [q]uit "
            print(f"\n{footer:-^{cols}}")

            try:
                cmd = input(": ").strip()
            except (KeyboardInterrupt, EOFError):
                break

            if cmd.lower() in ('q', 'quit'):
                break
            elif cmd.lower() in ('n', 'next', ''):
                if self.current_page < total_p - 1:
                    self.current_page += 1
            elif cmd.lower() in ('p', 'prev', 'back'):
                if self.current_page > 0:
                    self.current_page -= 1
            elif cmd.lower().startswith('g'):
                parts = cmd.split()
                if len(parts) > 1 and parts[1].isdigit():
                    target = int(parts[1]) - 1
                    if 0 <= target < total_p:
                        self.current_page = target
            elif cmd.lower() == 'b':
                if self.current_page not in self.bookmarks:
                    self.bookmarks.append(self.current_page)
                    print(f"[+] Bookmarked page {self.current_page + 1}")
                    input("Press Enter...")
            elif cmd == 'B':
                print("\nSaved Bookmarks:")
                for b in self.bookmarks:
                    print(f"  - Page {b + 1}")
                input("Press Enter...")
            elif cmd.lower() == 't':
                if not self.toc:
                    print("\n[No Table of Contents available]")
                else:
                    print("\nTable of Contents:")
                    for idx, item in enumerate(self.toc[:15], 1):
                        print(f"  [{idx}] {item['title']} (Page {item['page']+1})")
                    pick = input("Select chapter # to jump: ").strip()
                    if pick.isdigit() and 1 <= int(pick) <= len(self.toc):
                        self.current_page = self.toc[int(pick)-1]['page']
            elif cmd.startswith('/'):
                query = cmd[1:].strip().lower()
                if query:
                    found = False
                    for i in range(self.current_page + 1, total_p):
                        if query in self.pages[i].lower():
                            self.current_page = i
                            found = True
                            break
                    if not found:
                        print(f"No match found for '{query}'.")
                        input("Press Enter...")
            elif cmd.lower() == 'c':
                if self.copy_to_clipboard(raw_text):
                    print("[+] Page text copied to clipboard!")
                else:
                    print("[!] Clipboard tool unavailable.")
                input("Press Enter...")

        self._save_state()
        print(f"Progress saved at Page {self.current_page + 1}/{total_p}.")


def list_library(downloads_dir=None):
    """Lists downloaded books and their reading progress."""
    if not downloads_dir:
        downloads_dir = os.path.join(BASE_DIR, "downloads")
    
    state_file = STATE_FILE
    positions = {}
    if os.path.exists(state_file):
        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                positions = json.load(f).get("positions", {})
        except Exception:
            pass

    if not os.path.exists(downloads_dir):
        print("No downloads directory found.")
        return []

    files = [f for f in os.listdir(downloads_dir) if f.endswith(('.pdf', '.epub', '.txt', '.md'))]
    if not files:
        print("No books found in downloads library.")
        return []

    print("\n📚 Local Library:")
    print("-" * 65)
    for idx, f in enumerate(files, 1):
        f_path = os.path.abspath(os.path.join(downloads_dir, f))
        saved_page = positions.get(f_path, 0)
        print(f"  [{idx}] {f}")
        if saved_page > 0:
            print(f"      Progress: Page {saved_page + 1}")
    print("-" * 65)
    return files
