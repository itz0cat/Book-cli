"""
Console UI & Display Layer (v5.1)
Clean terminal display with support for Rich formatting, screen clearing, and pagination.
"""

import os
import sys
import shutil
import re

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


def strip_rich_tags(text):
    """Strips only Rich markup tags (e.g. [bold], [/dim], [cyan], [#fff]) without stripping numbers like [1], [2]."""
    # Match tags that start with / (e.g. [/bold]) or known color/style words or hex colors
    tag_pattern = r'\[/?(bold|dim|italic|underline|blink|reverse|strike|white|black|red|green|yellow|blue|magenta|cyan|bright_[a-z]+|#[0-9a-fA-F]{3,6}|[a-z]+=[^\]]+)\]'
    return re.sub(tag_pattern, '', str(text))


class BookConsole:
    def __init__(self, plain_mode=False):
        self.plain_mode = plain_mode or not RICH_AVAILABLE
        self.console = Console(force_terminal=True) if RICH_AVAILABLE and not plain_mode else None

    @property
    def terminal_width(self):
        try:
            return shutil.get_terminal_size((80, 24)).columns
        except Exception:
            return 80

    def clear(self):
        """Clears the terminal screen."""
        if not self.plain_mode and self.console:
            self.console.clear()
        else:
            os.system('cls' if os.name == 'nt' else 'clear')

    def print(self, message="", style=None):
        if self.plain_mode or not self.console:
            clean_msg = strip_rich_tags(message)
            print(clean_msg)
        else:
            self.console.print(message, style=style)

    def print_banner(self):
        if self.plain_mode or not self.console:
            print("--- book-cli v5.0.0 ---")
        else:
            self.console.print("[bold cyan]book-cli[/bold cyan] [dim]v5.0.0[/dim]")

    def print_card(self, index, result, total_count=None):
        confidence = result.get('confidence', 0)
        title = result.get('title', 'Unknown Title')
        authors = ", ".join(result.get('authors', [])) if isinstance(result.get('authors'), list) else str(result.get('authors', 'Unknown'))
        source = result.get('source_name', result.get('source', 'Unknown'))
        category = result.get('source_category', 'general')
        legitimate = result.get('legitimate', True)
        year = str(result.get('year') or '—')
        lang = str(result.get('language') or '—')
        fmt = str(result.get('format') or '—')
        read_url = result.get('read_online_url') or result.get('url') or 'N/A'
        download_url = result.get('download_url') or 'N/A'
        breakdown = result.get('score_breakdown', {})
        
        legit_label = "Public/Official" if legitimate else "Mirror"

        if self.plain_mode or not self.console:
            width = min(self.terminal_width, 70)
            sep = "-" * width
            count_str = f" ({index}/{total_count})" if total_count else ""
            print(f"\n{sep}")
            print(f"[{index}] {title} — {confidence}% match{count_str}")
            print(f"    Author(s): {authors}")
            print(f"    Source:    {source} ({category}) | {legit_label}")
            print(f"    Year:      {year}  |  Lang: {lang}  |  Format: {fmt}")
            if read_url != 'N/A':
                print(f"    Read:      {read_url}")
            if download_url and download_url != 'N/A':
                print(f"    Download:  {download_url}")
            if breakdown:
                print(f"    Score Details: {breakdown}")
            print(sep)
        else:
            width = min(self.terminal_width, 72)
            conf_color = "green" if confidence >= 70 else ("yellow" if confidence >= 35 else "dim")
            
            card_lines = [
                f"[bold white]{title}[/bold white]",
                f"[dim]Author:[/dim] [cyan]{authors}[/cyan]",
                f"[dim]Source:[/dim] [magenta]{source}[/magenta] [dim]({category})[/dim] • [dim]{legit_label}[/dim]",
                f"[dim]Year:[/dim] {year}  [dim]Lang:[/dim] {lang}  [dim]Format:[/dim] {fmt}",
            ]
            if read_url and read_url != 'N/A':
                card_lines.append(f"[dim]Read Online:[/dim] [underline blue]{read_url}[/underline blue]")
            if download_url and download_url != 'N/A':
                card_lines.append(f"[dim]Download:[/dim]    [underline green]{download_url}[/underline green]")
            if breakdown:
                card_lines.append(f"[dim]Match Factors:[/dim] [italic yellow]{breakdown}[/italic yellow]")

            count_str = f" ({index}/{total_count})" if total_count else ""
            panel_title = f"[{conf_color}][{index}]{count_str} {confidence}% match[/{conf_color}]"
            
            self.console.print(Panel(
                "\n".join(card_lines),
                title=panel_title,
                title_align="left",
                width=width,
                border_style=conf_color if confidence >= 70 else "blue"
            ))

    def prompt_suggestions(self, query, suggestions):
        if not suggestions:
            return query

        print(f"\nSuggestions for \"{query}\":")
        for idx, s in enumerate(suggestions, 1):
            auth_str = f" — {s.get('author')}" if s.get('author') and s.get('author') != 'Unknown' else ""
            src_str = f" ({s.get('source')})" if s.get('source') else ""
            print(f"  [{idx}] {s.get('title')}{auth_str}{src_str}")
        
        exact_opt = len(suggestions) + 1
        print(f"  [{exact_opt}] Search for \"{query}\" exactly")

        choice = self.prompt_text(f"Select [1-{exact_opt}]", default="1")
        if choice.isdigit():
            num = int(choice)
            if 1 <= num <= len(suggestions):
                selected = suggestions[num - 1]
                clean_title = re.sub(r'\s*\[.*?\]', '', selected.get("title", query)).strip()
                return clean_title
        return query

    def prompt_text(self, prompt_message, default=""):
        if self.plain_mode or not self.console:
            d_str = f" [{default}]" if default else ""
            ans = input(f"{prompt_message}{d_str}: ").strip()
            return ans if ans else default
        else:
            return Prompt.ask(prompt_message, default=default)

    def prompt_confirm(self, prompt_message, default=False):
        if self.plain_mode or not self.console:
            d_str = " (Y/n)" if default else " (y/N)"
            ans = input(f"{prompt_message}{d_str}: ").strip().lower()
            if not ans:
                return default
            return ans in ('y', 'yes', '1', 'true')
        else:
            return Confirm.ask(prompt_message, default=default)
