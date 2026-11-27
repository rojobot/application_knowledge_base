#!/usr/bin/env python3
"""l4_coord -- coordination for several agents working through docs/sprints/L4_Build_Tasks.yaml.

Agents (a local-model runner, Claude sessions, a person) must not take the same task, must not overwrite each
other's progress, and must not write the same catalog at the same moment. This module gives them three things,
all plain files so any agent on the same machine can use them:

  claims   docs/sprints/l4_claims/<task>.<role>.json   created atomically; whoever creates it owns the task
           until it expires (default 60 minutes) or the owner releases it. role is "draft" or "review".
  state    docs/sprints/l4_state/<task>.json           one small file per task, so agents never share a file
  locks    <catalog>.lock                              held while a catalog is read, changed and written

Use one machine (or one fully synced folder with no sync delay): file creation is atomic on a local disk, but
OneDrive and similar sync tools can show an agent an old copy of a claim or lock.

    python l4_coord.py status                    # task counts, active claims
    python l4_coord.py plan --agents 4           # split the remaining modules into balanced workstreams
    python l4_coord.py release TASK [--role R]    # free a claim left by a crashed agent
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import sys
import time
import uuid
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SPRINTS = REPO / "docs" / "sprints"
TASKS = SPRINTS / "L4_Build_Tasks.yaml"
CLAIMS = SPRINTS / "l4_claims"
STATE = SPRINTS / "l4_state"
DEFAULT_TTL = 60          # minutes a claim stays valid without a heartbeat
LOCK_STALE = 15 * 60      # seconds after which a lock file is treated as left behind


def now() -> dt.datetime:
    return dt.datetime.now()


def iso(t: dt.datetime) -> str:
    return t.isoformat(timespec="seconds")


def _retry(fn, tries: int = 60, pause: float = 0.01):
    """Windows refuses to replace or read a file another process has open for a moment; wait and try again."""
    for i in range(tries):
        try:
            return fn()
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(pause)


def atomic_write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        _retry(lambda: os.replace(tmp, path))
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def read_json(path: Path):
    """The JSON in a file, or None when it is missing or not valid (never a half-written file)."""
    try:
        return json.loads(_retry(lambda: path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------- locks

@contextlib.contextmanager
def file_lock(path: Path, timeout: float = 600, poll: float = 0.05, stale: float = LOCK_STALE):
    """Exclusive lock by creating <path> with O_EXCL. A lock older than `stale` seconds is treated as left
    behind by a crashed process and removed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + timeout
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {iso(now())}".encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > stale:
                    path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                raise TimeoutError(f"could not get the lock {path} within {timeout:.0f}s")
            time.sleep(poll)
        except PermissionError:       # Windows: the lock file is being deleted by its owner
            time.sleep(poll)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


# ---------------------------------------------------------------- claims

def claim_path(task_id: str, role: str, claims_dir: Path | None = None) -> Path:
    return (claims_dir or CLAIMS) / f"{task_id}.{role}.json"


def read_claim(task_id: str, role: str = "draft", claims_dir: Path | None = None) -> dict | None:
    return read_json(claim_path(task_id, role, claims_dir))


def claim_active(c: dict | None) -> bool:
    return bool(c) and dt.datetime.fromisoformat(c["expires_at"]) > now()


def claim(task_id: str, agent: str, role: str = "draft", ttl: int = DEFAULT_TTL,
          claims_dir: Path | None = None) -> bool:
    """Try to take a task. True when this agent now owns it (including when it already did)."""
    p = claim_path(task_id, role, claims_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = {"task": task_id, "role": role, "agent": agent, "claimed_at": iso(now()),
            "expires_at": iso(now() + dt.timedelta(minutes=ttl))}
    for _ in range(3):
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            cur = read_claim(task_id, role, claims_dir)
            if cur and cur["agent"] == agent:
                heartbeat(task_id, agent, role, ttl, claims_dir)
                return True
            if cur is None:               # being written by someone else right now
                time.sleep(0.05)
                if read_claim(task_id, role, claims_dir) is None and not p.exists():
                    continue
                return False
            if claim_active(cur):
                return False
            with contextlib.suppress(OSError):       # expired: clear it, then race again
                p.unlink()
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
        return True
    return False


def heartbeat(task_id: str, agent: str, role: str = "draft", ttl: int = DEFAULT_TTL,
              claims_dir: Path | None = None) -> bool:
    cur = read_claim(task_id, role, claims_dir)
    if not cur or cur["agent"] != agent:
        return False
    cur["expires_at"] = iso(now() + dt.timedelta(minutes=ttl))
    atomic_write(claim_path(task_id, role, claims_dir), json.dumps(cur))
    return True


def release(task_id: str, agent: str | None, role: str = "draft", claims_dir: Path | None = None) -> bool:
    """Free a claim. With agent=None, force it (for a crashed agent)."""
    cur = read_claim(task_id, role, claims_dir)
    if cur is None:
        return False
    if agent is not None and cur["agent"] != agent:
        return False
    claim_path(task_id, role, claims_dir).unlink(missing_ok=True)
    return True


def active_claims(claims_dir: Path | None = None) -> list[dict]:
    out = []
    for f in sorted((claims_dir or CLAIMS).glob("*.json")):
        c = read_json(f)
        if c and claim_active(c):
            out.append(c)
    return out


# ---------------------------------------------------------------- state

def state_path(task_id: str, state_dir: Path | None = None) -> Path:
    return (state_dir or STATE) / f"{task_id}.json"


def read_state(task_id: str, state_dir: Path | None = None) -> dict:
    return read_json(state_path(task_id, state_dir)) or {}


def write_state(task_id: str, entry: dict, state_dir: Path | None = None):
    atomic_write(state_path(task_id, state_dir), json.dumps(entry, indent=1, ensure_ascii=False))


def all_states(state_dir: Path | None = None) -> dict[str, dict]:
    out = {}
    for f in sorted((state_dir or STATE).glob("*.json")):
        entry = read_json(f)
        if entry is not None:
            out[f.stem] = entry
    return out


def migrate_legacy(legacy: Path, state_dir: Path | None = None) -> int:
    """Move the old single L4_Build_State.json into per-task files. Returns how many were written."""
    if not legacy.exists():
        return 0
    data = json.loads(legacy.read_text(encoding="utf-8"))
    n = 0
    for tid, entry in data.items():
        if not state_path(tid, state_dir).exists():
            write_state(tid, entry, state_dir)
            n += 1
    legacy.rename(legacy.with_suffix(".json.migrated"))
    return n


# ---------------------------------------------------------------- selection and planning

DONE = ("drafted", "merged", "reviewed")


def pick_tasks(tasks: list[dict], states: dict[str, dict], role: str = "draft", module: str | None = None,
               pillar: str | None = None, redo: bool = False, claims_dir: Path | None = None,
               max_attempts: int | None = None) -> list[dict]:
    """Tasks an agent could take now, in backlog order. With max_attempts, a task that has already been
    tried that many times (and is not done) is left for a person."""
    out = []
    for t in tasks:
        if module and t["module"] != module.upper():
            continue
        if pillar and t["pillar"] != pillar.upper():
            continue
        st = states.get(t["id"], {}).get("status", "not-started")
        if role == "draft" and st in DONE and not redo:
            continue
        if role == "draft" and max_attempts and not redo and states.get(t["id"], {}).get("attempts", 0) >= max_attempts:
            continue
        if role == "review" and st not in ("drafted", "merged", "partial"):
            continue
        if role == "review" and states.get(t["id"], {}).get("reviewed_by") and not redo:
            continue
        if claim_active(read_claim(t["id"], role, claims_dir)):
            continue
        out.append(t)
    return out


def plan(tasks: list[dict], states: dict[str, dict], agents: int) -> list[dict]:
    """Split the modules that still have unfinished L3 rows into balanced workstreams (greedy, largest first).
    Whole modules go to one agent so two agents rarely wait on the same catalog lock."""
    remaining: dict[str, dict] = {}
    for t in tasks:
        if states.get(t["id"], {}).get("status") in DONE:
            continue
        m = remaining.setdefault(t["module"], {"module": t["module"], "pillar": t["pillar"], "l3": 0, "tasks": 0})
        m["l3"] += len(t["l3"])
        m["tasks"] += 1
    lanes = [{"agent": f"agent-{i + 1}", "l3": 0, "tasks": 0, "modules": []} for i in range(agents)]
    for m in sorted(remaining.values(), key=lambda x: -x["l3"]):
        lane = min(lanes, key=lambda x: x["l3"])
        lane["modules"].append(m["module"])
        lane["l3"] += m["l3"]
        lane["tasks"] += m["tasks"]
    return lanes


def load_tasks(path: Path | None = None) -> list[dict]:
    return yaml.safe_load((path or TASKS).read_text(encoding="utf-8"))["tasks"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Coordinate agents working through the L4 build tasks.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p = sub.add_parser("plan")
    p.add_argument("--agents", type=int, default=4)
    r = sub.add_parser("release")
    r.add_argument("task")
    r.add_argument("--role", default="draft")
    a = ap.parse_args(argv)
    tasks = load_tasks()
    states = all_states()
    if a.cmd == "status":
        import collections
        c = collections.Counter(states.get(t["id"], {}).get("status", "not-started") for t in tasks)
        print(json.dumps({"tasks": len(tasks), "by_status": dict(c)}, indent=1))
        for cl in active_claims():
            print(f"  claimed: {cl['task']} ({cl['role']}) by {cl['agent']} until {cl['expires_at']}")
        return 0
    if a.cmd == "plan":
        for lane in plan(tasks, states, a.agents):
            print(f"{lane['agent']}: {lane['l3']} L3 in {lane['tasks']} tasks | {' '.join(lane['modules'])}")
        return 0
    if a.cmd == "release":
        print("released" if release(a.task, None, a.role) else "no such claim")
        return 0
    return 4


if __name__ == "__main__":
    sys.exit(main())
