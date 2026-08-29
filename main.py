#!/usr/bin/env python3
"""
book-cli — General-Purpose Book & Media Search Tool
CLI and interactive terminal tool for searching books across open archives and repositories.
"""

import os
import sys
import json
import argparse
import glob

# Add real project directory to path
BASE_DIR = os.path.dirname(os.path.realpath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.console import BookConsole
from core.searcher import BookSearcher
from core.downloader import BookDownloader
from core.exporter import BookExporter
from core.suggest import SuggestionEngine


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
        "max_results_per_source": 10,
        "timeout": 12,
        "confidence_threshold": 25
    }


def reload_past_search(filepath):
    if not os.path.exists(filepath):
        print(f"[!] File not found: {filepath}")
        return None, None
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            query = data.get("query", "Past Search")
            results = data.get("results", [])
            return query, results
    except Exception as e:
        print(f"[!] Failed to read results file: {e}")
        return None, None


def interactive_menu(console, config):
    suggest_engine = SuggestionEngine()

    while True:
        console.print_banner()
        console.print("\n[bold]Menu:[/bold]")
        console.print("  [1] Search for a Book")
        console.print("  [2] Reload Past Search")
        console.print("  [3] Settings")
        console.print("  [0] Exit")

        choice = console.prompt_text("\nOption [0-3]", default="1")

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
            
            console.print(f"\n[+] Searching sources for: '{title}'...")
            searcher = BookSearcher(config=config)
            confirmed_results, fallback_links = searcher.search(title, author=author or None, limit=15)

            if not confirmed_results and not fallback_links:
                console.print("[!] No matching results found.")
                continue

            suggest_engine.record_confirmed_search(title, author=author)

            if confirmed_results:
                console.print(f"\n[+] {len(confirmed_results)} results found:\n")
                for idx, r in enumerate(confirmed_results, 1):
                    console.print_card(idx, r, total_count=len(confirmed_results))

            if fallback_links:
                console.print("\n[dim]── Other Sources (Manual Search) ──[/dim]")
                for idx, r in enumerate(fallback_links, len(confirmed_results) + 1):
                    console.print_card(idx, r)

            all_display_results = confirmed_results + fallback_links

            exporter = BookExporter(results_dir=os.path.join(BASE_DIR, config.get("results_dir", "results")))
            saved_path = exporter.export(all_display_results, title, fmt=config.get("default_format", "json"))
            console.print(f"\n[dim]Saved to: {saved_path}[/dim]")

            while True:
                dl_choice = console.prompt_text("\nEnter result # to download, [e]xport, or [b]ack to menu", default="b")
                if dl_choice.lower() in ('b', 'back', 'q'):
                    break
                elif dl_choice.lower() in ('e', 'export'):
                    fmt = console.prompt_text("Format (json/csv/md/html)", default="md")
                    exp_path = exporter.export(all_display_results, title, fmt=fmt)
                    console.print(f"[+] Exported to: {exp_path}")
                elif dl_choice.isdigit():
                    num = int(dl_choice)
                    if 1 <= num <= len(all_display_results):
                        selected = all_display_results[num - 1]
                        dl_url = selected.get("download_url")
                        if not dl_url:
                            console.print(f"Online link: {selected.get('read_online_url')}")
                        else:
                            downloader = BookDownloader(
                                download_dir=os.path.join(BASE_DIR, config.get("download_dir", "downloads")),
                                plain_mode=config.get("plain_mode", False)
                            )
                            clean_filename = f"{selected.get('title')}.pdf"
                            downloader.download(dl_url, filename=clean_filename)
                    else:
                        console.print(f"Please enter 1-{len(all_display_results)}.")

        elif choice == "2":
            res_dir = os.path.join(BASE_DIR, config.get("results_dir", "results"))
            files = glob.glob(os.path.join(res_dir, "*.json"))
            if not files:
                console.print(f"No saved search results in {res_dir}.")
                continue
            console.print("\nSaved Searches:")
            for i, f in enumerate(files, 1):
                console.print(f"  [{i}] {os.path.basename(f)}")
            f_choice = console.prompt_text("Select file number")
            if f_choice.isdigit() and 1 <= int(f_choice) <= len(files):
                query, results = reload_past_search(files[int(f_choice)-1])
                if results:
                    console.print(f"\n[+] Loaded {len(results)} results for '{query}':\n")
                    for idx, r in enumerate(results, 1):
                        console.print_card(idx, r, total_count=len(results))
            else:
                console.print("Invalid selection.")

        elif choice == "3":
            console.print("\nSettings:")
            console.print(f"  Include Shadow Libraries: {config.get('include_shadow_libraries', False)}")
            console.print(f"  Show All Search Sources:  {config.get('show_all_sources', False)}")
            console.print(f"  Enable Suggestions:       {config.get('enable_suggestions', True)}")
            console.print(f"  Plain Mode:               {config.get('plain_mode', False)}")
            console.print(f"  Default Export Format:    {config.get('default_format', 'json')}")
            
            toggle_shadow = console.prompt_confirm("Toggle Shadow Libraries?", default=config.get("include_shadow_libraries", False))
            config["include_shadow_libraries"] = toggle_shadow
            toggle_sources = console.prompt_confirm("Show fallback sources by default?", default=config.get("show_all_sources", False))
            config["show_all_sources"] = toggle_sources
            console.print("Settings updated.")


def main():
    parser = argparse.ArgumentParser(
        prog="book",
        description="book-cli — General-Purpose Book & Media Search Tool"
    )
    parser.add_argument("query", nargs="?", help="Book title, author, or search keywords")
    parser.add_argument("--author", "-a", help="Author name to filter / boost confidence")
    parser.add_argument("--download", "-d", nargs="?", const="1", help="Download result index directly (e.g. -d 1)")
    parser.add_argument("--format", "-f", choices=["json", "csv", "md", "html"], default="json", help="Output export format")
    parser.add_argument("--output", "-o", help="Custom output filename/path")
    parser.add_argument("--reload", "-r", help="Reload and display a past search JSON file")
    parser.add_argument("--include-shadow-libraries", action="store_true", help="Include shadow libraries & mirrors (opt-in)")
    parser.add_argument("--show-all-sources", action="store_true", help="Display all fallback site search links")
    parser.add_argument("--no-suggestions", action="store_true", help="Disable type-ahead suggestion/autocomplete lookup")
    parser.add_argument("--plain", action="store_true", help="Disable rich formatting; use simple text output")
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

    console = BookConsole(plain_mode=config.get("plain_mode", False))

    if args.reload:
        query, results = reload_past_search(args.reload)
        if results:
            console.print(f"\n[+] Loaded {len(results)} results for '{query}':\n")
            for idx, r in enumerate(results, 1):
                console.print_card(idx, r, total_count=len(results))
        return

    if args.query:
        query = args.query
        suggest_engine = SuggestionEngine()

        if config.get("enable_suggestions", True) and not args.no_suggestions:
            suggestions = suggest_engine.get_suggestions(query, limit=4)
            if suggestions and len(suggestions) > 0:
                top_s = suggestions[0]
                if top_s.get("score", 0) >= 80:
                    console.print(f"[dim]Top suggestion: {top_s.get('title')}[/dim]")

        console.print(f"[+] Searching for: '{query}'...")
        searcher = BookSearcher(config=config)
        confirmed_results, fallback_links = searcher.search(query, author=args.author, limit=args.limit)

        all_results = confirmed_results + fallback_links
        if not all_results:
            console.print("No matching results found.")
            return

        suggest_engine.record_confirmed_search(query, author=args.author)

        if confirmed_results:
            console.print(f"\n[+] {len(confirmed_results)} results found:\n")
            for idx, r in enumerate(confirmed_results, 1):
                console.print_card(idx, r, total_count=len(confirmed_results))

        if fallback_links:
            console.print("\n[dim]── Other Sources (Manual Search) ──[/dim]")
            for idx, r in enumerate(fallback_links, len(confirmed_results) + 1):
                console.print_card(idx, r)

        exporter = BookExporter(results_dir=os.path.join(BASE_DIR, config.get("results_dir", "results")))
        saved_file = exporter.export(all_results, query, fmt=args.format, custom_filename=args.output)
        console.print(f"\n[dim]Results saved to: {saved_file}[/dim]")

        if args.download:
            try:
                idx = int(args.download)
                if 1 <= idx <= len(all_results):
                    sel = all_results[idx - 1]
                    dl_url = sel.get("download_url")
                    if dl_url:
                        console.print(f"\nDownloading: {sel.get('title')}")
                        downloader = BookDownloader(
                            download_dir=os.path.join(BASE_DIR, config.get("download_dir", "downloads")),
                            plain_mode=config.get("plain_mode", False)
                        )
                        downloader.download(dl_url, filename=f"{sel.get('title')}.pdf")
                    else:
                        console.print(f"Direct download unavailable. Read online at: {sel.get('read_online_url')}")
            except ValueError:
                console.print("Invalid download index.")
        return

    interactive_menu(console, config)


if __name__ == "__main__":
    main()
