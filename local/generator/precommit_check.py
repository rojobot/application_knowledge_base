"""Checks on the staged files before a commit (.githooks/pre-commit runs this). Enable once per clone with:
    git config core.hooksPath .githooks
It refuses: a working paper or .env file staged by force; a catalog that fails rexflow --check; an area, process or
step ID removed without a line in data/collected/retired_ids.yaml (CLAUDE.md: IDs are frozen); an ID clash from
id_check. Nothing is changed; fix the files and commit again.

It reads staged paths (names) and staged catalog text only; it never opens a .env or working-paper file.
rexflow --check and id_check read the working-tree files, not the staged copies. Partial staging of a catalog is
rare here, and reading the staged copy would need a temporary file."""
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frozen_ids  # noqa: E402
from layout import load_yaml  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PRIVATE = ("answers", "questionnaires", "facts", "policy", "reviews", "prefill", "uploaded")   # rex_export.PRIVATE
CATALOG = "data/collected/catalog/"
ROLES = "data/collected/roles/oracle_roles.yaml"
ID_FILES = ("data/collected/applications.yaml", "data/collected/discovery.yaml", "data/collected/pillars")


LEGACY_ROOT = ("answers", "facts", "prefill", "source", "dist", "archive", "reviews", "sprints", "policy",
               "uploads")   # .gitignore "Legacy root layout"


def _private_reason(parts: tuple[str, ...]) -> str | None:
    """Mirror of .gitignore, on path names only. Top-level question YAMLs under questionnaires/ are tracked."""
    low = tuple(x.lower() for x in parts)
    if low[-1] == ".env" or low[-1].startswith(".env."):
        return ".env files are never committed"
    why = "working papers stay in git-ignored folders"
    if low[0] == "questionnaires":
        return None if len(low) == 2 and low[1].endswith(".yaml") else why
    if low[0] in LEGACY_ROOT and len(low) > 1:
        return why
    if low[:2] == ("data", "uploaded") and len(low) > 2:
        return None if low[2:] == (".gitkeep",) else why
    if low[:2] == ("data", "index") and len(low) > 2:
        return why
    if low[:2] == ("data", "collected") and len(low) > 3:
        if low[2].startswith("questionnaires"):
            return None if len(low) == 4 and low[3].endswith(".yaml") and low[2] == "questionnaires" else why
        if low[2].startswith(PRIVATE + ("source",)):
            return why
    return None


def private_problems(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        reason = _private_reason(PurePosixPath(p).parts)
        if reason:
            out.append(f"{p}: {reason}")
    return out


def _ids(text: str | None) -> set[str]:
    return frozen_ids.catalog_ids(load_yaml(text)) if text else set()


def removed_id_problems(changed: dict, retired: set[str]) -> list[str]:
    """An ID is missing only if it is in no staged catalog's new text (a process moved between catalogs is kept)."""
    out = []
    now = set().union(*(_ids(after) for _before, after in changed.values())) if changed else set()
    for path, (before, _after) in sorted(changed.items()):
        out += [f"{path}: {i}: published before, now missing, and not in {frozen_ids.RETIRED_NAME}"
                for i in frozen_ids.missing_ids(_ids(before), now, retired)]
    return out


def _git(*args, run=subprocess.run) -> str | None:
    r = run(["git", "-c", "core.quotepath=off", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def main(argv=None, run=subprocess.run) -> int:
    listing = _git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=ACMRD", run=run)
    if listing is None:
        print("pre-commit: could not list the staged files (git failed); refusing to commit", file=sys.stderr)
        return 1
    staged = listing.splitlines()
    added = _git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=ACMR", run=run)
    if added is None:
        print("pre-commit: could not list the staged files (git failed); refusing to commit", file=sys.stderr)
        return 1
    problems = private_problems(added.splitlines())   # a deletion (git rm --cached) of a working paper is allowed
    catalogs = [p for p in staged if p.startswith(CATALOG) and p.count("/") == 3 and p.endswith(".yaml")]
    for c in catalogs:
        if (REPO / c).is_file():
            r = run([sys.executable, str(REPO / "local/generator/rexflow.py"), "--catalog", str(REPO / c),
                     "--roles", str(REPO / ROLES), "--check"], cwd=REPO, capture_output=True, text=True)
            if r.returncode:
                problems.append(f"{c}: rexflow --check failed\n{(r.stderr or r.stdout).strip()[:2000]}")
    changed = {c: (_git("show", f"HEAD:{c}", run=run), _git("show", f":{c}", run=run)) for c in catalogs}
    retired_text = _git("show", ":data/collected/retired_ids.yaml", run=run)
    retired = set(((load_yaml(retired_text) or {}).get("retired") or {}).keys()) if retired_text else set()
    problems += removed_id_problems(changed, retired)
    if catalogs or any(p.startswith(ID_FILES) for p in staged):
        import id_check
        errors, _warnings = id_check.check_repository()
        problems += [f"id_check: {e}" for e in errors]
    for p in problems:
        print(f"pre-commit: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
