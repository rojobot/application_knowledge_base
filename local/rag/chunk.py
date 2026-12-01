"""Records shared by the REX vector index: source files, chunks and artifact links."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

INDEXES = ("public", "private")
KINDS = frozenset({
    "guide_topic", "l3_process", "l4_flow", "l4_step", "question", "role", "scope", "reference", "config_item",
    "fscr",
    "generated_section", "answer", "questionnaire", "fact", "policy", "review", "prefill", "upload",
})


@dataclass(frozen=True)
class SourceFile:
    """One file to ingest. `rel` is the path stored in the index, `parser` picks the parser, `kind` the chunk kind."""
    index: str
    path: Path
    rel: str
    sha: str
    parser: str
    kind: str


@dataclass
class Chunk:
    id: str
    index: str
    kind: str
    source_path: str
    source_sha: str
    text: str
    item_ids: list[str] = field(default_factory=list)
    heading_path: str = ""
    guide: str = ""
    part_no: str = ""
    release: str = ""
    printed_pages: str = ""
    pdf_pages: str = ""
    url: str = ""
    flags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.index not in INDEXES:
            raise ValueError(f"unknown index {self.index!r}")
        if self.kind not in KINDS:
            raise ValueError(f"unknown chunk kind {self.kind!r}")

    def header(self) -> str:
        """Context line put in front of the text before embedding."""
        cite = " ".join(p for p in (self.guide, self.part_no) if p)
        if self.printed_pages:
            cite = f"{cite}, p.{self.printed_pages}" if cite else f"p.{self.printed_pages}"
        return " ".join(p for p in (self.heading_path, f"({cite})" if cite else "") if p)

    def embed_text(self) -> str:
        head = self.header()
        return f"{head}\n\n{self.text}" if head else self.text


@dataclass(frozen=True)
class Artifact:
    """A generated file linked to an item ID; listed with search results, never embedded."""
    item_id: str
    path: str
    kind: str
