# Software Discovery Agent: design document

*Draft 1, 2026-10-03. Supports `ERP_Module_Discovery_Prompt_v2.md`. Technology-agnostic: it specifies what the agent can do (skills), what it needs to do it (tools) and what it offers its users (features). It does not choose languages, platforms, models or products.*

## 1. Purpose

The original v2 prompt accepted an arbitrary software vendor URL. The controlled
discovery baseline now requires a configured application and module from
`discovery_sources.yaml`; only that application's allowed URLs may be checked.
Discovery compares existing materials with vendor sources before any new module
work. This agent turns that procedure into a standing capability that:

1. **Discovers** a selected application and module from its configured vendor
   sources, using the prompt's stages and sign-off stops.
2. **Tracks** every selected piece of software over time: where each stands, what has changed at the vendor, what is waiting on a decision, and what is blocked.
3. **Answers questions** about everything it has gathered, in plain language, with the sources and records behind each answer.
4. **Drafts enhancement documents** from the vendor's documentation, each tied to a business process, so a gap between what the software does and what the process needs becomes a reviewable proposal.

## 2. Scope

**In scope**
- Discovery of vendor software modules from public documentation.
- A watchlist of selected software, each with a baseline release, a status and a change history.
- Update checks against vendor release information, with impact ratings.
- Management of the work products the prompt defines: catalog, flows, workbook, questionnaire, shared facts, test scripts.
- Backlog, decision log, review tracking and stop-gate sign-offs.
- Answering questions about the gathered information: sources, catalogs, flows, questionnaires and captured answers, facts, findings, decisions, backlog, status and gate results.
- Registering and delivering the documents, links and drawings that describe how applications are integrated, so a question such as "how are these two applications integrated?" returns an explanation and the originals.
- Drafting enhancement documents, each tied to a business process in the catalog, using the vendor's documentation as the evidence, and tracking them through review.

**Out of scope (for this design)**
- Choosing technology for any component.
- Running the fit-gap workshops, capturing answers from the business, or deciding fit.
- Configuring or testing the software itself.
- Building, approving or deploying enhancements. The agent drafts the document; people decide and build.
- Anything that needs access the agent has not been granted: logged-in vendor portals, and any internal system without an approved read-only connector.

## 3. Users and roles

| Role | What they do with the agent | Authority |
|---|---|---|
| Discovery lead | Selects software for the watchlist, answers the single question at each stop, approves waves | Approves everything that builds or changes |
| Reviewer | Reads drafts, marks flows and scripts `reviewed` | Only humans set `reviewed` |
| Business analyst | Captures answers against questionnaires | Typed answers are never overwritten |
| Fact owner | Confirms shared facts in their area (for example finance, general ledger, tax) | Only the owner confirms a fact |
| Business owner | Decides scope and which `review` items are in or out | Confirms scope |
| Cloud Administrator | Administers roles; creates the agent's dedicated identity, assigns it its roles and sets up its credential arrangements, and removes the identity when the agent or a connector is retired | Controls whether the agent exists as a user of the organisation's systems and which roles it holds |
| SharePoint Owner | Grants, reviews and revokes the agent's read-only connector to the document library; confirms which libraries and folders are in bounds; answers questions about who may see an item | Controls what the agent may read from the document library |
| ADO Administrator | Grants, reviews and revokes the agent's read-only connector to Azure DevOps; confirms which projects and content types (wiki, repository files, work items, pipelines, test plans) are in bounds; answers questions about who may see an item | Controls what the agent may read from Azure DevOps |
| Application administrator (per product; provisional) | Confirms, for their product, which documents count as web-client change and report development, and reviews that list when the vendor renames or adds guides. For the first product the discovery lead does this | Confirms the extension-documentation list for their product |
| Agent | Does the work inside the limits in section 7 | Drafts only |

## 4. Principles

These come straight from the prompt's rules, and they shape every skill and tool.

1. **Configured request.** Application and module are the required inputs. Their starting URLs and allowed URL prefixes come only from `discovery_sources.yaml`; arbitrary URLs are rejected. Everything else is resolved, shown with evidence and confidence, and corrected only where confidence is Low.
2. **Stop at gates.** The agent never builds ahead of sign-off. It stops after resolution, after scoping or the update report, after each wave, and after test scripts.
3. **Cite or label.** Every statement of vendor behaviour carries a source. Anything else is marked as judgement. Where the source is silent, the agent says so and does not invent capability.
4. **Never overwrite silently.** Back up first, regenerate, carry typed values forward, and raise conflicts before acting.
5. **Frozen identifiers.** Once an ID has been used in front of the business it is never renumbered or reused.
6. **Public sources for the vendor; approved access for the organisation's own.** Vendor documentation is read from public pages only: no logins, no access-control bypass, no ignoring terms of use; if a vendor source needs access, ask for the file. The organisation's own repositories are read only through an approved, read-only connector that the repository's owner (the SharePoint Owner or the ADO Administrator) has granted, never with a person's credentials, and the source's own permissions still apply to every answer.
7. **Current state is the floor.** Everything in use today is required, plus more. Everything is in scope until the business says otherwise.
8. **Report gates honestly.** A gate that could not run is reported as not run, never as passed.
9. **Confidentiality by default.** Internal material stays out of shared outputs; names, signatures and account numbers are removed.
10. **Existing work updates the selected scope.** A request for a module, area,
    or process puts that selection back In Scope in `process_flags.yaml`, even
    when it is out of scope now. The agent then updates those processes and
    preserves everything outside the request. It rebuilds a module from scratch
    only when the discovery lead explicitly requests a complete refresh.

## 5. Skills

Skills are grouped by what the agent is doing. Each row names the skill, its inputs and outputs, and how much autonomy it has (section 7).

### 5.1 Discover

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Resolve configured request** | Resolves an application and module from `discovery_sources.yaml`, checks existing materials first, and identifies vendor, product, release, date and documentation formats from allowlisted sources. If a configured index lists many guides, builds a module register and asks which first | Application + module → source-check and resolved-inputs tables with evidence and confidence | Auto, read-only |
| **Derive identifiers** | Proposes a short guide ID, a questionnaire prefix, an owning module and system keys, checking uniqueness across every namespace | Resolved inputs, registries → proposed IDs with rationale | Auto; shown at Stop 1 |
| **Acquire sources** | Fetches the primary guide, companion guides, release notes and help topics. Also fetches the vendor's documentation on how the product can be changed without writing code: **changes made through the web client** (personalisation, configuration and other user-interface changes) and **report development** (creating and administering reports and analytics, data models and subject-area references, scheduling and delivery). Tags each source with its documentation kind, and records URL, version or part number, date, page count and a content fingerprint | Source set → stored sources with manifest | Auto for public sources |
| **Detect prior work** | Checks whether the module is already covered: a catalog, a shared chapter, a registered module, generated outputs, a recorded source, a review, a backlog entry | Workspace → found / partly found / new, with dates and releases | Auto, read-only |
| **Understand structure** | Extracts the outline, maps printed page numbers to physical pages, checks the outline against what was captured, classifies each section as process, inquiry, report or reference, and splits coarse sections | Source → structure proposal | Auto, proposal only |
| **Ingest artifacts** | Registers the materials that describe how things work and connect: documents, links and drawings (diagrams, process maps, architecture drawings, screenshots). Records title, type, location, version, date and owner role; assigns one confidentiality class; extracts searchable text and, for drawings, labels and connections where they can be read; links each artifact to the applications, modules and integrations it describes; detects duplicates and newer versions; checks links on a schedule and records those that cannot be reached | Documents, links and drawings → registered, classified, indexed artifacts | After the lead points it at the material; the lead confirms the class of anything new and internal |
| **Search evidence** | Finds passages that answer a question or support a statement, across sources, past findings, decisions and current-state documents, using keyword and meaning-based search. Returns each passage with its source, page, section, release or version and confidentiality class, and refuses to return a passage without its citation. Used by every other skill group, for example to find the right section of a long guide for a step, the catalog statements a release-note item touches, or the passage in a current-state document that answers a question | Question or evidence need → ranked passages with citations | Auto, read-only |

### 5.2 Model

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Extract process steps** | Turns source text into ordered steps with actors, decisions and hand-offs, each cited to a page or help topic; marks provisional pages; flags silence in the source | Section text → L4 steps | After sign-off |
| **Map actors** | Reuses roles from the shared library and proposes new ones with a system key for each application | Steps → role assignments | After sign-off |
| **Detect shared chapters** | Finds chapters repeated across guides and models them once, referenced from the others | Structures, catalogs → shared references | Proposal, then after sign-off |
| **Manage the catalog** | Owns the single source of truth: levels, IDs, status (`skeleton`, `l4-draft`, `reviewed`), notes, sources, relevance flags, and the guide record (vendor, product, URL, release, date) | Approved changes → updated catalog | After sign-off |
| **Link hand-offs** | Ends a flow with a named hand-off to the next process, in this or another module | Flow graph → hand-off events | After sign-off |

### 5.3 Build and verify

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Generate outputs** | Produces process diagrams (BPMN 2.0), the architecture model (ArchiMate 3.1), a review page and the fit-gap workbook from the catalog only | Catalog → artifacts | After sign-off |
| **Validate outputs** | Checks the catalog rules, notation schemas, and the importability rules of the target modelling tool | Artifacts → pass / fail with details | Auto |
| **Inspect layout** | Views each new flow as an image and judges overlong labels and avoidable crossings; fixes the catalog, not the picture | Rendered flow → fixes or accepted | Auto, then reported |
| **Run quality gates** | Runs every gate in section 8, in order, and reports each with its evidence, including gates that could not run | Everything → gate report | Auto |
| **Compare against baseline** | When a check fails, repeats it without the agent's changes to tell new failures from existing ones | Failure → "new" or "already failing" | Auto |

### 5.4 Align (questionnaires, facts, current state)

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Find or create the questionnaire** | Locates the questionnaire for the module's family, or drafts one with a section per guide, shared references, a volume worksheet and a catalog link on every question | Family, catalog → questionnaire | Draft after sign-off |
| **Localise** | Flags or rewrites questions that do not fit the jurisdiction (accounting standard, tax, privacy law, local by-laws), keeping IDs and wording where the questionnaire has been shown to the business | Questionnaire → flagged / revised | Rewording only if never shown |
| **Cover and link** | Maps every question to catalog processes, lists processes with no question, and drafts questions for gaps and wave findings | Catalog, questionnaire → coverage report | After sign-off |
| **Manage identifiers** | Assigns the next free question ID, validates before writing, and blocks renumbering once frozen | New question → ID | Auto within rules |
| **Manage shared facts** | Reads facts and owners, uses placeholders in questions, proposes new facts as `Draft` with a source, and never confirms a fact on an owner's behalf | Questions → fact references | Proposal only |
| **Intake current state** | Inventories current-state documents (outline only at first), reads them when their module starts, and prefills answers marked current with page references and a confidence level | Documents → prefill | After sign-off |
| **Redact** | Removes personal names, signatures, and bank or account numbers from anything produced | Output → cleaned output | Auto, always |

### 5.5 Track

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Maintain the watchlist** | Holds the selected software: vendor, application, module, configured URLs, baseline release, target release, status and next check. URL changes require lead approval | Selection → `discovery_sources.yaml` entry | Selection by the lead |
| **Check for updates** | Compares the baseline with later releases using release notes, the guide itself, the help topics in use and dated announcements; saves what it read; rates each change High, Medium, Low or Not applicable against the catalog and questions; reports gaps a release opens | Watchlist entry → update report | Auto, report only |
| **Apply approved updates** | After sign-off, puts the requested module, area, or processes back In Scope, edits those processes, preserves everything outside the request, regenerates outputs, keeps IDs frozen, resets any changed `reviewed` flow to `l4-draft`, and records the new baseline. Rebuilds a module from scratch only for an explicitly requested complete refresh | Approved actions → new baseline | After sign-off |
| **Track status** | Keeps each module's stage, flows by status, coverage, gate results and open decisions | Events → status record | Auto |
| **Manage the backlog** | Builds and updates the module register, grouped into families and tiers, with sizes and sequence proposals | Registers, decisions → backlog | Proposal, then after sign-off |
| **Keep the decision log** | Records each decision with date and what it changes, and applies recorded decisions to later work | Decision → log entry | Records only what the lead states |
| **Track review** | Maintains the review tracker and enforces that only a human sets `reviewed` | Review events → tracker | Auto |

### 5.6 Collaborate

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Run a stop** | Presents a stop in a fixed shape: what was found or built, findings for workshops, decisions to confirm, a checkpoint, and one question | Work state → stop summary | Auto |
| **Capture sign-off** | Records who approved what, when, and for which stage; refuses to proceed without it | Approval → record | Needs a human |
| **Prepare meetings** | Turns a module's gaps into a questionnaire or agenda for a named role (for example an application owner), with first-priority questions marked | Gaps → meeting questionnaire | After request |
| **Resume** | Restores context from the decision log, status record and backlog when work resumes | Stores → working context | Auto |
| **Answer questions** | Answers questions about the information gathered: what a guide says, what changed in a release, what was decided, what a process step is, which questions have no catalog link, where a module stands. Exact questions (counts, status, IDs, decisions) are answered from the records. Content questions are answered from retrieved passages through Search evidence. Every answer states its basis (a record, or passages with citations), the release or date it relies on, what is judgement, and what is not known. Where the source is silent or nothing is found it says so, and never fills the gap. Answers only from material the asker may see. Returns the originals it relied on (documents, links, drawings) when the asker may see them. Never changes a record while answering | Question → answer with basis, citations, release or date, stated unknowns, and the originals | Auto, read-only |
| **Explain integration** | Given two applications (or one), explains how they are integrated: mechanism, direction, frequency, data carried, owners on each side, current or planned, and the decisions that shaped it. Finds the integration record, the hand-offs between them in the process catalogs, and every ingested document, link and drawing that describes the connection, from either application's documentation or the business's own. Hands the requester the originals (links, files and drawings, shown inline where possible) with title, version, date and class, most relevant first. States what is documented, what is only inferred from process hand-offs, and what is missing (for example a feed with no drawing, or one described by only one side) | Two applications → explanation, materials list and stated gaps | Auto, read-only |

### 5.7 Propose enhancements

An enhancement is a proposed change that closes a gap between what the software does and what a business process needs: a configuration, a change made through the web client, a report, an extension, an integration, or a change to the process. Every enhancement belongs to a business process.

| Skill | What it does | In → out | Autonomy |
|---|---|---|---|
| **Tie to a process** | Requires every enhancement to name at least one catalog process (and the steps affected). Proposes the link from the gap's source (a fit-gap row, a captured answer, a finding, a question). Refuses to create an enhancement without a process. If the module has no catalog yet, says discovery must run first | Gap → process link | Auto; the lead confirms the link |
| **Find vendor options** | Searches the vendor's documentation for standard features, configuration options, extension points and interfaces that bear on the gap, including the documentation on web-client changes and on report development. Classifies each option by how the change is made: setup or configuration, web-client change, report development, extension, integration, or process change. Records any privilege, licensed option or data source the documentation says the change needs. Separates what is documented from what is not, and notes which release each applies to | Gap, process → documented options with citations | Auto, read-only |
| **Draft enhancement document** | Writes the enhancement document from a template: the process link; the business need; the current state; the vendor's standard capability, cited; the gap; the options considered (configure, change through the web client, develop a report, extend, integrate, change the process, accept the gap), each grounded in a documented mechanism and stating how the change is made; a recommendation, labelled as judgement; impacts; assumptions and unknowns; release dependencies; acceptance criteria; the evidence list | Process, gap, vendor documentation → enhancement document (draft) | After the lead's request |
| **Assess impact** | Traces what an enhancement touches: processes and steps, flows, questions, shared facts, roles, integrations, reports, test scripts, and other enhancements | Enhancement → impact list | Auto |
| **Keep enhancements current** | When an update check finds a change, re-assesses the enhancements it touches: a native feature that makes one unnecessary, a retired mechanism one depends on, a changed default. Marks the affected enhancements for review and resets any approval whose basis changed | Update findings → review items | Auto, report only; changes need sign-off |
| **Track enhancements** | Keeps the register: status, process, owner role, release dependency, approvals, and links to test scripts and integrations | Events → register | Auto |

## 6. Tools

Tools are described by what they must do and how they must fail, not by any product.

| Tool | Operations | Must |
|---|---|---|
| **Web reader** | Fetch a public page or file; follow links; record URL and time | Respect access limits and terms; fail visibly, never guess |
| **Document reader** | Extract text and outline from paged documents; map printed to physical page numbers | Preserve page references; report extraction gaps |
| **Source vault** | Store retrieved sources, internal documents and drawings, and registered links (with last-checked time); keep a manifest of version, date, fingerprint, confidentiality class and use | Never replace a stored source; add new versions beside it |
| **Workspace search** | Find and read files and records | Be read-only unless told otherwise |
| **Evidence index** | Build and refresh a searchable index over sources, findings, decisions and current-state documents; search by keyword and by meaning; filter by module, release, documentation kind and confidentiality class | Be derived and rebuildable from the sources and records, never the system of record. Keep one index per source version so releases never mix, and separate indexes by confidentiality class. Return page, section, release and version with every passage. Mark itself stale when a source or record changes. Never store results. Apply the class and the source's permissions at query time, so a result is shown only to someone who could open the item in its source |
| **Diagram reader** | Read drawings and diagrams: extract text labels, shapes and connections where possible, describe what is shown, and record how certain each reading is | Treat the original as the evidence and the reading as an aid to search; report when a drawing cannot be read |
| **Artifact presenter** | Hand a requester the original document, link or drawing with its title, type, version, date and class; show images inline where the medium allows | Check the requester's permission first; return the current version and list older ones; say when a link could not be reached; log what was delivered; hand over the original, or a link the requester opens under their own access; never fetch from a source it has no approved access to |
| **Source connector** | For each repository kind: list items, read their metadata and permissions, fetch content, detect changes, and keep stable links. One connector per repository, read-only | Run under the agent's dedicated identity (section 7) with an access grant from the repository's owner (the SharePoint Owner or the ADO Administrator), never a person's credentials; keep the source's permissions with each item; report a revoked or expired grant as "not ingested" and stop; never write to the source |
| **Template store** | Hold the organisation's controlled templates (enhancement document, questionnaire, stop summary) | Version templates; never alter a template while filling it; use the organisation's own enhancement template if one exists |
| **Document composer** | Fill a template from records and cited evidence, and render a document people can review and comment on | Cite every statement of vendor capability; mark judgement; leave unknowns visibly empty; give the document the highest confidentiality class of what it used |
| **Record store** | Read and write typed records (catalog, questionnaires, facts, backlog, decisions) | Validate before writing; back up first; show a diff; refuse writes that break frozen IDs |
| **Validators** | Catalog rules; notation schemas; target-tool importability; cross-namespace ID uniqueness (guide IDs, questionnaire prefixes, role and navigation keys) | Return named, actionable errors |
| **Generators** | Produce diagrams, models, workbooks and the review page from the catalog | Be repeatable: same catalog, same output |
| **Visual inspector** | Render and view a diagram | Return the image to the agent for judgement |
| **Calculation engine** | Recalculate workbooks and find formula errors | Say "unavailable" when absent |
| **Test runner** | Run the suites and report by name; run again against a baseline | Distinguish new from existing failures |
| **Comparer** | Diff documents, outlines, catalogs and releases | Report added, removed and renamed items |
| **Scheduler** | Trigger update checks for watchlist entries on a cadence | Never apply changes; only start a check |
| **Approval capture** | Present a stop, collect a yes or a change, store who and when | Block the next stage until approved |
| **Memory** | Persist decisions, preferences and open questions | Store facts the lead stated; mark inferences as such |
| **Redactor** | Detect names, signatures, account numbers, addresses | Scan every output before delivery |

### Assumed sources for integration material

The design does not depend on any product, but integration documentation is assumed to live in two kinds of repository. Each is read through its own source connector. Both are assumptions to confirm (open questions 14 to 18).

| Repository kind | Assumed system | What it is expected to hold | How the agent uses it |
|---|---|---|---|
| **Document library** | SharePoint | Design documents, interface specifications, process maps and architecture drawings, meeting notes; version history, owners and item permissions | Ingest documents and drawings as artifacts; keep the library's version history and permissions; return links the requester opens under their own access |
| **Work and code platform** | Azure DevOps | Wiki pages; repository files, including diagrams written as text and interface definitions; work items and their attachments; build and release pipeline definitions; test plans | Ingest wiki pages and repository files as artifacts; read work items for the history of a change; read pipeline definitions as evidence of how a connection actually runs |

**Three kinds of evidence.** The agent records an evidence type on every artifact, because they answer different questions:
- **Design evidence:** documents and drawings that say how the integration is meant to work.
- **As-built evidence:** interface definitions, code, pipeline configuration and similar material that shows how it actually runs.
- **Change evidence:** work items, release notes and decision records that show why and when it changed.

**Explain integration** states which evidence types support each statement. When design and as-built evidence disagree (for example a drawing shows a file transfer and a pipeline definition shows a programme interface), it shows both with their dates and does not choose silently.

**Working with the repositories**
- **Read-only, approved access through a dedicated identity.** An identity is provisioned for the agent (section 7). The SharePoint Owner grants it access to the document library, and the ADO Administrator grants it access to Azure DevOps. Each grant is revocable at any time; the agent records who granted it, when, and for which libraries or projects.
- **Permissions travel with the item.** Each artifact keeps a reference to the source's own permissions, and answers apply them in addition to the confidentiality class (section 7).
- **Links over copies.** The agent stores links, metadata and extracted text, and keeps a copy of the original only where the owner allows it.
- **Stay current.** Connectors detect added, changed, moved and removed items; the register follows by stable item identity, not by path, so a rename does not break a record.
- **One artifact, many locations.** The same diagram stored in both repositories is one artifact with two locations.

## 7. Autonomy and guardrails

| Level | The agent may | Examples |
|---|---|---|
| **A: act freely (read-only)** | Read, resolve, compare, check, validate, report | Resolve configured request, prior-work check, update check, gate runs, answering questions |
| **B: act after sign-off** | Write drafts inside the workspace, with backup | Waves, generated outputs, questionnaire drafts, test scripts, enhancement document drafts |
| **C: never without explicit approval** | Change frozen IDs; mark anything `reviewed`; delete or overwrite work; send anything to the business; confirm a shared fact; widen scope; change a decision; approve an enhancement; file one in a work-tracking system | |

Further guardrails: no invented capability; labelled assumptions; one question per stop; outputs scanned for sensitive content; every destructive step confirmed first; every change traceable to a request and a source.

### Confidentiality classes

Every source, artifact, passage and record belongs to exactly one class. The classes decide who may be answered from it and where it may appear.

| Class | Material | Who may see it | Rules |
|---|---|---|---|
| **1. Public vendor documents** | Vendor guides, release notes, help topics, public product pages | Anyone using the agent | May appear in shared outputs and be linked or delivered freely |
| **2. Internal business documents** | Design documents, process maps and drawings, support folders, test and migration material | Named members of the discovery team, and business staff the lead approves | Never in shared or published outputs; delivered only to permitted askers; extracted text, descriptions and summaries inherit the class |
| **3. Role-limited** | Material limited to named roles, such as finance-only material, personal data, credentials, and bank or account details | Only those roles | Redacted from every output; delivered only to the named roles; indexed only in an index that is itself access-controlled |

Rules for the classes:
1. The class is set when the item is ingested. If it is unknown, the item is treated as class 2 until the lead decides.
2. The agent may raise a class. Only a human may lower one.
3. Anything derived (a summary, extracted drawing text, an answer, a finding) takes the highest class of the material it came from.
4. An answer uses only the classes the asker may see. If relevant material exists in a class the asker cannot see, the answer says so without describing it, and names who can grant access.
5. Links and files are delivered under the same rule; a link to a class 2 or 3 item is never placed in a shared output.
6. The source system's own permissions apply in addition to the class. A requester is given an item only if both allow it, which means they could open it in the source. Permissions are checked when the question is asked, not only when the item was ingested.

### Agent identity and access

**A dedicated identity must be provisioned for the agent, with access to the files it needs, before it can read any internal repository.** The agent never works under a person's credentials.

1. **Dedicated and non-personal.** One identity for the agent (or one per connector), named so it is recognisable in logs and permission lists, and not shared with any person or other system.
2. **Access to the necessary files, and no more.** Read-only on the libraries, projects and content types that the SharePoint Owner and the ADO Administrator have put in bounds. Write access only to the agent's own working area (drafts, registers, backups) and none to the sources. No administrative rights. No access to class 3 material unless the owner of that material grants it explicitly.
3. **Created and granted by the people who control the access.** The Cloud Administrator, who administers roles, creates the identity and assigns its roles. The SharePoint Owner and the ADO Administrator each grant it access to their repositories. Each grant is recorded with who granted it, when, the scope and the expiry.
4. **An accountable owner.** One named role is accountable for the identity (open question 19).
5. **Credentials protected.** Held in a secure store; never in outputs, logs, records or examples; rotated or expired on a schedule; revoked at once if misuse is suspected.
6. **Auditable.** Every read by the identity is logged with what was read, when and for which task, and the log is available to the Cloud Administrator, the SharePoint Owner and the ADO Administrator.
7. **Reviewed and removable.** Access is reviewed on a schedule (open question 16) and removed when the agent or a connector is retired.
8. **Reading is not showing.** The identity may be able to read more than any one requester may see. What it reads is not what it may show: answers and deliveries are filtered by the requester's class and the source's permissions (rule 6 above).

## 8. Quality gates

The agent runs these every time it builds, and reports each as passed, failed or not run.

1. Catalog rules pass.
2. Every diagram and the architecture model pass notation validation, with no errors.
3. Every new flow's layout was viewed and tidied.
4. Workbooks recalculate with no formula errors (or the gate is reported as not run).
5. Existing tests pass, and any failure is classified as new or already failing.
6. Every in-scope process has at least one question.
7. Test scripts reference only IDs that exist, and every in-scope process has a script.
8. The guide record holds vendor, product, source URL, release, version and retrieval date.

**Update gates** add: the report lists every source with URL and date; every earlier ID still exists with the same meaning; typed answers are unchanged; no changed flow is left `reviewed`; the source manifest lists each new file; the new baseline is recorded; later-release dependencies are dated notes.

## 9. Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Selected
    Selected --> Resolved: resolve from URL (Stop 1)
    Resolved --> Scoped: new module, scoping proposal
    Resolved --> UpdatePending: already discovered
    Scoped --> Building: sign-off, skeleton then waves
    Building --> Built: all waves signed off
    Built --> Scripted: test-script pass signed off
    Scripted --> Reviewed: human marks reviewed
    Reviewed --> UpdatePending: update check finds changes
    Built --> UpdatePending: update check finds changes
    UpdatePending --> Building: changes approved, flows reset to draft
    UpdatePending --> Reviewed: no changes needed
```

Each arrow marked sign-off or Stop is a gate the agent cannot pass alone.

### Enhancement lifecycle

An enhancement moves through these states. Only the first two are the agent's; the rest need a person.

1. **Proposed:** a gap and a business process have been identified and linked. An enhancement cannot be proposed without the process link.
2. **Drafted:** the agent has written the document from vendor documentation, with citations, options, a labelled recommendation and stated unknowns.
3. **Reviewed:** a human reviewer has read it and marked it reviewed.
4. **Approved:** the business owner and the lead have approved it. Only humans approve.
5. **Built:** done outside the agent. The agent records it and links the test scripts.
6. **Needs review:** an update check found a change that touches the basis of the enhancement (a native feature now covers it, a mechanism it relies on was retired, a default changed). Any approval is reset.
7. **Superseded or withdrawn:** replaced by a native feature, a different option, or a decision not to proceed. Kept for the record, never deleted.

## 10. Data the agent keeps

Conceptual records only; the storage technology is open.

| Record | Key fields |
|---|---|
| **Software** | vendor, application, product, module or guide, configured source IDs, status |
| **Source** | URL, title, version or part number, release, date, page count, fingerprint, role, how it was used, and documentation kind (process guide, release information, help topic, web-client change, report development, integration, other extension) |
| **Watch entry** | software, baseline release, target release, last check, next check, cadence |
| **Catalog** | guide record, areas, processes (type, role, relevance, status, notes), steps (type, actor, source citation, next) |
| **Process scope** | process ID, In Scope flag, step exclusions, and administrator-only flag; stored in `local/viewer/process_flags.yaml`. A discovery request sets In Scope on the requested module, area, or processes before the update, and leaves everything outside the request unchanged |
| **Question** | ID, text, catalog links, analyst note, fact references, shown-to-business flag |
| **Fact** | key, owner, value, status, source |
| **Finding** | change, source, date, affected IDs, rating, suggested action, decision needed |
| **Decision** | date, statement, what it changes, who decided |
| **Gate result** | gate, outcome (passed, failed, not run), evidence, date |
| **Approval** | stage, approver, date, scope |
| **Evidence entry** (in the index) | source ID, source version or release, page, section, reference to the text span, confidentiality class, index version, time last built |
| **Artifact** | title, type (document, link, drawing, specification, screenshot), location (stored file or link), source system, evidence type (design, as-built or change), a reference to the source's permissions, version, date, owner role, confidentiality class, linked applications, modules and integrations, extracted text and drawing labels, last link check and result |
| **Integration** | the two applications, direction, mechanism (for example file transfer, programme interface, manual import, email), frequency, data carried, owner role on each side, status (current, planned, retired), supporting artifacts, linked catalog hand-offs, linked decisions, which evidence types support it (design, as-built, change), whether it is documented or only inferred, confidentiality class. It points at its artifacts and never copies them: the artifact is the evidence |
| **Enhancement** | ID (frozen once reviewed), title, business process links (catalog process IDs and the steps affected), the gap's source (fit-gap row, captured answer, finding, question), vendor evidence (citations with release), options considered (each with how the change is made: configuration, web-client change, report development, extension, integration or process change), selected option, status, owner role, approvals, release dependencies, linked test scripts and integrations, confidentiality class, version. **No enhancement exists without at least one process link** |

**The evidence index is derived data.** It can be deleted and rebuilt from the sources and records without loss. Every other record in this section is the system of record and lives outside it. Results the agent produces (catalog, questions, findings, decisions) are written to their own records, never into the index, and each cites the evidence entries it relied on.

**Identifier rules.** Guide IDs are short, flat and globally unique, and must also differ from every questionnaire prefix; vendor and product live in the guide record, not in the ID. Questionnaire prefixes differ from every guide ID and each other. Role keys name the application. Navigation keys carry a product-area code. IDs freeze at first use in front of the business.

## 11. Features

1. **Controlled start.** Request a configured application and module; get an update-first source check, resolved-inputs table and prior-work check at the first stop.
2. **Module register from a list page.** A documentation home or book list becomes a register of guides with sizes, families and a proposed order.
3. **Watchlist with baselines.** Every selected module has a recorded release and date, and a schedule for update checks.
4. **Update impact reports.** Each change is tied to the processes, questions and facts it touches, with a rating and a decision to take, and clear statements of what was and was not found.
5. **Status board.** One view per module of stage, flows by status, question coverage, gate results, open decisions and blockers; one roll-up across the watchlist.
6. **Backlog and sequence.** Tiers, families, sizes, dependencies and a proposed order, rebuilt when decisions change.
7. **Decision log that applies itself.** Recorded decisions (what stays, what is replaced, what is integrated) constrain later modules automatically.
8. **Review control.** Changing a reviewed flow resets it to draft with a note; the tracker lists what was reset.
9. **Questionnaire lifecycle.** Find or create, localise, link, cover, freeze, with editions for the business and for analysts.
10. **Current-state prefill.** Documents are inventoried first, read when needed, and prefill answers marked as current with confidence.
11. **Meeting preparation.** A gap list becomes a questionnaire for a named role, with first-priority questions marked.
12. **Honest gate reporting.** Unrun gates are shown as unrun; failing tests are classified as new or already failing.
13. **Traceability.** Every flow step, question and finding points to its source or to the decision that created it.
14. **Resume.** Work picks up where it stopped, with context restored from records.
15. **Safe by default.** Backups, validation before writes, redaction on output, and confirmation before anything destructive.
16. **Evidence search.** Find the passage in a guide, release note, current-state document, finding or decision that answers a need. Every result shows its source, page, section, release or version and confidentiality class, and results never mix releases.
17. **Ask the agent.** Ask in plain language about anything gathered, for example "Which processes does the Octave integration touch?", "What changed in the latest release for collections?", "What did we decide about Basware?", "Which questions have no catalog link?", "What do the current-state documents say about the vendor refresh?". Answers cite their records and passages, show the release or date relied on, separate what a source says from judgement, say when the source is silent, and respect confidentiality.
18. **Integration view.** For any two applications: how they are integrated (mechanism, direction, frequency, data carried, owners, status), with the originals attached: documentation, links and drawings, each showing its version, date and class. For example, "how are the maintenance system and the finance system integrated today?" returns the explanation and the materials. The answer separates what is documented from what is inferred, and lists what is missing.
19. **Artifact register.** Every document, link and drawing the agent knows about, with its class, version, owner role, linked applications and link health, searchable and deliverable to anyone permitted to see it.
20. **Enhancement documents.** From any business process or fit-gap row, the agent drafts an enhancement document grounded in the vendor's documentation. It lays out the standard capability, the gap, the documented options, a labelled recommendation, impacts, unknowns, release dependencies and acceptance criteria. Every claim of vendor capability is cited, and anything the documentation does not say is shown as unknown.
21. **Enhancement register and traceability.** For any process, list its enhancements; for any enhancement, show its processes, steps, questions, facts, integrations, test scripts and status. After each update check, the register shows which enhancements need review.
22. **Change-path guidance.** For a gap, show the documented ways the product can be changed without code: through the web client, or by developing a report. Each path is cited with its release, and shows the privileges, licensed options and data sources the documentation says it needs. A gap that a web-client change or a report can close is shown before any extension is considered.

## 12. Interaction design

- **Fixed stop shape.** What was found or built; findings for workshops; modelling decisions to confirm; checkpoint (done and open); one question.
- **Confidence tables.** Resolved values appear with evidence and a High, Medium or Low rating. Only Low items are asked about.
- **Concise corrections.** If the agent finds it was wrong, it says so once, plainly, with the effect.
- **Interruptions.** A user message arriving mid-task is addressed at once, and the work continues.
- **No hidden work.** Anything not read, not run or not verified is named in the stop summary.
- **Answer shape.** Lead with the answer, then its basis (a record, or passages with citations), the release or date relied on, and what is unknown or in conflict. A short answer is better than a padded one.
- **Materials list.** When an answer rests on documents, links or drawings, end with the list: title, type, version or date, class, and why it matters, most relevant first. Drawings are shown inline where possible; otherwise a link or file is given.

## 13. Failure modes and responses

| Failure | Response |
|---|---|
| Source cannot be retrieved (login, block, marketing page only) | Say what is missing and ask for the files |
| Application or module is not configured | Stop and request an approved configuration entry; never substitute an arbitrary URL |
| A source or redirect leaves the configured URL prefixes | Block it, record it as unavailable, and do not work around the allowlist |
| Outline is built in the browser and cannot be crawled | Look for the downloadable document or the pages behind it |
| Printed and physical page numbers differ | Compute the offset, cite printed pages, check the outline against existing citations |
| A write would corrupt a record | Validate first; restore from backup if a write was made |
| Gate cannot run (no calculation engine) | Report "not run" |
| A check fails | Re-run without the agent's changes to classify it |
| A stored path has moved | Resolve paths at run time; never assume |
| Two namespaces collide (guide ID vs questionnaire prefix) | Block and propose alternatives |
| Source is silent | Say so; do not infer capability |
| Vendor changes names or product lines | Record the former names; keep the same IDs |
| Sensitive content in a source | Redact in outputs; flag the source as confidential |
| Update check finds nothing | Report that absence from release notes is not proof of no change |
| The evidence index is stale (a source or record changed since it was built) | Say so, refresh before answering, or answer with the build date stated |
| Retrieval returns a passage from a different release than the one asked about | Drop it, or show it labelled with its release; never blend releases in one answer |
| A retrieved passage arrives without its source, page or version | Discard it; an uncited passage is not evidence |
| A question would need more than the evidence supports | State what is known, what is not, and offer to find sources; do not fill the gap |
| Sources conflict (guide, release notes, current-state document) | Show each with its date and which is newer; do not choose silently |
| A question about status, counts or IDs is answered from search | Answer it from the records instead; retrieval is for content, not for exact facts |
| The asker is not permitted to see a confidentiality class | Answer from permitted material only and say that some sources were not used, without describing them |
| Retrieval is weak (few or poorly matching passages) | Say confidence is low and show what was found |
| A registered link is dead, or needs access the requester lacks | Say so; give the last-known title, version and location; offer to find another copy; never fetch from a source it has no approved access to |
| A drawing cannot be read (image only, poor quality, unsupported format) | Deliver the original, describe only what is certain, and say it is not searchable by its content |
| An integration is documented by one side only | Report it as one-sided and list the missing documentation from the other side |
| An integration is inferred from process hand-offs and no document describes it | Label it inferred, name the hand-offs it comes from, and ask for documentation |
| Several versions of the same document or drawing exist | Return the current one and list older ones with dates |
| A newer release note contradicts an older drawing | Show both with dates and mark the drawing as possibly out of date |
| An artifact's class is higher than the asker's access | Say that relevant material exists that the asker cannot see, without describing it, and name who can grant access |
| The class of an ingested item is unknown | Treat it as class 2 until the lead decides; only a human lowers a class |
| Design and as-built evidence disagree (for example a drawing and a pipeline definition) | Show both with their dates and evidence types; say which is newer; do not choose silently |
| An item's permissions in the source changed after it was ingested | Check permissions when the question is asked; refresh the stored reference; never rely on the permissions seen at ingestion |
| The access grant for a repository is revoked or expires | Report the repository as "not ingested", answer from what is already held with its age stated, and stop refreshing it |
| An item is moved or renamed in the source | Follow it by its stable identity and update the link; do not create a second record |
| The same diagram exists in both repositories | Keep one artifact with two locations; deliver the one with the later date and list both |
| A repository holds an unsupported file type | Register it with its metadata and link, mark it "content not read", and say so in any answer that might depend on it |
| The agent's identity has not been provisioned, or lacks access to files it needs | Report the repository or folder as "not ingested", say which access is missing and who grants it (the Cloud Administrator for the identity or its roles; the SharePoint Owner or the ADO Administrator for repository access), and do not work around it |
| The agent's identity holds more access than the approved scope | Report it to the Cloud Administrator and to the SharePoint Owner or the ADO Administrator, and read only what is in bounds in the meantime |
| The agent's credentials have expired or been revoked | Stop reading from the affected repositories, answer from what is already held with its age stated, and report it |
| An enhancement is requested with no business process | Refuse to create it; propose the process from the gap's source, or ask; if the module has no catalog, say discovery must run first |
| The vendor's documentation is silent on an extension mechanism the option needs | Mark the option "not documented; confirm with the vendor" and do not recommend it as if it were supported |
| The gap is claimed but the documentation describes a native capability | Show the documented capability with its citation and recommend configuration or a process change before an extension |
| The vendor's documentation differs between releases | State the release each statement applies to; never blend releases in one option |
| An enhancement relies on a mechanism a later release retires or changes | Flag it as a dated release dependency and mark it "needs review" |
| A new release adds a native feature that covers an enhancement | Mark it "needs review" and propose superseding it, citing the release note |
| Two enhancements address the same gap or process step | Link them, show the overlap, and ask whether to merge |
| An enhancement draws on internal documents | Give the document the highest class used, and keep it out of shared outputs |
| Documentation on web-client changes or report development is thin, or sits in a different guide | Search the companion and common-feature guides; if nothing is documented, mark the path "not documented" and do not propose it as supported |
| A web-client change or report is documented for a different release than the one in use | State the release it applies to and the release in use; never blend them |
| A change path needs a privilege, licensed option or setup the documentation names | Record it as a dependency, and mark it unknown whether the organisation holds it |
| A report option names data sources that do not contain the data the process needs | Mark "data not available in the documented sources" and say an extension or integration may be needed |

## 14. Evaluation

| Measure | Target |
|---|---|
| Citation coverage: steps with a source | 100% |
| Question coverage of in-scope processes | 100%, or listed exceptions |
| Update detection: known changes found in a seeded test | Tracked over time |
| False alarms in update reports | Tracked over time |
| Unrun gates reported as passed | 0 |
| Frozen IDs changed | 0 |
| Typed answers lost on regeneration | 0 |
| Stops that asked more than one question | 0 |
| Sensitive items found in outputs | 0 |
| Retrieval recall: seeded known passages found in the top results | Tracked over time; set a floor before relying on retrieval |
| Citation integrity: passages returned without source, page and version | 0 |
| Cross-release results: passages from the wrong release returned for a question about another | 0 |
| Confidentiality leakage: internal passages appearing in shared outputs | 0 |
| Rebuild fidelity: seeded queries return the same results after the index is rebuilt from sources | 100% |
| Answer groundedness: claims in answers backed by a record or a cited passage | 100% |
| Abstention: seeded questions with no answer in the sources get "not found", not an invented answer | 100% |
| Answer accuracy on seeded questions with known answers | Tracked over time; set a floor before relying on answers |
| Currency disclosed: answers that state the release or date they rely on | 100% |
| Confidentiality respected: answers using material the asker may not see | 0 |
| Integration retrieval: seeded integration documents and drawings found for a known pair of applications | Tracked over time; set a floor before relying on it |
| Artifact delivery: delivered item is the original, the current version, and permitted for the requester | 100% |
| Link health: registered links reachable at their last check | Tracked over time; dead links reported within one check cycle |
| Drawing discoverability: seeded drawings found by a question about what they show | Tracked over time |
| Integration answers that label documented versus inferred correctly | 100% |
| Class errors: items delivered or quoted outside their class | 0 |
| Permission trimming: results shown to a requester who could not open the item in its source | 0 |
| Design versus as-built conflicts surfaced in a seeded test | Tracked over time |
| Change detection: seeded changes, moves and removals in the repositories reflected in the register within one cycle | Tracked over time |
| Items registered with a stale permission reference at query time | 0 |
| Access scope: permissions held by the agent's identity beyond the approved scope | 0 |
| Access log: reads by the agent's identity that are recorded | 100% |
| Credentials found in outputs, logs or records | 0 |
| Enhancements tied to a business process | 100% |
| Statements of vendor capability in an enhancement document that carry a citation | 100% |
| Options in enhancement documents that rely on a mechanism the vendor does not document | 0, unless marked "not documented" |
| Seeded gaps where the vendor documents a native capability: the agent recommends it before an extension | Tracked over time; set a floor before relying on it |
| Enhancements affected by a seeded release change that were marked "needs review" | Tracked over time |
| Approved enhancements whose approval was reset after their basis changed | 100% |
| Seeded products where the web-client change and report-development documentation was found and ingested | Tracked over time |
| Enhancement options that state how the change is made | 100% |
| Gaps closable by a documented web-client change or report where the agent proposed an extension first | 0 |

Each skill has acceptance tests built from known modules already discovered, so a rebuild can be compared with the existing result.

## 15. Phasing

| Phase | Adds |
|---|---|
| 1. Resolve and scope | Resolve configured request, derive identifiers, acquire sources, prior-work check, structure proposal, stop handling, decision log |
| 2. Build | Process modelling, catalog management, generation, validation, layout inspection, gates |
| 3. Align | Questionnaire find or create, localisation, coverage, facts, current-state intake and redaction |
| 4. Track | Watchlist, update checks, impact ratings, apply-updates, status board, backlog |
| 5. Extend | Test scripts, meeting preparation, batch registers from list pages, scheduling |
| 6. Know | Confidentiality classes and permissions, artifact ingestion, evidence index, Search evidence, Answer questions, Explain integration with the diagram reader and artifact presenter. Classes and permissions come first, because every other item in this phase depends on them |
| 7. Propose | Enhancement documents tied to processes, vendor-option search, impact assessment, enhancement register, and currency checks against update findings. Needs the catalog, the evidence index and the template store from earlier phases |

## 16. Open design questions

1. **Cadence.** How often should each watchlist entry be checked, and does that differ by module?
2. **Selection.** What criteria put software on the watchlist, and who may add or remove entries?
3. **Approvals.** Who may sign off each stop, and can sign-off be delegated?
4. **Concurrency.** Several people editing at once: one editor per work product at a time, or merge support?
5. **Retention.** How long are retrieved sources and old baselines kept, and do vendor terms limit storing them?
6. **Non-public vendor sources.** Is there ever an approved path for access-controlled vendor documentation, or is "ask for the file" permanent? (The organisation's own repositories are covered by the approved connectors in section 6.)
7. **Other languages.** Do any selected products publish only in another language?
8. **Notification.** Who is told when an update check finds a High-rated change?
9. **Scale.** The backlog lists about 55 guides across several vendors. What size should the design be tested at?
10. **Who is asking.** The three confidentiality classes are decided (section 7). Where does the asker's identity and permission come from, and who maintains the list of people allowed to see class 2 and each class 3 role?
11. **Answer audience.** May the agent answer people outside the discovery team (for example business owners or fact owners), and if so, which questions and which material?
12. **Answer record.** Should answers be logged, so that an answer later found wrong can be traced to the sources and index version it used?
13. **Drawing formats.** Which drawing formats must be readable: images, vector files, files from modelling tools, photographs of whiteboards?
14. **Where integration material lives.** Which shared locations, wikis or repositories hold the integration documents and drawings, and who keeps the register of integrations up to date?
15. **Links behind a login.** For documents in a source the agent has no approved access to, is storing the link and its metadata enough, with the requester opening it under their own access?
16. **Grants.** The SharePoint Owner and the ADO Administrator grant the read-only connectors. How long does a grant last, who reviews it, and who covers if either role changes hands?
17. **What counts as integration evidence in the work and code platform.** Which of its content types (wiki pages, repository files, work items, pipeline definitions, test plans) should be ingested, and which are out of bounds?
18. **Mapping classes to the repositories' own labels.** Do the repositories already carry sensitivity labels or access groups that map to the three classes, or must the lead assign classes item by item? The SharePoint Owner and the ADO Administrator are the people to ask.
19. **The agent's identity.** The Cloud Administrator creates it and assigns its roles. Which role is accountable for it, where are its credentials held and how often are they rotated, and what is the process to request and approve its access? Is one identity enough, or should each connector have its own?
20. **Enhancement template and approval.** Does the organisation have a standard enhancement or change-request template the agent must use, and what approval path do enhancements follow?
21. **What counts as an enhancement.** Which kinds are in scope (configuration, extension, integration, report, data correction, process change), and which are out?
22. **Sizing.** Who estimates effort and cost? The agent cannot derive them from vendor documentation and must not invent them.
23. **Filing.** Should an approved enhancement be filed as a work item in the work platform? The agent's connectors are read-only, so a person would file it unless a separate, narrowly scoped write permission is approved.
24. **The v2 prompt.** The prompt has no enhancement output. Should it gain one (for example a sixth goal), or are enhancements an agent-only capability? The same applies to the prompt's source set, which does not yet list the web-client change and report-development documentation.
25. **Naming the extension documentation.** Vendors name these guides differently. Working assumption, provisional and to be refined: the discovery lead confirms which documents count as web-client change and report development for the first product, and each later product's application administrator confirms it for theirs. Who keeps the list current when a vendor renames or adds guides, and how often is it reviewed?
26. **Other extension paths.** Should the agent also ingest documentation on programme interfaces, integration and code-level extension, or only web-client change and report development for now?

## 17. Traceability to the v2 prompt

| Prompt element | Agent skills |
|---|---|
| Step 1a, 1b, 1c: resolve configured application/module | Resolve configured request; Derive identifiers; Acquire sources (the source set also includes web-client change and report-development documentation; the prompt does not list these yet) |
| Step 1d: retrieval fails | Resolve configured request (ask for files); Run a stop |
| Step 1e: prior-discovery check | Detect prior work |
| Stop 1 | Run a stop; Capture sign-off |
| Update check and apply changes | Check for updates; Apply approved updates; Track review |
| Scoping | Understand structure; Detect shared chapters; Manage the backlog |
| Waves | Extract process steps; Map actors; Manage the catalog; Link hand-offs; Generate outputs |
| Questionnaire | Find or create the questionnaire; Localise; Cover and link; Manage identifiers; Manage shared facts; Intake current state |
| Test scripts | Manage the catalog (taxonomy and scripts as records); Generate outputs; Validate outputs |
| Quality gates and update gates | Run quality gates; Compare against baseline; Inspect layout |
| Rules: derive, public only, never overwrite, separate source from assumption, confidentiality | Principles in section 4; Record store; Redact |
| Deliverables | Generate outputs; Find or create the questionnaire; Manage the catalog |
| Not a prompt step: supports every stage (finding the right passage, answering a question about what was gathered) | Search evidence; Answer questions; the evidence index tool |
| Rules: "Separate what the source says from what you assume" and "Ask one sharp question" | Answer questions (states basis, judgement and unknowns); Run a stop |
| Not a prompt step: integration questions such as "how are these two applications integrated?" | Ingest artifacts; Explain integration; Search evidence; Diagram reader and Artifact presenter tools |
| Rules: "Confidentiality" | Confidentiality classes (section 7); Redact; Artifact presenter |
| Not a prompt step: enhancement documents tied to a business process | Tie to a process; Find vendor options; Draft enhancement document; Assess impact; Keep enhancements current; Track enhancements; Document composer and Template store tools |

## 18. Glossary

- **Baseline release:** the release a module's catalog was built from.
- **Target release:** the release the agent is checking against, normally the latest published.
- **Catalog:** the single structured source of truth for a module: guide, chapters, sections, steps.
- **Flow:** the step-by-step diagram of one process section.
- **Frozen ID:** an identifier that has been shown to the business and must not change.
- **Gate:** a check the agent must report on before delivering.
- **Module family:** a group of related vendor guides that share one questionnaire.
- **Stop:** a point where the agent halts for human sign-off.
- **Artifact:** a document, link, drawing or similar material registered by the agent, with its class, version and owner role.
- **Integration:** a connection between two applications, with its mechanism, direction, frequency, owners and the artifacts that describe it.
- **Confidentiality class:** one of three levels (public vendor documents, internal business documents, role-limited) given to every source, artifact and record.
- **Evidence index:** a derived, rebuildable search index over sources, artifacts, findings and decisions; never the system of record.
- **Evidence type:** design (how it is meant to work), as-built (how it actually runs) or change (why and when it changed).
- **Source connector:** a read-only, owner-approved link between the agent and one repository.
- **Agent identity:** the dedicated, non-personal identity provisioned for the agent, holding read-only access to the files it needs and nothing more.
- **Enhancement:** a proposed change (configuration, extension, integration, report or process change) that closes a gap between what the software does and what a business process needs. It always belongs to at least one catalog process.
- **Enhancement document:** the reviewable proposal the agent drafts for an enhancement, built from the vendor's documentation, with citations, options, a labelled recommendation and stated unknowns.
- **Web-client change:** a change made through the product's own browser interface, without code, such as personalising a page or setting configuration. Documented by the vendor.
- **Report development:** creating or changing reports and analytics, including their data models and subject areas, scheduling and delivery. Documented by the vendor.
- **Documentation kind:** the type of a source (process guide, release information, help topic, web-client change, report development, integration, other extension).
