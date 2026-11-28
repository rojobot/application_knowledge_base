"""Embedders for the REX vector index. Every backend runs on this machine; no outside service is called."""
from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.request
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import yaml

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class EmbedderError(RuntimeError):
    pass


class Embedder(Protocol):
    backend: str
    model_id: str

    @property
    def dim(self) -> int: ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FakeEmbedder:
    """Hashed bag of words. Deterministic and offline; for tests only."""
    backend = "fake"
    model_id = "fake-hash-64"

    def __init__(self, dim: int = 64):
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self._dim
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16) % self._dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class LMStudioEmbedder:
    """LM Studio's OpenAI-compatible /v1/embeddings endpoint on this machine."""
    backend = "lmstudio"

    def __init__(self, base_url: str, model: str, *, document_prefix: str = "", query_prefix: str = "",
                 timeout: float = 120.0):
        if urlparse(base_url).hostname not in LOCAL_HOSTS:
            raise EmbedderError(f"the LM Studio endpoint must be on this machine (localhost); got {base_url}")
        self.url = base_url.rstrip("/") + "/embeddings"
        self.model_id = model
        self.document_prefix = document_prefix
        self.query_prefix = query_prefix
        self.timeout = timeout
        self._dim: int | None = None

    def _post(self, inputs: list[str]) -> list[list[float]]:
        req = urllib.request.Request(self.url, data=json.dumps({"model": self.model_id, "input": inputs}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            # no proxy: a system proxy could carry the text off this machine
            with _NO_PROXY.open(req, timeout=self.timeout) as r:
                data = json.load(r)
            rows = sorted(data["data"], key=lambda d: d["index"])
            vecs = [[float(x) for x in d["embedding"]] for d in rows]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise EmbedderError(f"LM Studio embeddings call to {self.url} failed: {exc}") from exc
        if len(vecs) != len(inputs):
            raise EmbedderError(f"LM Studio returned {len(vecs)} vectors for {len(inputs)} texts")
        return vecs

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._dim = len(self._post(["dimension probe"])[0])
        return self._dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._post([self.document_prefix + t for t in texts]) if texts else []

    def embed_query(self, text: str) -> list[float]:
        return self._post([self.query_prefix + text])[0]


class SentenceTransformerEmbedder:
    """In-process sentence-transformers model. The model download is its only network use; no text is sent."""
    backend = "sentence_transformers"

    def __init__(self, model: str, *, document_prefix: str = "", query_prefix: str = ""):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbedderError("sentence-transformers is not installed: pip install sentence-transformers, "
                                "or use the lmstudio backend") from exc
        self.model_id = model
        self.document_prefix = document_prefix
        self.query_prefix = query_prefix
        self._model = SentenceTransformer(model)

    @property
    def dim(self) -> int:
        return int(self._model.get_sentence_embedding_dimension())

    def _encode(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in v] for v in self._model.encode(texts, normalize_embeddings=True)]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode([self.document_prefix + t for t in texts]) if texts else []

    def embed_query(self, text: str) -> list[float]:
        return self._encode([self.query_prefix + text])[0]


def load_config(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def make_embedder(cfg: dict) -> Embedder:
    backend = cfg.get("backend")
    if backend == "fake":
        return FakeEmbedder()
    if backend == "lmstudio":
        c = cfg.get("lmstudio") or {}
        if not c.get("model"):
            raise EmbedderError("config lmstudio.model is required")
        return LMStudioEmbedder(c.get("base_url", "http://localhost:1234/v1"), c["model"],
                                document_prefix=c.get("document_prefix", ""), query_prefix=c.get("query_prefix", ""))
    if backend == "sentence_transformers":
        c = cfg.get("sentence_transformers") or {}
        if not c.get("model"):
            raise EmbedderError("config sentence_transformers.model is required")
        return SentenceTransformerEmbedder(c["model"], document_prefix=c.get("document_prefix", ""),
                                           query_prefix=c.get("query_prefix", ""))
    raise EmbedderError(f"unknown embedder backend {backend!r} (lmstudio, sentence_transformers or fake)")
