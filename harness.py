#!/usr/bin/env python3
"""A small guard for coding agents. One file, standard library only, Python 3.11 or later.

    python harness.py check --staged            what is about to be committed (Git pre-commit)
    python harness.py check --worktree          everything since the branch left main (end of a session)
    python harness.py check --range BASE        BASE to HEAD (Continuous Integration)
    python harness.py hook                      a Claude Code hook; reads the event from standard input
    python harness.py rules                     list the rules with their age and reason

The rules live in harness.toml in the repository. This file holds no organization's rules.
Exit codes: 0 clean, 1 at least one blocking finding, 2 the check itself could not run.
"""
from __future__ import annotations

import argparse
import ast
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

VERSION = "0.1.0"
CONFIG = "harness.toml"
LEVELS = ("warn", "block")


class HarnessError(Exception):
    """The check could not run. Never treat this as a pass."""


@dataclass(frozen=True)
class Finding:
    rule: str
    level: str
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{self.level.upper():5} {self.rule}: {where}: {self.message}"


# ---------------------------------------------------------------- paths and Git

def glob_regex(glob: str) -> re.Pattern:
    """`**/` is any depth, `*` stays inside one folder, `?` is one character. A pattern matches the whole path."""
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z", re.IGNORECASE)


def matches(path: str, globs) -> bool:
    return any(glob_regex(g).match(path) for g in globs)


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True)
    if r.returncode:
        raise HarnessError(f"git {' '.join(args[:3])} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


@dataclass
class Change:
    """The difference between a base commit and the index, the working tree or HEAD."""

    root: Path
    mode: str
    base: str
    _cache: dict = field(default_factory=dict)

    @classmethod
    def staged(cls, root: Path) -> Change:
        return cls(root, "staged", _fork_point(root))

    @classmethod
    def worktree(cls, root: Path) -> Change:
        return cls(root, "worktree", _fork_point(root))

    @classmethod
    def range(cls, root: Path, base: str) -> Change:
        return cls(root, "range", git(root, "merge-base", base, "HEAD").strip())

    def _diff_args(self) -> list[str]:
        return {"staged": ["--cached", self.base], "worktree": [self.base], "range": [self.base, "HEAD"]}[self.mode]

    @cached_property
    def files(self) -> dict[str, str]:
        """Path to A (added), M (modified) or D (deleted). A rename is a deletion and an addition."""
        parts = git(self.root, "diff", "--name-status", "--no-renames", "-z", *self._diff_args()).split("\0")
        found = {p: s[0].replace("T", "M") for s, p in zip(parts[::2], parts[1::2])}   # T: a file became a link
        if self.mode == "worktree":
            for p in git(self.root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
                if p:
                    found[p] = "A"
        return found

    def before(self, path: str) -> str | None:
        return self._show(self.base, path)

    def after(self, path: str) -> str | None:
        if self.mode == "worktree":
            p = self.root / path
            return p.read_text(encoding="utf-8-sig", errors="replace") if p.is_file() else None
        return self._show("" if self.mode == "staged" else "HEAD", path)

    def _show(self, tree: str, path: str) -> str | None:
        key = (tree, path)
        if key not in self._cache:
            r = subprocess.run(["git", "show", f"{tree}:{path}"], cwd=self.root, capture_output=True)
            self._cache[key] = r.stdout.decode("utf-8-sig", "replace") if r.returncode == 0 else None
        return self._cache[key]

    def load(self, paths: list[str]) -> None:
        """Read many files of the changed version in one Git call; one call per file is slow in a large repository."""
        tree = "" if self.mode == "staged" else "HEAD"
        wanted = [p for p in paths if (tree, p) not in self._cache and "\n" not in p]
        if self.mode == "worktree" or not wanted:
            return
        r = subprocess.run(["git", "cat-file", "--batch"], cwd=self.root, capture_output=True,
                           input="".join(f"{tree}:{p}\n" for p in wanted).encode())
        data, at = r.stdout, 0
        for p in wanted:
            end = data.index(b"\n", at)
            head, at = data[at:end].split(), end + 1
            if len(head) == 3 and head[1] == b"blob":
                size = int(head[2])
                self._cache[tree, p] = data[at:at + size].decode("utf-8-sig", "replace")
                at += size + 1

    @cached_property
    def all_paths(self) -> list[str]:
        if self.mode == "range":
            return [p for p in git(self.root, "ls-tree", "-r", "--name-only", "-z", "HEAD").split("\0") if p]
        paths = [p for p in git(self.root, "ls-files", "-z").split("\0") if p]
        return paths + [p for p in self.files if p not in set(paths)] if self.mode == "worktree" else paths

    def added(self, path: str) -> list[tuple[int, str]]:
        """Lines this change adds to a file, with their line numbers."""
        if self.mode == "worktree" and self.before(path) is None:
            return list(enumerate((self.after(path) or "").splitlines(), 1))
        out, line, old, new = [], 0, 0, 0
        text = git(self.root, "diff", "--no-renames", "--no-ext-diff", "--no-color", "-U0", *self._diff_args(), "--", path)
        for row in text.split("\n"):
            hunk = None if old or new else re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", row)
            if hunk:
                old, line, new = int(hunk[1] or 1), int(hunk[2]), int(hunk[3] or 1)
            elif new and row.startswith("+"):
                out.append((line, row[1:]))
                line, new = line + 1, new - 1
            elif old and row.startswith("-"):
                old -= 1
        return out

    @cached_property
    def allowed(self) -> list[tuple[str, str, str]]:
        """What a person has let through, as rule, path pattern and reason. It comes from a commit message
        (`Harness-Allow: <rule>:<path> <reason>`) or, for the commit being made, from HARNESS_ALLOW=<rule>:<path>,..."""
        found = [(*e.strip().split(":", 1), "HARNESS_ALLOW") for e in os.environ.get("HARNESS_ALLOW", "").split(",") if ":" in e]
        for m in re.finditer(r"^Harness-Allow:\s*([\w-]+):(\S+)[ \t]+(\S.*)$", self._messages(), re.M):
            found.append((m[1], m[2], m[3].strip()))
        return found

    def _messages(self) -> str:
        try:
            return git(self.root, "log", "--format=%B", f"{self.base}..HEAD")
        except HarnessError:
            return ""   # no commit yet

    def let_through(self, finding: Finding) -> str | None:
        return next((why for rule, path, why in self.allowed if rule == finding.rule and matches(finding.path, [path])), None)


def _fork_point(root: Path) -> str:
    """Where this branch left main, so that a file added on the branch is still new. During a merge, both sides count."""
    heads = ["HEAD"]
    try:
        heads.append(git(root, "rev-parse", "--verify", "-q", "MERGE_HEAD").strip())
    except HarnessError:
        heads = ["HEAD"]
    for main in ("origin/HEAD", "origin/main", "origin/master"):
        try:
            return git(root, "merge-base", main, *heads).strip()
        except HarnessError:
            continue
    return _head(root)


def _head(root: Path) -> str:
    try:
        return git(root, "rev-parse", "--verify", "HEAD").strip()
    except HarnessError:
        return git(root, "hash-object", "-t", "tree", "/dev/null").strip()   # no commit yet: the empty tree


# ---------------------------------------------------------------- rules on a change

def selected(rule: dict, change: Change, status: str = "AM") -> list[str]:
    return [p for p, s in sorted(change.files.items())
            if s in status and matches(p, rule.get("files", ["**"])) and not matches(p, rule.get("except", []))]


def forbid_path(rule, change):
    """No file may be added or changed at these paths."""
    for p in selected(rule, change):
        yield p, 0, "this path must not be committed"


def forbid_added(rule, change):
    """No added line may match a pattern. Existing lines are left alone."""
    pattern = re.compile(rule["pattern"])
    for p in selected(rule, change):
        for n, text in change.added(p):
            if pattern.search(text):
                yield p, n, "added line matches a forbidden pattern"


def immutable(rule, change):
    """A file that is already in the base commit must not change or go away."""
    if rule.get("after_adoption") and change.before(CONFIG) is None:
        return   # this change brings the guard in; from the next one on, the files are protected
    for p in selected(rule, change, "MD"):
        yield p, 0, "a file that is already in main may not change here"


def frozen_ids(rule, change):
    """An ID that was in the base commit must still exist, or be listed as retired."""
    pattern = re.compile(rule["pattern"], re.M)
    before, now = {}, set()
    for p in selected(rule, change, "AMD"):
        for m in pattern.finditer(change.before(p) or ""):
            before.setdefault(m[1], p)
        now.update(m[1] for m in pattern.finditer(change.after(p) or ""))
    gone = set(before) - now
    if gone and rule.get("retired"):
        listed = change.after(rule["retired"]) or ""
        gone -= {i for i in gone if re.search(rf"^\s*[\"']?{re.escape(i)}[\"']?\s*:", listed, re.M)}
    for i in sorted(gone):
        yield before[i], 0, f"{i} was published and is now missing" + (f"; retire it in {rule['retired']}" if rule.get("retired") else "")


SECRETS = [
    r"sk-ant-[A-Za-z0-9_-]{20,}", r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    r"\bgh[pousr]_[A-Za-z0-9]{36,}", r"\bgithub_pat_[A-Za-z0-9_]{40,}", r"\bxox[abprs]-[A-Za-z0-9-]{20,}",
    r"\bAIza[0-9A-Za-z_-]{35}", r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
]
ASSIGNED = re.compile(r"(?i)(?:api_?key|secret|passw(?:or)?d|token|credential)\w*[\"']?\s*(?::\s*[\w.\[\] |]+)?\s*[:=]\s*"
                      r"(?:[\"']([^\"'\s]{16,})[\"']|([A-Za-z0-9+/_=-]{16,})\s*(?:#.*)?$)")
IN_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@\"']+:([^\s@/\"'{}<>$]{3,})@(?!localhost|127\.0\.0\.1|example\.)")


def secrets(rule, change):
    """No key, token, password or private key in an added line. The value is never printed."""
    known = re.compile("|".join(SECRETS))
    for p in selected(rule, change):
        text = change.after(p) or ""
        lines = change.added(p)
        if "\0" in text[:8000]:   # Git shows no lines for a file it takes as binary, such as UTF-16 text
            lines = list(enumerate(text.replace("\0", "").splitlines(), 1))
        for n, row in lines:
            literal = ASSIGNED.search(row)
            value = (literal[1] or literal[2]) if literal else ""
            random = re.search(r"\d", value) and re.search(r"[A-Za-z]", value) and len(set(value)) > 9 and not re.search(r"[{}<>$]", value)
            if known.search(row) or IN_URL.search(row) or random:
                yield p, n, "looks like a live credential (value hidden)"


def _parse(text: str | None) -> ast.Module | None:
    try:
        return ast.parse(text or "")
    except (SyntaxError, ValueError):
        return None


FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def _python(rule, change, status="AM"):
    for p in selected(rule, change, status):
        if p.endswith(".py"):
            yield p, _parse(change.before(p)), _parse(change.after(p))


def swallowed_exception(rule, change):
    """No new handler that catches everything and does nothing with it."""
    def silent(tree):
        for node in ast.walk(tree) if tree else ():
            if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "suppress":
                if any(isinstance(a, ast.Name) and a.id in ("Exception", "BaseException") for a in node.args):
                    yield node
            if not isinstance(node, ast.ExceptHandler):
                continue
            kinds = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
            broad = any(k is None or (isinstance(k, ast.Name) and k.id in ("Exception", "BaseException")) for k in kinds)
            idle = all(isinstance(s, (ast.Pass, ast.Continue)) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
                       or (isinstance(s, ast.Return) and (s.value is None or not any(
                           isinstance(n, (ast.Name, ast.Call)) for n in ast.walk(s.value)))) for s in node.body)
            if broad and idle:
                yield node
    for p, old, new in _python(rule, change):
        if new is None:
            yield p, 0, "Python cannot parse this file, so it was not checked"
            continue
        added = {n for n, _ in change.added(p)}
        spare = len(list(silent(new))) - len(list(silent(old)))
        for node in silent(new):
            if spare > 0 and added & set(range(node.lineno, node.end_lineno + 1)):
                spare -= 1
                yield p, node.lineno, "catches every error and says nothing; catch the one you expect, or report it"


HOLLOW = re.compile(r"assertTrue\(\s*True\b|assertFalse\(\s*False\b|^\s*assert\s+True\b|\bor\s+True\b|\bTrue\s+or\b"
                    r"|pytest\.mark\.(?:skip(?!if)|xfail)|@(?:unittest\.)?skip\b(?!If|Unless)")


def weakened_test(rule, change):
    """Tests must not be skipped, hollowed out or removed."""
    def shape(tree):
        tests, asserts = set(), 0
        for node in ast.walk(tree) if tree else ():
            if isinstance(node, FUNC) and node.name.startswith("test"):
                # A skip under an `if` or `except` is honest (no symlinks here, package missing); a bare one is not.
                bare_skip = any(isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                                and getattr(s.value.func, "attr", "") in ("skip", "skipTest", "xfail") for s in node.body)
                if not bare_skip:
                    tests.add(node.name)
            called = node.func if isinstance(node, ast.Call) else None
            name = getattr(called, "attr", getattr(called, "id", ""))
            asserts += isinstance(node, ast.Assert) or name.startswith("assert") or name in ("raises", "fail")
        return tests, asserts
    moved = set()
    for p, _old, new in _python(rule, change):
        moved |= shape(new)[0]
    for p, old, new in _python(rule, change, "AMD"):
        for n, text in change.added(p) if change.files[p] != "D" else ():
            if HOLLOW.search(text):
                yield p, n, "this makes a test skip or always pass"
        (had, a), (has, b) = shape(old), shape(new)
        gone = sorted(had - has - moved)
        for name in gone:
            if len(has) < len(had):
                yield p, 0, f"{name} was removed or always skips"
            else:
                yield p, 0, f"{name} is gone and another test took its place; check that it still tests the same thing", "warn"
        if len(has) >= len(had) and b < a:
            yield p, 0, f"{a - b} fewer assertion(s) than before"


def _package(spec: str) -> str:
    return re.sub(r"[-_.]+", "-", re.split(r"[\s\[<>=!~;@(]", spec.strip(), maxsplit=1)[0]).lower()


MANIFEST = re.compile(r"pyproject\.toml|package\.json|requirements.*\.(?:txt|in)")


def dependencies(path: str, text: str | None) -> set[str]:
    name = path.rsplit("/", 1)[-1]
    if not text:
        return set()
    try:
        if name == "pyproject.toml":
            doc = tomllib.loads(text)
            project = doc.get("project", {})
            specs = [*project.get("dependencies", []), *doc.get("build-system", {}).get("requires", [])]
            for group in [*project.get("optional-dependencies", {}).values(), *doc.get("dependency-groups", {}).values()]:
                specs += [s for s in group if isinstance(s, str)]
            return {_package(s) for s in specs}
        if name == "package.json":
            doc = json.loads(text)
            return {d for k in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies") for d in doc.get(k, {})}
        if MANIFEST.fullmatch(name):
            rows = (r.split("#")[0].strip() for r in text.splitlines())
            return {_package(r) for r in rows if r and not r.startswith("-")}
    except (ValueError, AttributeError) as e:
        raise HarnessError(f"cannot read the dependencies in {path}: {e}") from e
    return set()


def new_dependency(rule, change):
    """A new package needs a person's yes."""
    paths = selected(rule, change)
    manifests = [p for p in change.all_paths if MANIFEST.fullmatch(p.rsplit("/", 1)[-1])] if paths else []
    known = set().union(*(dependencies(p, change.before(p)) for p in manifests))
    for p in paths:
        for d in sorted(dependencies(p, change.after(p)) - known):
            yield p, 0, f"new package {d}; a person has to agree to it"


def _fingerprint(func) -> str | None:
    """The function's shape with its own names, notes and annotations taken out."""
    node = ast.parse(ast.unparse(func)).body[0]
    if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
        node.body = node.body[1:]
    names: dict[str, str] = {}
    a = node.args
    for arg in [*a.posonlyargs, *a.args, a.vararg, *a.kwonlyargs, a.kwarg]:
        if arg:
            names[arg.arg] = f"v{len(names)}"
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.setdefault(n.id, f"v{len(names)}")
    size = 0
    for stmt in node.body:
        for n in ast.walk(stmt):
            size += 1
            if isinstance(n, ast.Name):
                n.id = names.get(n.id, n.id)
            elif isinstance(n, ast.arg):
                n.arg = names.get(n.arg, n.arg)
    return "|".join(ast.dump(s) for s in node.body) if size >= 12 else None


def copied_function(rule, change):
    """No new function that is an existing one under another name."""
    fresh = []
    for p, old, new in _python(rule, change):
        had = {n.name for n in ast.walk(old) if isinstance(n, FUNC)} if old else set()
        fresh += [(p, n, _fingerprint(n)) for n in (ast.walk(new) if new else ()) if isinstance(n, FUNC) and n.name not in had]
    wanted = {f for _p, _n, f in fresh if f}
    if not wanted:
        return
    existing: dict[str, tuple[str, str]] = {}
    paths = [p for p in change.all_paths
             if p.endswith(".py") and matches(p, rule.get("files", ["**"])) and not matches(p, rule.get("except", []))]
    change.load(paths)
    new = {(p, n.name) for p, n, _f in fresh}
    for p in paths:
        tree = _parse(change.after(p))
        for n in ast.walk(tree) if tree else ():
            if isinstance(n, FUNC) and (p, n.name) not in new and (f := _fingerprint(n)) in wanted:
                existing.setdefault(f, (p, n.name))
    for p, node, f in fresh:
        if f and f not in existing:
            existing[f] = (p, node.name)   # the first of several new ones; a later one repeats it
        elif f in existing:
            where, name = existing[f]
            yield p, node.lineno, f"{node.name} repeats {name} in {where}; use that one"


KINDS = {f.__name__: f for f in (forbid_path, forbid_added, immutable, frozen_ids, secrets, swallowed_exception,
                                 weakened_test, new_dependency, copied_function)}
OPTIONS = {"immutable": {"after_adoption"}, "forbid_added": {"pattern"}, "frozen_ids": {"pattern", "retired"}}
REQUIRED = {"forbid_path": {"files"}, "forbid_added": {"pattern"}, "immutable": {"files"}, "frozen_ids": {"files", "pattern"}}


# ---------------------------------------------------------------- configuration

def load_config(text: str) -> dict:
    """Every rule says what it is, how hard it holds, why it exists and since when. An unknown key is an error."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise HarnessError(f"{CONFIG}: {e}") from e
    problems, seen = [], set()
    if extra := set(doc) - {"rule", "command", "private"}:
        problems.append(f"unknown section {', '.join(sorted(extra))}")
    for r in doc.setdefault("rule", []):
        rid, kind = r.get("id", "?"), r.get("kind")
        if kind not in KINDS:
            problems.append(f"{rid}: unknown kind {kind}")
            continue
        need = {"id", "kind", "level", "why", "added"} | REQUIRED.get(kind, set())
        if missing := need - set(r):
            problems.append(f"{rid}: missing {', '.join(sorted(missing))}")
        if extra := set(r) - need - {"files", "except"} - OPTIONS.get(kind, set()):
            problems.append(f"{rid}: unknown option {', '.join(sorted(extra))}")
        if r.get("level") not in LEVELS:
            problems.append(f"{rid}: level must be one of {', '.join(LEVELS)}")
        if rid in seen:
            problems.append(f"{rid}: used twice")
        seen.add(rid)
        problems += _bad_patterns(rid, r, ("pattern",))
        if kind == "frozen_ids" and "pattern" in r and not _bad_patterns(rid, r, ("pattern",)) and re.compile(r["pattern"]).groups < 1:
            problems.append(f"{rid}: the pattern needs a group around the ID")
    for c in doc.setdefault("command", []):
        if missing := {"id", "action", "pattern", "why"} - set(c):
            problems.append(f"command {c.get('id', '?')}: missing {', '.join(sorted(missing))}")
        if extra := set(c) - {"id", "action", "pattern", "unless", "why", "raw"}:
            problems.append(f"command {c.get('id', '?')}: unknown option {', '.join(sorted(extra))}")
        if c.get("action") not in ("deny", "ask"):
            problems.append(f"command {c.get('id', '?')}: action must be deny or ask")
        problems += _bad_patterns(f"command {c.get('id', '?')}", c, ("pattern", "unless"))
    if problems:
        raise HarnessError(f"{CONFIG}: " + "; ".join(problems))
    for key in ("files", "except"):
        doc.setdefault("private", {}).setdefault(key, [])
    return doc


def _bad_patterns(name: str, table: dict, keys) -> list[str]:
    out = []
    for k in keys:
        try:
            re.compile(table.get(k, ""))
        except re.error as e:
            out.append(f"{name}: {k} is not a valid pattern ({e})")
    return out


def weakened_guard(change: Change, config: dict):
    """A change may add rules freely. Dropping, lowering or re-aiming one always needs a person."""
    old_text = change.before(CONFIG)
    if old_text is None or CONFIG not in change.files:
        return
    try:
        old = load_config(old_text)
    except HarnessError:
        return   # the base version was already broken; this change can only repair it
    now = {r["id"]: r for r in config["rule"]}
    for r in old["rule"]:
        new = now.get(r["id"])
        if new is None:
            yield Finding("guard", "block", CONFIG, 0, f"rule {r['id']} was removed")
        elif LEVELS.index(new["level"]) < LEVELS.index(r["level"]):
            yield Finding("guard", "block", CONFIG, 0, f"rule {r['id']} was lowered from {r['level']} to {new['level']}")
        elif {k: v for k, v in new.items() if k not in ("why", "added", "level")} != {k: v for k, v in r.items() if k not in ("why", "added", "level")}:
            yield Finding("guard", "block", CONFIG, 0, f"rule {r['id']} changed what it covers; a person has to agree to it")
    commands = {c["id"]: c for c in config["command"]}
    for c in old["command"]:
        if commands.get(c["id"]) != c:
            yield Finding("guard", "block", CONFIG, 0, f"command rule {c['id']} was removed or changed; a person has to agree to it")
    if set(old["private"]["files"]) - set(config["private"]["files"]) or set(config["private"]["except"]) - set(old["private"]["except"]):
        yield Finding("guard", "block", CONFIG, 0, "the list of private files was loosened; a person has to agree to it")


def run_check(change: Change, config: dict) -> tuple[list[Finding], list[Finding]]:
    """Findings that stand, and findings a person has let through."""
    found = list(weakened_guard(change, config))
    for r in config["rule"]:
        for path, line, message, *softer in KINDS[r["kind"]](r, change):
            found.append(Finding(r["id"], softer[0] if softer else r["level"], path, line, f"{message}. Why: {r['why']}"))
    return [f for f in found if not change.let_through(f)], [f for f in found if change.let_through(f)]


# ---------------------------------------------------------------- Claude Code hooks

SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
HEREDOC = re.compile(r"^(?P<line>[^\n]*?)<<-?[ \t]*(['\"]?)(?P<end>\w+)\2(?P<rest>[^\n]*)\n(?P<body>.*?)^[ \t]*(?P=end)[ \t]*$", re.S | re.M)


def simple_commands(text: str) -> list[list[str]]:
    """The single commands in a shell command line, each as a list of words with the quotes taken off.
    Commands inside $(...), backticks, `bash -c "..."`, `eval`, `ssh` and a heredoc fed to a shell are included."""
    out: list[list[str]] = []

    def heredoc(m):
        first = re.split(r"[;|&]", m["line"])[-1].split()
        if first and first[0].rsplit("/", 1)[-1] in SHELLS | {"ssh"}:
            out.extend(simple_commands(m["body"]))
        return m["line"] + m["rest"]

    text = HEREDOC.sub(heredoc, text).replace("\\\n", " ")
    words: list[str] = []
    word: str | None = None

    def inner(at: int, close: str) -> int:
        """Read a substitution that starts at `at`; add its commands and return where it ends."""
        depth, k = 1, at
        while k < len(text):
            if close == ")" and text[k] == "(":
                depth += 1
            elif text[k] == close:
                depth -= 1
                if not depth:
                    break
            k += 1
        out.extend(simple_commands(text[at:k]))
        return k + 1

    def finish():
        nonlocal words, word
        if word is not None:
            words.append(word)
        if words:
            out.append(words)
        words, word = [], None

    i = 0
    while i < len(text):
        c = text[i]
        if c == "'":
            end = text.find("'", i + 1)
            end = len(text) if end < 0 else end
            word, i = (word or "") + text[i + 1:end], end + 1
        elif c == '"':
            word, i = word or "", i + 1
            while i < len(text) and text[i] != '"':
                if text[i] == "\\" and i + 1 < len(text):
                    word, i = word + text[i + 1], i + 2
                elif text.startswith("$(", i):
                    i = inner(i + 2, ")")
                elif text[i] == "`":
                    i = inner(i + 1, "`")
                else:
                    word, i = word + text[i], i + 1
            i += 1
        elif c == "\\" and i + 1 < len(text):
            word, i = (word or "") + text[i + 1], i + 2
        elif text.startswith("$(", i):
            word, i = word or "", inner(i + 2, ")")
        elif c == "`":
            word, i = word or "", inner(i + 1, "`")
        elif c == "#" and word is None:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif c == "&" and (text[i - 1:i] in (">", "<") or text[i + 1:i + 2] == ">"):
            word, i = (word or "") + c, i + 1   # part of a redirection such as 2>&1
        elif c in ";|&\n()":
            finish()
            i += 1
        elif c.isspace():
            if word is not None:
                words.append(word)
            word, i = None, i + 1
        elif c in "<>" and word is not None and not word.isdigit() and word != "&" and not word.endswith((">", "<")):
            words.append(word)   # `>file` and `x>file`: the file is a word of its own
            word, i = c, i + 1
        else:
            word, i = (word or "") + c, i + 1
    finish()
    for command in list(out):
        out.extend(_nested(command))
    return out


def _nested(command: list[str]) -> list[list[str]]:
    words = plain(command)
    name = words[0].rsplit("/", 1)[-1] if words else ""
    if name in SHELLS:
        for k, w in enumerate(words[1:-1], 1):
            if re.fullmatch(r"-\w*c", w):
                return simple_commands(words[k + 1])
    if name == "eval" or (name == "ssh" and len(words) > 2):
        return simple_commands(" ".join(words[1 if name == "eval" else 2:]))
    return []


def plain(words: list[str]) -> list[str]:
    """A command without what only wraps it (`sudo`, `timeout 60`, `VAR=1`) and without Git's own leading options."""
    words = [w for w in words if w not in ("{", "}", "!", "then", "do", "else")]
    while words:
        name = words[0].rsplit("/", 1)[-1]
        if re.match(r"\w+=", words[0]) or name in ("sudo", "env", "time", "nohup", "exec", "command", "xargs", "if", "while"):
            words = words[1:]
        elif name in ("timeout", "nice") and len(words) > 1:
            words = words[2:]
        elif words[:2] in (["uv", "run"], ["poetry", "run"]):
            words = words[2:]
        else:
            break
    while len(words) > 2 and words[0] == "git" and words[1] in ("-C", "-c"):
        if words[1] == "-c" and "hookspath" in words[2].lower():
            break
        words = [words[0], *words[3:]]
    return words


def judge_tool(config: dict, tool: str, args: dict, root: Path) -> tuple[str, str] | None:
    """What to do with a tool call before it runs: ("deny" or "ask", why), or None to leave it alone."""
    if tool != "Bash":
        for key in ("file_path", "path", "notebook_path", "glob"):
            if args.get(key) and _private(args[key], config, root):
                return "deny", f"private: {args[key]} is a private file; ask the person for what you need"
        return None
    text = args.get("command", "")
    found = [("deny", why) for why in [_reads_private(text, config, root)] if why]
    lines = [" ".join('""' if re.search(r"\s", w) or not w else w for w in plain(words)) for words in simple_commands(text)]
    for c in config["command"]:
        for line in [text] if c.get("raw") else lines:
            if re.search(c["pattern"], line) and not (c.get("unless") and re.search(c["unless"], line)):
                found.append((c["action"], f"{c['id']}: {c['why']}"))
    return min(found, key=lambda f: f[0] != "deny") if found else None


def _reads_private(text: str, config: dict, root: Path) -> str | None:
    for words in map(plain, simple_commands(text)):
        if words[:2] == ["git", "check-ignore"]:
            continue
        if words and words[0] in ("echo", "printf"):   # only where the text goes matters
            words = [w for before, w in zip(words, words[1:]) if before.endswith(">")] + [w for w in words if w.startswith(">")]
        for w in words:
            for part in {w, w.lstrip("<>"), w.rsplit("=", 1)[-1], w.rsplit(":", 1)[-1]}:
                if part and not re.search(r"\s", part) and _private(part, config, root):
                    return f"private: {part} is a private file; ask the person for what you need"
    return None


def _private(path: str, config: dict, root: Path) -> bool:
    full = Path(os.path.normpath(root / path))
    inside = full.relative_to(root).as_posix() if full.is_relative_to(root) else full.as_posix().lstrip("/")
    private = config["private"]
    if matches(inside, private["files"]) and not matches(inside, private["except"]):
        return True
    name = inside.rsplit("/", 1)[-1]   # a wildcard such as .env* reaches a private file too
    return name.startswith(".") and "*" in name and any(
        fnmatch.fnmatch(g.rsplit("/", 1)[-1].replace("*", "x"), name) for g in private["files"])


def _decision(action: str, why: str) -> str:
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": action,
                                              "permissionDecisionReason": why}})


def hook(root: Path, event: dict) -> int:
    name = event.get("hook_event_name")
    config = read_config(root)
    if name == "PreToolUse":
        verdict = judge_tool(config, event.get("tool_name", ""), event.get("tool_input") or {}, root)
        if verdict:
            print(_decision(*verdict))
        return 0
    if name not in ("PostToolUse", "Stop"):
        return 0
    if name == "Stop" and event.get("stop_hook_active"):
        return 0   # said once this turn already; the pre-commit and CI checks still stand
    change = Change.worktree(root)
    if name == "PostToolUse":   # only the file that was just written, so that this stays quick
        target = (root / (event.get("tool_input") or {}).get("file_path", "")).resolve()
        change.files = {p: s for p, s in change.files.items() if (root / p).resolve() == target}
    standing, _ = run_check(change, config)
    blocking = [f for f in standing if f.level == "block"]
    if name == "Stop":
        standing = blocking
    if standing:
        print("Harness findings. Fix each one, or tell the person why it should stand.", file=sys.stderr)
        print("\n".join(map(str, standing)), file=sys.stderr)
    return 2 if standing else 0


# ---------------------------------------------------------------- command line

def read_config(root: Path) -> dict:
    try:
        return load_config((root / CONFIG).read_text(encoding="utf-8"))
    except OSError as e:
        raise HarnessError(f"cannot read {CONFIG}: {e.strerror}") from e


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    where = check.add_mutually_exclusive_group(required=True)
    where.add_argument("--staged", action="store_true")
    where.add_argument("--worktree", action="store_true")
    where.add_argument("--range", metavar="BASE")
    commands.add_parser("hook")
    commands.add_parser("rules")
    args = parser.parse_args(argv)
    event = {}
    try:
        if args.command == "hook":
            event = json.load(sys.stdin)
        start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd()) if event else Path.cwd()
        root = Path(git(start, "rev-parse", "--show-toplevel").strip()).resolve()
        if args.command == "hook":
            return hook(root, event)
        config = read_config(root)
        if args.command == "rules":
            for r in config["rule"]:
                age = (datetime.date.today() - datetime.date.fromisoformat(str(r["added"]))).days
                print(f"{r['level']:5} {r['id']} ({r['kind']}, {age} days old): {r['why']}")
            return 0
        change = Change.staged(root) if args.staged else Change.worktree(root) if args.worktree else Change.range(root, args.range)
        standing, let_through = run_check(change, config)
    except (HarnessError, json.JSONDecodeError, OSError, ValueError) as e:
        print(f"harness could not run: {e}", file=sys.stderr)
        if event.get("hook_event_name") == "PreToolUse":   # unguarded, so a person decides
            print(_decision("ask", f"The harness could not run: {e}"))
            return 0
        return 1 if args.command == "hook" else 2   # a broken hook after the fact warns; a broken check fails
    for f in let_through:
        print(f"LET THROUGH ({change.let_through(f)}) {f}")
    for f in standing:
        print(f)
    counts = Counter(f.level for f in standing)
    print(f"harness {VERSION}: {len(change.files)} changed files, {len(config['rule'])} rules, "
          f"{counts['block']} blocking, {counts['warn']} to read")
    if counts["block"]:
        print("Fix each one. Only a person may let one through: README.md of the harness says how.")
    return 1 if counts["block"] else 0


if __name__ == "__main__":
    sys.exit(main())
