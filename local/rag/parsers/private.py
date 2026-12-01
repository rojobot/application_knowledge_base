"""Private working papers that need their own reader: answer workbooks (one chunk per row) and DOCX uploads."""
from __future__ import annotations

import re
from pathlib import Path

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers import markdown
from rag.parsers.common import Part, finalise, ids_in_text


def _cell_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def parse_xlsx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    from openpyxl import load_workbook
    wb = load_workbook(src.path, read_only=True, data_only=True)
    parts: list[Part] = []
    try:
        for ws in wb.worksheets:
            header: list[str] | None = None
            for n, row in enumerate(ws.iter_rows(values_only=True), 1):
                vals = [_cell_text(v) for v in row]
                if not any(vals):
                    continue
                if header is None:
                    header = [h or f"col{i + 1}" for i, h in enumerate(vals)]
                    continue
                text = "\n".join(f"{header[i] if i < len(header) else f'col{i + 1}'}: {v}"
                                 for i, v in enumerate(vals) if v)
                parts.append(Part(f"{src.path.stem} > {ws.title} > row {n}", text, ids_in_text(text, ctx.known_ids)))
    finally:
        wb.close()
    return finalise(parts, src), []


def _table_rows(table) -> list[str]:
    rows: list[str] = []
    for row in table.rows:
        cells: list[str] = []
        prev = None
        for c in row.cells:
            if prev is not None and c._tc is prev:  # a horizontally merged cell repeats the same cell
                continue
            prev = c._tc
            cells.append(" ".join(c.text.split()).replace("|", r"\|"))
        rows.append("| " + " | ".join(cells) + " |")
        if len(rows) == 1:
            rows.append("| " + " | ".join("---" for _ in cells) + " |")
    return rows


def docx_to_markdown(path: Path) -> str:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(str(path))
    lines: list[str] = []
    for child in d.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "tbl":
            lines += ["", *_table_rows(Table(child, d)), ""]
        elif tag == "p":
            p = Paragraph(child, d)
            text = p.text.strip()
            if not text:
                lines.append("")
                continue
            style = p.style.name if p.style is not None else ""
            m = re.match(r"Heading (\d)", style)
            if m:
                lines.append(f"{'#' * min(int(m.group(1)), 6)} {text}")
            elif style == "Title":
                lines.append(f"# {text}")
            else:
                lines.append(text)
    return "\n".join(lines)


def parse_docx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return markdown.parse_text(docx_to_markdown(src.path), src, ctx), []
