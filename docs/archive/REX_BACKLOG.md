# REX backlog

Work planned for a future, including an AI agent. Nothing here is built yet. Each item needs sign-off on scope before building.

## 1. Custom business process from an uploaded document

**Status:** Proposed. The upload side is built; the agent side is not.

**Problem.** Teams amend a catalog business process to make it custom, and the amendment arrives as a document. Today REX stores the file and lists it under the process (Versions block), but nothing reads it.

**Already built**
- Uploads page (`/uploads`) saves files to `data/uploaded/inbox/` (admin only, 25 MB limit).
- An upload can name the process it amends (`process`, `label`) in a `.meta.json` file beside it.
- The process detail lists the original and each custom version with a download link.

**Proposed agent work**
1. Read each unprocessed file in `data/uploaded/inbox/` that has a `process` link.
2. Draft a custom process: name, steps (L4), roles and a process map, based on the original catalog process.
3. Save it as a separate custom version. The original catalog process is never overwritten.
4. Show the original and the custom version side by side in the viewer, with a diff of the steps.
5. Mark the upload as processed, and keep a human review step before the custom version is accepted.

**Success criteria**
- Both the original and the custom process stay available at all times.
- A custom version can be reviewed, accepted or rejected by an administrator.
- Scope flags (L2 to L4) work on custom versions the same way as on catalog processes.

**Out of scope for now**
- Editing custom steps by hand in the viewer.
- Custom versions for processes outside the catalog.

**Open questions**
- What formats will the uploads take (Word, Visio, spreadsheet)?
- Should a custom version carry its own questions and test scripts, or inherit the original's?
- Where is the custom version stored (new folder, `process_flags.yaml`, or a new file)?
- Which agent runs this, and does it run on demand or on a schedule?

## 2. Scope recommendation from SKU and licence documents

**Status:** Proposed.

**Problem.** Scope was set by hand from `Oracle_SKUs_Details.docx` (HCM) with stated assumptions. Other pillars still need the same exercise.
**Agent work.** Read a SKU or licence document dropped in the Uploads inbox, map entitlements to modules and areas, and propose in/out of scope with the reason for each. An administrator approves before any flag changes.
**Open questions.** Which documents are authoritative per pillar? How are ambiguous mappings flagged?

## 3. Scope and coverage analytics dashboard

**Status:** Proposed.

**Idea.** A page showing in-scope counts by application, pillar, module and area, plus scope changes over time. It would also show how many in-scope processes have answers, questions and test scripts, so gaps are visible.
**Open questions.** Is history of flag changes needed (requires an audit log, see item 7)?

## 4. Answer drafting and gap detection for questions

**Status:** Proposed.

**Idea.** For each in-scope process, an agent drafts answers to discovery questions from uploaded documents and flags questions with no evidence. A person confirms every draft.
**Constraints.** Answers are privileged; keep processing local. Never overwrite a human-entered answer.

## 5. Fit-gap and customization analysis

**Status:** Proposed. Builds on item 1.

**Idea.** Compare a custom process with its original and classify each difference (added, removed, changed step, role change). Summarize impact on security roles and test scripts.

## 6. Test script generation and maintenance

**Status:** Proposed.

**Idea.** Generate or update test scripts for in-scope processes and for custom versions, and flag scripts that no longer match their process steps.

## 7. Audit trail of scope and version changes

**Status:** Partly built (2026-10-14). Scope flag changes in the local viewer are logged: previous value, new value, when, reason and approver, in `local/viewer/scope_changes.jsonl` (rule in [ITIL_Decisions.md](../ITIL_Decisions.md), ITIL-06). Not built: accepted custom versions (item 1), a sign-in so that "who" is verified, and the viewer prompt for a reason. Answer changes are kept by item 12's answer history.

**Idea.** Record who changed a scope flag or accepted a custom version, when, and the previous value. This is also the data source for item 3 trends. There is no login today, so "who" needs a decision.

## 8. Natural-language search and Q&A over the catalog

**Status:** Proposed.

**Idea.** Ask questions such as "which in-scope billing processes use the AR Manager role?" and get answers with links to the processes. Answers must cite catalog IDs, not free text.

## 9. Role and security conflict analytics

**Status:** Proposed. Cross-application segregation of duties is item 11.

**Idea.** Using the Roles data, flag roles that span many processes, possible segregation-of-duties conflicts, and in-scope processes with no primary role.

## 10. Integration and planned-application mapping

**Status:** Proposed.

**Idea.** For the planned applications (Octave EAM, UKG, Dynamics 365, POSSE), suggest which Oracle processes they touch and list candidate interfaces for review. Replaces the generic notes in `pillars.yaml` once confirmed.

## 11. Segregation of duties (SoD) analysis, including across applications

**Status:** Proposed. Extends item 9, which covers single-application role analytics.

**Problem.** A person can hold access in more than one application (Oracle, Octave EAM, UKG, Dynamics 365, POSSE). A conflict may only exist across them, for example creating a vendor in one system and approving its payment in another. Per-application security reviews miss this.

**Assumptions (inputs)**
- Security data from each application (roles, privileges, users and role assignments) has been uploaded to the inbox.
- Business process documentation exists that shows where processes cross applications and which tasks are handled in each.

**Agent work**
1. Normalize each application's security export to a common model: user, role, privilege, task.
2. Map roles and privileges to business tasks and to catalog processes (L3) and steps (L4), including the custom versions from item 1.
3. Use the process documentation to find crossover tasks, meaning steps that hand off between applications.
4. Apply a SoD rule set (task pairs that one person must not hold, such as request and approve, create and pay, maintain master data and process transactions). Rules are reviewed and owned by the business, with an editable library.
5. Report conflicts within one application and across applications, per role and per user, with severity, the processes and steps involved, and the evidence (source file and row).
6. Suggest mitigations: role redesign, split of duties, compensating controls. A person decides.

**Outputs.** A conflict register, a role-by-role and cross-application conflict matrix, and per-process views in the viewer showing SoD risk next to the Security Roles page.

**Success criteria**
- Every reported conflict cites the rule, the roles or users, and the source evidence.
- Cross-application conflicts are reported separately from single-application ones.
- Results can be limited to in-scope processes.

**Out of scope for now**
- Changing access in any application. Analysis only.
- Real-time monitoring.

**Constraints.** User-level access data is sensitive. Keep it local, restrict the page to administrators, and keep uploaded security files out of git.

**Open questions**
- Which applications supply security data first, and in what formats?
- Is there an existing business SoD rule set, or should one be drafted from Oracle's published conflict guidance?
- Is analysis at role level only, or at user level (needs user assignments)?
- How is identity matched across applications (employee ID, email)?
- Where are crossover tasks documented, and is that machine-readable?

## 12. Questions and answers by application, pillar and module

**Status:** Built in the local viewer (2026-10-14); the open questions below are answered. A viewer page, not an agent. Related to item 4 (drafting answers) and item 7 (who changed what).

**As built**
- The Questions page (`/qa`) groups questions by Application, then Pillar, then Module. A module's questions load when it is opened.
- Every answer received is appended to `data/collected/answers/answer_history.jsonl` (git-ignored, like the other answers) with its sequence number and received date and time. The answer workbook still holds the latest answer for the pipeline.
- A question that applies to several modules has one history, shown under each of them, with an "Also listed under" line. On the real data 129 questions are shared.
- An answer typed before the history existed is kept as a baseline entry, labelled "Recorded before the history began", when the question is next answered.
- Saving values identical to the latest answer adds nothing. Fields not sent with a new answer (for example "Agrees with Fact(s)?") carry over from the previous one.
- The process view's "Edit answer" button is now "Add answer" and shows the same history.

**Answers to the open questions.** The history is stored in the JSONL file, not the workbook. A new answer on a shared question shows under every module that lists it, because the history belongs to the question.

**Still open.** Answers in the questionnaire workbook (not the answer workbook) are read-only here and have no history. Linking an answer to a user waits for sign-in.

**Problem.** Discovery questions and their answers are shown on each process. A question can be listed under more than one module. Today a save replaces the single answer row in that module's answer workbook, so an earlier answer is lost.

**Proposed page**
1. A new page groups questions and answers by Application, then Pillar, then Module.
2. When the same question appears under more than one module, the page shows the answers already recorded and offers a way to add another answer.
3. Existing answers are never deleted or overwritten. A new answer is added.
4. Each answer is date/time stamped when it is received.
5. Later, each answer will be tied to a user. There is no login today, so that link is not part of this item.

**Success criteria**
- A shared question shows every answer it already has, in the order they were received.
- Adding an answer leaves the earlier answers in place, each with its received date and time.

**Out of scope for now**
- Signing in, and recording which user wrote an answer.
- An agent drafting answers (item 4).
- Deleting or editing an answer after it is received.

**Open questions**
- Where is the answer history stored, given that the answer workbooks hold one row per question today?
- Does a new answer on a shared question show under every module that lists it, or only under the module where it was added?

## Cross-cutting rules for all AI features
- A person approves every AI output before it changes scope, answers or catalog data.
- Originals are never overwritten; AI output is stored separately and labelled.
- Processing stays local unless the business approves otherwise.
