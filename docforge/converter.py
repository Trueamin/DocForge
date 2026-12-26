"""Zero-dependency document conversion engine for DocForge.

Supports bidirectional conversions between:
  - txt  (plain text)
  - md   (Markdown)
  - html (styled HTML5 document, standalone)
  - json (structured sections / rows / metadata)
  - csv  (tabular data / Markdown tables)
"""

from __future__ import annotations

import csv
import html
import io
import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Dict, List, Tuple

SUPPORTED_FORMATS = ("txt", "md", "html", "json", "csv")

MIME_TYPES = {
    "txt": "text/plain; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "html": "text/html; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
}

CONVERSION_MATRIX: Dict[str, List[str]] = {
    "txt": ["md", "html", "json", "csv"],
    "md": ["html", "txt", "json", "csv"],
    "html": ["txt", "md", "json", "csv"],
    "json": ["csv", "md", "html", "txt"],
    "csv": ["json", "md", "html", "txt"],
}


@dataclass
class ConversionResult:
    source_format: str
    target_format: str
    content: str
    filename: str
    mime_type: str
    bytes_in: int
    bytes_out: int


def detect_format(filename: str = "", content: str = "") -> str:
    """Detect format from file extension first, then fall back to lightweight content sniffing."""
    ext = (filename or "").rsplit(".", 1)[-1].lower().strip() if "." in (filename or "") else ""
    if ext == "markdown":
        return "md"
    if ext == "htm":
        return "html"
    if ext in SUPPORTED_FORMATS:
        return ext

    s = (content or "").lstrip()
    if s.startswith("{") or s.startswith("["):
        try:
            json.loads(s)
            return "json"
        except (ValueError, json.JSONDecodeError):
            pass
    if re.search(r"<!DOCTYPE html|<html|<body|<p>|<h[1-6]>|<div", s, re.I):
        return "html"
    lines = [ln for ln in s.splitlines() if ln.strip()]
    if lines and any(re.match(r"^(#{1,6}\s+|[-*]\s+|\d+\.\s+|>\s+)", ln.strip()) for ln in lines):
        return "md"
    if len(lines) >= 2 and all("," in ln for ln in lines[:3]):
        return "csv"
    return "txt"


class _HTMLTextExtractor(HTMLParser):
    def __init__(self, as_markdown: bool = False) -> None:
        super().__init__()
        self.as_markdown = as_markdown
        self.parts: List[str] = []
        self._skip = False
        self._list_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("script", "style", "head"):
            self._skip = True
            return
        if self._skip:
            return
        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(t[1])
            self.parts.append("\n" + ("#" * level + " " if self.as_markdown else ""))
        elif t in ("p", "div", "tr", "br", "hr"):
            self.parts.append("\n--- \n" if (t == "hr" and self.as_markdown) else "\n")
        elif t in ("ul", "ol"):
            self._list_depth += 1
        elif t == "li":
            self.parts.append("\n" + ("  " * max(0, self._list_depth - 1)) + ("- " if self.as_markdown else "• "))
        elif t == "blockquote" and self.as_markdown:
            self.parts.append("\n> ")
        elif t in ("strong", "b") and self.as_markdown:
            self.parts.append("**")
        elif t in ("em", "i") and self.as_markdown:
            self.parts.append("*")
        elif t == "code" and self.as_markdown:
            self.parts.append("`")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "head"):
            self._skip = False
            return
        if self._skip:
            return
        if t in ("ul", "ol"):
            self._list_depth = max(0, self._list_depth - 1)
            self.parts.append("\n")
        elif t in ("p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "tr"):
            self.parts.append("\n")
        elif t in ("strong", "b") and self.as_markdown:
            self.parts.append("**")
        elif t in ("em", "i") and self.as_markdown:
            self.parts.append("*")
        elif t == "code" and self.as_markdown:
            self.parts.append("`")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self.parts)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def _inline_md_to_html(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def _md_to_html(md_text: str, title: str = "DocForge Document") -> str:
    lines = (md_text or "").splitlines()
    out: List[str] = []
    in_ul = False
    in_code = False
    code_buf: List[str] = []
    in_table = False
    table_rows: List[List[str]] = []

    def close_ul() -> None:
        nonlocal in_ul
        if in_ul:
            out.append("</ul>")
            in_ul = False

    def flush_table() -> None:
        nonlocal in_table, table_rows
        if not in_table or not table_rows:
            in_table = False
            table_rows = []
            return
        out.append("<table>")
        out.append("<thead><tr>" + "".join(f"<th>{_inline_md_to_html(c)}</th>" for c in table_rows[0]) + "</tr></thead>")
        if len(table_rows) > 1:
            out.append("<tbody>")
            for r in table_rows[1:]:
                out.append("<tr>" + "".join(f"<td>{_inline_md_to_html(c)}</td>" for c in r) + "</tr>")
            out.append("</tbody>")
        out.append("</table>")
        in_table = False
        table_rows = []

    for ln in lines:
        s = ln.strip()
        if s.startswith("```"):
            close_ul()
            flush_table()
            if in_code:
                out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append(ln)
            continue
        if not s:
            close_ul()
            flush_table()
            continue
        if s.startswith("|") and s.endswith("|"):
            close_ul()
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                continue
            in_table = True
            table_rows.append(cells)
            continue
        else:
            flush_table()

        m_h = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m_h:
            close_ul()
            lvl = len(m_h.group(1))
            out.append(f"<h{lvl}>{_inline_md_to_html(m_h.group(2))}</h{lvl}>")
        elif s.startswith("> "):
            close_ul()
            out.append(f"<blockquote>{_inline_md_to_html(s[2:])}</blockquote>")
        elif re.match(r"^[-*]\s+", s):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item_txt = re.sub(r"^[-*]\s+", "", s)
            out.append(f"<li>{_inline_md_to_html(item_txt)}</li>")
        elif re.match(r"^---+$", s):
            close_ul()
            out.append("<hr />")
        else:
            close_ul()
            out.append(f"<p>{_inline_md_to_html(s)}</p>")

    close_ul()
    flush_table()
    if in_code:
        out.append("<pre><code>" + html.escape("\n".join(code_buf)) + "</code></pre>")

    body = "\n  ".join(out)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        "  <meta charset=\"UTF-8\" />\n"
        f"  <title>{html.escape(title)}</title>\n"
        "  <style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:820px;margin:32px auto;padding:0 20px;line-height:1.65;color:#111827;background:#fff;}"
        "pre{background:#0f172a;color:#e2e8f0;padding:12px 14px;border-radius:8px;overflow-x:auto;}"
        "code{background:#f1f5f9;padding:2px 5px;border-radius:4px;font-size:0.92em;}"
        "pre code{background:transparent;padding:0;}"
        "blockquote{border-left:4px solid #10b981;margin:12px 0;padding:4px 14px;color:#374151;background:#f0fdf4;}"
        "table{width:100%;border-collapse:collapse;margin:14px 0;}th,td{border:1px solid #cbd5e1;padding:8px 10px;text-align:left;}th{background:#f8fafc;}"
        "</style>\n</head>\n<body>\n  "
        + body
        + "\n</body>\n</html>\n"
    )


def _rows_to_md_table(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    keys = list(rows[0].keys())
    lines = [
        "| " + " | ".join(str(k) for k in keys) + " |",
        "| " + " | ".join("---" for _ in keys) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(k, "")).replace("\n", " ") for k in keys) + " |")
    return "\n".join(lines) + "\n"


def _csv_to_rows(csv_text: str) -> List[Dict[str, str]]:
    reader = csv.DictReader(io.StringIO((csv_text or "").strip()))
    return [dict(row) for row in reader]


def _rows_to_csv(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    keys: List[str] = []
    for r in rows:
        for k in r.keys():
            if k not in keys:
                keys.append(k)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=keys)
    writer.writeheader()
    for r in rows:
        writer.writerow({k: r.get(k, "") for k in keys})
    return buf.getvalue()


def _md_to_plain(md_text: str) -> str:
    s = md_text or ""
    s = re.sub(r"```.*?```", lambda m: m.group(0).replace("```", ""), s, flags=re.S)
    s = re.sub(r"^#{1,6}\s+", "", s, flags=re.M)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", s)
    return s.strip() + "\n"


def _md_table_to_rows(md_text: str) -> List[Dict[str, str]]:
    tbl_lines = [ln.strip() for ln in (md_text or "").splitlines() if ln.strip().startswith("|") and ln.strip().endswith("|")]
    if len(tbl_lines) < 2:
        return [{"line": ln} for ln in (md_text or "").splitlines() if ln.strip()]
    headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
    rows: List[Dict[str, str]] = []
    for ln in tbl_lines[1:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
            continue
        rows.append({headers[i]: (cells[i] if i < len(cells) else "") for i in range(len(headers))})
    return rows


def convert_document(
    content: str,
    target_format: str,
    source_format: str = "",
    filename: str = "document.txt",
) -> ConversionResult:
    """Convert text content from source_format (auto-detected if empty) to target_format."""
    src = (source_format or "").lower().strip() or detect_format(filename=filename, content=content)
    if src == "markdown":
        src = "md"
    if src == "htm":
        src = "html"
    dst = (target_format or "").lower().strip()
    if dst == "markdown":
        dst = "md"
    if dst == "htm":
        dst = "html"

    if src not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported source format: '{src}'. Choose from {', '.join(SUPPORTED_FORMATS)}.")
    if dst not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported target format: '{dst}'. Choose from {', '.join(SUPPORTED_FORMATS)}.")

    bytes_in = len((content or "").encode("utf-8"))
    stem = os.path.splitext(os.path.basename(filename or "document"))[0] or "document"
    out_name = f"{stem}.{dst}"

    if src == dst:
        out = content
    elif src == "csv":
        rows = _csv_to_rows(content)
        if dst == "json":
            out = json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
        elif dst == "md":
            out = _rows_to_md_table(rows)
        elif dst == "html":
            out = _md_to_html(_rows_to_md_table(rows), title=stem)
        else:
            out = "\n".join(" | ".join(f"{k}: {v}" for k, v in r.items()) for r in rows) + "\n"
    elif src == "json":
        parsed = json.loads(content)
        if isinstance(parsed, list) and all(isinstance(x, dict) for x in parsed):
            rows = parsed
        elif isinstance(parsed, dict):
            rows = [parsed]
        else:
            rows = [{"value": parsed}]
        if dst == "csv":
            out = _rows_to_csv(rows)
        elif dst == "md":
            out = _rows_to_md_table(rows)
        elif dst == "html":
            out = _md_to_html(_rows_to_md_table(rows), title=stem)
        else:
            out = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    elif src == "html":
        ext_md = _HTMLTextExtractor(as_markdown=(dst in ("md", "json")))
        ext_md.feed(content)
        extracted = ext_md.get_text()
        if dst == "txt":
            out = extracted + "\n"
        elif dst == "md":
            out = extracted + "\n"
        elif dst == "json":
            lines = [ln for ln in extracted.splitlines() if ln.strip()]
            out = json.dumps({"title": stem, "lines": lines}, indent=2, ensure_ascii=False) + "\n"
        else:
            lines = [ln for ln in extracted.splitlines() if ln.strip()]
            out = _rows_to_csv([{"index": i + 1, "text": ln} for i, ln in enumerate(lines)])
    elif src == "md":
        if dst == "html":
            out = _md_to_html(content, title=stem)
        elif dst == "txt":
            out = _md_to_plain(content)
        elif dst == "csv":
            out = _rows_to_csv(_md_table_to_rows(content))
        else:
            rows = _md_table_to_rows(content)
            out = json.dumps({"title": stem, "items": rows}, indent=2, ensure_ascii=False) + "\n"
    else:  # src == "txt"
        lines = [ln.strip() for ln in (content or "").splitlines() if ln.strip()]
        if dst == "md":
            out = "\n\n".join(lines) + "\n"
        elif dst == "html":
            out = _md_to_html("\n\n".join(lines), title=stem)
        elif dst == "csv":
            out = _rows_to_csv([{"index": i + 1, "text": ln} for i, ln in enumerate(lines)])
        else:
            out = json.dumps({"title": stem, "lines": lines}, indent=2, ensure_ascii=False) + "\n"

    return ConversionResult(
        source_format=src,
        target_format=dst,
        content=out,
        filename=out_name,
        mime_type=MIME_TYPES[dst],
        bytes_in=bytes_in,
        bytes_out=len(out.encode("utf-8")),
    )


import os  # noqa: E402
