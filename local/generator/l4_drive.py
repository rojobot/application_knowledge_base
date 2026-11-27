#!/usr/bin/env python3
"""l4_drive -- run the L4 build backlog unattended with a local model, merging each finished task.

    python l4_drive.py --model prism-ml/bonsai-27b --agent drive-1                 # the whole backlog
    python l4_drive.py --model prism-ml/bonsai-27b --agent drive-1 --pillar HCM    # one pillar
    python l4_drive.py ... --module ABS --batch 5                                  # one module

It calls run_l4_task.py (with --merge) in batches, so every finished task lands in its catalog as `l4-draft`
(with a backup and the rexflow check) before the next batch starts. It resumes after a crash or reboot because
progress is one state file per task, and it never takes a task another agent has claimed.

Stops (and says why) when: nothing is left to do; the file docs/sprints/L4_STOP exists (create it to stop
cleanly after the current batch); LM Studio stops answering or a different model is loaded; or the last
--max-bad-batches batches made no progress. A task is tried at most --max-attempts times; the rest are listed
in the progress file for a person.

Progress: docs/sprints/L4_Progress.md is rewritten after each batch.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l4_coord as co  # noqa: E402

HERE = Path(__file__).resolve().parent
STOP = co.SPRINTS / "L4_STOP"
PROGRESS = co.SPRINTS / "L4_Progress.md"


def loaded_models(base: str) -> list[str]:
    root = base.rstrip("/").rsplit("/v1", 1)[0]
    with urllib.request.urlopen(root + "/api/v0/models", timeout=15) as r:
        data = json.load(r)["data"]
    return [m["id"] for m in data if m.get("state") == "loaded" and m.get("type") != "embeddings"
            and "embed" not in m["id"]]


def write_progress(tasks, states, started, model, note=""):
    by = collections.Counter(states.get(t["id"], {}).get("status", "not-started") for t in tasks)
    per_mod: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for t in tasks:
        per_mod[t["module"]][states.get(t["id"], {}).get("status", "not-started")] += 1
    done = by.get("merged", 0) + by.get("drafted", 0)
    lines = ["# L4 build progress", "",
             f"Updated {dt.datetime.now().isoformat(timespec='seconds')} | model {model} | started {started}",
             note, "",
             f"Tasks: {len(tasks)} | finished {done} | " + " | ".join(f"{k} {v}" for k, v in sorted(by.items())),
             "", "Needs a person (tried the maximum times and not finished):", ""]
    stuck = [t["id"] for t in tasks if states.get(t["id"], {}).get("status") in ("blocked", "partial")
             and states[t["id"]].get("attempts", 0) >= 2]
    lines += [f"- {x}" for x in stuck[:200]] or ["- none"]
    lines += ["", "| Module | merged | drafted | partial | blocked | not-started |", "|---|---:|---:|---:|---:|---:|"]
    for m, c in sorted(per_mod.items()):
        lines.append(f"| {m} | {c['merged']} | {c['drafted']} | {c['partial']} | {c['blocked']} | {c['not-started']} |")
    co.atomic_write(PROGRESS, "\n".join(lines) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run the L4 build backlog unattended.")
    ap.add_argument("--model", required=True)
    ap.add_argument("--agent", required=True)
    ap.add_argument("--module")
    ap.add_argument("--pillar")
    ap.add_argument("--batch", type=int, default=5, help="tasks per batch")
    ap.add_argument("--max-attempts", type=int, default=2)
    ap.add_argument("--max-bad-batches", type=int, default=3)
    ap.add_argument("--base", default="http://localhost:1234/v1")
    ap.add_argument("--context", type=int, default=32768)
    ap.add_argument("--max-tokens", type=int, default=6000)
    ap.add_argument("--timeout", type=int, default=1500)
    ap.add_argument("--no-merge", action="store_true", help="draft only; leave the catalogs untouched")
    a = ap.parse_args(argv)
    started = dt.datetime.now().isoformat(timespec="seconds")
    bad = 0
    while True:
        tasks = co.load_tasks()
        states = co.all_states()
        if STOP.exists():
            write_progress(tasks, states, started, a.model, "Stopped: stop file present.")
            print("stop file found; stopping")
            return 0
        todo = co.pick_tasks(tasks, states, "draft", a.module, a.pillar, False, max_attempts=a.max_attempts)
        if not todo:
            write_progress(tasks, states, started, a.model, "Finished: nothing left to do.")
            print("nothing left to do")
            return 0
        try:
            models = loaded_models(a.base)
        except OSError as exc:
            write_progress(tasks, states, started, a.model, f"Stopped: LM Studio not answering ({exc}).")
            print(f"LM Studio not answering: {exc}")
            return 3
        if models != [a.model]:
            write_progress(tasks, states, started, a.model, f"Stopped: loaded models are {models}.")
            print(f"expected only {a.model} loaded, found {models}; stopping so nothing else is loaded or unloaded")
            return 3
        before = sum(1 for t in tasks if states.get(t["id"], {}).get("status") in co.DONE)
        cmd = [sys.executable, str(HERE / "run_l4_task.py"), "--agent", a.agent, "--limit", str(a.batch),
               "--model", a.model, "--base", a.base, "--think", "--context", str(a.context),
               "--max-tokens", str(a.max_tokens), "--timeout", str(a.timeout),
               "--max-attempts", str(a.max_attempts)]
        if not a.no_merge:
            cmd.append("--merge")
        if a.module:
            cmd += ["--module", a.module]
        if a.pillar:
            cmd += ["--pillar", a.pillar]
        t0 = time.time()
        proc = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
        states = co.all_states()
        after = sum(1 for t in tasks if states.get(t["id"], {}).get("status") in co.DONE)
        print(f"{dt.datetime.now():%H:%M:%S} batch of {a.batch}: finished {after - before}, "
              f"{time.time() - t0:.0f}s, exit {proc.returncode}", flush=True)
        write_progress(tasks, states, started, a.model)
        bad = 0 if after > before else bad + 1
        if bad >= a.max_bad_batches:
            write_progress(tasks, states, started, a.model,
                           f"Stopped: {bad} batches in a row finished nothing. Last output: "
                           f"{(proc.stdout + proc.stderr)[-300:]!r}")
            print("no progress; stopping")
            return 3


if __name__ == "__main__":
    sys.exit(main())
