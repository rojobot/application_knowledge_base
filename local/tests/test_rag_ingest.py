"""rag.sources, rag.ingest and rex_ingest: public sources, incremental updates, failures, refusals."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_ingest, sources  # noqa: E402
from rag.chunk import SourceFile  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import EmbedderError, FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.store import Store, StoreError  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


class FlakyEmbedder(FakeEmbedder):
    def __init__(self, fail_after):
        super().__init__()
        self.calls = 0
        self.fail_after = fail_after

    def embed_documents(self, texts):
        self.calls += 1
        if self.calls > self.fail_after:
            raise EmbedderError("LM Studio went away")
        return super().embed_documents(texts)


class ShortEmbedder(FakeEmbedder):
    def embed_documents(self, texts):
        return super().embed_documents(texts)[:-1]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.export = self.base / "export"
        self.data = self.base / "data"
        self.data.mkdir()
        self.root = self.base / "index"

    def tearDown(self):
        self.tmp.cleanup()

    def run_ingest(self, embedder=None, files=None, **kw):
        write_export(self.export, files or {"catalog/xyz.yaml": CATALOG})
        srcs = sources.public_sources(self.export, data_root=self.data)
        ctx = build_context("public", self.export / "catalog", self.base / "cache")
        with Store("public", root=self.root) as store:
            rep = ingest(store, embedder or FakeEmbedder(), srcs, ctx, batch_size=2, **kw)
            return rep, store.count(), store.source_paths()


class PublicSources(Base):
    def test_classification(self):
        c = sources.classify_public
        self.assertEqual(c("catalog/abs.yaml"), ("catalog", "l3_process"))
        self.assertEqual(c("catalog/crosswalk/abs.yaml"), ("yaml", "reference"))
        self.assertEqual(c("pdf/faiam_x.pdf"), ("guide_pdf", "guide_topic"))
        self.assertEqual(c("output/by_application/A/B/x_sop.md"), ("generated_md", "generated_section"))
        self.assertEqual(c("output/bpmn/X-1.bpmn"), ("artifact", "artifact"))
        self.assertEqual(c("roles/lane_pools.yaml"), ("yaml", "role"))
        self.assertEqual(c("scope/process_flags.yaml"), ("yaml", "scope"))
        self.assertEqual(c("applications.yaml"), ("yaml", "reference"))
        self.assertEqual(c("docs/guide.md"), ("markdown", "reference"))
        self.assertIsNone(c("media/logo.png"))

    def test_refusals(self):
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.base / "nowhere", data_root=self.data)
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.data, data_root=self.data)
        write_export(self.export, {"answers/a.md": "private"})
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.export, data_root=self.data)

    def _manifest(self, entries, raw=None):
        self.export.mkdir(parents=True, exist_ok=True)
        text = raw if raw is not None else json.dumps({"files": entries})
        (self.export / "manifest.json").write_text(text, encoding="utf-8")

    def test_bad_manifest_entries_refuse_the_whole_run(self):
        good = {"path": "catalog/xyz.yaml", "sha256": "s"}
        bad_paths = ["../x.md", "Answers/a.md", "collected/answers/a.md", "answers\\a.md", "/abs.md", "",
                     "C:/x.md", "catalog/./x.yaml", "catalog/../x.yaml", "catalog/Uploaded/x.md", ".env",
                     "catalog/.ENV.local", "answers./a.md", "Facts /a.md", None, 5]
        for rel in bad_paths:
            with self.subTest(rel=rel), self.assertRaises(sources.SourceError):
                self._manifest([good, {"path": rel, "sha256": "s"}])
                sources.public_sources(self.export, data_root=self.data)
        for raw in ("{not json", "{}", "[]"):
            with self.subTest(raw=raw), self.assertRaises(sources.SourceError):
                self._manifest(None, raw=raw)
                sources.public_sources(self.export, data_root=self.data)
        for entry in ({"path": "a.md"}, {"sha256": "s"}, "a.md"):
            with self.subTest(entry=entry), self.assertRaises(sources.SourceError):
                self._manifest([entry])
                sources.public_sources(self.export, data_root=self.data)

    def test_symlink_out_of_the_export_is_refused(self):
        outside = self.base / "outside.md"
        outside.write_text("x", encoding="utf-8")
        self.export.mkdir()
        try:
            (self.export / "link.md").symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        self._manifest([{"path": "link.md", "sha256": "s"}])
        with self.assertRaises(sources.SourceError):
            sources.public_sources(self.export, data_root=self.data)

    def test_export_nested_under_a_data_root_is_refused(self):
        nested = self.data / "x" / "export"
        write_export(nested, {"catalog/xyz.yaml": CATALOG})
        with self.assertRaises(sources.SourceError):
            sources.public_sources(nested, data_root=self.data)

    def test_sha_comes_from_the_manifest(self):
        write_export(self.export, {"catalog/xyz.yaml": CATALOG})
        man = json.loads((self.export / "manifest.json").read_text(encoding="utf-8"))
        [src] = sources.public_sources(self.export, data_root=self.data)
        self.assertEqual((src.index, src.rel, src.sha), ("public", "catalog/xyz.yaml", man["files"][0]["sha256"]))


class PrivateSources(Base):
    def test_refuses_an_export_manifest(self):
        for name in ("manifest.json", "MANIFEST.json"):
            with self.subTest(name=name):
                folder = self.data / "collected" / "answers"
                folder.mkdir(parents=True, exist_ok=True)
                (folder / name).write_text("{}", encoding="utf-8")
                with self.assertRaises(sources.SourceError):
                    sources.private_sources(self.data)
                (folder / name).unlink()

    def test_happy_path_yields_private_sources_only(self):
        (self.data / "collected" / "answers").mkdir(parents=True)
        (self.data / "uploaded").mkdir()
        (self.data / "collected" / "catalog").mkdir()
        (self.data / "collected" / "answers" / "a.md").write_text("answer", encoding="utf-8")
        (self.data / "uploaded" / "u.md").write_text("upload", encoding="utf-8")
        (self.data / "collected" / "catalog" / "c.yaml").write_text("x: 1", encoding="utf-8")
        got = sources.private_sources(self.data)
        self.assertEqual({s.index for s in got}, {"private"})
        self.assertEqual(sorted(s.rel for s in got), ["data/collected/answers/a.md", "data/uploaded/u.md"])


class Incremental(Base):
    def test_first_run_then_unchanged(self):
        rep, count, paths = self.run_ingest()
        self.assertEqual((rep.parsed, rep.counts["l3_process"], rep.counts["l4_flow"], rep.counts["l4_step"]),
                         (["catalog/xyz.yaml"], 2, 1, 2))
        self.assertEqual((count, paths), (5, ["catalog/xyz.yaml"]))
        rep2, count2, _ = self.run_ingest()
        self.assertEqual((rep2.parsed, rep2.unchanged, count2), ([], 1, 5))

    def test_changed_file_is_reparsed_and_unchanged_text_reuses_vectors(self):
        self.run_ingest()
        rep, count, _ = self.run_ingest(files={"catalog/xyz.yaml": CATALOG.replace("Review balances",
                                                                                  "Review all balances")})
        self.assertEqual((rep.parsed, count), (["catalog/xyz.yaml"], 5))
        self.assertEqual(rep.reused, 4)

    def test_removed_file_loses_its_chunks(self):
        self.run_ingest(files={"catalog/xyz.yaml": CATALOG, "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        rep, count, paths = self.run_ingest()
        self.assertEqual((rep.removed, paths, count), (["catalog/abc.yaml"], ["catalog/xyz.yaml"], 5))

    def test_broken_file_is_skipped_and_the_run_continues(self):
        rep, count, _ = self.run_ingest(files={"catalog/bad.yaml": "guide: [unclosed", "catalog/xyz.yaml": CATALOG})
        self.assertEqual([p for p, _ in rep.skipped], ["catalog/bad.yaml"])
        self.assertEqual((rep.parsed, count), (["catalog/xyz.yaml"], 5))

    def test_embedder_failure_stops_but_finished_files_stay(self):
        files = {"catalog/abc.yaml": CATALOG.replace("XYZ", "ABC"), "catalog/xyz.yaml": CATALOG}
        rep, count, paths = self.run_ingest(embedder=FlakyEmbedder(fail_after=3), files=files)
        self.assertIn("LM Studio went away", rep.stopped)
        self.assertEqual((rep.parsed, paths, count), (["catalog/abc.yaml"], ["catalog/abc.yaml"], 5))

    def test_failed_reparse_removes_the_old_chunks(self):
        rep, count, paths = self.run_ingest()
        self.assertEqual((count, paths), (5, ["catalog/xyz.yaml"]))
        rep, count, paths = self.run_ingest(files={"catalog/xyz.yaml": "guide: [unclosed"})
        self.assertEqual([p for p, _ in rep.skipped], ["catalog/xyz.yaml"])
        self.assertEqual((count, paths), (0, []))

    def test_short_embedder_output_stops_the_run(self):
        rep, count, _ = self.run_ingest(embedder=ShortEmbedder())
        self.assertIn("embedder failed on catalog/xyz.yaml", rep.stopped)
        self.assertEqual((rep.parsed, count), ([], 0))

    def test_unknown_parser_is_skipped_and_wrong_index_refused(self):
        ctx = build_context("public", self.base, self.base / "cache")
        odd = SourceFile("public", self.base / "x.bin", "x.bin", "s", "nope", "reference")
        with Store("public", root=self.root) as store:
            rep = ingest(store, FakeEmbedder(), [odd], ctx)
            self.assertEqual(rep.skipped, [("x.bin", "no parser registered for 'nope'")])
            wrong = SourceFile("private", self.base / "a.md", "data/a.md", "s", "markdown", "answer")
            with self.assertRaises(StoreError):
                ingest(store, FakeEmbedder(), [wrong], ctx)

    def test_catalog_change_reparses_every_file(self):
        self.run_ingest(files={"catalog/xyz.yaml": CATALOG, "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        rep, _, _ = self.run_ingest(files={"catalog/xyz.yaml": CATALOG.replace("set the rate", "set it"),
                                           "catalog/abc.yaml": CATALOG.replace("XYZ", "ABC")})
        self.assertEqual(sorted(rep.parsed), ["catalog/abc.yaml", "catalog/xyz.yaml"])


    def test_an_index_built_before_step_chunks_is_reparsed_without_rebuild(self):
        """A new parser version changes the context fingerprint, so the next normal ingest re-parses unchanged files."""
        import rag.context as rc
        from unittest import mock
        with mock.patch.object(rc, "PARSER_VERSION", "old"):
            self.run_ingest()
        rep, count, _ = self.run_ingest()
        self.assertEqual((rep.parsed, rep.unchanged, count), (["catalog/xyz.yaml"], 0, 5))
        self.assertEqual(rep.counts["l4_step"], 2)
        rep, _, _ = self.run_ingest()
        self.assertEqual((rep.parsed, rep.unchanged), ([], 1))


class Cli(Base):
    def test_public_run_writes_a_report(self):
        write_export(self.export, {"catalog/xyz.yaml": CATALOG})
        cfg = fake_config(self.base / "config.yaml")
        code = rex_ingest.main(["--index", "public", "--from", str(self.export), "--config", str(cfg),
                                "--index-root", str(self.root), "--data-root", str(self.data)])
        self.assertEqual(code, 0)
        self.assertIn("1 parsed", (self.root / "public-ingest-report.txt").read_text(encoding="utf-8"))

    def test_public_needs_an_export_and_private_refuses_one(self):
        cfg = fake_config(self.base / "config.yaml")
        with self.assertRaises(SystemExit):
            rex_ingest.main(["--index", "public", "--config", str(cfg)])
        with self.assertRaises(SystemExit):
            rex_ingest.main(["--index", "private", "--from", str(self.export), "--config", str(cfg)])


if __name__ == "__main__":
    unittest.main()
