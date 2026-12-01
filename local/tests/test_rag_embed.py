"""rag.embed: fake embedder, LM Studio client against a local stub, local-only guard, config."""
import json
import math
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL))

from rag import embed  # noqa: E402


def dot(u, v):
    return sum(x * y for x, y in zip(u, v))


class Fake(unittest.TestCase):
    def test_deterministic_normalised_and_similar_texts_closer(self):
        e = embed.FakeEmbedder()
        a, b, c = e.embed_documents(["accrual rules for absence", "absence accrual rules", "purchase order clauses"])
        self.assertEqual(len(a), e.dim)
        self.assertAlmostEqual(math.sqrt(dot(a, a)), 1.0, places=6)
        self.assertGreater(dot(a, b), dot(a, c))
        self.assertEqual(e.embed_query("accrual rules for absence"), a)


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append(body)
        data = [{"index": i, "embedding": [float(len(t)), 1.0, 0.0]} for i, t in enumerate(body["input"])]
        out = json.dumps({"data": list(reversed(data))}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class LMStudio(unittest.TestCase):
    def setUp(self):
        _Handler.seen = []
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}/v1"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_order_prefix_and_dimension(self):
        e = embed.LMStudioEmbedder(self.base, "m", document_prefix="doc: ", query_prefix="q: ")
        self.assertEqual(e.embed_documents(["a", "bbb"]), [[6.0, 1.0, 0.0], [8.0, 1.0, 0.0]])
        self.assertEqual(_Handler.seen[-1], {"model": "m", "input": ["doc: a", "doc: bbb"]})
        e.embed_query("x")
        self.assertEqual(_Handler.seen[-1]["input"], ["q: x"])
        self.assertEqual(e.dim, 3)

    def test_server_down_is_an_embedder_error(self):
        e = embed.LMStudioEmbedder(self.base, "m")
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaises(embed.EmbedderError):
            e.embed_documents(["a"])


class Guards(unittest.TestCase):
    def test_remote_endpoint_is_refused(self):
        with self.assertRaises(embed.EmbedderError):
            embed.LMStudioEmbedder("https://api.example.com/v1", "m")

    def test_make_embedder_backends(self):
        self.assertIsInstance(embed.make_embedder({"backend": "fake"}), embed.FakeEmbedder)
        e = embed.make_embedder({"backend": "lmstudio",
                                 "lmstudio": {"base_url": "http://localhost:1234/v1", "model": "nomic"}})
        self.assertEqual((e.backend, e.model_id), ("lmstudio", "nomic"))
        with self.assertRaises(embed.EmbedderError):
            embed.make_embedder({"backend": "cloud"})
        with self.assertRaises(embed.EmbedderError):
            embed.make_embedder({"backend": "lmstudio", "lmstudio": {}})

    def test_shipped_config_is_local(self):
        cfg = embed.load_config(LOCAL / "rag" / "config.yaml")
        self.assertEqual(cfg["backend"], "lmstudio")
        self.assertIn(urlparse(cfg["lmstudio"]["base_url"]).hostname, embed.LOCAL_HOSTS)


if __name__ == "__main__":
    unittest.main()
