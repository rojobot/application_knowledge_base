"""The published site must not reveal that the client is a city, a municipality or in Ontario.

Scans the sources whose text reaches the site (full and lite): catalogs, roles, top-level discovery
config in the REX content (data/collected in REX, content/ or BPH_CONTENT in BPH), the viewer web
templates (when present) and the docs/*.md files that catalogs link to
(export_static.publish_repo_document publishes only those). Questionnaires, facts, the policy
register and answer packs are working papers for the client and are not published, so they are not
scanned here.

Vendor and generic text is allowed: Oracle product and guide wording (Oracle Municipal Code Officer,
Brazil Municipal Inscription, Oracle's Ontario payroll examples), Oracle worked-example cities, and
City as an address or tax field.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "local" / "viewer") not in sys.path:
    sys.path.append(str(ROOT / "local" / "viewer"))
# The patterns, the allowed phrases and find_hits live in client_wording (both sides), shared with rex_export.
from client_wording import ALLOWED, PATTERNS, find_hits  # noqa: E402,F401
# REX content: BPH_CONTENT, else content/ (the synced REX export, in BPH), else data/collected (REX). The docs that
# catalogs link to: the export's docs/ when DATA is an export, else the repository's docs/.
from content_root import CONTENT as DATA, docs_root  # noqa: E402


def published_sources():
    catalogs = sorted((DATA / "catalog").glob("*.yaml"))
    # Never pass on nothing: a wrong or empty content folder must fail, not scan zero files.
    assert catalogs, f"no catalogs to scan under {DATA}"
    files = list(catalogs)
    files += sorted((DATA / "roles").glob("*.yaml"))   # glob of a missing folder yields nothing
    files += sorted(DATA.glob("*.yaml")) + sorted(DATA.glob("*.json"))
    web = ROOT / "local" / "viewer" / "web"   # the Hub's pages (BPH); not in REX after the split
    if web.is_dir():
        files += sorted(p for p in web.rglob("*") if p.suffix in {".html", ".js", ".css"} and "vendor" not in p.parts)
    docs = set()
    for cat in catalogs:
        docs.update(re.findall(r"docs/([\w.-]+\.md)", cat.read_text(encoding="utf-8")))
    folder = docs_root(DATA)
    files += sorted(folder / d for d in docs if (folder / d).is_file())
    return files


def test_patterns_catch_client_wording():
    assert find_hits("Ontario municipal view: confirm with the City.")
    assert find_hits("CITY DECISION: the rule")
    assert find_hits("depends on City policy and council members")
    assert not find_hits("Assign Oracle Municipal Code Officer role; Explore Your City Map; City Tax")


def test_published_sources_have_no_client_city_wording():
    problems = []
    for path in published_sources():
        for hit in find_hits(path.read_text(encoding="utf-8", errors="replace")):
            problems.append(f"{path}: ...{hit}...")
    assert not problems, "Client city wording found:\n" + "\n".join(problems[:50])
