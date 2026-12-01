"""Query synonyms: groups of equivalent words or phrases from synonyms.yaml, used to widen a search query."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from rag.parsers.common import ITEM_REF

SYNONYMS_FILE = Path(__file__).resolve().parent / "synonyms.yaml"


@dataclass(frozen=True)
class Group:
    """`triggers` are the members that start an expansion; `members` all of them. Two-way: the same list."""
    triggers: list[str]
    members: list[str]


@dataclass
class Expansion:
    """`inline` is the query with "X or Y" written in place; `extra` the added terms, in order."""
    original: str
    inline: str
    extra: list[str] = field(default_factory=list)

    @property
    def appended(self) -> str:
        return " ".join([self.original, *self.extra])


def _words(v) -> bool:
    return isinstance(v, list) and len(v) >= 1 and all(isinstance(w, str) and w.strip() for w in v)


def load_groups(path: Path | None = None) -> list[Group]:
    """The synonym rules: two-way `groups`, then `one_way` entries. A missing or malformed file is reported on
    stderr and gives none; a malformed `one_way` entry is skipped with a message. A bare list counts as `groups`."""
    path = Path(path) if path else SYNONYMS_FILE
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        print(f"rex search: cannot read {path} ({type(exc).__name__}); searching without synonyms", file=sys.stderr)
        return []
    if isinstance(doc, list):
        doc = {"groups": doc}
    groups = doc.get("groups", []) if isinstance(doc, dict) else None
    one_way = doc.get("one_way", []) if isinstance(doc, dict) else None
    ok = (isinstance(doc, dict) and set(doc) <= {"groups", "one_way"} and isinstance(groups, list) and isinstance(one_way, list)
          and all(_words(g) and len(g) >= 2 for g in groups))
    if not ok:
        print(f"rex search: {path} must hold `groups` (lists of two or more words or phrases) and `one_way` "
              "entries; searching without synonyms", file=sys.stderr)
        return []
    norm = lambda w: " ".join(w.split())  # noqa: E731
    rules = [Group([norm(w) for w in g], [norm(w) for w in g]) for g in groups]
    for n, e in enumerate(one_way, 1):
        if not (isinstance(e, dict) and isinstance(e.get("from"), str) and e["from"].strip() and _words(e.get("add"))):
            print(f"rex search: {path}: one_way entry {n} needs `from` (a word or phrase) and `add` (a list); "
                  "skipped", file=sys.stderr)
            continue
        rules.append(Group([norm(e["from"])], [norm(e["from"]), *[norm(w) for w in e["add"]]]))
    return rules


def _pattern(phrase: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + r"\s+".join(re.escape(w) for w in phrase.split()) + r"(?!\w)", re.IGNORECASE)


def expand(query: str, groups: list) -> Expansion:
    """Add the other members of every group that has a member in the query. Item IDs are never touched."""
    protected = [m.span() for m in ITEM_REF.finditer(query)]

    def free(a: int, b: int) -> bool:
        return not any(a < pe and b > ps for ps, pe in protected)

    hits: list[tuple[int, int, str, list[str]]] = []  # (start, end, matched text, members to add)
    taken: list[tuple[int, int]] = []
    for g in groups:
        g = g if isinstance(g, Group) else Group(g, g)
        matched = None
        for member in g.triggers:
            for m in _pattern(member).finditer(query):
                if free(*m.span()) and not any(m.start() < e and m.end() > s for s, e in taken):
                    matched = (m.start(), m.end(), m.group(0))
                    break
            if matched:
                break
        if not matched:
            continue
        present = {w.lower() for w in g.members if any(free(*m.span()) for m in _pattern(w).finditer(query))}
        add = [w for w in g.members if w.lower() not in present]
        if add:
            hits.append((*matched, add))
            taken.append(matched[:2])
    out = query
    for start, end, text, add in sorted(hits, reverse=True):
        out = out[:start] + " or ".join([text, *add]) + out[end:]
    extra = [w for *_, add in sorted(hits) for w in add]
    return Expansion(query, out, list(dict.fromkeys(extra)))
