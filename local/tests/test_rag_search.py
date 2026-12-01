"""rag.search and rex_search: exact IDs first, filters, latest release, artifacts, CLI JSON."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import rex_search, sources  # noqa: E402
from rag.chunk import Artifact, Chunk  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.search import latest_releases, release_key, search  # noqa: E402
from rag.store import Store  # noqa: E402
from rag_fixtures import CATALOG, fake_config, write_export  # noqa: E402


def topic(cid, release, guide="faxyz", text="accrual rules carry over balances"):
    return Chunk(cid, "public", "guide_topic", f"pdf/{cid}.pdf", "s", text, heading_path="Implementing Things",
                 guide=guide, release=release, printed_pages="5")


class Search(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "index"
        export = write_export(base / "export", {"catalog/xyz.yaml": CATALOG})
        (base / "data").mkdir()
        self.e = FakeEmbedder()
        self.store = Store("public", root=self.root)
        ingest(self.store, self.e, sources.public_sources(export, data_root=base / "data"),
               build_context("public", export / "catalog", base / "cache"))
        for cid, rel in (("old", "26C"), ("new", "26D"), ("plain", "unversioned")):
            c = topic(cid, rel)
            self.store.replace_file(c.source_path, "s", [c], self.e.embed_documents([c.embed_text()]), [])
        self.store.replace_file("output/x.bpmn", "s", [], [], [Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn")])

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_release_helpers(self):
        self.assertEqual(release_key("26d"), (26, "D"))
        self.assertIsNone(release_key("unversioned"))
        self.assertEqual(latest_releases([("g", "26C"), ("g", "26D"), ("g", "unversioned"), ("h", "x")]),
                         {"g": "26D"})

    def test_exact_process_and_step_ids_rank_first(self):
        r = search("XYZ-ABS-02 balances", self.store, self.e)
        self.assertIn("XYZ-ABS-02", r[0].chunk.item_ids)
        r = search("what happens at XYZ-ABS-01/S04", self.store, self.e)
        self.assertEqual((r[0].chunk.kind, r[0].chunk.id), ("l4_step", "catalog/xyz.yaml#XYZ-ABS-01/S04"))
        self.assertEqual(r[1].chunk.kind, "l4_flow")  # the flow that names the step still follows it
        r = search("XYZ-ABS-01/S01", self.store, self.e)  # an event has no step chunk: its flow answers
        self.assertEqual(r[0].chunk.kind, "l4_flow")

    def test_process_id_ranks_l3_first_and_step_chunks_stay_out_of_the_exact_list(self):
        from rag.search import _exact
        ids = [self.store.chunk(r).id for r in _exact("XYZ-ABS-01", self.store)]
        self.assertEqual(ids, ["catalog/xyz.yaml#XYZ-ABS-01", "catalog/xyz.yaml#XYZ-ABS-01/flow"])
        self.assertEqual(search("XYZ-ABS-01", self.store, self.e)[0].chunk.kind, "l3_process")

    def test_step_chunks_list_their_process_artifacts_and_obey_the_kind_filter(self):
        r = search("XYZ-ABS-01/S04", self.store, self.e, kinds={"l4_step"})
        self.assertTrue(r and all(x.chunk.kind == "l4_step" for x in r))
        self.assertIn(Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn"), r[0].artifacts)
        self.assertEqual(r[0].to_dict()["artifacts"][0]["path"], "output/x.bpmn")
        self.assertEqual(search("accrual", self.store, self.e, kinds={"l4_flow"})[0].chunk.kind, "l4_flow")

    def test_synonyms_widen_the_query_for_the_embedder_and_the_keyword_search(self):
        seen = []

        class Spy(FakeEmbedder):
            def embed_query(self, text):
                seen.append(text)
                return super().embed_query(text)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "syn.yaml"
            f.write_text("- [carryover, carry over]\n- [rule, policy]\n", encoding="utf-8")
            import rag.synonyms as syn
            from unittest import mock
            with mock.patch.object(syn, "SYNONYMS_FILE", f):
                search("define carryover XYZ-ABS-01", self.store, Spy())
                search("define carryover XYZ-ABS-01", self.store, Spy(), synonyms=False)
                calls = []
                real = self.store.keyword_search

                def spy(q, k, extra=()):
                    calls.append((q, list(extra)))
                    return real(q, k, extra)
                with mock.patch.object(self.store, "keyword_search", side_effect=spy):
                    search("zzzz policy", self.store, self.e)
                    with_syn = calls[:]
                    calls.clear()
                    search("zzzz policy", self.store, self.e, synonyms=False)
        self.assertEqual(seen[0], "define carryover or carry over XYZ-ABS-01")
        self.assertEqual(seen[1], "define carryover XYZ-ABS-01")
        self.assertTrue(with_syn and all(q == "zzzz policy" and e == ["rule"] for q, e in with_syn))
        self.assertTrue(calls and all(e == [] for _, e in calls))

    def test_step_weight_demotes_a_step_chunk_below_an_equally_ranked_l3_chunk(self):
        import rag.search as rs
        from unittest import mock
        text = "zebra quokka narwhal"
        step = Chunk("s#P-1/S01", "public", "l4_step", "s.yaml", "s", text, item_ids=["P-1", "P-1/S01"],
                     heading_path="h")
        l3 = Chunk("s#P-1", "public", "l3_process", "s.yaml", "s", text, item_ids=["P-1"], heading_path="h")
        with tempfile.TemporaryDirectory() as d, Store("public", root=Path(d)) as st:
            st.set_embedder("fake", self.e.model_id, self.e.dim)
            chunks = [step, l3]  # equal text, so equal scores before the weight
            st.replace_file("s.yaml", "s", chunks, self.e.embed_documents([c.embed_text() for c in chunks]), [])
            with mock.patch.object(rs, "STEP_WEIGHT", 1.0):
                tie = search(text, st, self.e, synonyms=False)
                self.assertAlmostEqual(tie[0].score, tie[1].score)
            r = search(text, st, self.e, synonyms=False)
            self.assertEqual([x.chunk.kind for x in r], ["l3_process", "l4_step"])
            self.assertLess(r[1].score, r[0].score)
            # the exact-ID boost is not weighted: naming the step still puts it first
            self.assertEqual(search("P-1/S01", st, self.e, synonyms=False)[0].chunk.kind, "l4_step")

    def test_keyword_search_ors_in_extra_terms_and_phrases(self):
        plain = [r for r, _ in self.store.keyword_search("zzzz", 10)]
        extra = [r for r, _ in self.store.keyword_search("zzzz", 10, ["accrual rule", "carry over"])]
        self.assertEqual(plain, [])
        self.assertTrue(extra)
        self.assertEqual([r for r, _ in self.store.keyword_search("zzzz", 10, ["rule accrual"])], [])

    def test_kind_and_module_filters(self):
        r = search("accrual", self.store, self.e, kinds={"l4_flow"})
        self.assertTrue(r and all(x.chunk.kind == "l4_flow" for x in r))
        self.assertTrue(search("accrual", self.store, self.e, module="XYZ"))
        self.assertEqual(search("accrual", self.store, self.e, module="ABC"), [])
        r = search("balances", self.store, self.e, item_prefix="XYZ-ABS-02")
        self.assertTrue(r and all(any(i.startswith("XYZ-ABS-02") for i in x.chunk.item_ids) for x in r))

    def test_filters_still_fill_k_when_the_pool_is_small(self):
        full = search("accrual", self.store, self.e, kinds={"l4_flow"})
        self.assertTrue(full)
        small = search("accrual", self.store, self.e, kinds={"l4_flow"}, pool=1)
        self.assertEqual([x.chunk.id for x in small], [x.chunk.id for x in full])
        self.assertEqual(search("accrual", self.store, self.e, k=0), [])

    def test_vector_k_is_capped_but_filtered_search_still_fills_k(self):
        from unittest import mock
        import rag.search as rs
        seen = []
        real = self.store.vector_search
        self.store.vector_search = lambda v, n: (seen.append(n), real(v, n))[1]
        with mock.patch.object(rs, "VEC_K_MAX", 3):
            r = search("accrual", self.store, self.e, module="XYZ", pool=1, k=3)
        self.assertTrue(seen and max(seen) <= 3)
        full = search("accrual", self.store, self.e, module="XYZ", k=3)
        self.assertEqual(len(full), 3)
        # the capped vector list ranks fewer candidates, so the order may differ; k is still filled from the module
        self.assertEqual(len({x.chunk.id for x in r}), 3)
        self.assertTrue(all(any(i.startswith("XYZ") for i in x.chunk.item_ids) for x in r))

    def test_latest_release_by_default_and_explicit_release(self):
        ids = [x.chunk.id for x in search("accrual rules carry over balances", self.store, self.e,
                                          kinds={"guide_topic"})]
        self.assertEqual(sorted(ids), ["new", "plain"])
        ids = [x.chunk.id for x in search("accrual rules", self.store, self.e, kinds={"guide_topic"}, release="26C")]
        self.assertEqual(ids, ["old"])

    def test_results_carry_artifacts_and_citation(self):
        r = search("XYZ-ABS-01", self.store, self.e)[0]
        self.assertIn(Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn"), r.artifacts)
        self.assertIn("G00000-01", r.citation())
        d = r.to_dict()
        self.assertEqual(d["artifacts"][0]["path"], "output/x.bpmn")
        self.assertIn("XYZ-ABS-01", d["item_ids"])

    def test_artifacts_are_one_entry_per_path_with_their_item_ids(self):
        from rag.search import Result, group_artifacts
        arts = [Artifact("XYZ-ABS-02", "output/x.bpmn", "bpmn"), Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn"),
                Artifact("XYZ-ABS-01", "output/y.xlsx", "xlsx")]
        self.assertEqual(group_artifacts(arts), [
            {"path": "output/x.bpmn", "kind": "bpmn", "item_ids": ["XYZ-ABS-02", "XYZ-ABS-01"]},
            {"path": "output/y.xlsx", "kind": "xlsx", "item_ids": ["XYZ-ABS-01"]}])
        d = Result(topic("c", "26D"), 1.0, arts).to_dict()
        self.assertEqual([a["path"] for a in d["artifacts"]], ["output/x.bpmn", "output/y.xlsx"])

    def test_cli_json(self):
        self.store.close()
        cfg = fake_config(Path(self.tmp.name) / "config.yaml")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rex_search.main(["XYZ-ABS-01", "--json", "-k", "2", "--config", str(cfg),
                                    "--index-root", str(self.root)])
        self.store = Store("public", root=self.root)
        self.assertEqual(code, 0)
        rows = json.loads(out.getvalue())
        self.assertEqual(len(rows), 2)
        self.assertIn("XYZ-ABS-01", rows[0]["item_ids"])

    def test_cli_text_output_lists_results_and_files(self):
        self.store.close()
        cfg = fake_config(Path(self.tmp.name) / "config.yaml")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rex_search.main(["XYZ-ABS-01", "-k", "2", "--config", str(cfg),
                                    "--index-root", str(self.root)])
        self.store = Store("public", root=self.root)
        self.assertEqual(code, 0)
        self.assertIn("1. [", out.getvalue())
        self.assertIn("items: XYZ-ABS-01", out.getvalue())

    def test_cli_no_synonyms_flag_reaches_search(self):
        from unittest import mock
        self.store.close()
        cfg = fake_config(Path(self.tmp.name) / "config.yaml")
        for flags, want in (([], True), (["--no-synonyms"], False)):
            with mock.patch.object(rex_search, "search", return_value=[]) as m, \
                    contextlib.redirect_stdout(io.StringIO()):
                rex_search.main(["XYZ-ABS-01", "--config", str(cfg), "--index-root", str(self.root), *flags])
            self.assertEqual(m.call_args.kwargs["synonyms"], want)
        self.store = Store("public", root=self.root)

    def test_cli_database_error_is_exit_2_on_stderr(self):
        import sqlite3
        from unittest import mock
        self.store.close()
        cfg = fake_config(Path(self.tmp.name) / "config.yaml")
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.object(rex_search, "search", side_effect=sqlite3.OperationalError("disk I/O error")),                 contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            code = rex_search.main(["XYZ-ABS-01", "--config", str(cfg), "--index-root", str(self.root)])
        self.store = Store("public", root=self.root)
        self.assertEqual(code, 2)
        self.assertIn("disk I/O error", err.getvalue())
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
