# local/tests/test_rex_export.py
import json
import sys
import contextlib
import io
import tempfile
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "local" / "generator"))
import rex_export  # noqa: E402


def write_file(path: Path, text: str = "x", header=("ID", "Fit Status")):
    """A real file for its type: an .xlsx workbook (header row, then the text), an Office zip with the text in an XML
    part, a one-page PDF, or plain text."""
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        wb.active.title = "Process Catalog"
        wb.active.append(list(header))
        wb.active.append([text] + [""] * (len(header) - 1))
        wb.save(path)
    elif suffix in (".docx", ".pptx", ".vsdx"):
        import zipfile
        part = {".docx": "word/document.xml", ".pptx": "ppt/slides/slide1.xml", ".vsdx": "visio/pages/page1.xml"}[suffix]
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(part, f'<?xml version="1.0"?><doc><w:p><w:r><w:t>{text}</w:t></w:r></w:p></doc>')
    elif suffix == ".pdf":
        _pdf(path.parent, text, path.name)
    else:
        path.write_text(text, encoding="utf-8")


def fake_repo(root: Path) -> Path:
    files = {
        "data/collected/catalog/ghr.yaml": "areas: []\n",
        "data/collected/roles/oracle_roles.yaml": "roles: {}\n",
        "data/collected/applications.yaml": "applications: []\n",
        "data/collected/scope/process_flags.yaml": "{}\n",
        "data/collected/reference/training_links.yaml": "modules: {}\n",
        "data/collected/reference/training_step_pages.json": "{}\n",
        "data/collected/reference/navigation_taxonomy.yaml": "navigation: []\n",
        "data/collected/reference/other.yaml": "x",
        "data/collected/discovery.yaml": "roles: roles/oracle_roles.yaml\ncatalogs: []\n",
        "data/collected/catalog/doc.yaml": "refs:\n  a: {url: docs/Pub.md}\n  b: {url: https://x.example/y}\n",
        "docs/Pub.md": "published",
        "docs/Private.md": "not cited",
        "data/collected/scope/scope_changes.jsonl": '{"who": "x"}\n',
        "data/collected/fscr/offering_map.yaml": "offerings: {}\n",
        "data/collected/answers/ghr_answers.xlsx": "secret",
        "data/collected/facts/shared_facts.yaml": "secret",
        "dist/web/output/by_application/OFC/HCM/GHR/HCM_GHR_review.md": "doc",
        "data/collected/source/oracle_pdf/Uncited.pdf": "%PDF",     # the export is refused without any guide PDF
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


class ExportTests(unittest.TestCase):
    def test_exports_publishable_content_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            doc = rex_export.export(out, repo=repo, commit="abc1234", check=None)
            paths = {f["path"] for f in doc["files"]}
            self.assertIn("catalog/ghr.yaml", paths)
            self.assertIn("scope/process_flags.yaml", paths)
            self.assertIn("reference/training_links.yaml", paths)
            self.assertIn("reference/training_step_pages.json", paths)    # the Hub reads all three references
            self.assertIn("reference/navigation_taxonomy.yaml", paths)
            self.assertNotIn("reference/other.yaml", paths)
            self.assertIn("discovery.yaml", paths)
            self.assertIn("docs/Pub.md", paths)
            self.assertNotIn("docs/Private.md", paths)
            self.assertNotIn("scope/scope_changes.jsonl", paths)
            self.assertIn("output/by_application/OFC/HCM/GHR/HCM_GHR_review.md", paths)
            self.assertFalse(any(p.startswith(("answers/", "facts/")) for p in paths))
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "abc1234")

    def test_hashes_match_files(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            for f in rex_export.export(out, repo=repo, commit="x", check=None)["files"]:
                self.assertEqual(hashlib.sha256((out / f["path"]).read_bytes()).hexdigest(), f["sha256"])

    def test_answer_columns_in_an_output_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            bad = repo / "dist/web/output/by_application/OFC/HCM/GHR/Training/GHR_answers.xlsx"
            bad.parent.mkdir(parents=True)
            bad.write_text("x", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertFalse((Path(tmp) / "out").exists())

    def test_env_file_in_an_export_source_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/.env.local").write_text("k=v", encoding="utf-8")   # a dot file, not a dot-folder
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertFalse((Path(tmp) / "out").exists())

    def test_a_failing_catalog_check_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(out, repo=repo, commit="x", check=lambda r: ["ghr.yaml: bad node"])
            self.assertFalse(out.exists())

    def test_catalog_entries_follow_discovery_yaml(self):
        doc = {"roles": "roles/r.yaml", "catalogs": [{"catalog": "catalog/a.yaml", "fit_gap": "f"}]}
        self.assertEqual(rex_export.catalog_entries(doc), [("data/collected/catalog/a.yaml", "data/collected/roles/r.yaml")])

    def test_public_step_guide_pdf_named_questionnaire_is_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            pdf = repo / "dist/web/output/by_application/OFC/SCM/PRO/Training/PRO-QUA-12/StepGuide_Provide_External_Questionnaire_Respon.pdf"
            write_file(pdf, "Provide an external questionnaire response")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertIn(pdf.relative_to(repo / "dist/web").as_posix(), {f["path"] for f in doc["files"]})

    def guide_repo(self, tmp):
        repo = fake_repo(Path(tmp) / "repo")
        (repo / "data/collected/catalog/guide.yaml").write_text(
            "guide: {file: Cited_Guide.pdf}\nrefs:\n  r: {source_file: Cited_Ref.pdf}\n  m: {file: Missing.pdf}\n"
            "  q: {file: Policy_Guide.pdf}\n", encoding="utf-8")
        folder = repo / "data/collected/source/oracle_pdf"
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("Cited_Guide.pdf", "Cited_Ref.pdf", "Uncited.pdf", "Policy_Guide.pdf"):
            (folder / name).write_bytes(b"%PDF client text City of X is not checked in vendor PDFs")
        (folder / "notes.txt").write_text("not a pdf", encoding="utf-8")
        return repo

    def test_cited_guide_pdfs_are_exported_to_pdf_without_a_text_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.guide_repo(tmp)
            (repo / "data/collected/catalog/guide.yaml").write_text(
                "guide: {file: Cited_Guide.pdf}\nrefs:\n  r: {source_file: Cited_Ref.pdf}\n  m: {file: Missing.pdf}\n",
                encoding="utf-8")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            paths = {f["path"] for f in doc["files"]}
            self.assertEqual({p for p in paths if p.startswith("pdf/")}, {"pdf/Cited_Guide.pdf", "pdf/Cited_Ref.pdf"})
            self.assertTrue((Path(tmp) / "out/pdf/Cited_Guide.pdf").is_file())

    def test_a_guide_pdf_with_a_private_name_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.guide_repo(tmp)       # Policy_Guide.pdf is cited and present: the guard still applies
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertIn("pdf/Policy_Guide.pdf", str(caught.exception))
            self.assertFalse((Path(tmp) / "out").exists())

    def test_an_export_with_no_outputs_is_refused_and_writes_nothing(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            shutil.rmtree(repo / "dist")
            out = Path(tmp) / "out"
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="x", check=None)
            self.assertIn("no generated outputs", str(caught.exception))
            self.assertFalse(out.exists())
            self.assertFalse(Path(str(out) + ".staging").exists())

    def test_an_export_with_no_guide_pdfs_is_refused_and_writes_nothing(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            shutil.rmtree(repo / "data/collected/source")
            out = Path(tmp) / "out"
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="x", check=None)
            self.assertIn("no guide PDFs", str(caught.exception))
            self.assertFalse(out.exists())

    def test_the_cli_refuses_an_empty_source_with_a_non_zero_exit(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            shutil.rmtree(repo / "dist")
            out = Path(tmp) / "out"
            real = rex_export.REPO
            rex_export.REPO = repo
            try:
                code = rex_export.main(["--out", str(out), "--data-from", str(repo)])
            finally:
                rex_export.REPO = real
            self.assertEqual(code, 1)
            self.assertFalse(out.exists())

    def test_data_from_names_the_checkout_that_holds_the_outputs_and_pdfs(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "worktree")          # like a worktree: tracked files only
            shutil.rmtree(repo / "dist")
            shutil.rmtree(repo / "data/collected/source")
            data = Path(tmp) / "main"
            write_file(data / "dist/web/output/by_application/OFC/HCM/GHR/HCM_GHR_sop.md", "sop")
            write_file(data / "data/collected/source/oracle_pdf/Cited_Guide.pdf", "%PDF")
            (repo / "data/collected/catalog/guide.yaml").write_text("guide: {file: Cited_Guide.pdf}\n", encoding="utf-8")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None, data=data)
            paths = {f["path"] for f in doc["files"]}
            self.assertIn("output/by_application/OFC/HCM/GHR/HCM_GHR_sop.md", paths)
            self.assertIn("pdf/Cited_Guide.pdf", paths)
            self.assertIn("catalog/ghr.yaml", paths)          # tracked content still comes from the repository itself

    def test_sources_lists_a_doc_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/doc.yaml").write_text(
                "refs:\n  a: {url: docs/Fabric_MDM_Canonical_Model.md}\n", encoding="utf-8")
            (repo / "docs/Fabric_MDM_Canonical_Model.md").write_text("doc", encoding="utf-8")
            listed = rex_export.sources(repo)
            self.assertEqual(len(listed), len(set(listed)))
            self.assertEqual(sum(1 for _s, d in listed if d == "docs/Fabric_MDM_Canonical_Model.md"), 1)

    def test_only_what_the_hub_reads_is_exported_from_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            mod = "dist/web/output/by_application/OFC/HCM/GHR/"
            kept = [mod + "HCM_GHR_sop.md", mod + "HCM_GHR_fit_gap.xlsx", mod + "HCM_GHR_test_scripts.yaml",
                    mod + "HCM_GHR_configuration.md", mod + "HCM_GHR_process_flows.vsdx", mod + "HCM_GHR_test_scripts.xlsx",
                    mod + "bpmn/GHR-01.bpmn", mod + "preview/GHR-01.png", mod + "Training/GHR-01/StepGuide_Hire.pdf",
                    mod + "Training/Overview.pptx", "dist/web/output/archimate/OFC_HCM_GHR_archimate.xml"]
            left = ["dist/web/output/published/OFC/GHR/HCM_GHR_sop.html",
                    "dist/web/output/archive/questionnaires_pre_x/a_questions.yaml",
                    "dist/web/output/archive/old_review.md",
                    "dist/web/output/cmdb/cmdb_cis.csv",
                    "dist/web/output/archi/xsd/model.xsd",
                    "dist/web/output/by_application/OFC/_shared/Policy_Requirements_Register.xlsx",
                    "dist/web/output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx",
                    "dist/web/output/by_application/OFC/_shared/briefings/Workshop_Briefing_x.docx",
                    mod + ".backup/HCM_GHR_review_20261001.md",
                    mod + "notes.md",
                    mod + "bpmn/GHR-01.png",
                    mod + "Training/GHR-01/deeper/StepGuide_Deep.pdf",       # sub-subfolder: not published
                    mod + "Training/notes.txt",                              # not a training type
                    mod + "Training/~$Overview.pptx",                        # Office lock file
                    "dist/web/output/archimate/OFC_HCM_GHR_model.xml",    # not *_archimate.xml
                    "dist/web/output/archimate/readme.txt",
                    "dist/web/output/by_application/OFC/HCM/_GHR/HCM_GHR_sop.md",   # "_" module folder
                    "data/collected/catalog/.backup/x.yaml"]
            for rel in kept + left:
                write_file(repo / rel)
            paths = {f["path"] for f in rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)["files"]}
            for rel in kept:
                self.assertIn(rel.replace("dist/web/", ""), paths)
            for rel in left:
                self.assertNotIn(rel.replace("dist/web/", "").replace("data/collected/", ""), paths)
            self.assertFalse(any("/." in p or p.startswith(".") for p in paths))

    def test_guard_refuses_the_reviewed_working_papers(self):
        for rel in ("output/archive/questionnaires_pre_x/a_questions.yaml",
                    "output/by_application/OFC/_shared/Policy_Requirements_Register.xlsx",
                    "output/by_application/OFC/_shared/Scope_Workshop_Pack.xlsx",
                    "output/by_application/OFC/_shared/briefings/Workshop_Briefing_x.docx",
                    "catalog/.backup/x.yaml",
                    "output/by_application/OFC/HCM/GHR/x_answer_workbook.pdf",
                    "output/by_application/OFC/HCM/GHR/Training/GHR-01/x_answer_workbook.pdf",
                    "output/by_application/OFC/HCM/GHR/x_questions.yaml",
                    "catalog/.env.local",
                    "output/by_application/OFC/HCM/GHR/POLICY_notes.md"):
            with self.subTest(rel=rel):
                self.assertIsNotNone(rex_export.refusal(rel))

    def test_guard_exempts_only_step_guide_pdfs_under_training(self):
        self.assertIsNone(rex_export.refusal(
            "output/by_application/OFC/SCM/PRO/Training/PRO-QUA-12/StepGuide_Provide_External_Questionnaire_Respon.pdf"))
        self.assertIsNotNone(rex_export.refusal("output/by_application/OFC/SCM/PRO/StepGuide_x_Questionnaire_y.pdf"))
        self.assertIsNotNone(rex_export.refusal("output/by_application/OFC/SCM/PRO/Training/PRO-QUA-12/x_Questionnaire_y.pdf"))
        self.assertIsNotNone(rex_export.refusal("output/by_application/OFC/SCM/PRO/Training/StepGuide_x_Questionnaire.docx"))

    def test_guard_refusal_reaches_the_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            bad = repo / "dist/web/output/by_application/OFC/HCM/GHR/Training/GHR-01/GHR_answer_workbook.pdf"
            bad.parent.mkdir(parents=True)
            bad.write_bytes(b"%PDF")
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertIn("GHR_answer_workbook.pdf", str(caught.exception))

    def test_client_wording_in_staged_text_fails_and_names_the_file(self):
        for text in ("Confirm with the City before go-live.", "Internal draft. Privileged and confidential."):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
                (repo / "data/collected/fscr/notes.yaml").write_text(f"note: {text}\n", encoding="utf-8")
                with self.assertRaises(rex_export.ExportError) as caught:
                    rex_export.export(out, repo=repo, commit="x", check=None)
                self.assertIn("fscr/notes.yaml", str(caught.exception))
                self.assertFalse(out.exists())

    def test_allowed_vendor_wording_is_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/fscr/notes.yaml").write_text("role: Oracle Municipal Code Officer\n", encoding="utf-8")
            bpmn = repo / "dist/web/output/by_application/OFC/HCM/GHR/bpmn/GHR-01.bpmn"
            bpmn.parent.mkdir(parents=True)
            bpmn.write_text("<documentation>For Ontario use the &#x27;ON&#x27; suffix</documentation>", encoding="utf-8")
            paths = {f["path"] for f in rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)["files"]}
            self.assertIn("fscr/notes.yaml", paths)
            self.assertIn("output/by_application/OFC/HCM/GHR/bpmn/GHR-01.bpmn", paths)

    def test_a_failed_export_leaves_the_previous_export_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            first = rex_export.export(out, repo=repo, commit="first", check=None)
            (repo / "data/collected/fscr/notes.yaml").write_text("the City\n", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(out, repo=repo, commit="second", check=None)
            kept = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(kept["rex_commit"], "first")
            self.assertEqual(len(kept["files"]), len(first["files"]))
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["out", "repo"])   # no stage or old copy left

    def test_a_second_export_replaces_the_first_beside_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rex_export.export(out, repo=repo, commit="first", check=None)
            (out / "stale.txt").write_text("x", encoding="utf-8")
            rex_export.export(out, repo=repo, commit="second", check=None)
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "second")
            self.assertFalse((out / "stale.txt").exists())
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["out", "repo"])

    def test_viewer_folder_does_not_shadow_generator_modules(self):
        # In a fresh interpreter (other tests put local/viewer first in this one): importing rex_export appends it.
        import subprocess
        code = ("import sys; g = sys.argv[1]; v = sys.argv[2]; sys.path.insert(0, g); import rex_export; "
                "assert sys.path.index(g) < sys.path.index(v), sys.path")
        run = subprocess.run([sys.executable, "-c", code, str(REPO / "local" / "generator"), str(REPO / "local" / "viewer")],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)


    def test_fit_gap_is_exported_without_its_answer_column(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rel = "output/by_application/OFC/HCM/GHR/HCM_GHR_fit_gap.xlsx"
            write_file(repo / "dist/web" / rel, "GHR-01", header=("ID", "Linked Answers", "Fit Status"))
            doc = rex_export.export(out, repo=repo, commit="x", check=None)
            self.assertIn(rel, {f["path"] for f in doc["files"]})
            wb = load_workbook(out / rel, read_only=True)
            heads = [c for ws in wb.worksheets for row in ws.iter_rows(max_row=1, values_only=True) for c in row]
            wb.close()
            self.assertIn("ID", heads)
            self.assertNotIn("Linked Answers", heads)
            self.assertEqual(rex_export.export_checks.fit_gap_answer_columns(out / rel), [])
            # the original in REX keeps its column
            self.assertTrue(rex_export.export_checks.fit_gap_answer_columns(repo / "dist/web" / rel))

    def test_client_wording_in_office_files_fails(self):
        mod = "dist/web/output/by_application/OFC/HCM/GHR/"
        for rel in (mod + "HCM_GHR_test_scripts.xlsx", mod + "Training/Overview.docx", mod + "Training/Deck.pptx",
                    mod + "HCM_GHR_process_flows.vsdx"):
            with self.subTest(rel=rel), tempfile.TemporaryDirectory() as tmp:
                repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
                write_file(repo / rel, "Does the City want payroll encumbrances?")
                with self.assertRaises(rex_export.ExportError) as caught:
                    rex_export.export(out, repo=repo, commit="x", check=None)
                self.assertIn(rel.replace("dist/web/", ""), str(caught.exception))
                self.assertFalse(out.exists())

    def test_docx_word_split_over_runs_is_caught(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.docx"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("word/document.xml", "<w:p><w:r><w:t>Ask the Ci</w:t></w:r><w:r><w:t>ty first</w:t></w:r></w:p>"
                                                "<w:p><w:r><w:t>Oracle Municipal Code Officer</w:t></w:r></w:p>")
            hits = rex_export.text_problems(path)
            self.assertTrue(hits)
            self.assertTrue(all("the City first" in h and "Municipal" not in h for h in hits), hits)

    def test_client_wording_only_in_a_visio_cell_value_fails(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rel = "output/by_application/OFC/HCM/GHR/HCM_GHR_process_flows.vsdx"
            (repo / "dist/web" / rel).parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(repo / "dist/web" / rel, "w") as z:
                z.writestr("visio/pages/page1.xml", '<PageContents><Shapes><Shape ID="1"><Cell N="Value" '
                                                    'V="Ask the City&#39;s clerk"/><Text>Approve request</Text>'
                                                    '</Shape></Shapes></PageContents>')
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="x", check=None)
            self.assertIn(rel, str(caught.exception))
            self.assertFalse(out.exists())

    def test_client_wording_in_alt_text_and_xlsx_comments_is_caught(self):
        import zipfile
        from openpyxl import Workbook
        from openpyxl.comments import Comment
        with tempfile.TemporaryDirectory() as tmp:
            for name, attr in (("a.docx", "descr"), ("b.pptx", "title")):
                with self.subTest(name=name):
                    with zipfile.ZipFile(Path(tmp) / name, "w") as z:
                        z.writestr("word/document.xml", f'<w:p><wp:docPr id="1" name="Picture 1" {attr}="Map of the '
                                                        f'City wards"/><w:r><w:t>Flow</w:t></w:r></w:p>')
                    self.assertTrue(rex_export.text_problems(Path(tmp) / name))
            wb = Workbook()
            wb.active.append(["ID", "Fit Status"])
            wb.active["A1"].comment = Comment("Confirm with the City first", "x")
            wb.save(Path(tmp) / "c.xlsx")
            hits = rex_export.text_problems(Path(tmp) / "c.xlsx")
            self.assertTrue(hits and all("the City first" in h for h in hits), hits)

    def test_a_failed_restore_says_where_the_previous_export_is(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rex_export.export(out, repo=repo, commit="first", check=None)
            stage, old = out.with_name("out.staging"), out.with_name("out.old")
            real_rename = Path.rename

            def rename(self, target):
                if self in (stage, old):        # the stage cannot take its name, and the old copy cannot go back
                    raise PermissionError("in use")
                return real_rename(self, target)

            with mock.patch.object(Path, "rename", rename), self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="second", check=None)
            self.assertIn(str(old), str(caught.exception))
            self.assertNotIn("unchanged", str(caught.exception))
            self.assertEqual(json.loads((old / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "first")
            self.assertFalse(stage.exists())

    def test_unreadable_office_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.pptx"
            path.write_text("not a zip", encoding="utf-8")
            self.assertTrue(rex_export.text_problems(path))

    def test_markup_and_entities_do_not_hide_client_wording(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (("a.html", "<p>Confirm with the <b>City</b> first.</p>"),
                               ("b.bpmn", '<task name="Ask"><documentation>Ont&#97;rio rules</documentation></task>'),
                               ("c.md", "Confirm with the&#32;City first.")):
                with self.subTest(name=name):
                    (Path(tmp) / name).write_text(text, encoding="utf-8")
                    self.assertTrue(rex_export.text_problems(Path(tmp) / name))

    def test_a_locked_previous_export_is_reported_and_left_as_it_was(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rex_export.export(out, repo=repo, commit="first", check=None)
            real_rename = Path.rename

            def rename(self, target):
                if self == out:
                    raise PermissionError("in use")
                return real_rename(self, target)

            with mock.patch.object(Path, "rename", rename), self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="second", check=None)
            self.assertIn("close programs", str(caught.exception))
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "first")
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["out", "repo"])

    def test_manifest_lists_the_published_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/ghr.yaml").write_text(
                "areas: [{id: GHR-A, processes: [{id: GHR-A-01, steps: [{id: S00}]}]}]\n", encoding="utf-8")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertIn("GHR-A-01/S00", doc["ids"])
            saved = json.loads((Path(tmp) / "out/manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["ids"], sorted(saved["ids"]))

    def test_a_removed_id_refuses_the_export_and_keeps_the_previous_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            cat = repo / "data/collected/catalog/ghr.yaml"
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}, {id: GHR-A-02}]}]\n", encoding="utf-8")
            rex_export.export(out, repo=repo, commit="a", check=None)
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}]}]\n", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="b", check=None)
            self.assertIn("GHR-A-02", str(caught.exception))
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["rex_commit"], "a")

    def test_a_retired_removal_is_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            cat = repo / "data/collected/catalog/ghr.yaml"
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}, {id: GHR-A-02}]}]\n", encoding="utf-8")
            rex_export.export(out, repo=repo, commit="a", check=None)
            cat.write_text("areas: [{id: GHR-A, processes: [{id: GHR-A-01}]}]\n", encoding="utf-8")
            (repo / "data/collected/retired_ids.yaml").write_text(
                "retired:\n  GHR-A-02: {date: 2026-12-12, note: test}\n", encoding="utf-8")
            self.assertEqual(rex_export.export(out, repo=repo, commit="b", check=None)["rex_commit"], "b")

    def test_previous_manifest_without_ids_is_not_compared(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            out.mkdir()
            (out / "manifest.json").write_text('{"rex_commit": "old", "exported": "x", "files": []}', encoding="utf-8")
            self.assertEqual(rex_export.export(out, repo=repo, commit="b", check=None)["rex_commit"], "b")

    def test_a_reused_retired_id_refuses_the_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/ghr.yaml").write_text(
                "areas: [{id: GHR-A, processes: [{id: GHR-A-01}]}]\n", encoding="utf-8")
            (repo / "data/collected/retired_ids.yaml").write_text(
                "retired:\n  GHR-A-01: {date: 2026-12-12, note: test}\n", encoding="utf-8")
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None)
            self.assertIn("GHR-A-01", str(caught.exception))

    def test_no_previous_manifest_prints_a_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None)
            self.assertIn("published IDs not compared: no previous manifest", err.getvalue())

    def test_previous_manifest_without_ids_prints_a_notice_naming_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            out.mkdir()
            (out / "manifest.json").write_text('{"rex_commit": "old", "files": []}', encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rex_export.export(out, repo=repo, commit="b", check=None)
            self.assertIn("published IDs not compared: previous manifest", err.getvalue())
            self.assertIn("has no ids", err.getvalue())

    def test_no_notice_when_ids_are_compared(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            rex_export.export(out, repo=repo, commit="a", check=None)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rex_export.export(out, repo=repo, commit="b", check=None)
            self.assertNotIn("not compared", err.getvalue())

    def test_previous_can_name_another_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            prev = Path(tmp) / "hub_manifest.json"
            prev.write_text(json.dumps({"ids": ["GONE-01"]}), encoding="utf-8")
            with self.assertRaises(rex_export.ExportError):
                rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None, previous=prev)


    def _cli(self, repo, out, hub, *extra):
        real_repo, real_hub = rex_export.REPO, rex_export.HUB_MANIFEST
        rex_export.REPO, rex_export.HUB_MANIFEST = repo, hub
        try:
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = rex_export.main(["--out", str(out), "--data-from", str(repo), *extra])
        finally:
            rex_export.REPO, rex_export.HUB_MANIFEST = real_repo, real_hub
        return code, err.getvalue()

    def test_the_cli_compares_with_the_hub_manifest_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            hub = Path(tmp) / "hub/content/manifest.json"
            hub.parent.mkdir(parents=True)
            hub.write_text(json.dumps({"ids": ["GONE-01"]}), encoding="utf-8")
            code, err = self._cli(repo, Path(tmp) / "out", hub)
            self.assertEqual(code, 1)
            self.assertIn("GONE-01", err)

    def test_previous_overrides_the_hub_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            hub = Path(tmp) / "hub_manifest.json"
            hub.write_text(json.dumps({"ids": ["GONE-01"]}), encoding="utf-8")
            prev = Path(tmp) / "prev.json"
            prev.write_text(json.dumps({"ids": []}), encoding="utf-8")
            code, err = self._cli(repo, Path(tmp) / "out", hub, "--previous", str(prev))
            self.assertEqual(code, 0, err)

    def test_without_a_hub_checkout_the_cli_falls_back_to_the_out_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            out.mkdir()
            (out / "manifest.json").write_text(json.dumps({"ids": ["GONE-01"]}), encoding="utf-8")
            code, err = self._cli(repo, out, Path(tmp) / "no_hub/manifest.json")
            self.assertEqual(code, 1)
            self.assertIn("GONE-01", err)

    def test_an_explicit_previous_that_is_missing_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            gone = Path(tmp) / "typo_manifest.json"
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None, previous=gone)
            self.assertIn("typo_manifest.json", str(caught.exception))

    def test_a_corrupt_previous_manifest_refuses_with_its_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            prev = Path(tmp) / "bad.json"
            for text in ("{not json", "[1, 2]"):
                prev.write_text(text, encoding="utf-8")
                with self.assertRaises(rex_export.ExportError) as caught:
                    rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None, previous=prev)
                self.assertIn("bad.json", str(caught.exception))

    def test_previous_ids_that_are_not_a_list_of_strings_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            prev = Path(tmp) / "odd.json"
            for ids in ("GHR-A-01", [1, 2], {"a": 1}):
                prev.write_text(json.dumps({"ids": ids}), encoding="utf-8")
                with self.assertRaises(rex_export.ExportError) as caught:
                    rex_export.export(Path(tmp) / "out", repo=repo, commit="b", check=None, previous=prev)
                self.assertIn("odd.json", str(caught.exception))

    def test_written_manifest_parses_and_matches_the_returned_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = fake_repo(Path(tmp) / "repo")
            (repo / "data/collected/catalog/ghr.yaml").write_text(
                "areas: [{id: GHR-A, processes: [{id: GHR-A-01, steps: [{id: S00}, {id: S01}]}, {id: GHR-A-02}]}]\n",
                encoding="utf-8")
            doc = rex_export.export(Path(tmp) / "out", repo=repo, commit="x", check=None)
            self.assertGreater(len(doc["ids"]), 3)
            saved = json.loads((Path(tmp) / "out/manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, doc)


def _pdf(folder, text, name="guide.pdf"):
    """A one-page PDF whose extractable text is `text` (synthetic, no real material)."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    w = PdfWriter()
    page = w.add_blank_page(300, 200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = w._add_object(stream)
    page.compress_content_streams()   # real PDFs are compressed: raw bytes hide the text
    path = Path(folder) / name
    with open(path, "wb") as f:
        w.write(f)
    return path


class BinaryWordingTests(unittest.TestCase):
    """PDFs and ZIPs staged for the Hub are checked like text; unreadable means unchecked, which fails closed."""

    def test_pdf_banner_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(rex_export.text_problems(_pdf(d, "Privileged and confidential")))

    def test_clean_pdf_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(rex_export.text_problems(_pdf(d, "Create an invoice")), [])

    def test_unreadable_pdf_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"not a pdf")
            self.assertTrue(rex_export.text_problems(p))

    def test_zip_text_member_is_checked(self):
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "course.zip"
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("readme.txt", "Privileged and confidential")
                z.writestr("logo.png", b"\x89PNG")
            self.assertTrue(rex_export.text_problems(p))

    def test_clean_zip_passes(self):
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "course.zip"
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("readme.txt", "Create an invoice")
            self.assertEqual(rex_export.text_problems(p), [])

    def test_checked_types_include_pdf_and_zip(self):
        self.assertIn(".pdf", rex_export.CHECKED_TYPES)
        self.assertIn(".zip", rex_export.CHECKED_TYPES)

    def test_vendor_guide_pdfs_are_not_checked_other_pdfs_are(self):
        self.assertFalse(rex_export.wording_checked("pdf/Cited_Guide.pdf"))
        self.assertTrue(rex_export.wording_checked("output/by_application/OFC/HCM/GHR/Training/GHR-01/StepGuide_Hire.pdf"))
        self.assertTrue(rex_export.wording_checked("pdf/notes.md"))
        self.assertTrue(rex_export.wording_checked("output/by_application/OFC/HCM/GHR/Training/course.zip"))
        self.assertFalse(rex_export.wording_checked("output/by_application/OFC/HCM/GHR/preview/GHR-01.png"))

    def test_client_wording_in_a_training_pdf_fails_the_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, out = fake_repo(Path(tmp) / "repo"), Path(tmp) / "out"
            write_file(repo / "dist/web/output/by_application/OFC/HCM/GHR/Training/GHR-01/StepGuide_Hire.pdf",
                       "Confirm with the City before go-live")
            with self.assertRaises(rex_export.ExportError) as caught:
                rex_export.export(out, repo=repo, commit="x", check=None)
            self.assertIn("StepGuide_Hire.pdf", str(caught.exception))
            self.assertFalse(out.exists())


class MarkerTests(unittest.TestCase):
    REFUSED = ["C2C_answers.xlsx", "x_answer_book.docx", "OFC_questionnaire.docx", "c2c_questions.yaml",
               "policy.md", "Travel_Policy.docx", "travel-policy.pdf", "workshop_pack.pptx", "Briefing.md",
               "PolicyDraft.md", "ExpensePolicy.pdf"]

    def test_true_refusals_kept(self):
        for name in self.REFUSED:
            with self.subTest(name=name):
                self.assertIsNotNone(rex_export.refusal(Path("docs") / name))

    def test_no_reviewed_exemption_is_a_true_refusal(self):
        self.assertFalse(set(self.REFUSED) & rex_export.MARKER_EXEMPT)

    def test_an_exempt_name_passes_only_the_marker_check(self):
        with mock.patch.object(rex_export, "MARKER_EXEMPT", frozenset({"insurance_policy_types.png"})):
            self.assertIsNone(rex_export.refusal("output/by_application/OFC/x/insurance_policy_types.png"))
            self.assertIsNotNone(rex_export.refusal("output/by_application/OFC/x/Insurance_Policy_Types.png"))
            self.assertIsNotNone(rex_export.refusal("answers/insurance_policy_types.png"))
            self.assertIsNotNone(rex_export.refusal("output/.backup/insurance_policy_types.png"))


if __name__ == "__main__":
    unittest.main()
