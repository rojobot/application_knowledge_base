"""SQLite store for one index: chunks, item links, artifacts, FTS5 keywords and sqlite-vec vectors."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import struct
import subprocess
from pathlib import Path

import sqlite_vec

from rag.chunk import Artifact, Chunk

REPO = Path(__file__).resolve().parents[2]
INDEX_ROOT = REPO / "data" / "index"
SCHEMA_VERSION = "1"
IGNORE_LINE = "/data/index/"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files(source_path TEXT PRIMARY KEY, sha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks(
  rid INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, source_path TEXT NOT NULL,
  source_sha TEXT NOT NULL, heading_path TEXT NOT NULL, guide TEXT NOT NULL, part_no TEXT NOT NULL,
  release TEXT NOT NULL, printed_pages TEXT NOT NULL, pdf_pages TEXT NOT NULL, url TEXT NOT NULL,
  flags TEXT NOT NULL, text TEXT NOT NULL, embed_sha TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chunks_source ON chunks(source_path);
CREATE INDEX IF NOT EXISTS chunks_embed_sha ON chunks(embed_sha);
CREATE TABLE IF NOT EXISTS chunk_items(rid INTEGER NOT NULL, item_id TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chunk_items_item ON chunk_items(item_id);
CREATE INDEX IF NOT EXISTS chunk_items_rid ON chunk_items(rid);
CREATE TABLE IF NOT EXISTS artifacts(item_id TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
  source_path TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS artifacts_item ON artifacts(item_id);
CREATE INDEX IF NOT EXISTS artifacts_source ON artifacts(source_path);
CREATE VIRTUAL TABLE IF NOT EXISTS fts_chunks USING fts5(heading_path, text);
"""
# English function words left out of the keyword query, so "how are accrual rules set up" ranks on its content words.
# Content words that are common in REX ("set", "plan", "absence") are not listed: they still carry meaning.
STOPWORDS = frozenset("""
a an the and or but if of at by for with from in into on onto off out up down over under to as than then so
is are was were be been being am do does did done doing have has had having can could will would shall should may
might must how what when where which who whom whose why this that these those there here it its i me my we our
you your he him his she her they them their not no
""".split())
_COLS = ("id", "kind", "source_path", "source_sha", "heading_path", "guide", "part_no", "release",
         "printed_pages", "pdf_pages", "url", "flags", "text")


class StoreError(RuntimeError):
    pass


def index_path(index: str, root: Path = INDEX_ROOT) -> Path:
    if index == "public":
        return Path(root) / "public.db"
    if index == "private":
        return Path(root) / "private" / "private.db"
    raise StoreError(f"unknown index {index!r}")


def embed_sha(chunk: Chunk) -> str:
    return hashlib.sha256(chunk.embed_text().encode("utf-8")).hexdigest()


def _check_ignored(root: Path) -> None:
    """The real index folder must be git-ignored before anything is written there."""
    if Path(root).resolve() != INDEX_ROOT.resolve():
        return
    gi = REPO / ".gitignore"
    lines = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    if IGNORE_LINE not in (ln.strip() for ln in lines):
        raise StoreError(f"{IGNORE_LINE} is not in .gitignore; refusing to write an index git could pick up")


def _git_ignored(path: Path) -> bool:
    """True only when git says the path is ignored; any failure (outside the repo, no git) counts as not ignored."""
    try:
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", str(Path(path).resolve())],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


class Store:
    def __init__(self, index: str, *, root: Path = INDEX_ROOT, private_ok: bool = False, readonly: bool = False,
                 _allow_any_root: bool = False):
        if index not in ("public", "private"):
            raise StoreError(f"unknown index {index!r}")
        if index == "private" and not private_ok:
            raise StoreError("the private index opens only in private mode")
        _check_ignored(root)
        if (index == "private" and not _allow_any_root and Path(root).resolve() != INDEX_ROOT.resolve()
                and not _git_ignored(index_path(index, root))):
            raise StoreError(f"the private index may live only in {INDEX_ROOT} or a git-ignored folder; "
                             f"{index_path(index, root)} is not git-ignored")
        self.index = index
        self.path = index_path(index, root)
        if readonly:
            if not self.path.exists():
                raise StoreError(f"no {index} index at {self.path}; run rex_ingest.py first")
            self.db = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        if not readonly:
            self.db.executescript(SCHEMA)

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    # ------------------------------------------------------------------ meta and embedder

    def meta(self) -> dict[str, str]:
        return dict(self.db.execute("SELECT key, value FROM meta"))

    def set_meta(self, key: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    def _has_vectors(self) -> bool:
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'vec_chunks'").fetchone() is not None

    def _require_vectors(self) -> None:
        if not self._has_vectors():
            raise StoreError("the index has no embedder set; call set_embedder first")

    def check_embedder(self, model_id: str, dim: int) -> None:
        m = self.meta()
        if (m.get("model_id"), m.get("dim")) != (model_id, str(dim)):
            raise StoreError(f"the {self.index} index was built with {m.get('model_id')} (dim {m.get('dim')}); "
                             f"the configured embedder is {model_id} (dim {dim}). Rerun rex_ingest.py --rebuild.")

    def set_embedder(self, backend: str, model_id: str, dim: int, *, rebuild: bool = False) -> None:
        m = self.meta()
        if rebuild:
            self.clear()
        elif m.get("model_id") and (m["model_id"], m["dim"]) != (model_id, str(dim)):
            self.check_embedder(model_id, dim)
        with self.db:
            for k, v in {"backend": backend, "model_id": model_id, "dim": str(dim),
                         "schema_version": SCHEMA_VERSION}.items():
                self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
            self.db.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks USING vec0(embedding float[{int(dim)}])")

    def clear(self) -> None:
        with self.db:
            self.db.execute("DROP TABLE IF EXISTS vec_chunks")
            for table in ("chunks", "chunk_items", "artifacts", "files", "fts_chunks", "meta"):
                self.db.execute(f"DELETE FROM {table}")

    # ------------------------------------------------------------------ writing

    def file_shas(self) -> dict[str, str]:
        return dict(self.db.execute("SELECT source_path, sha FROM files"))

    def _delete_source(self, source_path: str) -> None:
        rids = [r for (r,) in self.db.execute("SELECT rid FROM chunks WHERE source_path = ?", (source_path,))]
        for rid in rids:
            self.db.execute("DELETE FROM chunk_items WHERE rid = ?", (rid,))
            self.db.execute("DELETE FROM fts_chunks WHERE rowid = ?", (rid,))
            if self._has_vectors():
                self.db.execute("DELETE FROM vec_chunks WHERE rowid = ?", (rid,))
        self.db.execute("DELETE FROM chunks WHERE source_path = ?", (source_path,))
        self.db.execute("DELETE FROM artifacts WHERE source_path = ?", (source_path,))

    def replace_file(self, source_path: str, sha: str, chunks: list[Chunk], vectors: list[list[float]],
                     artifacts: list[Artifact]) -> None:
        """Replace everything one source file contributed, in one transaction."""
        self._require_vectors()
        if len(chunks) != len(vectors):
            raise StoreError(f"{source_path}: {len(chunks)} chunks but {len(vectors)} vectors")
        with self.db:
            self._delete_source(source_path)
            for c, v in zip(chunks, vectors):
                row = [getattr(c, col) for col in _COLS]
                row[_COLS.index("flags")] = json.dumps(c.flags)
                cur = self.db.execute(f"INSERT INTO chunks({', '.join(_COLS)}, embed_sha) "
                                      f"VALUES ({', '.join('?' * (len(_COLS) + 1))})", row + [embed_sha(c)])
                rid = cur.lastrowid
                self.db.executemany("INSERT INTO chunk_items VALUES (?, ?)",
                                    [(rid, i) for i in dict.fromkeys(c.item_ids)])
                self.db.execute("INSERT INTO fts_chunks(rowid, heading_path, text) VALUES (?, ?, ?)",
                                (rid, c.heading_path, c.text))
                self.db.execute("INSERT INTO vec_chunks(rowid, embedding) VALUES (?, ?)",
                                (rid, sqlite_vec.serialize_float32(v)))
            self.db.executemany("INSERT INTO artifacts VALUES (?, ?, ?, ?)",
                                [(a.item_id, a.path, a.kind, source_path) for a in dict.fromkeys(artifacts)])
            self.db.execute("INSERT OR REPLACE INTO files VALUES (?, ?)", (source_path, sha))

    def remove_file(self, source_path: str) -> None:
        with self.db:
            self._delete_source(source_path)
            self.db.execute("DELETE FROM files WHERE source_path = ?", (source_path,))

    # ------------------------------------------------------------------ reading

    def vectors_by_embed_sha(self, shas: list[str]) -> dict[str, list[float]]:
        """Stored vectors for chunks whose embedded text has these sha256 values (to skip re-embedding)."""
        if not self._has_vectors():
            return {}
        out: dict[str, list[float]] = {}
        uniq = list(dict.fromkeys(shas))
        for i in range(0, len(uniq), 500):
            batch = uniq[i:i + 500]
            rows = self.db.execute(f"SELECT embed_sha, MIN(rid) FROM chunks WHERE embed_sha IN "
                                   f"({', '.join('?' * len(batch))}) GROUP BY embed_sha", batch).fetchall()
            for sha, rid in rows:
                blob = self.db.execute("SELECT embedding FROM vec_chunks WHERE rowid = ?", (rid,)).fetchone()
                if blob:
                    out[sha] = list(struct.unpack(f"{len(blob[0]) // 4}f", blob[0]))
        return out

    def vector_search(self, vector: list[float], k: int) -> list[tuple[int, float]]:
        self._require_vectors()
        return [(rid, dist) for rid, dist in self.db.execute(
            "SELECT rowid, distance FROM vec_chunks WHERE embedding MATCH ? AND k = ? ORDER BY distance",
            (sqlite_vec.serialize_float32(vector), int(k)))]

    def keyword_search(self, query: str, k: int, extra: tuple[str, ...] | list[str] = ()) -> list[tuple[int, float]]:
        """BM25 over the words of the query, OR the `extra` words or phrases (synonyms; a phrase must match whole).
        Function words (STOPWORDS) are dropped unless the query has nothing else."""
        words = re.findall(r"\w+", query)
        words = [w for w in words if w.lower() not in STOPWORDS] or words
        terms = [f'"{t}"' for t in words]
        for phrase in extra:
            words = re.findall(r"\w+", phrase)
            if words:
                terms.append('"' + " ".join(words) + '"')
        terms = list(dict.fromkeys(terms))
        if not terms:
            return []
        match = " OR ".join(terms)
        return [(rid, score) for rid, score in self.db.execute(
            "SELECT rowid, bm25(fts_chunks) FROM fts_chunks WHERE fts_chunks MATCH ? "
            "ORDER BY bm25(fts_chunks) LIMIT ?", (match, int(k)))]

    def rids_of_kind(self, rids, kind: str) -> set[int]:
        """The rids among `rids` whose chunk has this kind."""
        rids = list(rids)
        out: set[int] = set()
        for i in range(0, len(rids), 500):
            batch = rids[i:i + 500]
            out.update(r for (r,) in self.db.execute(
                f"SELECT rid FROM chunks WHERE kind = ? AND rid IN ({', '.join('?' * len(batch))})", [kind, *batch]))
        return out

    def rids_for_item(self, item_id: str) -> list[int]:
        return [r for (r,) in self.db.execute(
            "SELECT DISTINCT rid FROM chunk_items WHERE item_id = ? ORDER BY rid", (item_id,))]

    def rids_for_prefix(self, prefix: str) -> list[int]:
        like = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        return [r for (r,) in self.db.execute(
            "SELECT DISTINCT rid FROM chunk_items WHERE item_id LIKE ? ESCAPE '\\' ORDER BY rid", (like,))]

    def _item_ids(self, rid: int) -> list[str]:
        return [i for (i,) in self.db.execute("SELECT item_id FROM chunk_items WHERE rid = ? ORDER BY rowid", (rid,))]

    def _row_to_chunk(self, rid: int, row: tuple) -> Chunk:
        values = dict(zip(_COLS, row))
        values["flags"] = json.loads(values["flags"])
        return Chunk(index=self.index, item_ids=self._item_ids(rid), **values)

    def chunk(self, rid: int) -> Chunk:
        row = self.db.execute(f"SELECT {', '.join(_COLS)} FROM chunks WHERE rid = ?", (rid,)).fetchone()
        if row is None:
            raise StoreError(f"no chunk with rid {rid}")
        return self._row_to_chunk(rid, row)

    def chunk_by_id(self, chunk_id: str) -> Chunk | None:
        row = self.db.execute(f"SELECT rid, {', '.join(_COLS)} FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        return None if row is None else self._row_to_chunk(row[0], row[1:])

    def artifacts_for(self, item_ids: list[str]) -> list[Artifact]:
        ids = list(dict.fromkeys(item_ids))
        if not ids:
            return []
        rows = self.db.execute(f"SELECT DISTINCT item_id, path, kind FROM artifacts WHERE item_id IN "
                               f"({', '.join('?' * len(ids))}) ORDER BY path, item_id", ids)
        return [Artifact(*r) for r in rows]

    def guide_releases(self) -> list[tuple[str, str]]:
        return list(self.db.execute(
            "SELECT DISTINCT guide, release FROM chunks WHERE kind = 'guide_topic' AND guide != ''"))

    def source_paths(self) -> list[str]:
        return [p for (p,) in self.db.execute("SELECT DISTINCT source_path FROM chunks ORDER BY source_path")]

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
