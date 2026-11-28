"""Private working papers that need their own reader: answer workbooks (one chunk per row) and DOCX uploads."""
from __future__ import annotations

import re
from pathlib import Path

from rag.chunk import Artifact, Chunk, SourceFile
from rag.context import ParseContext
from rag.parsers import markdown
from rag.parsers.common import Part, finalise, ids_in_text


def parse_xlsx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    from openpyxl import load_workbook
    wb = load_workbook(src.path, read_only=True, data_only=True)
    parts: list[Part] = []
    try:
        for ws in wb.worksheets:
            header: list[str] | None = None
            for n, row in enumerate(ws.iter_rows(values_only=True), 1):
                vals = ["" if v is None else str(v).strip() for v in row]
                if not any(vals):
                    continue
                if header is None:
                    header = [h or f"col{i + 1}" for i, h in enumerate(vals)]
                    continue
                text = "\n".join(f"{h}: {v}" for h, v in zip(header, vals) if v)
                parts.append(Part(f"{src.path.stem} > {ws.title} > row {n}", text, ids_in_text(text, ctx.known_ids)))
    finally:
        wb.close()
    return finalise(parts, src), []


def docx_to_markdown(path: Path) -> str:
    import docx
    d = docx.Document(str(path))
    lines: list[str] = []
    for p in d.paragraphs:
        text = p.text.strip()
        if not text:
            lines.append("")
            continue
        m = re.match(r"Heading (\d)", p.style.name if p.style is not None else "")
        lines.append(f"{'#' * int(m.group(1))} {text}" if m else text)
    for table in d.tables:
        lines.append("")
        lines += [" | ".join(c.text.strip() for c in row.cells) for row in table.rows]
    return "\n".join(lines)


def parse_docx(src: SourceFile, ctx: ParseContext) -> tuple[list[Chunk], list[Artifact]]:
    return markdown.parse_text(docx_to_markdown(src.path), src, ctx), []
