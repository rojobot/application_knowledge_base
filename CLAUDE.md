# REX knowledge base: standing rules

These rules apply to every change in this repository.

## Builds
- Use subagents for builds, reviews and multi-file investigations; do small edits and checks directly. A subagent
  cannot ask the user, so any gate that needs an answer stays with the parent agent.

## IDs are frozen

- Process, step, question, fact and configuration-item IDs never change once published. Renaming an item changes its
  name, not its ID. Removing an item retires its ID; the ID is not reused.
- Outputs, the Hub, answers and links in other systems refer to items by ID, so a changed ID breaks them silently.

## Cite sources

- Every L4 step cites a printed page of a guide, or a help topic with its release and URL. No citation, no step.
- Model what the source gives: build a process as far as the source goes and end with a note saying what is missing.
  Do not assume, extrapolate or invent.
- Status says how far an item has been checked (`skeleton`, `l4-draft`, `reviewed`). Only a person moves an item to
  `reviewed`.

## Working papers stay private

- Answers, questionnaires (rendered editions and workbooks), facts, policy, reviews, prefill and uploads are working
  papers. They stay in this repository's git-ignored folders and on this machine.
- Never copy them into an export, a commit, a published document, a prompt to an outside service or another
  repository. `.env` files are never read, printed or committed.
- Use only AI tools the business has approved on this material.

## Publish with `rex export`

- The Business Process Hub reads REX only through an export:
  `python local/generator/rex_export.py --out <folder>`. The Hub syncs it into its `content/` folder.
- Do not copy files into the Hub by hand, and do not widen the export's allowlist to reach a working paper.
- The export checks every text file for disallowed wording. Fix the source when it refuses; never bypass the check.
- The export compares published IDs with the Hub's `content/manifest.json` (or `--previous <manifest>`) and refuses
  when one is gone without an entry in `data/collected/retired_ids.yaml`. Retire the ID there; never bypass the check.

## The guard

- `harness.py` checks every change against `harness.toml`: in the hooks, before a commit and in Continuous Integration.
  Fix what it reports. If a finding should stand, say so and leave the decision to a person.
- While you work, run tests with `-q -x`: short output, stop at the first error. CI runs its full tier.
- Switch the pre-commit check on once per clone: `git config core.hooksPath .githooks`.
