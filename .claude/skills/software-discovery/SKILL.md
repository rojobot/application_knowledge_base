---
name: software-discovery
description: Executes controlled, update-first software discovery for a configured application and module. Use only when explicitly requested to run software discovery with an application and module.
disable-model-invocation: true
---

# Software Discovery

Execute discovery only for an application and module registered in
`discovery_sources.yaml`.

## Required input

Require both:

- application ID or alias
- module ID or alias

If either is missing, ask for it. Never substitute a URL supplied in the request.

## Workflow

1. Read `discovery_sources.yaml`, `README.md`, the active backlog, and the relevant
   catalog and questionnaire.
2. Run the update-first check:

   ```powershell
   python generator/run_source_discovery.py --application <application> --module <module>
   ```

3. Stop if the application or module is unconfigured.
4. Put the requested scope back **In Scope** in `data/collected/scope/process_flags.yaml`
   before any update is limited by the current flags. A module request sets
   `in_scope: true` on every level-3 process of that module, including processes
   with no flag yet. A request that names an area or process IDs sets
   `in_scope: true` only on that set. Leave `admin_only`, `steps_out`, and every
   process outside the request unchanged. Report each process that moved from
   out of scope to in scope. This flag update is part of accepting the request;
   it does not wait for download approval.
5. Use only configured material URLs and URL prefixes. `shared_url_prefixes`
   apply to every application; `https://client.example/` also allows subdomains of
   that domain. Never fetch, follow, search, or redirect to another host or path.
   Report blocked redirects and unavailable sources; do not work around the restriction.
6. Compare remote materials with existing local files before doing new discovery.
   Report each material as `unchanged`, `updated`, `new`, or `unavailable`.
7. Present the source-check result, the scope change, and prior-work findings.
   Do not download or modify catalogs at this stage.
8. Wait for explicit approval before storing new or updated material.
9. After approval, run the same request with `--download`. New versions are stored
   beside existing files; existing baselines are never replaced.
10. If prior work exists, update the processes now marked **In Scope** for this
    request. Preserve processes outside the request without refreshing or
    expanding them. The run is still an update of existing work. Refresh the
    whole module from scratch only when the request explicitly asks for a
    **complete refresh**.
11. Continue with the repository's Stop 1, scoping/update, wave, and validation gates.

## Safety rules

- `discovery_sources.yaml` is the human-managed source allowlist.
- `source/.discovery_state.json` is pipeline-managed; never hand-edit it.
- Do not add an unapproved URL merely to make discovery succeed.
- Do not log in, bypass access controls, or use another search engine to find
  substitute materials.
- A source check that cannot run is `unavailable`, never `unchanged`.
- Separate vendor evidence from judgement and preserve source versions.
- Never confirm shared facts, change frozen IDs, or mark a flow `reviewed`.
- A specific request puts that module, area, or process back In Scope, even
  when it is out of scope now. Then update those processes. Leave everything
  outside the request unchanged, and require an explicit complete-refresh
  request to rebuild the module from scratch.

## Example requests

- `Run software discovery for oracle-fusion AST.`
- `Use software-discovery with application Octave EAM and module EAM.`
