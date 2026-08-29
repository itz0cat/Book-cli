"""
Core Exporter Engine
Exports search results to JSON, CSV, Markdown, and responsive HTML formats.
"""

import os
import json
import csv
import time
import re


class BookExporter:
    def __init__(self, results_dir="results"):
        self.results_dir = results_dir
        os.makedirs(self.results_dir, exist_ok=True)

    def _sanitize_slug(self, query):
        clean = re.sub(r'[^a-zA-Z0-9_\-]', '_', query.strip().lower())
        return clean[:30] or "search"

    def export(self, results, query, fmt="json", custom_filename=None):
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        slug = self._sanitize_slug(query)

        if custom_filename:
            filepath = custom_filename if os.path.isabs(custom_filename) else os.path.join(self.results_dir, custom_filename)
        else:
            filepath = os.path.join(self.results_dir, f"{slug}_{timestamp}.{fmt.lower()}")

        fmt_lower = fmt.lower()
        if fmt_lower == "json":
            self._export_json(results, query, filepath)
        elif fmt_lower == "csv":
            self._export_csv(results, query, filepath)
        elif fmt_lower == "md":
            self._export_markdown(results, query, filepath)
        elif fmt_lower == "html":
            self._export_html(results, query, filepath)
        else:
            self._export_json(results, query, filepath)

        return filepath

    def _export_json(self, results, query, filepath):
        payload = {
            "query": query,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "total_results": len(results),
            "results": results
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    def _export_csv(self, results, query, filepath):
        fields = [
            "confidence", "title", "authors", "source_name", "source_category",
            "legitimate", "year", "language", "publisher", "format", "read_online_url", "download_url"
        ]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for r in results:
                row = r.copy()
                if isinstance(row.get("authors"), list):
                    row["authors"] = "; ".join(row["authors"])
                writer.writerow(row)

    def _export_markdown(self, results, query, filepath):
        lines = [
            f"# 📚 Book OSINT Search Results: `{query}`",
            f"\n*Generated on {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())} • Total Matches: {len(results)}*\n",
            "---",
            ""
        ]

        for i, r in enumerate(results, 1):
            conf = r.get("confidence", 0)
            title = r.get("title", "Unknown Title")
            authors = ", ".join(r.get("authors", [])) if isinstance(r.get("authors"), list) else str(r.get("authors", "Unknown"))
            source = r.get("source_name", "Unknown")
            cat = r.get("source_category", "general")
            legit = "✅ Public/Legitimate" if r.get("legitimate", True) else "⚠️ Shadow Library"
            year = r.get("year") or "—"
            lang = r.get("language") or "—"
            fmt = r.get("format") or "—"
            read_url = r.get("read_online_url") or "N/A"
            dl_url = r.get("download_url") or "N/A"

            lines.append(f"### {i}. {title} `({conf}% Match)`")
            lines.append(f"- **Author(s):** {authors}")
            lines.append(f"- **Source:** {source} *({cat})* — {legit}")
            lines.append(f"- **Year:** {year} | **Language:** {lang} | **Format:** {fmt}")
            if read_url != "N/A":
                lines.append(f"- **🔗 Read Online:** [{read_url}]({read_url})")
            if dl_url != "N/A":
                lines.append(f"- **⬇️ Direct Download:** [{dl_url}]({dl_url})")
            lines.append("")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _export_html(self, results, query, filepath):
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Book Search: {query}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 15px; background: #0f172a; color: #f8fafc; }}
        .header {{ text-align: center; margin-bottom: 20px; }}
        h1 {{ font-size: 1.4rem; color: #38bdf8; margin-bottom: 5px; }}
        .meta {{ font-size: 0.85rem; color: #94a3b8; }}
        .card {{ background: #1e293b; border-radius: 8px; padding: 12px; margin-bottom: 12px; border-left: 4px solid #38bdf8; }}
        .high {{ border-left-color: #22c55e; }}
        .med {{ border-left-color: #eab308; }}
        .low {{ border-left-color: #ef4444; }}
        .title {{ font-size: 1.1rem; font-weight: bold; margin-bottom: 6px; }}
        .author {{ font-size: 0.9rem; color: #cbd5e1; margin-bottom: 4px; }}
        .source {{ font-size: 0.8rem; color: #94a3b8; margin-bottom: 8px; }}
        .badge {{ background: #334155; padding: 2px 6px; border-radius: 4px; font-size: 0.75rem; }}
        .links a {{ display: inline-block; padding: 6px 12px; background: #0284c7; color: white; text-decoration: none; border-radius: 4px; font-size: 0.85rem; margin-right: 8px; margin-top: 5px; }}
        .links a.dl {{ background: #16a34a; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📚 Book OSINT: {query}</h1>
        <div class="meta">Generated: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())} • Matches: {len(results)}</div>
    </div>
"""
        for r in results:
            conf = r.get("confidence", 0)
            c_class = "high" if conf >= 70 else ("med" if conf >= 40 else "low")
            authors = ", ".join(r.get("authors", [])) if isinstance(r.get("authors"), list) else str(r.get("authors", "Unknown"))
            read_url = r.get("read_online_url")
            dl_url = r.get("download_url")

            html += f"""    <div class="card {c_class}">
        <div class="title">{r.get('title')} <span class="badge">{conf}% Match</span></div>
        <div class="author">By: {authors}</div>
        <div class="source">Source: {r.get('source_name')} ({r.get('source_category')}) • Year: {r.get('year') or '—'} • Format: {r.get('format') or '—'}</div>
        <div class="links">
"""
            if read_url:
                html += f'            <a href="{read_url}" target="_blank">🔗 Read Online</a>\n'
            if dl_url:
                html += f'            <a href="{dl_url}" target="_blank" class="dl">⬇️ Download</a>\n'
            html += "        </div>\n    </div>\n"

        html += "</body>\n</html>"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)
