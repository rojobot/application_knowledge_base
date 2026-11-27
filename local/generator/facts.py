"""
facts -- shared cross-module facts.

People edit facts/shared_facts.yaml (value, status Draft/Confirmed/Retired). The pipeline keeps
facts/.fact_state.json: every CONFIRMED value it has seen, as numbered versions. People never edit
the state file, and the pipeline never edits the YAML, so comments and layout survive.

Stamps: an answer records the fact values it was given against as
    key@<label>#<hash>   e.g. business_units@draft#1a2b3c4d  or  business_units@v2#9f8e7d6c
An answer is STALE when the latest confirmed hash for a key differs from the stamped hash.
Draft edits never make answers stale; only a newly confirmed, different value does.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path

import yaml

TYPES = {"list", "text", "yesno", "number"}
STATUSES = {"Draft", "Confirmed", "Retired"}
PLACEHOLDER = re.compile(r"\{\{fact:([a-z0-9_]+)\}\}")


class FactsError(Exception):
    pass


def _norm(value):
    if isinstance(value, list):
        return [str(v).strip() for v in value]
    return str(value).strip()


def vhash(value) -> str:
    return hashlib.sha1(json.dumps(_norm(value), ensure_ascii=False).encode()).hexdigest()[:8]


class Facts:
    def __init__(self, facts_path: Path, state_path: Path):
        self.path, self.state_path = Path(facts_path), Path(state_path)
        raw = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        self.facts = raw.get("facts", {})
        self._validate()
        self.state = json.loads(self.state_path.read_text(encoding="utf-8")) if self.state_path.exists() else {}
        self.changes = []  # (key, old_version, new_version) recorded by update_state

    def _validate(self):
        errs = []
        for k, f in self.facts.items():
            if not re.fullmatch(r"[a-z0-9_]+", k):
                errs.append(f"{k}: key must be lower_snake_case")
            for req in ("owner", "type", "status", "value", "label"):
                if req not in f:
                    errs.append(f"{k}: missing '{req}'")
            if f.get("type") not in TYPES:
                errs.append(f"{k}: type must be one of {sorted(TYPES)}")
            if f.get("status") not in STATUSES:
                errs.append(f"{k}: status must be one of {sorted(STATUSES)}")
            if f.get("type") == "list" and not isinstance(f.get("value"), list):
                errs.append(f"{k}: type list needs a YAML list value")
        if errs:
            raise FactsError("Facts file invalid:\n  " + "\n  ".join(errs))

    # ---- versions
    def versions(self, key):
        return self.state.get(key, {}).get("versions", [])

    def latest_confirmed(self, key):
        v = self.versions(key)
        return v[-1] if v else None

    def update_state(self, today: str | None = None) -> list:
        """Record a new version for every Confirmed fact whose value differs from its last confirmed version."""
        today = today or dt.date.today().isoformat()
        for k, f in self.facts.items():
            if f["status"] != "Confirmed":
                continue
            h, last = vhash(f["value"]), self.latest_confirmed(k)
            if last and last["hash"] == h:
                continue
            n = (last["v"] if last else 0) + 1
            self.state.setdefault(k, {"versions": []})["versions"].append(
                {"v": n, "hash": h, "value": _norm(f["value"]), "date": today,
                 "confirmed_by": str(f.get("confirmed_by", "") or "")})
            self.changes.append((k, last["v"] if last else 0, n))
        return self.changes

    def save_state(self):
        self.state_path.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- display
    @staticmethod
    def _fmt(value):
        return "; ".join(_norm(value)) if isinstance(value, list) else _norm(value)

    def display(self, key, audience: str) -> str:
        """business: latest CONFIRMED value, else a placeholder. analyst: current file value with its status."""
        if key not in self.facts:
            raise FactsError(f"unknown fact {key}")
        f, last = self.facts[key], self.latest_confirmed(key)
        if audience == "business":
            return self._fmt(last["value"]) if last else f"[to be confirmed by {f['owner']}]"
        tag = f"v{last['v']}" if (f["status"] == "Confirmed" and last) else f["status"]
        return f"{self._fmt(f['value'])} ({tag})"

    def render(self, template: str, audience: str) -> str:
        return PLACEHOLDER.sub(lambda m: self.display(m.group(1), audience), template)

    def keys_in(self, template: str) -> list:
        return sorted(set(PLACEHOLDER.findall(template)))

    # ---- stamps
    def stamp(self, keys) -> str:
        parts = []
        for k in sorted(keys):
            f, last = self.facts[k], self.latest_confirmed(k)
            label = f"v{last['v']}" if (f["status"] == "Confirmed" and last and last["hash"] == vhash(f["value"])) else "draft"
            parts.append(f"{k}@{label}#{vhash(f['value'])}")
        return "; ".join(parts)

    def stale_reasons(self, stamp: str) -> list:
        out = []
        for part in filter(None, (s.strip() for s in (stamp or "").split(";"))):
            m = re.fullmatch(r"([a-z0-9_]+)@([^#]+)#([0-9a-f]{8})", part)
            if not m:
                out.append(f"unreadable stamp '{part}'")
                continue
            k, label, h = m.groups()
            last = self.latest_confirmed(k)
            if last and last["hash"] != h:
                owner = self.facts.get(k, {}).get("owner", "?")
                out.append(f"{k} confirmed as v{last['v']} by {owner} on {last['date']} (answer given against {label})")
        return out
