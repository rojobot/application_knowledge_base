---
name: verify-discovery-change
description: Pick and run the smallest meaningful verification for a change to catalogs, generators, facts, questionnaires or sources, and report results honestly. Use before saying an ERP discovery change is done.
---

# Verify a discovery change

Choose by what changed, run it, and report the real output. A failure is reported as a failure.

| Changed | Run (from `local/generator` unless noted) |
|---|---|
| a catalog | `python rexflow.py --catalog ../../data/collected/catalog/<id>.yaml --roles ../../data/collected/roles/oracle_roles.yaml --check`, then generate with xsd and archi rules and look for `0 errors, 0 warnings`. `python local/viewer/server.py --check` also prints the Configuration & Support counts; a new matching task appears there without a catalog edit. |
| generator code or schema | `cd local && python -m pytest tests -q` |
| facts, questionnaires, answers | a scoped or full `run_discovery.py --config ...` (see `regenerate-module-outputs`); read its coverage and stale counts |
| `discovery_sources.yaml` | YAML parse, then `run_source_discovery.py ... --module <id>` without `--download`; read the `summary` |
| server code | `cd server && python -m pytest tests -q` |

## Checks beyond the command

- Frozen IDs unchanged: `git diff` the catalog and confirm no ID was renamed or removed.
- Every new L4 step has a page or ref, and every new gateway branch has a label.
- No unintended generated-file changes: `git status --short`, ignoring the known mass deletions on this branch.
- Say which outputs were not opened (diagrams, workbooks).

## Report

State what changed, which command ran, the actual result line, and anything not verified. Keep it short.
