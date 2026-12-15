# local/generator/rex_export.py
"""Export REX's publishable content for the Business Process Hub (spec 2026-11-18-rex-bph-split-design.md).

    python local/generator/rex_export.py --out <folder>

Writes catalogs, roles, applications, scope flags, FSCR knowledge and the generated outputs the Hub publishes, with
manifest.json (REX commit, export time, path, size and SHA-256 of every file). Working papers never leave REX:

1. Allowlist. Only EXPORTED, the docs the site publishes, the guide PDFs the catalogs cite, and the outputs the Hub build reads (hub_output_files) are
   walked. Dot-folders (.backup and the like) are never walked.
2. Guard. Every file that the allowlist yields is checked again (refusal): a private folder, a dot name or a
   working-paper name fails the export.
3. Wording. Every staged text, Office, PDF and ZIP file is checked against client_wording (and for "Privileged and
   confidential"), except the cited Oracle guide PDFs in pdf/. Images and videos (.png, .mp4) have no text to check and
   rely on the allowlist and the guard.
4. Frozen IDs. Area, process and step IDs in the Hub's content/manifest.json (or `--previous`; without a Hub checkout,
   the previous export's manifest) must still be in the catalogs or be listed in data/collected/retired_ids.yaml; a retired ID must not be reused.

The export is staged in a sibling folder of --out and renamed into place; a refusal or a failure leaves the previous
export as it was."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[2]
# The published state: the manifest of the export the Hub last synced (its checkout sits beside this one). The CLI
# compares published IDs with it unless --previous names another manifest.
HUB_MANIFEST = REPO.parent / "business-process-hub" / "content" / "manifest.json"
_VIEWER = str(REPO / "local" / "viewer")
if _VIEWER not in sys.path:
    sys.path.append(_VIEWER)      # appended, so a viewer module never shadows a generator module
from client_wording import find_hits  # noqa: E402  (the one list of disallowed wording; shared with the wording test)
from repo_docs import published_docs, published_guide_pdfs  # noqa: E402  (the one list of docs the site publishes; shared with export_static)
import export_checks  # noqa: E402  (the answer-column check export_static applies to fit-gap workbooks)
import export_fit_gap  # noqa: E402  (the fit-gap copy without answer columns that export_static publishes)
import frozen_ids  # noqa: E402  (published IDs and the retirement record; CLAUDE.md "IDs are frozen")

EXPORTED = (                      # (source under the repository, destination under the export)
    ("data/collected/catalog", "catalog"),
    ("data/collected/roles", "roles"),
    ("data/collected/scope/process_flags.yaml", "scope/process_flags.yaml"),  # not scope_changes.jsonl: it names people
    ("data/collected/fscr", "fscr"),
    ("data/collected/applications.yaml", "applications.yaml"),
    # The three references the Hub reads (catalog_index.REFERENCE); no other reference is exported. training_step_pages
    # puts each step's guide page on the process page; navigation_taxonomy gives each test-script step its page, status
    # and citation (split Task 14 equivalence build).
    ("data/collected/reference/training_links.yaml", "reference/training_links.yaml"),
    ("data/collected/reference/training_step_pages.json", "reference/training_step_pages.json"),
    ("data/collected/reference/navigation_taxonomy.yaml", "reference/navigation_taxonomy.yaml"),
    ("data/collected/discovery.yaml", "discovery.yaml"),  # Hub tests and catalog checks read the module list (Task 8 review)
    # The doc the Hub's MDM sample tables (mdm_model.yaml) are transcribed from; no catalog cites it, so it is
    # listed here. test_mdm_page checks that the tables' DDL still matches it.
    ("docs/Fabric_MDM_Canonical_Model.md", "docs/Fabric_MDM_Canonical_Model.md"),
    # plus each doc export_static publishes (repo_docs.published_docs) -> "docs/<name>"; see sources()
)
# The generated outputs: only what the Hub build reads (hub_output_files), never the whole folder. Not exported:
# output/published (the site build's own output), output/archive, output/archi, output/cmdb, by_application/<APP>/_shared
# and every dot-folder.
OUTPUT = ("dist/web/output", "output")
# Oracle's public guide PDFs (owner 2026-11-19): exported to pdf/ so the Hub can link and publish them; BPH git-ignores
# content/pdf/. They get the guard like every file but no wording check (owner 2026-12-12): vendor guide text names no
# client, and the cited guides are Oracle's own published PDFs. Every other PDF (training, step guides) is checked.
GUIDE_PDF_DIR = "data/collected/source/oracle_pdf"
VENDOR_PDF_DIR = "pdf"
# Module-level files the Hub reads: export_static.ROOT_DOCS and FIT_GAP, and catalog_index's *_test_scripts.yaml.
HUB_MODULE_DOCS = re.compile(r"(_review|_sop|_configuration)\.md$|_process_flows\.vsdx$|_test_scripts\.(xlsx|yaml)$"
                             r"|_fit_gap\.xlsx$")
FIT_GAP = re.compile(r"_fit_gap\.xlsx$")   # export_static.FIT_GAP: staged as export_fit_gap.publishable_copy, never as is
TRAINING_TYPES = {".pdf", ".html", ".docx", ".pptx", ".xlsx", ".mp4", ".zip"}   # export_static.TRAINING_TYPES

# Guard (second line of defence). A path part starting with one of PRIVATE, any part starting with ".", or a file name
# containing one of WORKING_PAPER_MARKERS (case-insensitive) fails the export.
PRIVATE = ("answers", "questionnaires", "facts", "policy", "reviews", "prefill", "uploaded")
WORKING_PAPER_MARKERS = ("_answer", "answer_book", "_questionnaire", "_questions.", "policy", "workshop_pack", "briefing")
# The one exemption from the markers: Oracle step guides are public and some are named "..._Questionnaire_Response_...".
# Exact file names the owner has reviewed and found to be no working paper although a marker matches part of a word
# (for example "policy" in an insurance product name). Exact names only, never a pattern: ExpensePolicy.pdf must still
# be refused. A name here skips only the marker check; private folders, dot names and the wording check still apply.
MARKER_EXEMPT: frozenset = frozenset()
STEP_GUIDE = re.compile(r"StepGuide_.*\.pdf", re.I)
# Text files staged for the Hub are checked for client wording and for the working-paper banner.
TEXT_TYPES = {".yaml", ".yml", ".md", ".json", ".js", ".html", ".htm", ".css", ".csv", ".txt", ".xml", ".bpmn", ".svg"}
MARKUP_TYPES = {".html", ".htm", ".xml", ".bpmn", ".svg"}      # tags stripped first, so "the <b>City</b>" is caught
OFFICE_TYPES = {".xlsx", ".docx", ".pptx", ".vsdx"}           # cell text, or the text of the zip's XML parts
PDF_TYPES = {".pdf"}                                          # the extracted text of every page
ZIP_TYPES = {".zip"}                                          # member names, and the text of text members
CHECKED_TYPES = TEXT_TYPES | OFFICE_TYPES | PDF_TYPES | ZIP_TYPES
_TAG = re.compile(r"<[^>]*>")
# In Office XML a word can be split over several runs, so tags are removed without a space, except paragraph, line and
# shape-text ends (Word w:p, PowerPoint/drawing a:p, Visio Text), which become a space.
_OFFICE_BREAK = re.compile(r"</(?:w:p|a:p|Text)>|<(?:w:br|w:cr|w:tab|a:br)\b[^>]*>")
# Attributes that hold text: Visio cell values (<Cell N="Prompt" V="..."/>) and alt text (descr, title) in docx/pptx.
_TEXT_ATTRS = re.compile(r'\s(?:V|descr|title)\s*=\s*"([^"]*)"')
PRIVILEGED = re.compile(r"privileged\s+and\s+confidential", re.I)


class ExportError(RuntimeError):
    pass


def catalog_entries(doc: dict) -> list:
    """(catalog path, roles path) pairs relative to data/collected, as run_discovery reads discovery.yaml."""
    if "catalogs" in doc:
        entries = [e["catalog"] for e in doc["catalogs"]]
    else:
        entries = [doc["catalog"]]
    return [("data/collected/" + c, "data/collected/" + doc["roles"]) for c in entries]


def sources(repo: Path) -> list:
    """EXPORTED plus the repository documents the site publishes, each as (source, destination)."""
    docs = [(rel, rel) for rel in published_docs(repo / "data/collected/catalog") if (repo / rel).is_file()]
    return list(dict.fromkeys(list(EXPORTED) + docs))     # a doc that is both in EXPORTED and cited is listed once


def guide_pdfs(repo: Path, data: Path | None = None) -> list:
    """(source, destination) for each Oracle guide PDF the Hub publishes: the ones the catalogs cite that are in
    data/collected/source/oracle_pdf (repo_docs.published_guide_pdfs, the rule catalog_index uses), to pdf/<name>.
    The PDF folder is read from `data` (a checkout with the git-ignored data folders) when it is given, else from repo."""
    folder = (data or repo) / GUIDE_PDF_DIR
    return [(f"{GUIDE_PDF_DIR}/{name}", f"pdf/{name}")
            for name in published_guide_pdfs(repo / "data/collected/catalog", folder)]


def git_commit(repo: Path) -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True, text=True,
                          check=True).stdout.strip()


def _dirs(folder: Path):
    """Sub-folders, dot-folders left out."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith("."))


def _plain(folder: Path):
    """Files directly in a folder."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file())


def _files(src: Path):
    """A file, or every file under a folder; dot-folders are not walked (git-ignored scratch such as .backup)."""
    if src.is_file():
        yield src
    elif src.is_dir():
        yield from _plain(src)
        for sub in _dirs(src):
            yield from _files(sub)


def hub_output_files(output: Path):
    """The files under dist/web/output that the Hub build reads (export_static.copy_module_documents and copy_training,
    catalog_index._attach_test_scripts and module_output_files):
        by_application/<APP>/<PILLAR>/<MODULE>/<review, SOP, configuration, process flows, test scripts, fit-gap>
        by_application/<APP>/<PILLAR>/<MODULE>/bpmn/*.bpmn and preview/*.png
        by_application/<APP>/<PILLAR>/<MODULE>/Training/<file> and Training/<process ID>/<file> (training types)
        archimate/*_archimate.xml
    A pillar folder starting with "_" (_shared) is not a module's pillar and is never read."""
    for app in _dirs(output / "by_application"):
        for pillar in _dirs(app):
            if pillar.name.startswith("_"):
                continue
            for module in _dirs(pillar):
                if module.name.startswith("_"):
                    continue
                yield from (f for f in _plain(module) if HUB_MODULE_DOCS.search(f.name))
                yield from (f for f in _plain(module / "bpmn") if f.suffix.lower() == ".bpmn")
                yield from (f for f in _plain(module / "preview") if f.suffix.lower() == ".png")
                training = module / "Training"
                for f in _plain(training) + [g for d in _dirs(training) for g in _plain(d)]:
                    if f.suffix.lower() in TRAINING_TYPES and not f.name.startswith("~$"):
                        yield f
    yield from (f for f in _plain(output / "archimate") if f.name.endswith("_archimate.xml"))


def refusal(rel) -> str | None:
    """Why a path (relative to the export) is a working paper, or None. The second line of defence behind the
    allowlist: it is applied to every file the allowlist yields."""
    parts = PurePosixPath(str(rel).replace("\\", "/")).parts
    for part in parts:
        low = part.lower()
        if low.startswith("."):
            return f"hidden or scratch name {part!r}"
        if low.startswith(PRIVATE):
            return f"private folder {part!r}"
    name = parts[-1].lower()
    if STEP_GUIDE.fullmatch(parts[-1]) and "training" in (p.lower() for p in parts[:-1]):
        return None
    if parts[-1] in MARKER_EXEMPT:
        return None
    for marker in WORKING_PAPER_MARKERS:
        if marker in name:
            return f"working-paper name ({marker!r})"
    return None


def _office_text(path: Path) -> str:
    """The text of an Office file: cell values of an .xlsx (read-only), or the XML parts of a .docx, .pptx or .vsdx with
    the tags stripped and entities unescaped."""
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True)
        try:
            cells = [ws.title for ws in wb.worksheets]
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    cells += [str(v) for v in row if isinstance(v, str)]
        finally:
            wb.close()
        # Read-only openpyxl skips cell comments: read their XML parts (legacy and threaded) from the zip.
        return "\n".join(cells + [_xml_text(xml) for xml in _xml_parts(path, ("xl/comments", "xl/threadedcomments"))])
    return "\n".join(_xml_text(xml) for xml in _xml_parts(path, ("",)))


def _xml_parts(path: Path, prefixes: tuple):
    """The XML parts of an Office zip whose names start with one of the prefixes (case-insensitive)."""
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            low = name.lower()
            if low.endswith(".xml") and low.startswith(prefixes):
                yield z.read(name).decode("utf-8", errors="replace")


def _xml_text(xml: str) -> str:
    """Element text (tags stripped, see _OFFICE_BREAK) plus the attribute values that carry text: Visio cell values
    (V="...") and docx/pptx alt text (descr="...", title="..."). Everything unescaped."""
    attrs = [html.unescape(v) for v in _TEXT_ATTRS.findall(xml)]
    return "\n".join([html.unescape(_TAG.sub("", _OFFICE_BREAK.sub(" ", xml)))] + attrs)


def _pdf_text(path: Path) -> str:
    """The extracted text of every page of a PDF."""
    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _zip_text(path: Path) -> str:
    """The member names of a ZIP, and the text of the members whose type is checked as text."""
    parts = []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            parts.append(info.filename)
            if PurePosixPath(info.filename).suffix.lower() in TEXT_TYPES:
                parts.append(z.read(info).decode("utf-8", errors="replace"))
    return "\n".join(parts)


def wording_checked(rel) -> bool:
    """Whether the wording check reads this staged file: text, Office, PDF and ZIP files, except the cited Oracle guide
    PDFs exported to pdf/."""
    rel = PurePosixPath(str(rel).replace("\\", "/"))
    suffix = rel.suffix.lower()
    if suffix in PDF_TYPES and rel.parts[:1] == (VENDOR_PDF_DIR,):
        return False
    return suffix in CHECKED_TYPES


def text_problems(path: Path) -> list:
    """Client wording or the working-paper banner in one staged text, Office, PDF or ZIP file."""
    suffix = path.suffix.lower()
    readers = {**dict.fromkeys(OFFICE_TYPES, _office_text), **dict.fromkeys(PDF_TYPES, _pdf_text),
               **dict.fromkeys(ZIP_TYPES, _zip_text)}
    if suffix in readers:
        try:
            text = readers[suffix](path)
        except Exception as error:     # unreadable means unchecked: fail closed
            return [f"could not be read to check its wording ({type(error).__name__})"]
    else:
        text = path.read_text(encoding="utf-8", errors="replace")
        if suffix in MARKUP_TYPES:
            text = _TAG.sub(" ", text)
        # Entities unescaped (after the tags), so ALLOWED phrases match ("Oracle&#x27;s example ...") and an encoded
        # word is caught ("Ont&#97;rio").
        text = html.unescape(text)
    found = [f"...{hit}..." for hit in find_hits(text)]
    if PRIVILEGED.search(text):
        found.append('marked "Privileged and confidential"')
    return found


def check_catalogs(repo: Path) -> list:
    """Run `rexflow.py --check` on every catalog that discovery.yaml lists, with its roles file. Returns problems."""
    import yaml
    doc = yaml.safe_load((repo / "data/collected/discovery.yaml").read_text(encoding="utf-8")) or {}
    problems = []
    for entry in catalog_entries(doc):           # (catalog path, roles path) pairs
        run = subprocess.run([sys.executable, str(repo / "local/generator/rexflow.py"), "--catalog", str(repo / entry[0]),
                              "--roles", str(repo / entry[1]), "--check"], capture_output=True, text=True)
        if run.returncode:
            problems.append(f"{entry[0]}: {(run.stderr or run.stdout).strip()[-500:]}")
    return problems


def candidates(repo: Path, data: Path | None = None):
    """(source file, path relative to the export) for everything the allowlist exports. The git-ignored data folders
    (generated outputs, guide PDFs) are read from `data` when it is given, else from repo."""
    data = data or repo
    for src_rel, dest_rel in sources(repo):
        src = repo / src_rel
        for path in _files(src):
            yield path, (PurePosixPath(dest_rel) / path.relative_to(src).as_posix() if src.is_dir() else PurePosixPath(dest_rel))
    for src_rel, dest_rel in guide_pdfs(repo, data):
        yield data / src_rel, PurePosixPath(dest_rel)
    output = data / OUTPUT[0]
    for path in hub_output_files(output):
        yield path, PurePosixPath(OUTPUT[1]) / path.relative_to(output).as_posix()


def check_data(data: Path) -> list:
    """Problems with the git-ignored data folders the export reads: they are missing from a git worktree or a fresh
    clone, and an export without them would publish no downloads, diagrams, ArchiMate or guide PDFs."""
    problems = []
    output = data / OUTPUT[0]
    if not (output / "by_application").is_dir() or not next(hub_output_files(output), None):
        problems.append(f"no generated outputs under {output / 'by_application'}")
    pdfs = data / GUIDE_PDF_DIR
    if not pdfs.is_dir() or not any(p.suffix.lower() == ".pdf" for p in _plain(pdfs)):
        problems.append(f"no guide PDFs in {pdfs}")
    return problems


def _remove(folder: Path):
    if folder.exists():
        shutil.rmtree(folder)


def frozen_id_problems(repo: Path, previous: Path | None) -> tuple[list[str], list[str]]:
    """(problems, current IDs). previous is an earlier export's manifest.json; one without "ids" (an export made before
    this guard) is not compared, but a retired ID in use is still a problem."""
    current = frozen_ids.published_ids(repo / "data/collected/catalog")
    retired = frozen_ids.retired_ids(repo / "data/collected/retired_ids.yaml")
    before = set()
    why = "no previous manifest"
    if previous is not None:
        path = Path(previous)
        if not path.is_file():
            raise ExportError(f"--previous {path} is not a file; the published IDs cannot be compared")
        try:
            prior = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ExportError(f"previous manifest {path} cannot be read ({error})") from error
        if not isinstance(prior, dict):
            raise ExportError(f"previous manifest {path} is not a JSON object")
        listed = prior.get("ids")
        if listed is not None and not (isinstance(listed, list) and all(isinstance(i, str) for i in listed)):
            raise ExportError(f"previous manifest {path} has an \"ids\" value that is not a list of strings")
        before = set(listed or [])
        if listed is None:
            why = f"previous manifest {path} has no ids"
        else:
            why = ""
    if why:
        print(f"published IDs not compared: {why}", file=sys.stderr)
    return frozen_ids.id_problems(before, current, retired), sorted(current)


def export(out: Path, repo: Path = REPO, commit: str | None = None, check=check_catalogs,
           data: Path | None = None, previous: Path | None = None) -> dict:
    """`data` names a checkout whose git-ignored data folders (OUTPUT, GUIDE_PDF_DIR) are used instead of repo's own, so
    the export can run from a git worktree. The export is refused, and nothing written, when they are empty or missing."""
    data = Path(data) if data else repo
    missing = check_data(data)
    if missing:
        raise ExportError("the source has no data to export (" + "; ".join(missing)
                          + "); run from the main checkout or pass --data-from <checkout>")
    commit = commit or git_commit(repo)
    problems = check(repo) if check else []
    if problems:
        raise ExportError("catalog check failed:\n" + "\n".join(problems))
    out = Path(out)
    if previous is None and (out / "manifest.json").is_file():
        previous = out / "manifest.json"
    id_problems, ids = frozen_id_problems(repo, previous)
    if id_problems:
        raise ExportError(f"published IDs changed without a retirement record ({len(id_problems)}):\n"
                          + "\n".join(id_problems[:200]))
    stage, old = out.with_name(out.name + ".staging"), out.with_name(out.name + ".old")
    _remove(stage)                       # left by an earlier run that was killed
    stage.mkdir(parents=True)
    try:
        files = []
        for path, rel in candidates(repo, data):
            why = refusal(rel)
            if why:
                raise ExportError(f"working paper in the export: {rel} ({why})")
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if FIT_GAP.search(path.name):
                # The copy export_static publishes: answer columns removed; the original stays in REX.
                left = export_fit_gap.publishable_copy(path, target)
                left = left or ([] if not target.is_file() else export_checks.fit_gap_answer_columns(target))
                if left or not target.is_file():
                    raise ExportError(f"answer columns remain in the fit-gap copy: {rel} ({'; '.join(left)})")
            else:
                shutil.copyfile(path, target)
            blob = target.read_bytes()
            files.append({"path": rel.as_posix(), "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()})
        hits = []
        for f in files:
            if wording_checked(f["path"]):
                hits += [f"{f['path']}: {p}" for p in text_problems(stage / f["path"])]
        if hits:
            raise ExportError(f"published text names the client or is marked private ({len(hits)}):\n"
                              + "\n".join(hits[:50]))
        doc = {"rex_commit": commit, "exported": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "files": files, "ids": ids}
        # indent=1 for the files list; the IDs (about 100,000) stay on one line so the manifest does not grow by a line each
        head = json.dumps({k: v for k, v in doc.items() if k != "ids"}, indent=1)
        (stage / "manifest.json").write_text(head[:-2] + ',\n "ids": ' + json.dumps(ids, separators=(",", ":")) + "\n}",
                                             encoding="utf-8")
    except BaseException:
        _remove(stage)
        raise
    # Swap: the previous export moves aside, the stage takes its name, and only then is the previous export removed.
    where = f"the previous export is unchanged at {out}"
    try:
        _remove(old)
        if out.exists():
            out.rename(old)
        try:
            stage.rename(out)
        except OSError:
            if old.exists() and not out.exists():
                try:
                    old.rename(out)
                except OSError:
                    where = f"the previous export could not be put back and is now at {old}; rename it to {out.name}"
            raise
    except OSError as error:
        shutil.rmtree(stage, ignore_errors=True)
        raise ExportError(f"could not replace {out} ({error}); close programs using it and run the export again; "
                          f"{where}") from error
    try:
        _remove(old)
    except OSError as error:
        print(f"warning: the previous export {old} could not be removed ({error}); delete it by hand", file=sys.stderr)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Export REX's publishable content for the Hub.")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--data-from", type=Path, default=None,
                    help="a checkout whose git-ignored data folders (dist/web/output, data/collected/source/oracle_pdf) "
                         "are used instead of this repository's own (default: this repository)")
    ap.add_argument("--previous", type=Path, help="an earlier export's manifest.json to compare published IDs with "
                    "(default: the Hub's content/manifest.json, the published state; without a Hub checkout, "
                    "<out>/manifest.json)")
    args = ap.parse_args(argv)
    previous = args.previous or (HUB_MANIFEST if HUB_MANIFEST.is_file() else None)
    try:
        doc = export(args.out, data=args.data_from, previous=previous)
    except ExportError as error:
        print(f"export refused: {error}", file=sys.stderr)
        return 1
    print(f"{args.out}: {len(doc['files'])} files from REX {doc['rex_commit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
