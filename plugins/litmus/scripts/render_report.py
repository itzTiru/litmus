#!/usr/bin/env python3
"""Litmus HTML report renderer.

Reads report.md and the JSON artifacts in an output directory, writes a single
self-contained report.html with inline CSS. No external dependencies, stdlib only.

Usage:
    python3 render_report.py <output_dir>

Where <output_dir> is the litmus-reports/<timestamp>/ directory produced by the
SKILL orchestrator. The script reads:
    report.md
    atoms.json
    citations.json
    independent-design.md
    lenses/*.json
    sycophancy.json

and writes:
    report.html (overwrites if present)

Exits 0 on success, 1 if required files are missing.
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path


def _load_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"warn: failed to parse {path.name}: {e}", file=sys.stderr)
        return None


def _load_text(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def _md_to_html(md: str) -> str:
    """Minimal markdown → HTML. Headings, paragraphs, lists, tables, bold, italic,
    inline code, code fences, blockquotes, links, horizontal rules. No nested
    constructs beyond what report-format.md actually uses.
    """
    lines = md.split("\n")
    out: list[str] = []
    i = 0
    in_code = False
    code_buf: list[str] = []
    table_buf: list[str] = []
    in_table = False

    def flush_table() -> None:
        nonlocal in_table, table_buf
        if not table_buf:
            in_table = False
            return
        # First row is header; second is separator; rest are body
        rows = [r for r in table_buf if r.strip()]
        if len(rows) < 2:
            in_table = False
            table_buf = []
            return
        header_cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
        body_rows = rows[2:]
        out.append('<table class="lit-table">')
        out.append("<thead><tr>")
        for c in header_cells:
            out.append(f"<th>{_inline(c)}</th>")
        out.append("</tr></thead>")
        out.append("<tbody>")
        for row in body_rows:
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            out.append("<tr>")
            for c in cells:
                out.append(f"<td>{_inline(c)}</td>")
            out.append("</tr>")
        out.append("</tbody></table>")
        in_table = False
        table_buf = []

    def _inline(s: str) -> str:
        s = escape(s)
        # Inline code
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        # Bold
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        # Italic (single * not adjacent to alnum)
        s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
        # Links [text](url)
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                   lambda m: f'<a href="{escape(m.group(2), quote=True)}" target="_blank" rel="noopener noreferrer">{m.group(1)}</a>',
                   s)
        return s

    while i < len(lines):
        line = lines[i]

        # Code fences
        if line.startswith("```"):
            if in_code:
                out.append('<pre class="lit-code"><code>' + escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # Tables
        if line.lstrip().startswith("|") and "|" in line.lstrip()[1:]:
            if not in_table:
                in_table = True
                table_buf = []
            table_buf.append(line)
            i += 1
            continue
        else:
            if in_table:
                flush_table()

        # Horizontal rule
        if re.match(r"^[-*_]{3,}\s*$", line):
            out.append("<hr/>")
            i += 1
            continue

        # Headings
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            text = _inline(m.group(2).rstrip())
            out.append(f"<h{level}>{text}</h{level}>")
            i += 1
            continue

        # Blockquote
        if line.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].startswith(">"):
                quote_lines.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append("<blockquote>" + _inline(" ".join(quote_lines)) + "</blockquote>")
            continue

        # Unordered list
        if re.match(r"^\s*[-*+]\s+", line):
            list_items = []
            while i < len(lines) and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i]).rstrip()
                list_items.append(item_text)
                i += 1
            out.append("<ul>")
            for it in list_items:
                out.append(f"<li>{_inline(it)}</li>")
            out.append("</ul>")
            continue

        # Ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            list_items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i]).rstrip()
                list_items.append(item_text)
                i += 1
            out.append("<ol>")
            for it in list_items:
                out.append(f"<li>{_inline(it)}</li>")
            out.append("</ol>")
            continue

        # Paragraph: gather consecutive non-empty, non-special lines
        if line.strip() == "":
            i += 1
            continue
        para_lines = [line]
        i += 1
        while (
            i < len(lines)
            and lines[i].strip() != ""
            and not lines[i].startswith("#")
            and not lines[i].startswith("```")
            and not lines[i].startswith(">")
            and not re.match(r"^\s*[-*+]\s+", lines[i])
            and not re.match(r"^\s*\d+\.\s+", lines[i])
            and not (lines[i].lstrip().startswith("|") and "|" in lines[i].lstrip()[1:])
        ):
            para_lines.append(lines[i])
            i += 1
        para_text = " ".join(l.strip() for l in para_lines)
        out.append(f"<p>{_inline(para_text)}</p>")

    if in_table:
        flush_table()
    if in_code:
        out.append('<pre class="lit-code"><code>' + escape("\n".join(code_buf)) + "</code></pre>")

    return "\n".join(out)


CSS = """
:root {
  --bg: #0e1116;
  --bg-panel: #151a22;
  --bg-soft: #1c2230;
  --fg: #e6edf3;
  --fg-dim: #9da7b3;
  --accent: #f0a76a;
  --accent-soft: #4a3625;
  --danger: #ff7373;
  --warn: #ffd166;
  --ok: #7ed4a2;
  --link: #79b8ff;
  --border: #2a3140;
  --mono: 'JetBrains Mono', 'SF Mono', Menlo, Consolas, monospace;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--fg); }
body { font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
       font-size: 15px; line-height: 1.6; }
.container { max-width: 1080px; margin: 0 auto; padding: 48px 32px 80px; }
h1 { font-size: 30px; margin: 0 0 8px; border-bottom: 2px solid var(--accent); padding-bottom: 12px; }
h2 { font-size: 22px; margin-top: 40px; color: var(--fg); border-bottom: 1px solid var(--border); padding-bottom: 6px; }
h3 { font-size: 17px; margin-top: 24px; color: var(--fg); }
h4 { font-size: 15px; margin-top: 18px; color: var(--fg-dim); text-transform: uppercase; letter-spacing: 0.05em; }
p { margin: 12px 0; }
a { color: var(--link); text-decoration: none; border-bottom: 1px dotted var(--link); }
a:hover { border-bottom-style: solid; }
code { font-family: var(--mono); font-size: 0.92em; background: var(--bg-soft); padding: 1px 6px; border-radius: 3px; }
pre.lit-code { background: var(--bg-soft); border: 1px solid var(--border); border-radius: 6px;
               padding: 14px 16px; overflow-x: auto; font-size: 13px; }
pre.lit-code code { background: transparent; padding: 0; }
blockquote { border-left: 3px solid var(--accent); margin: 16px 0; padding: 8px 16px;
             background: var(--bg-panel); color: var(--fg-dim); }
hr { border: none; border-top: 1px solid var(--border); margin: 32px 0; }
ul, ol { padding-left: 22px; }
li { margin: 4px 0; }
table.lit-table { width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 13.5px; }
table.lit-table th, table.lit-table td { padding: 8px 12px; text-align: left; vertical-align: top;
                                           border-bottom: 1px solid var(--border); }
table.lit-table th { background: var(--bg-soft); color: var(--accent); font-weight: 600;
                     text-transform: uppercase; font-size: 12px; letter-spacing: 0.04em; }
table.lit-table tbody tr:hover { background: var(--bg-panel); }
.tldr { background: var(--bg-panel); border: 1px solid var(--border); border-left: 3px solid var(--accent);
        padding: 16px 22px; border-radius: 6px; margin: 20px 0 32px; }
.tldr ul { margin: 8px 0 0; padding-left: 20px; }
.banner { background: linear-gradient(90deg, var(--accent-soft), transparent);
          padding: 18px 22px; border-radius: 8px; margin-bottom: 32px;
          border: 1px solid var(--accent); }
.banner .label { color: var(--accent); font-weight: 600; font-size: 12px;
                  text-transform: uppercase; letter-spacing: 0.08em; }
.banner .source { font-family: var(--mono); font-size: 13px; color: var(--fg-dim);
                   margin-top: 4px; word-break: break-all; }
.meta { color: var(--fg-dim); font-size: 13px; margin-top: 4px; }
.status-GROUNDED { color: var(--ok); font-weight: 600; }
.status-CONTRADICTED { color: var(--danger); font-weight: 600; }
.status-UNGROUNDED { color: var(--warn); font-weight: 600; }
.status-UNFALSIFIABLE { color: var(--fg-dim); font-weight: 600; }
.severity-P0 { color: var(--danger); font-weight: 700; }
.severity-P1 { color: var(--warn); font-weight: 600; }
.severity-P2 { color: var(--fg-dim); }
.severity-P3 { color: var(--fg-dim); opacity: 0.8; }
.anchor { display: inline-block; padding: 2px 8px; border-radius: 4px;
          font-family: var(--mono); font-size: 11px; font-weight: 600; }
.anchor-100 { background: var(--danger); color: #fff; }
.anchor-75 { background: var(--accent); color: #fff; }
.anchor-50 { background: var(--bg-soft); color: var(--fg-dim); border: 1px solid var(--border); }
footer { margin-top: 64px; padding-top: 24px; border-top: 1px solid var(--border);
         color: var(--fg-dim); font-size: 12px; text-align: center; }
"""


def render(outdir: Path) -> int:
    report_md_path = outdir / "report.md"
    if not report_md_path.exists():
        print(f"error: {report_md_path} not found", file=sys.stderr)
        return 1

    report_md = report_md_path.read_text(encoding="utf-8")
    atoms = _load_json(outdir / "atoms.json") or {}
    citations = _load_json(outdir / "citations.json") or {}

    # Title from first H1
    m = re.search(r"^#\s+(.+)$", report_md, re.MULTILINE)
    title = (m.group(1) if m else "Litmus Report").strip()

    body_html = _md_to_html(report_md)
    classification = atoms.get("doc_classification", "unknown") if isinstance(atoms, dict) else "unknown"
    n_atoms = len(atoms.get("atoms", [])) if isinstance(atoms, dict) else 0
    citation_list = citations.get("citations", []) if isinstance(citations, dict) else []
    n_grounded = sum(1 for c in citation_list if c.get("status") == "GROUNDED")
    n_contradicted = sum(1 for c in citation_list if c.get("status") == "CONTRADICTED")
    n_ungrounded = sum(1 for c in citation_list if c.get("status") == "UNGROUNDED")
    n_unfalsifiable = sum(1 for c in citation_list if c.get("status") == "UNFALSIFIABLE")

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    banner_summary = (
        f"Classification: <strong>{escape(str(classification))}</strong>"
        f" · Atoms: {n_atoms}"
        f" · Grounding: <span class='status-GROUNDED'>{n_grounded}G</span>"
        f" · <span class='status-CONTRADICTED'>{n_contradicted}C</span>"
        f" · <span class='status-UNGROUNDED'>{n_ungrounded}U</span>"
        f" · <span class='status-UNFALSIFIABLE'>{n_unfalsifiable}Uf</span>"
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="container">
  <div class="banner">
    <div class="label">Litmus Report · evidence-first · no verdict line</div>
    <div class="meta">{banner_summary}</div>
    <div class="meta">Generated {escape(generated_at)} · Output dir: <code>{escape(str(outdir))}</code></div>
  </div>
  {body_html}
  <footer>
    Litmus, reality-check for AI-generated documents · github.com/itzTiru/litmus
  </footer>
</div>
</body>
</html>
"""

    out = outdir / "report.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Render Litmus report.md → report.html")
    p.add_argument("outdir", type=Path, help="Litmus output directory")
    args = p.parse_args()
    if not args.outdir.is_dir():
        print(f"error: {args.outdir} is not a directory", file=sys.stderr)
        return 1
    return render(args.outdir)


if __name__ == "__main__":
    sys.exit(main())
