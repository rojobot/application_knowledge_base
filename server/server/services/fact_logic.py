"""Pure fact logic over DB-shaped views. vhash and PLACEHOLDER come from generator/facts.py;
stamp, stale-reason and display rules are reimplemented here and pinned by parity tests."""
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .generator_bridge import DEFAULT_ROOT, load_generator_module

_STAMP_PART = re.compile(r"([a-z0-9_]+)@([^#]+)#([0-9a-f]{8})")


def _gen():
    return load_generator_module(DEFAULT_ROOT, "facts")


@dataclass(frozen=True)
class FactVersionView:
    v: int
    hash: str
    value: Any
    confirmed_by: str
    date: str  # ISO YYYY-MM-DD


@dataclass(frozen=True)
class FactView:
    key: str
    owner: str
    status: str
    value: Any
    versions: tuple[FactVersionView, ...] = ()

    @property
    def latest(self) -> FactVersionView | None:
        return self.versions[-1] if self.versions else None


def vhash(value) -> str:
    return _gen().vhash(value)


def norm(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value]
    return str(value).strip()


def placeholder_keys(text: str) -> list[str]:
    return sorted(set(_gen().PLACEHOLDER.findall(text or "")))


def label(fact: FactView) -> str:
    last = fact.latest
    if fact.status == "Confirmed" and last and last.hash == vhash(fact.value):
        return f"v{last.v}"
    return "draft"


def stamp(facts: Mapping[str, FactView], keys: Iterable[str]) -> str:
    parts = []
    for k in sorted(keys):
        f = facts.get(k)
        if f is None:
            continue
        parts.append(f"{k}@{label(f)}#{vhash(f.value)}")
    return "; ".join(parts)


def stale_reasons(facts: Mapping[str, FactView], stamp_text: str) -> list[str]:
    out = []
    for part in filter(None, (s.strip() for s in (stamp_text or "").split(";"))):
        m = _STAMP_PART.fullmatch(part)
        if not m:
            out.append(f"unreadable stamp '{part}'")
            continue
        key, lab, h = m.groups()
        fact = facts.get(key)
        last = fact.latest if fact else None
        if last and last.hash != h:
            out.append(f"{key} confirmed as v{last.v} by {fact.owner} on {last.date} "
                       f"(answer given against {lab})")
    return out


def _fmt(value) -> str:
    return "; ".join(norm(value)) if isinstance(value, list) else norm(value)


def display(fact: FactView, audience: str) -> str:
    """business: latest CONFIRMED value, else a placeholder. analyst: current value with its status."""
    last = fact.latest
    if audience == "business":
        return _fmt(last.value) if last else f"[to be confirmed by {fact.owner}]"
    tag = f"v{last.v}" if (fact.status == "Confirmed" and last) else fact.status
    return f"{_fmt(fact.value)} ({tag})"
