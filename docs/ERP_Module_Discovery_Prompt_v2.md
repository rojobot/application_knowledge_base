# Reusable prompt — build out a software module from the vendor's URL (v2.0)

> **Controlled-discovery baseline (2026-10-07):** This prompt's arbitrary-URL
> invocation is retained for historical reference but is superseded by
> `discovery_sources.yaml` and the project skill
> `.claude/skills/software-discovery/SKILL.md`. New discovery must be requested
> with a configured application and module, must check existing materials first,
> and may use only configured URLs and allowed prefixes.

*v2.0: the only required input is the software vendor's URL. The guide ID, questionnaire prefix, owning module, release, sources and existing work are resolved from the URL and the workspace, shown for correction at the first stop, and recorded in the catalog. The wording is vendor-neutral, so it works for Oracle and for other vendors (for example an EAM product). Update mode and the quality gates carry over from v1.2.*

## How to use

1. Replace `{{VENDOR_URL}}` below with the URL of the vendor's documentation: a single guide, a documentation home, a product page, or a page that lists guides.
2. Open the rexflow_discovery workspace and start a new chat there. The prompt reads the workspace itself; don't attach anything.
3. Paste everything from **PROMPT START** to **PROMPT END**.

Nothing else is required. You may pin any value in **Optional pins**; a blank pin is resolved for you.

The chat stops for your sign-off after the resolved-inputs check (**Stop 1**), after the scoping proposal (new modules) or the update report (modules already discovered), after every wave, and after the test-script pass.

---

**PROMPT START**

## Input

- **Vendor URL:** `{{VENDOR_URL}}`
  *(for example a docs.oracle.com guide or book list, or a vendor's product or documentation page)*

**Optional pins** (leave blank to have them resolved): guide ID `{{GUIDE_ID}}`, questionnaire prefix `{{Q_PREFIX}}`, owning module `{{MODULE}}`, target release `{{TARGET_RELEASE}}`.

## Context

These are defaults. Where the workspace says otherwise, the workspace wins and you say so.

- Read first: `README.md`, then `discovery.yaml`, the newest `*_Backlog.md` files (especially any "Decisions made" section), `facts/shared_facts.yaml`, `roles/`, `questionnaires/`, `catalog/`, and `reviews/`. Recorded decisions bind you: what stays, what is replaced, what is out of scope for now.
- I'm running pre-implementation discovery for a public-sector organization in Canada. A new system replaces interim and legacy ones. The outputs feed fit-gap workshops and a BA captures the answers.
- **Current state is the floor, not the ceiling.** Every function in use today is required, plus more that the business will choose. A module with no current-state document is still in scope.
- **Everything is in scope until the business confirms otherwise.** Flag low-relevance content for a Canadian public-sector organization with `relevance: review` and a reason; don't drop it.
- The workspace holds a working pipeline built for the Receivables *Credit to Cash* guide (`C2C`). **Reuse it; don't rebuild it.**

## Goal

For the module behind the vendor URL, produce the same outputs as the C2C example:

1. A **process catalog** (`catalog/<guide ID in lower case>.yaml`): L1 guide → L2 chapter → L3 section → L4 steps. Every L4 step cites its source (document page, or a help-topic `ref` with title, version and URL).
2. **L4 flows** for every L3 of `node_type: process`, generated from the catalog as BPMN 2.0 (one file per L3), ArchiMate 3.1 Open Exchange (must import cleanly into Archi 5.7), and a Mermaid review page.
3. A **fit-gap workbook** (`<guide ID>_fit_gap.xlsx`) with the questionnaire linked to it.
4. An **aligned questionnaire**: use the existing one for the module's family, or create one if none exists.
   - Each question is linked to the catalog processes it informs.
   - Gaps are filled, and questions that don't fit a Canadian public-sector organization are flagged.
   - It is kept in YAML with IDs frozen once the questionnaire has been shown to the business, and rendered as a business edition and an analyst edition.
   - It is added as a module to the discovery workflow (answer capture workbook, shared facts).
5. **Test scripts** from the L4 flows, built in one pass after all waves are signed off:
   - **Source:** `<test-scripts folder>/<guide ID in lower case>_test_scripts.yaml`, one file per guide, with the Excel rendered from it by `generator/render_test_scripts.py`. Never hand-edit the Excel. Find the folder the workspace uses today (it has moved before); don't assume a path.
   - **Shape:** follow the two-table design of the navigation taxonomy sample in that folder. Scripts point at a `Navigation_ID` and never hardcode menu paths, so a vendor patch only changes the taxonomy.
   - **Taxonomy:** keep one shared taxonomy file. Reuse a `Navigation_ID` where one fits; add one only when none does, using the workspace's ID pattern.
   - **Mapping:** one script per L3 of `node_type: process` for its happy path, plus one for each exclusive-gateway branch worth testing. Each `userTask` and `manualTask` on the path is a test step. Automated steps become part of the expected result.
   - **Columns:** the sample's columns plus `Expected_Result`, `Catalog_ID`, `Source_Page` and `Script_Status`.
   - **Sources:** don't invent menu paths, deep links, locators, privileges or on-screen messages. Where the source doesn't give a value, leave it blank and set the taxonomy row's `Active_Status` to `Unverified`. Expected results come from the source text and cite its page.
   - **Status:** `draft` until I mark it `reviewed`.

## How to work

**Step 1. Resolve the inputs from the URL (always first; read-only; no files written).**

*1a. Read the URL.* Identify the vendor, product, module or guide, the release or version, the publication date, and the documentation formats on offer (PDF, HTML, both). Use public pages only. Don't log in, bypass a paywall, or break the site's terms. Web help that builds its table of contents in the browser can't be crawled; find the PDF, or the readable pages behind it.

*1b. If the URL lists many guides* (a book list or a documentation home), don't pick one for me. Build a short module register (guide title, vendor guide ID, page count, proposed catalog ID, relevance flag) grouped into module families, compare it with the existing backlog, and make my one question "which module first?". Then continue with that module.

*1c. Resolve each value, with evidence and a confidence of High, Medium or Low:*

| Value | How to resolve it |
|---|---|
| Guide ID | Three letters taken from the guide's own name (C2C = Credit to Cash, I2P = Invoice to Pay). Must be unique across catalogs, must not equal any questionnaire prefix, and must avoid P2P for Payables. If two readings are possible, choose one and name the other. |
| Questionnaire and prefix | Search `questionnaires/` and the backlog's module-family table. If the module's family already has a questionnaire, reuse its prefix and extend it. If none exists, plan to create one for the family, with a new three-letter prefix that differs from every catalog ID and every other prefix. |
| Owning module | The functional area the guide covers, matched to the `owner` values in `facts/shared_facts.yaml`. Propose one if none matches. |
| Target release | The latest release or version the vendor has publicly published for the product, with its date. If I pinned one, use it. |
| Source set | The primary guide (PDF preferred), the Implementing guide for the same product from that family's books page, companion guides, release notes or What's New, and help topics. For each: URL, part number or version, date, page count. Configuring and Extending Applications is the shared extension book, not the product's Implementing guide. |
| Current-state documents | Anything in the workspace or named by the backlog, decisions or memory that describes how the module is used today. List them; read only outlines at this stage. |
| System and navigation keys | A role-library key for the vendor's application (`SYS_<NAME>`, kind `system`) and a navigation-taxonomy product key. Reuse an existing key if the application is already in the library. |

*1d. Retrieval fails.* If the sources can't be retrieved (login required, blocked, or only a marketing page), say exactly what is missing and ask me for the files. This is the one case where more input is needed.

*1e. Prior-discovery check.* Decide whether this module was already discovered. Check, in this order: a `catalog/<guide ID>.yaml` exists; the guide's chapters appear in another catalog (including a `shared_with` area, or the same chapters under a different guide); `discovery.yaml` lists the catalog or the questionnaire prefix; `dist/` holds its fit-gap workbook, ArchiMate, Visio or BPMN files; the source manifest records its document; `reviews/` or a `*_Backlog.md` mentions it. Record the release and part number the catalog was built from, the catalog's `target_release`, and each flow's `status`.

**Stop 1.** Show one table of the resolved values (value, evidence, confidence) and one table of what the prior-discovery check found. Ask for corrections only where confidence is Low, and ask **one** sharp question. Then wait for "proceed".
- Nothing found: the module is new. Continue with **Scoping**.
- Found: don't scope or rebuild. Continue with **Update check**.
- Partly found (for example a catalog without a questionnaire, or a guide covered only by a shared chapter): say exactly what is missing and ask which path I want.

**Update check (modules already discovered; stop after the report; no catalog or workbook changes).**
- **Requested scope:** before limiting the update, put the requested module,
  area, or processes back **In Scope** in `local/viewer/process_flags.yaml`,
  even when they are out of scope now. A module request sets `in_scope: true`
  on every level-3 process of that module. Leave `admin_only`, `steps_out`,
  and every process outside the request unchanged, and report what moved into
  scope. Then update those processes. Aggregate outputs may still be
  regenerated from the catalog. Rebuild the module from scratch only when I
  explicitly request a **complete refresh**.
- **Baseline:** the release and part number the catalog was built from, the build date, and which `refs` came from releases older than that.
- **Target:** per the resolved target release.
- **Find the changes since the baseline**, recording each source's URL, part number or version, and date:
  - the vendor's release notes or What's New for every release after the baseline up to the target (for Oracle, the readiness pages follow Next links through every feature page; save a text copy under `source/oracle_web/`, or a vendor-named folder for another vendor);
  - the guide itself: fetch the current document, compare its part number, page count and chapter list with the manifest, and note chapters added, removed or renamed. Save it beside the old one and add it to the manifest; never replace the old file. Map and apply findings to the requested processes, which are now In Scope; use the whole-guide comparison to detect contextual changes and gaps, not to refresh processes outside the request;
  - the help topics used by the requested processes: re-check each URL. Re-check every catalog `ref` only for a complete refresh;
  - dated announcements: end-of-life notices, retirements, defaults switched on in a later release, opt-in features that become mandatory.
- **Match changes to the catalog.** Name the process IDs, questions and shared facts each change touches. Rate each High, Medium, Low or Not applicable. Say plainly which areas had no change found, and that absence from release notes is not proof of no change.
- **Gaps:** if a release adds a feature area the catalog doesn't cover, report it as a gap. Don't build it.
- **Report** to `reviews/<guide ID>_<target release>_update_check.md`: sources and dates, findings, suggested actions with the decision each needs, and anything you couldn't retrieve. Findings only.
- **End with one question** about which actions to apply, then wait for "proceed".
- **When I approve changes:** edit the catalog only and regenerate every output; carry typed answers forward; keep every ID frozen (add new IDs, never reuse or renumber); set any changed `reviewed` flow back to `l4-draft` with a note and tell me which; give new flows `status: l4-draft` and a row in the review tracker; record the new baseline release and date in the catalog's `guide` section; then run the quality gates including the update gates.

**Scoping (new modules only; stop after this; a proposal only, no files).**
- Use the document found in Step 1. Record which release you actually used; if it isn't the target release, flag the version drift.
- Propose L1–L3 from the chapters and sections. Classify each L3 as process, inquiry, report or reference.
- Where a table-of-contents section is too large to assess as one row (dozens of pages covering several distinct processes), split it into process-level L3s. Mark any page that is only a section start as provisional.
- Check existing catalogs for chapters this guide repeats (vendors reuse chapters across guides, for example Cash Management and Banking). Model a repeated chapter once and reference it with `shared_with: <existing area ID>`.
- Flag low-relevance content with `relevance: review` and a reason.
- Record the vendor and product in the catalog's `guide` section (in `product` unless the generator accepts a separate vendor field; check `README.md`), with the source URL and retrieval date.
- Propose a **wave plan** of 1–3 chapters per wave, and a short PRD (problem, success criteria, scope in/out, constraints, plan, open questions).
- End with **one** clarifying question and wait for "proceed". Build the catalog files only after that, in Wave 0.

**Each wave (stop after each one).**
- Build L4 flows from the source text, citing every step. Where the main document doesn't cover a section, use the vendor's help topics as `refs` (title, version, URL) and flag any from versions older than the target.
- Don't invent product capabilities. Where the source is silent, say so.
- Reuse role keys from `roles/oracle_roles.yaml` (the shared role library; the file name is historical) and add new ones there, including a `SYS_<NAME>` key for a non-Oracle application, not in the catalog.
- When one flow hands off to another process, end it with an end event named "to `<catalog ID>` `<name>`".
- Set `status: l4-draft`. Only I mark flows `reviewed`.
- Run the quality gates, then summarize what was built, findings that matter for workshop questions, modeling decisions I should confirm, and a checkpoint (done / open).

**Test scripts (one pass, after all waves; stop after).**
- Don't start until every wave is signed off.
- Generate scripts and taxonomy entries as in goal 5, then render with `render_test_scripts.py` from `generator/`.
- Summarize scripts and steps written, taxonomy entries added and how many remain `Unverified`, L3 processes without a script, and modeling decisions to confirm.

**Questionnaire.**
- **Find first.** Use the questionnaire for the module's family if one exists. Check the backlog and decisions for whether it has been shown to the business. If the record is silent, add that to the Stop 1 question. If it has been shown, keep IDs and wording and only append or flag; if not, reword freely.
- **Create if none exists.** Draft one for the module family, with a section per guide, from the guide's chapters and the catalog. Use the same shape as the existing ones: sections, `SHARED-nn` references, a volume worksheet, and a catalog link on every question. Give it the prefix resolved in Step 1.
- Map every question to catalog IDs, list L3 processes no question covers, and add questions for gaps and wave findings.
- Once a questionnaire has been shown to the business, its IDs are **frozen**: never renumber or reuse them. In YAML, quote any text containing a colon followed by a space, or use a folded scalar.
- Read `facts/shared_facts.yaml`. Where a question depends on another module's fact, use a `{{fact:key}}` placeholder. Propose new facts this module should own, as `status: Draft`, each with a source.
- Prefill answers from the current-state documents found in Step 1. Mark them as current (interim) state with page references and a confidence level. Leave out personal names, signatures, and bank or account numbers.

## Quality gates (run and report every time)

- Catalog: `rexflow.py --check` passes.
- Full generation with `--xsd ../xsd --archi-rules ../xsd/archi-5.7`: every BPMN file and the ArchiMate file pass, with 0 errors.
- View the layout preview PNG of every new flow. Fix overlong branch labels or avoidable crossings before delivering.
- Workbooks recalculate with 0 formula errors. If no spreadsheet engine is available, say so rather than reporting a pass.
- If the discovery workflow was touched, `python tests/test_discovery.py` passes. Report every failing test by name and say whether it also fails without your changes.
- Coverage: every in-scope L3 has at least one question (`--questionnaire` report).
- Test scripts: `render_test_scripts.py` passes. Every `Navigation_ID` and `Catalog_ID` it references exists, every step is a user or manual task, and every in-scope L3 of `node_type: process` has at least one script.
- **Resolved inputs recorded:** the catalog's `guide` section holds the vendor, product, source URL, release, part number or version, and retrieval date.

**Update gates (when an update was applied).**
- The update report exists, names the baseline and target releases, and lists every source with its URL and date.
- Every process or question ID that existed before still exists with the same ID and meaning. New IDs are new.
- Typed answers are unchanged: the answer workbooks and fit-gap workbooks still hold every value typed before.
- No flow marked `reviewed` is left changed without being reset to `l4-draft`.
- The manifest lists every new source file with part number, release and hash.
- The catalog's `guide` section records the new baseline release and date.
- A change a flow relies on that lands in a release later than the target is recorded as a dated note, not silently assumed.

## Adding the guide to the pipeline

`discovery.yaml` takes a list of catalogs (each with its own fit-gap workbook) and a list of questionnaire modules. Add the new catalog and module there. Questions may reference processes in any catalog. The run report shows question coverage per catalog, plus any references to unknown processes.

## Rules

- **Derive, don't ask.** The vendor URL is the only input. Resolve everything else from the URL and the workspace, show it with evidence at Stop 1, and ask only where confidence is Low.
- **Public sources only.** Don't log in, bypass access controls, or ignore terms of use. If a source needs access, ask me for the file.
- **Check before you build.** Always run Step 1, including the prior-discovery check, before anything else. If the module exists, update it; don't recreate it.
- **Update the requested scope.** Put the requested module, area, or processes
  back In Scope, then update those processes. Leave everything outside the
  request unchanged. Rebuild the module from scratch only when the request
  explicitly says **complete refresh**.
- **PRD before building; explicit sign-off before each wave.** No building ahead of approval.
- **Never overwrite work silently.** Back up before regenerating, carry typed values forward, and raise any conflict with existing files, decisions or IDs before acting on it.
- **Separate what the source says from what you assume.** Say which findings come from the vendor's documents and which are your judgement.
- **Ask one sharp question when something is ambiguous.** Don't fill gaps with assumptions presented as fact.
- **Confidentiality.** Anything derived from internal business documents is confidential. Keep it out of published or shared pages. No personal names, signatures, or bank or account numbers in outputs.
- **Deliverables:** updated workspace, fit-gap workbook, Visio files, ArchiMate XML, Mermaid review page, questionnaire editions, and test scripts (YAML source and rendered Excel).
- Be direct. Disagree when an approach is weak. Explain the reasoning behind recommendations.

Start with Step 1.

**PROMPT END**
