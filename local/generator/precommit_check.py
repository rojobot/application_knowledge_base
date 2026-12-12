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


def private_problems(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        parts = PurePosixPath(p).parts
        if parts[-1].lower() == ".env" or parts[-1].lower().startswith(".env."):
            out.append(f"{p}: .env files are never committed")
        elif parts[:2] == ("data", "collected") and len(parts) > 3 and parts[2].lower().startswith(PRIVATE):
            out.append(f"{p}: working papers stay in git-ignored folders")
    return out


def _ids(text: str | None) -> set[str]:
    return frozen_ids.catalog_ids(load_yaml(text)) if text else set()


def removed_id_problems(changed: dict, retired: set[str]) -> list[str]:
    out = []
    for path, (before, after) in sorted(changed.items()):
        out += [f"{path}: {p}" for p in frozen_ids.id_problems(_ids(before), _ids(after), retired)
                if "now missing" in p]
    return out


def _git(*args, run=subprocess.run) -> str | None:
    r = run(["git", "-c", "core.quotepath=off", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def main(argv=None, run=subprocess.run) -> int:
    staged = (_git("diff", "--cached", "--name-only", "--diff-filter=ACMRD", run=run) or "").splitlines()
    problems = private_problems(staged)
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
