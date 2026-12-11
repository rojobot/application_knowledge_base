"""rag.store: round trip, replace and remove, search primitives, embedder meta, private and read-only guards."""
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag.chunk import Artifact, Chunk  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.store import Store, StoreError, embed_sha  # noqa: E402


def mk(cid, text="t", items=(), source="catalog/a.yaml", kind="l3_process", **kw):
    return Chunk(cid, "public", kind, source, "sha1", text, item_ids=list(items), **kw)


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)  # cleanups run last-in first-out, so stores close before the folder goes
        self.root = Path(tmp.name)
        self.e = FakeEmbedder()

    def open(self, **kw):
        s = Store("public", root=self.root, **kw)
        self.addCleanup(s.close)
        return s

    def vecs(self, chunks):
        return self.e.embed_documents([c.embed_text() for c in chunks])

    def filled(self):
        s = self.open()
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        cs = [mk("a#1", "accrual rules for absence plans", ["X-1", "X-1/S01"]),
              mk("a#2", "purchase order clauses", ["X-2"])]
        s.replace_file("catalog/a.yaml", "sha1", cs, self.vecs(cs), [Artifact("X-1", "output/x.bpmn", "bpmn")])
        return s, cs

    def test_round_trip_item_links_and_artifacts(self):
        s, _ = self.filled()
        self.assertEqual(s.file_shas(), {"catalog/a.yaml": "sha1"})
        got = s.chunk(s.rids_for_item("X-1/S01")[0])
        self.assertEqual((got.id, got.text, got.item_ids), ("a#1", "accrual rules for absence plans",
                                                             ["X-1", "X-1/S01"]))
        self.assertEqual(s.chunk_by_id("a#2").item_ids, ["X-2"])
        self.assertIsNone(s.chunk_by_id("missing"))
        self.assertEqual(s.artifacts_for(["X-1"]), [Artifact("X-1", "output/x.bpmn", "bpmn")])
        self.assertEqual(len(s.rids_for_prefix("X-")), 2)
        self.assertEqual(s.count(), 2)

    def test_vector_and_keyword_search_find_the_chunk(self):
        s, _ = self.filled()
        rid = s.rids_for_item("X-1")[0]
        self.assertEqual(s.vector_search(self.e.embed_query("absence accrual"), 1)[0][0], rid)
        self.assertEqual(s.keyword_search("accrual", 5)[0][0], rid)
        self.assertEqual(s.keyword_search("!!!", 5), [])

    def test_keyword_search_ignores_function_words(self):
        # "how are ... set up" must not outrank the chunk that has the content words
        s = self.open()
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        cs = [mk("a#1", "accrual rules", ["X-1"]),
              mk("a#2", "how are the plans set up and how are they used once they are up", ["X-2"])]
        s.replace_file("catalog/a.yaml", "sha1", cs, self.vecs(cs), [])
        self.assertEqual(s.chunk(s.keyword_search("how are accrual rules set up", 5)[0][0]).id, "a#1")
        # a query of function words only still searches them
        self.assertEqual([s.chunk(r).id for r, _ in s.keyword_search("how are they", 5)], ["a#2"])

    def test_keyword_search_keeps_negation(self):
        # "no" and "not" change the meaning, so they stay in the query
        s = self.open()
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        cs = [mk("a#1", "invoices matched to receipts", ["X-1"]),
              mk("a#2", "invoices not matched to receipts", ["X-2"])]
        s.replace_file("catalog/a.yaml", "sha1", cs, self.vecs(cs), [])
        self.assertEqual(s.chunk(s.keyword_search("invoices not matched", 5)[0][0]).id, "a#2")

    def test_replacing_a_file_removes_its_old_chunks(self):
        s, _ = self.filled()
        new = [mk("a#3", "carryover", ["X-3"])]
        s.replace_file("catalog/a.yaml", "sha2", new, self.vecs(new), [])
        self.assertEqual(s.count(), 1)
        self.assertEqual(s.rids_for_item("X-1"), [])
        self.assertEqual(s.keyword_search("accrual", 5), [])
        self.assertEqual(s.artifacts_for(["X-1"]), [])
        self.assertEqual(s.file_shas(), {"catalog/a.yaml": "sha2"})

    def test_remove_file(self):
        s, _ = self.filled()
        s.remove_file("catalog/a.yaml")
        self.assertEqual((s.count(), s.file_shas(), s.source_paths()), (0, {}, []))

    def test_vectors_are_found_by_embedded_text(self):
        s, cs = self.filled()
        got = s.vectors_by_embed_sha([embed_sha(cs[0]), "nope"])
        self.assertEqual(list(got), [embed_sha(cs[0])])
        for x, y in zip(got[embed_sha(cs[0])], self.vecs(cs)[0]):
            self.assertAlmostEqual(x, y, places=5)

    def test_model_mismatch_is_refused_and_rebuild_clears(self):
        s, _ = self.filled()
        with self.assertRaises(StoreError):
            s.set_embedder("fake", "other-model", 64)
        with self.assertRaises(StoreError):
            s.check_embedder("other-model", 64)
        s.set_embedder("fake", "other-model", 32, rebuild=True)
        self.assertEqual((s.count(), s.meta()["dim"], s.meta()["model_id"]), (0, "32", "other-model"))

    def test_replace_needs_embedder_and_matching_vectors(self):
        s = self.open()
        with self.assertRaises(StoreError):
            s.replace_file("a", "s", [mk("a#1")], [[0.0] * 64], [])
        s.set_embedder("fake", self.e.model_id, self.e.dim)
        with self.assertRaises(StoreError):
            s.replace_file("a", "s", [mk("a#1")], [], [])

    def test_private_needs_private_mode(self):
        with self.assertRaises(StoreError):
            Store("private", root=self.root)
        s = Store("private", root=self.root, private_ok=True, _allow_any_root=True)
        self.addCleanup(s.close)
        self.assertEqual(s.path, self.root / "private" / "private.db")

    def test_private_refuses_a_root_that_is_not_git_ignored(self):
        with self.assertRaises(StoreError):
            Store("private", root=self.root, private_ok=True)
        self.assertFalse((self.root / "private").exists())
        Store("public", root=self.root).close()  # the public index has no such rule

    def test_readonly_needs_an_existing_index(self):
        with self.assertRaises(StoreError):
            Store("public", root=self.root, readonly=True)
        s, _ = self.filled()
        s.close()
        ro = Store("public", root=self.root, readonly=True)
        self.addCleanup(ro.close)
        self.assertEqual(ro.count(), 2)


if __name__ == "__main__":
    unittest.main()
