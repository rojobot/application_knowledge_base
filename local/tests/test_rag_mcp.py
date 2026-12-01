"""rag.mcp_server: the read-only Service behind the MCP tools, and the tool list."""
import asyncio
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import mcp_server, sources  # noqa: E402
from rag.chunk import Artifact  # noqa: E402
from rag.context import build_context  # noqa: E402
from rag.embed import FakeEmbedder  # noqa: E402
from rag.ingest import ingest  # noqa: E402
from rag.store import Store  # noqa: E402
from rag_fixtures import CATALOG, write_export  # noqa: E402


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        export = write_export(base / "export", {"catalog/xyz.yaml": CATALOG})
        (base / "data").mkdir()
        self.e = FakeEmbedder()
        with Store("public", root=base / "index") as s:
            ingest(s, self.e, sources.public_sources(export, data_root=base / "data"),
                   build_context("public", export / "catalog", base / "cache"))
            s.replace_file("output/x.bpmn", "s", [], [], [Artifact("XYZ-ABS-01", "output/x.bpmn", "bpmn")])
        self.store = Store("public", root=base / "index", readonly=True)
        self.svc = mcp_server.Service(self.store, self.e)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_search_clamps_k_and_returns_dicts(self):
        rows = self.svc.search("XYZ-ABS-01", k=500)
        self.assertLessEqual(len(rows), 50)
        self.assertIn("XYZ-ABS-01", rows[0]["item_ids"])
        self.assertEqual(self.svc.search("accrual", kinds=["l4_flow"])[0]["kind"], "l4_flow")

    def test_get_chunk_and_get_item(self):
        row = self.svc.get_chunk("catalog/xyz.yaml#XYZ-ABS-01")
        self.assertEqual(row["kind"], "l3_process")
        self.assertIn("error", self.svc.get_chunk("nope"))
        item = self.svc.get_item("XYZ-ABS-01")
        self.assertEqual(sorted(c["kind"] for c in item["chunks"]), ["l3_process", "l4_flow", "l4_step", "l4_step"])
        step = self.svc.get_item("XYZ-ABS-01/S04")
        self.assertEqual(sorted(c["kind"] for c in step["chunks"]), ["l4_flow", "l4_step"])
        self.assertEqual(self.svc.get_chunk("catalog/xyz.yaml#XYZ-ABS-01/S04")["kind"], "l4_step")
        self.assertEqual(item["artifacts"], [{"path": "output/x.bpmn", "kind": "bpmn", "item_ids": ["XYZ-ABS-01"]}])

    def test_search_passes_the_synonyms_switch(self):
        from unittest import mock
        with mock.patch.object(mcp_server, "search", return_value=[]) as m:
            self.svc.search("accrual")
            self.svc.search("accrual", synonyms=False)
        self.assertEqual([c.kwargs["synonyms"] for c in m.call_args_list], [True, False])

    def test_search_returns_shaped_errors(self):
        import sqlite3
        from unittest import mock
        from rag.embed import EmbedderError
        from rag.store import StoreError
        for exc in (EmbedderError("embedder down"), StoreError("index changed"), sqlite3.DatabaseError("corrupt")):
            with mock.patch.object(mcp_server, "search", side_effect=exc):
                out = self.svc.search("accrual")
            self.assertEqual(out, {"error": str(exc)})

    def test_get_item_unknown_id_is_an_error(self):
        self.assertEqual(self.svc.get_item("NOPE-99"), {"error": "no item 'NOPE-99'"})

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "mcp not installed")
    def test_server_exposes_three_read_only_tools(self):
        server = mcp_server.build_server(self.svc)
        names = sorted(t.name for t in asyncio.run(server.list_tools()))
        self.assertEqual(names, ["get_chunk", "get_item", "search"])


if __name__ == "__main__":
    unittest.main()
