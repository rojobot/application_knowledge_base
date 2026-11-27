# Phase 2 (A+B): Hardening, Answers and Facts Backend: Design

Status: draft for review. Date: 2026-10-07. Builds on Phase 1 (`server/` package, merged to `main`).
The web editor (Phase 2 C) is a separate spec and plan that follows this one.

## 1. Goal

Make the server safe to accept edits, then move answers and facts out of Excel and YAML into the database, with the existing generator pipeline still working off exports. After this phase a user can, through the API only: save and review answers with conflict detection, see live Stale status, and (if they own the fact's module) confirm facts.

## 2. Decisions already made

| Decision | Choice |
|---|---|
| Split | Plan covers hardening (A) + data/collected/answers/facts backend (B); web editor is next |
| Fact authority | Admins, plus editors **assigned to the fact's owner** (e.g. GL, HR) |
| Facts store | **DB is the source**; YAML is a one-time import plus an export so the generator keeps working |
| Answers store | DB source of truth (decided in Phase 1); Excel is import/export |
| Stack | Unchanged: FastAPI, SQLAlchemy, Alembic, Postgres (SQLite in tests) |

## 3. Scope

In: sessions table and revocation, CSRF defence, atomic audit, login throttling, user activate/deactivate/role-change API, DB role check, facts and answers tables and APIs, live Stale status, owner assignments, `reads_facts` on questions, CLI import/export for facts and answers, parity tests against the generator.

Out (later plans): the web UI; catalog-sync speedups, background sync job and retiring processes that vanish from catalogs; rendering questionnaires or context packs from the DB; the consolidated Finance/Procurement questionnaire workbook (still read only by the old pipeline); Entra ID sign-in; AI-agent answer collection endpoints.

## 4. Hardening (A)

### 4.1 Revocable sessions
- New table `sessions(id, user_id, created_at, expires_at, revoked_at)`. `id` is `secrets.token_urlsafe(32)`.
- The cookie still carries a signed token (itsdangerous), but its payload is `{"sid": <id>}`. A request is authenticated only if the row exists, `revoked_at` is null, `expires_at` is in the future, and the user is active. Role and `active` are still re-read from `users` on every request.
- Login inserts a row (lifetime `session_max_age`, 8 h). Logout revokes the caller's row (and is audited). Deactivating a user revokes all of that user's sessions. Expired rows are purged opportunistically at login.

### 4.2 CSRF
- Session cookie becomes `SameSite=Strict` (still `HttpOnly`; `Secure` from settings).
- HTTP middleware for every method other than GET/HEAD/OPTIONS: reject with 403 `{"detail":"cross-site request rejected"}` if `Sec-Fetch-Site` is `cross-site`, or if an `Origin` header is present and is neither the request's own origin nor in `Settings.allowed_origins` (list, default empty). A missing `Origin` is allowed because cross-site browser requests always carry one; this keeps curl and tests working. This also covers login CSRF.
- State-changing routes remain JSON-only; no state change on GET.

### 4.3 Atomic audit
- `audit.record(db, actor, action, detail="", *, commit=True)`. New code in this phase passes `commit=False` and commits once, so the change and its audit row are one transaction. The existing `user_created` audit is moved to this pattern.

### 4.4 Login throttling
- New table `login_attempts(id, username, at, success)`; usernames compared lower-cased. Failures counted since the later of the last success and `now - login_window_seconds` (default 900). At `login_max_failures` (default 5) login returns 429 with `Retry-After` and does not verify the password. Unknown usernames are counted the same way, so the response never reveals whether an account exists. Per-IP limiting stays a reverse-proxy job.

### 4.5 User management
- `PATCH /api/users/{username}` (admin) with `{active?, role?}`. Refuses (409) to deactivate or demote the last active admin. Deactivation revokes sessions.

### 4.6 Schema
- Migration `0002` adds a CHECK constraint on `users.role` (`viewer`, `editor`, `admin`) using batch mode so it also runs on SQLite.

## 5. Data model (B)

All new tables are in migration `0002`.

- `facts(key pk, label, owner, type, status, value JSON, source, note, confirmed_by, confirmed_date)`. `key` matches `[a-z0-9_]+`; `type` in `list|text|yesno|number`; `status` in `Draft|Confirmed|Retired`; a `list` value must be a JSON list. Same rules as `local/generator/facts.py`.
- `fact_versions(id, fact_key fk, v, hash, value JSON, confirmed_by, date)`, unique `(fact_key, v)`. `hash` is the generator's `vhash` (sha1 of normalised value, first 8 hex chars).
- `fact_owner_assignments(user_id fk, owner)`, primary key `(user_id, owner)`.
- `questions` gains `reads_facts JSON` and `confirms_facts JSON` (default `[]`). Catalog sync fills `reads_facts` from the `{{fact:key}}` placeholders in the question text (using the generator's `PLACEHOLDER` pattern) and `confirms_facts` from the question's `confirms_facts` list.
- `answers(question_id pk fk, answer, evidence, respondent, interview_date date, answer_source, agrees_with_facts, disagreement_detail, carry_into_oracle, fact_versions_used, facts_shown_stamp, superseded_answer, version int, updated_by, updated_at)`. A row exists only after the first save; no row means Unanswered at version 0. **Answer Status is never stored**; it is computed.
- `answer_history(id, question_id, version, changed_by, changed_at, changes JSON)` holds `{field: [old, new]}`, append-only.

## 6. Behaviour

### 6.1 Answer validation
Same rules as `local/viewer/server.py` `save_answer`:
- Writable fields (name: max length): Answer 50000; Evidence / Interview Notes 50000; Respondent 500; Interview Date 10; Answer Source 100; Agrees with Fact(s)? 20; Disagreement Detail 50000; Carry into Oracle? 40; Re-stamp? 3. Anything else is rejected ("Unsupported answer fields").
- Enums (empty string clears): Answer Source `BA | AI-assisted (BA reviewed) | AI-conducted (respondent confirmed)`; Agrees with Fact(s)? `Yes | No | Partly | n/a`; Carry into Oracle? `Yes - as is | Yes - changed | No - interim only | Undecided`; Re-stamp? `Yes`.
- Interview Date must be `YYYY-MM-DD` and is stored as a real date.
- The constants live in one module (`server/services/answer_rules.py`) and a test asserts they equal the viewer's and the generator's lists, so they cannot drift.

### 6.2 Optimistic locking
`PUT /api/answers/{qid}` carries `expected_version` (0 for a first save). A mismatch returns 409 with the current version. A successful save increments `version`, writes an `answer_history` row and an audit row, all in one transaction.

### 6.3 Status and staleness (computed on read)
- Unanswered if the answer text is empty; else Stale if any stale reason exists; else Captured.
- A question with no `reads_facts` can never be Stale.
- Fact stamp: `key@<label>#<hash8>` joined by `; `, where label is `vN` only if the fact is Confirmed and its last confirmed hash equals the current value's hash, otherwise `draft`.
- Stale reasons come from comparing `fact_versions_used` with each fact's latest confirmed version, with the same text as the generator. A key with no confirmed version is never stale; an unreadable stamp yields "unreadable stamp '...'".
- First save of a non-empty answer on a fact-reading question with empty `fact_versions_used` sets it to the current stamp. Saving `Re-stamp?` = `Yes` sets it to the current stamp immediately; the flag itself is never stored.
- The server reuses the generator's `vhash` and `PLACEHOLDER` (loaded by file path under a unique module name, not by putting `local/generator/` on `sys.path`) and reimplements stamp, stale-reason and display logic as pure functions over DB rows.

### 6.4 Facts
- Anyone signed in may read facts and their versions.
- Create: admin only.
- Edit value/label/source/note, confirm, retire: admin, or an editor with a `fact_owner_assignments` row for the fact's `owner`.
- Editing the value of a Confirmed fact sets it back to Draft; the last confirmed version stays authoritative for the business edition until the fact is confirmed again. Draft edits never make answers Stale.
- Confirm: if the current value's hash differs from the last version's hash (or there is none), append version `v+1` with `confirmed_by` = the acting user and today's date; if it is identical, no version is created (so confirming an unchanged value does not make answers Stale). Retired facts cannot be confirmed.
- Owner assignments are managed by admins.

## 7. API (all under `/api`, JSON)

| Route | Who | Notes |
|---|---|---|
| `PATCH /users/{username}` | admin | `{active?, role?}`, last-admin guard |
| `PUT /users/{username}/fact-owners` | admin | `{owners: [..]}` replaces the set |
| `GET /facts`, `GET /facts/{key}` | any user | with versions and computed label |
| `POST /facts` | admin | create (Draft) |
| `PUT /facts/{key}` | admin / owner-editor | edit; see 6.4 |
| `POST /facts/{key}/confirm`, `POST /facts/{key}/retire` | admin / owner-editor | |
| `GET /answers?module=<prefix>` | any user | each row has computed `status`, `stale_reason` |
| `GET /answers/{qid}` | any user | row plus `history` summary |
| `PUT /answers/{qid}` | editor, admin | `{updates, expected_version}` |

Errors: 400 validation, 401, 403, 404, 409 (version conflict, last admin), 422 (schema), 429 (throttle).

## 8. CLI (bridge to the existing pipeline)

- `import-facts [--facts PATH] [--state PATH]`: loads `data/collected/facts/shared_facts.yaml` and `data/collected/facts/.fact_state.json`; validates; a Confirmed fact with no state version gets `v1` (date = `confirmed_date`, else today). Idempotent; never overwrites existing DB facts without `--overwrite`.
- `import-answers [--dir answers] [--overwrite]`: reads each `<PREFIX>_answers.xlsx` with the generator's `_read_existing`, creates answers (version 1, `updated_by` = `import`) for rows with any input value, copies the three pipeline columns as-is, reports questions not in the DB.
- `export-facts [--out PATH] [--force]`: writes YAML and state compatible with `local/generator/facts.py`. Refuses to overwrite an existing file without `--force` and always backs it up under a `.backup/` folder first.
- `export-answers [--dir answers]`: backs up each workbook, then writes the DB's input columns into rows matched by Question ID (Interview Date as a real date cell), leaving every other sheet and column alone; reports workbooks or rows it could not match. After `export-facts` and `export-answers`, `run_discovery.py` works unchanged with the DB as the source.

## 9. Testing

- **Parity with the generator** (ported from `tests/test_discovery.py`): editing a Draft fact does not make answers Stale; confirming the same value does not; confirming a changed value makes exactly the dependent answers Stale with a reason containing `business_units confirmed as v2`; re-stamp clears Stale; rows without placeholders are never Stale; hash and stamp outputs equal the generator's for the same facts.
- **Validation parity**: constants equal `local/viewer/server.py` and `local/generator/answers.py` values; tests mirror `local/tests/test_viewer_answers.py` cases (bad enum, bad date, unknown question, pipeline field rejected).
- **Locking**: two writers with the same `expected_version`, second gets 409; history and audit rows written atomically (a forced failure leaves neither).
- **Authorization matrix** test for every new route and role, including owner-editor allowed vs not allowed, plus an every-`/api`-route-requires-sign-in guard that already exists.
- **Hardening**: revoked and expired sessions rejected; deactivation revokes; cross-site `Origin` and `Sec-Fetch-Site` rejected on POST/PUT/PATCH, same-origin and absent `Origin` accepted; 5 failures then 429 with `Retry-After`, success resets; last-admin guard.
- **Import/export round trip**: temp copy of a real answers workbook and facts YAML, import then export, compare input columns and fact values; migration test upgrades 0001 to 0002 on SQLite and checks no drift via `compare_metadata`.
- **Real Postgres (POC target):** tests default to in-memory SQLite for speed, but the suite also runs against the compose Postgres when `ERP_TEST_DATABASE_URL` is set (for example `postgresql+psycopg://erp:devpass@127.0.0.1:5432/erp_test`, a throwaway database the tests create and drop). The conftest builds the schema from the Alembic migrations in that mode, not `create_all`, so migration 0002 is exercised on Postgres. Behaviour that SQLite hides (column length limits, CHECK constraints, timezone-aware timestamps, unique-violation errors) gets at least one Postgres-only test each. The Phase 2 plan includes a compose override that publishes the db port on 127.0.0.1 only for this purpose.
- Full run stays green: `python -m pytest tests/server_api tests/test_viewer_answers.py tests/test_viewer_module_sort.py` (SQLite), and the `tests/server_api` suite again with `ERP_TEST_DATABASE_URL` set (Postgres).

## 10. Risks and notes

- Answer data on disk is almost empty (1 answer in 83 workbooks, 38 facts: 37 Draft, 1 Confirmed), so import risk is low; the real risk is **round-trip fidelity** of the export into workbooks the old pipeline rewrites.
- Facts are no longer hand-edited after cutover. Until the generator is ported, anyone who edits `shared_facts.yaml` directly will have it overwritten by the next `export-facts --force`; the CLI warns and backs up.
- The consolidated questionnaire workbook still feeds the old pipeline only; its typed answers are not imported in this phase (check it for typed answers before cutover).
- CSRF relies on `SameSite=Strict` plus the Origin / Sec-Fetch-Site check, with no token. Revisit if the app is ever served from a shared parent domain with other apps.
- Stale status is computed per request per row; fine at current volume (about 1,700 questions), and module-level listing loads facts once.
