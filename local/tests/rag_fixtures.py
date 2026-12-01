"""Synthetic fixtures for the rag tests: a small catalog, an export writer and a fake-embedder config."""
import hashlib
import json
from pathlib import Path

CATALOG = """\
guide:
  id: XYZ
  name: Things Management
  title: Implementing Things
  source_release: 26D
  source_doc: https://docs.oracle.com/xyz/implementing-things.pdf
  source_part_no: G00000-01
  source_file: faxyz_26d_implementing-things.pdf
refs:
  help_topic: {title: "Things / Defining things", release: "12.4", url: "https://help.example.com/things/1"}
  using: {title: Using Things, release: 26D, part_no: G00000-02, file: fuxyz_26d_using-things.pdf,
          url: "https://docs.oracle.com/xyz/using-things.pdf"}
areas:
- id: XYZ-ABS
  name: Absence Plans
  chapter: 1
  page: 1
  processes:
  - id: XYZ-ABS-01
    name: Define accrual rules
    node_type: process
    relevance: standard
    status: l4-draft
    primary_role: HR_APP_ADMIN
    page: 2
    notes: Accrual rules set the rate.
    steps:
      - {id: S01, name: Accruals are needed, type: startEvent, lane: HR_APP_ADMIN, page: 2, next: [S02]}
      - {id: S02, name: Define the accrual rule, type: userTask, lane: HR_APP_ADMIN, page: 3, ref: help_topic,
         notes: Rate and frequency., next: [S03]}
      - {id: S03, name: "Carry over?", type: exclusiveGateway, lane: HR_APP_ADMIN, page: 3,
         next: [{to: S04, label: "Yes"}, {to: E01, label: "No"}]}
      - {id: S04, name: Define carryover, type: userTask, lane: HR_APP_ADMIN, page: 4, next: [E01]}
      - {id: E01, name: Accrual rules in place, type: endEvent, lane: HR_APP_ADMIN, page: 4}
  - id: XYZ-ABS-02
    name: Review balances
    node_type: process
    status: skeleton
    doc: using
    page: 10
"""


def write_export(root: Path, files: dict) -> Path:
    """Write files (str or bytes) under root and a rex-export-style manifest.json listing them."""
    root.mkdir(parents=True, exist_ok=True)
    entries = []
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8") if isinstance(content, str) else content
        p.write_bytes(data)
        entries.append({"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (root / "manifest.json").write_text(json.dumps({"rex_commit": "test", "files": entries}), encoding="utf-8")
    return root


def fake_config(path: Path) -> Path:
    path.write_text("backend: fake\nbatch_size: 2\n", encoding="utf-8")
    return path
