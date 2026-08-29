#!/usr/bin/env python3
"""
book-cli — Multi-Source Book & Document Search Tool (v5)
CLI and interactive terminal tool for searching and reading books across open archives and repositories.
"""

import os
import sys
import json
import argparse
import glob
import time

# Add real project directory to path
BASE_DIR = os.path.dirname(os.path.realpath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.console import BookConsole
from core.searcher import BookSearcher
from core.downloader import BookDownloader
from core.exporter import BookExporter
from core.suggest import SuggestionEngine
from core.reader import TerminalReader, list_library

STATE_DIR = os.path.expanduser("~/.book-cli")
HISTORY_FILE = os.path.join(STATE_DIR, "history.json")


def load_config(config_path=None):
    if not config_path:
        config_path = os.path.join(BASE_DIR, "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "results_dir": "results",
        "download_dir": "downloads",
        "default_format": "json",
        "include_shadow_libraries": False,
        "show_all_sources": False,
        "enable_suggestions": True,
        "plain_mode": False,
        "max_concurrent": 40,
        "per_site_timeout_seconds": 8,
        "total_search_timeout_seconds": 90,
        "results_order": "best_last",
        "confidence_threshold": 20
    }


def save_config(config, config_path=None):
    if not config_path:
        config_path = os.path.join(BASE_DIR, "config.json")
    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def log_history(entry_type, title, metadata=None):
    os.makedirs(STATE_DIR, exist_ok=True)
    history = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            pass
    
    history.insert(0, {
        "type": entry_type,
        "title": title,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "metadata": metadata or {}
    })
    # Keep last 50 history entries
    history = history[:50]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_last_search():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
                for h in history:
                    if h.get("type") == "search":
                        return h.get("title")
        except Exception:
            pass
    return None


def run_setup_wizard(console, config):
    console.clear()
    console.print("[bold]Book-CLI Setup Wizard[/bold]\n")
    
    max_c = console.prompt_text("Max concurrent requests (10-100, default: 40)", default=str(config.get("max_concurrent", 40)))
    config["max_concurrent"] = int(max_c) if max_c.isdigit() else 40

    fmt = console.prompt_text("Default export format (json/csv/md/html)", default=config.get("default_format", "json"))
    config["default_format"] = fmt if fmt in ("json", "csv", "md", "html") else "json"

    order = console.prompt_text("Results order (best_last / best_first)", default=config.get("results_order", "best_last"))
    config["results_order"] = order if order in ("best_last", "best_first") else "best_last"

    shadow = console.prompt_confirm("Enable shadow library mirrors by default?", default=config.get("include_shadow_libraries", False))
    config["include_shadow_libraries"] = shadow

    plain = console.prompt_confirm("Force plain text output (no rich styling)?", default=config.get("plain_mode", False))
    config["plain_mode"] = plain

    save_config(config)
    console.print("\n[green]Configuration saved to config.json![/green]")
    input("Press Enter to continue...")


def display_results_paginated(console, confirmed_results, fallback_links, title, config):
    all_results = confirmed_results + fallback_links
    if not all_results:
        console.print("No matching results found.")
        return

    page_size = 5
    current_page = 0
    total_pages = (len(confirmed_results) + page_size - 1) // page_size if confirmed_results else 1

    exporter = BookExporter(results_dir=os.path.join(BASE_DIR, config.get("results_dir", "results")))
    saved_path = exporter.export(all_results, title, fmt=config.get("default_format", "json"))

    while True:
        console.clear()
        console.print_banner()
        console.print(f"\n[+] Results for: '{title}' ({len(confirmed_results)} verified matches)")
        
        start_idx = current_page * page_size
        end_idx = min(start_idx + page_size, len(confirmed_results))

        for idx in range(start_idx, end_idx):
            console.print_card(idx + 1, confirmed_results[idx], total_count=len(confirmed_results))

        if fallback_links and current_page == total_pages - 1:
            console.print("\n[dim]── Other Sources (Manual Search) ──[/dim]")
            for idx, r in enumerate(fallback_links[:5], len(confirmed_results) + 1):
                console.print_card(idx, r)

        nav_line = f"Page {current_page + 1}/{total_pages} | [n]ext, [p]rev, [d]ownload <#>, [r]ead <#>, [e]xport, [b]ack"
        console.print(f"\n[dim]{nav_line}[/dim]")
        
        try:
            action = console.prompt_text("Action", default="b").strip().lower()
        except (KeyboardInterrupt, EOFError):
            break

        if action in ('b', 'back', 'q'):
            break
        elif action in ('n', 'next') and current_page < total_pages - 1:
            current_page += 1
        elif action in ('p', 'prev') and current_page > 0:
            current_page -= 1
        elif action.startswith('d'):
            parts = action.split()
            idx_str = parts[1] if len(parts) > 1 else console.prompt_text("Result # to download")
            if idx_str.isdigit() and 1 <= int(idx_str) <= len(all_results):
                selected = all_results[int(idx_str) - 1]
                dl_url = selected.get("download_url")
                if not dl_url:
                    console.print(f"Direct download unavailable. Read online: {selected.get('read_online_url')}")
                    input("Press Enter...")
                else:
                    downloader = BookDownloader(
                        download_dir=os.path.join(BASE_DIR, config.get("download_dir", "downloads")),
                        plain_mode=config.get("plain_mode", False)
                    )
                    clean_name = f"{selected.get('title')}.pdf"
                    f_path = downloader.download(dl_url, filename=clean_name)
                    if f_path:
                        log_history("download", selected.get("title"), {"path": f_path})
                        read_now = console.prompt_confirm("Read downloaded book now in terminal?", default=True)
                        if read_now:
                            try:
                                reader = TerminalReader(f_path)
                                reader.render()
                            except Exception as e:
                                console.print(f"[!] Reader error: {e}")
                                input("Press Enter...")
        elif action.startswith('r'):
            parts = action.split()
            idx_str = parts[1] if len(parts) > 1 else console.prompt_text("Result # to read online")
            if idx_str.isdigit() and 1 <= int(idx_str) <= len(all_results):
                selected = all_results[int(idx_str) - 1]
                console.print(f"\nOnline URL: {selected.get('read_online_url')}")
                log_history("read_online", selected.get("title"), {"url": selected.get("read_online_url")})
                input("Press Enter to continue...")
        elif action in ('e', 'export'):
            fmt = console.prompt_text("Format (json/csv/md/html)", default="md")
            exp_path = exporter.export(all_results, title, fmt=fmt)
            console.print(f"[+] Exported to: {exp_path}")
            input("Press Enter...")


def interactive_menu(console, config):
    suggest_engine = SuggestionEngine()

    while True:
        console.clear()
        console.print_banner()
        console.print("\n[bold]Main Menu:[/bold]")
        console.print("  [1] Search for a Book (Title / Author / Manga / LN)")
        console.print("  [2] Saved Searches (results/)")
        console.print("  [3] Reading History (~/.book-cli/history.json)")
        console.print("  [4] Repeat Last Search")
        console.print("  [5] 📖 Open Terminal Reader / Library")
        console.print("  [6] Settings & Configuration")
        console.print("  [0] Exit")

        choice = console.prompt_text("\nOption [0-6]", default="1")

        if choice == "0":
            console.print("Goodbye!")
            break

        elif choice == "1":
            raw_title = console.prompt_text("Enter title or keywords")
            if not raw_title:
                continue

            title = raw_title
            if config.get("enable_suggestions", True):
                suggestions = suggest_engine.get_suggestions(raw_title, limit=4)
                if suggestions:
                    title = console.prompt_suggestions(raw_title, suggestions)

            author = console.prompt_text("Enter author name (optional, press Enter to skip)")
            
            console.print(f"\n[+] Searching 1000+ sources for: '{title}'...")
            searcher = BookSearcher(config=config)
            confirmed_results, fallback_links = searcher.search(title, author=author or None, limit=15)

            log_history("search", title, {"author": author, "matches": len(confirmed_results)})
            suggest_engine.record_confirmed_search(title, author=author)

            display_results_paginated(console, confirmed_results, fallback_links, title, config)

        elif choice == "2":
            res_dir = os.path.join(BASE_DIR, config.get("results_dir", "results"))
            files = glob.glob(os.path.join(res_dir, "*.json"))
            if not files:
                console.print(f"No saved search files found in {res_dir}.")
                input("Press Enter...")
                continue
            console.print("\nSaved Searches:")
            for i, f in enumerate(files[:15], 1):
                clean_name = os.path.basename(f).replace(".json", "").replace("_", " ").title()
                console.print(f"  [{i}] {clean_name}")
            f_choice = console.prompt_text("Select file #")
            if f_choice.isdigit() and 1 <= int(f_choice) <= len(files):
                with open(files[int(f_choice)-1], 'r', encoding='utf-8') as f_obj:
                    data = json.load(f_obj)
                    q = data.get("query", "Past Search")
                    r_list = data.get("results", [])
                    display_results_paginated(console, r_list, [], q, config)

        elif choice == "3":
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                    history = json.load(f)
                console.print("\nRecent Activity:")
                for h in history[:10]:
                    print(f"  • [{h.get('timestamp')}] {h.get('type').upper()}: {h.get('title')}")
            else:
                console.print("No history recorded yet.")
            input("\nPress Enter to continue...")

        elif choice == "4":
            last_q = get_last_search()
            if not last_q:
                console.print("No previous search found.")
                input("Press Enter...")
                continue
            console.print(f"\n[+] Repeating search for: '{last_q}'...")
            searcher = BookSearcher(config=config)
            confirmed, fallbacks = searcher.search(last_q, limit=15)
            display_results_paginated(console, confirmed, fallbacks, last_q, config)

        elif choice == "5":
            books = list_library(os.path.join(BASE_DIR, "downloads"))
            if books:
                pick = console.prompt_text("Select book # to read, or [r]esume last session", default="r")
                if pick.lower() == 'r':
                    try:
                        reader = TerminalReader()
                        reader.render()
                    except Exception as e:
                        console.print(f"[!] {e}")
                        input("Press Enter...")
                elif pick.isdigit() and 1 <= int(pick) <= len(books):
                    selected_file = os.path.join(BASE_DIR, "downloads", books[int(pick)-1])
                    try:
                        reader = TerminalReader(selected_file)
                        reader.render()
                    except Exception as e:
                        console.print(f"[!] {e}")
                        input("Press Enter...")
            else:
                input("Press Enter...")

        elif choice == "6":
            run_setup_wizard(console, config)


def main():
    parser = argparse.ArgumentParser(
        prog="book",
        description="book-cli — Multi-Source Book & Document Search Tool"
    )
    parser.add_argument("query", nargs="?", help="Book title, author, or search keywords")
    parser.add_argument("--author", "-a", help="Author name to filter / boost confidence")
    parser.add_argument("--author-only", help="Search by author catalog")
    parser.add_argument("--download", "-d", nargs="?", const="1", help="Download result index directly (e.g. -d 1)")
    parser.add_argument("--read", nargs="?", const="", help="Read a book in the terminal (e.g. --read file.pdf)")
    parser.add_argument("--library", action="store_true", help="View downloaded books library")
    parser.add_argument("--setup", action="store_true", help="Run interactive setup wizard")
    parser.add_argument("--format", "-f", choices=["json", "csv", "md", "html"], default="json", help="Output export format")
    parser.add_argument("--output", "-o", help="Custom output filename/path")
    parser.add_argument("--reload", "-r", help="Reload and display a past search JSON file")
    parser.add_argument("--include-shadow-libraries", action="store_true", help="Include shadow libraries & mirrors (opt-in)")
    parser.add_argument("--show-all-sources", action="store_true", help="Display all fallback site search links")
    parser.add_argument("--no-suggestions", action="store_true", help="Disable type-ahead suggestion/autocomplete lookup")
    parser.add_argument("--explain-confidence", action="store_true", help="Print breakdown of confidence match scoring")
    parser.add_argument("--json-only", action="store_true", help="Emit raw JSON to stdout for piping")
    parser.add_argument("--plain", action="store_true", help="Disable rich formatting; use simple text output")
    parser.add_argument("--best-first", action="store_true", help="Show best match first")
    parser.add_argument("--best-last", action="store_true", help="Show best match last (default on mobile)")
    parser.add_argument("--limit", "-l", type=int, default=15, help="Max results to fetch")
    parser.add_argument("--interactive", "-i", action="store_true", help="Launch interactive menu")

    args = parser.parse_args()
    config = load_config()

    if args.include_shadow_libraries:
        config["include_shadow_libraries"] = True
    if args.show_all_sources:
        config["show_all_sources"] = True
    if args.no_suggestions:
        config["enable_suggestions"] = False
    if args.plain:
        config["plain_mode"] = True
    if args.format:
        config["default_format"] = args.format
    if args.best_first:
        config["results_order"] = "best_first"
    if args.best_last:
        config["results_order"] = "best_last"
    if args.explain_confidence:
        config["explain_confidence"] = True

    console = BookConsole(plain_mode=config.get("plain_mode", False))

    if args.setup:
        run_setup_wizard(console, config)
        return

    if args.library:
        list_library(os.path.join(BASE_DIR, "downloads"))
        return

    if args.read is not None:
        target_read = args.read if args.read else None
        try:
            reader = TerminalReader(target_read)
            reader.render()
        except Exception as e:
            console.print(f"[!] {e}")
        return

    if args.reload:
        if os.path.exists(args.reload):
            with open(args.reload, 'r', encoding='utf-8') as f:
                data = json.load(f)
                display_results_paginated(console, data.get("results", []), [], data.get("query", "Saved"), config)
        return

    search_query = args.query or args.author_only
    if search_query:
        searcher = BookSearcher(config=config)
        author_val = args.author or (args.author_only if args.author_only else None)
        confirmed_results, fallback_links = searcher.search(search_query, author=author_val, limit=args.limit)

        all_results = confirmed_results + fallback_links

        if args.json_only:
            print(json.dumps(all_results, indent=2, ensure_ascii=False))
            return

        if not all_results:
            console.print("No matching results found.")
            return

        console.print_banner()
        console.print(f"[+] {len(confirmed_results)} verified results found for '{search_query}':\n")
        for idx, r in enumerate(confirmed_results, 1):
            console.print_card(idx, r, total_count=len(confirmed_results))

        if fallback_links:
            console.print("\n[dim]── Other Sources (Manual Search) ──[/dim]")
            for idx, r in enumerate(fallback_links, len(confirmed_results) + 1):
                console.print_card(idx, r)

        exporter = BookExporter(results_dir=os.path.join(BASE_DIR, config.get("results_dir", "results")))
        saved_file = exporter.export(all_results, search_query, fmt=args.format, custom_filename=args.output)
        console.print(f"\n[dim]Results saved to: {saved_file}[/dim]")

        if args.download:
            try:
                idx = int(args.download)
                if 1 <= idx <= len(all_results):
                    sel = all_results[idx - 1]
                    dl_url = sel.get("download_url")
                    if dl_url:
                        downloader = BookDownloader(
                            download_dir=os.path.join(BASE_DIR, config.get("download_dir", "downloads")),
                            plain_mode=config.get("plain_mode", False)
                        )
                        clean_filename = f"{sel.get('title')}.pdf"
                        downloader.download(dl_url, filename=clean_filename)
            except ValueError:
                console.print("Invalid download index.")
        return

    interactive_menu(console, config)


if __name__ == "__main__":
    main()
