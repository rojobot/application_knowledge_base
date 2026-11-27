# Server Migration Overview (REX to a multi-user server)

Status: draft for review. Date: 2026-10-07. Summarizes the approved design (`C:\Users\ronjo\.claude\plans\migrating-the-app-to-rosy-willow.md`) and the two plans in this folder, and adds what the REX viewer has gained since, so the migration covers it.

## 1. What is being migrated

From: a flat-file, single-user toolkit. Catalogs and questionnaires in YAML, answers in `data/collected/answers/<PREFIX>_answers.xlsx`, facts in `data/collected/facts/shared_facts.yaml`, and the local REX viewer (`local/viewer/server.py`, no login, bound to 127.0.0.1).

To: a shared server with a database, sign-in and roles, where users add documents and answers and (later) chat with the business-process knowledge. The data is privileged and confidential.

## 2. Decisions on record

| Topic | Decision |
|---|---|
| Stack | FastAPI, SQLAlchemy, Alembic, Postgres (pgvector for RAG later); SQLite in tests; containerised |
| Source of truth | The database. Excel and YAML become exports plus one-time import |
| Catalog and questionnaire YAML | Stay in git as authoring source; a sync command loads them into the database. Question IDs are frozen |
| Roles | `viewer < editor < admin`; fact authority: admins, plus editors assigned to the fact's owner |
| Auth | Local accounts first (argon2, revocable sessions); Entra ID later |
| Hosting and LLM vendor | **Undecided.** Everything external sits behind adapters; the default LLM adapter is disabled |
| Generator | `local/generator/` is not modified; the pipeline keeps working from exports |

## 3. Phases

| Phase | Content | Status |
|---|---|---|
| 1. Foundation | Server skeleton, DB and migrations, auth and roles, catalog sync, Dockerfile, CI | Planned: [server foundation plan](../plans/2026-10-07-server-foundation.md). Design says merged to `main` |
| 2A. Hardening | Revocable sessions, CSRF defence, atomic audit, login throttling, user management, role CHECK | Planned: [hardening plan](../plans/2026-10-07-hardening-answers-facts.md), [design](2026-10-07-answers-facts-backend-design.md) |
| 2B. Answers and facts backend | Facts and answers in the DB with version conflict detection, live Stale status, CLI import and export | Same plan and design |
| 2C. Web editor | Answer editor UI in the viewer | Separate spec, follows 2A and 2B |
| 3. Documents and RAG | Upload, text extraction, chunking, embeddings, search | Not started |
| 4. Chat | LLM adapter, retrieval, citations, conversation history | Not started |
| 5. Output formats | Registry that wraps the existing generators (BPMN, ArchiMate, Visio, fit-gap) | Not started |
| 6. Hardening and deployment | Backups, deployment docs (Azure or on-prem), security and load review | Not started |

## 4. Cutover for existing data

1. `import-facts`: loads `data/collected/facts/shared_facts.yaml` and its state file (38 facts: 37 Draft, 1 Confirmed). Idempotent.
2. `import-answers`: reads each answers workbook. Only 1 answer exists across 83 workbooks, so import risk is low.
3. After cutover, `export-facts` and `export-answers` regenerate the files so `run_discovery.py` works unchanged. Exports back up first and refuse to overwrite without `--force`.
4. Anyone who hand-edits `shared_facts.yaml` after cutover will have it overwritten by the next `export-facts --force`.

The real risk is round-trip fidelity of the export into workbooks the old pipeline rewrites; a parity test covers it.

## 5. REX features added after the design (not yet covered by the plans)

These live in the local viewer today and need a home in the server. Proposed handling, to confirm:

| REX feature today | Where it is stored today | Proposed in the server |
|---|---|---|
| Scope flags at module, area, process and step level (`in_scope`, `steps_out`) | `local/viewer/process_flags.yaml` | Table keyed by process or step ID; editing needs `editor` or `admin`; each change audited. The viewer's `--admin` becomes the `admin` role |
| In scope only filter and HCM scope set from the SKU list | Same file | One-time import of the flags file, then DB |
| Uploads inbox and custom process versions | `data/uploaded/inbox/` plus `.meta.json` files | Documents table (owner, class, process link, label) and the FileStore adapter; this is the Phase 3 upload path. Custom versions stay separate from the original process |
| Planned applications (Octave EAM, UKG, Dynamics 365, POSSE) | `local/viewer/pillars.yaml` | Stay in git as authoring source, loaded by catalog sync |
| About page, REX branding, resizable panel | `local/viewer/static/` | Static pages kept as is |

The AI backlog ([AI_BACKLOG.md](../../../AI_BACKLOG.md)) builds on this server: items 1 to 11, including cross-application segregation of duties, need the document store, the database and the adapters.

## 6. Open items

- Hosting (Azure or on-prem) and approval of an LLM and embedding vendor. No data leaves the tenant until one is approved.
- Entra ID sign-in.
- Whether HR and payroll need per-module access.
- Initial document corpus beyond the 173 Oracle PDFs.
- Who owns the server (IT Security, Cloud Administrator) and the backup and retention rules.
- Whether the viewer's `--admin` mode stays as a local fallback or is retired at cutover.
- Per-user audit: the local viewer has no login, so past scope changes have no recorded author.
