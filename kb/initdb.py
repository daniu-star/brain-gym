"""建库：创建三库与全部表。

幂等：已存在则只补缺表。用法：python -m kb.initdb
"""
from __future__ import annotations

import sys

from .common import INTERNAL_DB, META_DB, PUBLIC_DB, connect, ensure_dirs, ulid

DOC_CHUNK_DDL = [
    """
    CREATE TABLE IF NOT EXISTS doc (
      doc_uid       TEXT PRIMARY KEY,
      doi           TEXT,
      title         TEXT NOT NULL,
      title_fp      TEXT NOT NULL,
      year          INTEGER,
      journal       TEXT,
      authors       TEXT,
      study_type    TEXT,
      evidence_level INTEGER,
      license       TEXT,
      license_rank  INTEGER DEFAULT 3,
      source_url    TEXT,
      oa_url        TEXT,
      retrieved_at  TEXT NOT NULL,
      content_hash  TEXT,
      fulltext_status TEXT,
      retracted_at  TEXT,
      parse_note    TEXT,
      cited_by_count INTEGER DEFAULT 0
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_doc_doi ON doc(doi) WHERE doi IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS ix_doc_fp ON doc(title_fp)",
    """
    CREATE TABLE IF NOT EXISTS chunk (
      chunk_uid     TEXT PRIMARY KEY,
      doc_uid       TEXT NOT NULL REFERENCES doc(doc_uid),
      snapshot_id   TEXT NOT NULL,
      sec_path      TEXT,
      ord           INTEGER NOT NULL,
      kind          TEXT,
      text          TEXT NOT NULL,
      text_norm     TEXT NOT NULL,
      seg_text      TEXT,
      page          INTEGER,
      sent_spans    TEXT,
      evidence_level INTEGER,
      has_number    INTEGER DEFAULT 0,
      is_secondhand INTEGER DEFAULT 0,
      superseded_at TEXT,
      retired_at    TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_chunk_doc ON chunk(doc_uid)",
    "CREATE INDEX IF NOT EXISTS ix_chunk_snap ON chunk(snapshot_id, retired_at)",
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts USING fts5(
      text_norm, seg_text,
      content='chunk', content_rowid='rowid',
      tokenize='unicode61 remove_diacritics 2'
    )
    """,
]

META_DDL = [
    """
    CREATE TABLE IF NOT EXISTS corpus_snapshot (
      snapshot_id     TEXT PRIMARY KEY,
      created_at      TEXT NOT NULL,
      embedding_model TEXT NOT NULL,
      dim             INTEGER NOT NULL,
      chunker_ver     TEXT NOT NULL,
      status          TEXT NOT NULL,
      parent_id       TEXT,
      n_docs          INTEGER,
      n_chunks        INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS serving (
      id INTEGER PRIMARY KEY CHECK (id = 1),
      public_snapshot TEXT,
      internal_snapshot TEXT,
      updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS constants (
      const_key   TEXT PRIMARY KEY,
      value       TEXT NOT NULL,
      scale       TEXT,
      nature      TEXT NOT NULL,
      formula_ref TEXT,
      owner       TEXT,
      note        TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS claims (
      claim_id    TEXT PRIMARY KEY,
      const_key   TEXT,
      statement   TEXT NOT NULL,
      forbidden   TEXT,
      scope       TEXT,
      status      TEXT NOT NULL,
      strength    TEXT,
      layer       TEXT,
      reviewer    TEXT,
      reviewed_at TEXT,
      valid_to_snapshot TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS claim_sources (
      claim_id  TEXT NOT NULL REFERENCES claims(claim_id),
      chunk_uid TEXT NOT NULL,
      relation  TEXT NOT NULL,
      quote     TEXT,
      PRIMARY KEY (claim_id, chunk_uid)
    )
    """,
    "CREATE TABLE IF NOT EXISTS sync_state (channel TEXT PRIMARY KEY, cursor TEXT, updated_at TEXT)",
    """
    CREATE TABLE IF NOT EXISTS fetch_queue (
      uid TEXT PRIMARY KEY,
      doi TEXT,
      url TEXT,
      status TEXT,
      retry_count INTEGER DEFAULT 0,
      next_retry_at TEXT,
      err TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit (
      ts TEXT NOT NULL, actor TEXT, action TEXT, entity TEXT, entity_id TEXT,
      before_hash TEXT, after_hash TEXT, snapshot_id TEXT, reason TEXT
    )
    """,
]


def build(db_path: str, ddl: list[str]) -> None:
    con = connect(db_path)
    try:
        for stmt in ddl:
            con.execute(stmt)
        con.commit()
    finally:
        con.close()


def init() -> dict[str, str]:
    ensure_dirs()
    build(PUBLIC_DB, DOC_CHUNK_DDL)
    build(INTERNAL_DB, DOC_CHUNK_DDL)
    build(META_DB, META_DDL)

    con = connect(META_DB)
    try:
        con.execute(
            "INSERT OR IGNORE INTO serving(id, public_snapshot, internal_snapshot, updated_at)"
            " VALUES (1, NULL, NULL, datetime('now'))"
        )
        con.commit()
    finally:
        con.close()

    return {"public": PUBLIC_DB, "internal": INTERNAL_DB, "meta": META_DB}


def new_snapshot(embedding_model: str = "BAAI/bge-m3", dim: int = 1024,
                 chunker_ver: str = "v1", status: str = "draft") -> str:
    sid = ulid()
    con = connect(META_DB)
    try:
        cur = con.execute("SELECT public_snapshot FROM serving WHERE id=1").fetchone()
        parent = cur["public_snapshot"] if cur else None
        con.execute(
            "INSERT INTO corpus_snapshot(snapshot_id, created_at, embedding_model, dim,"
            " chunker_ver, status, parent_id) VALUES (?,?,?,?,?,?,?)",
            (sid, __import__("datetime").datetime.utcnow().isoformat(timespec="seconds"),
             embedding_model, dim, chunker_ver, status, parent),
        )
        con.commit()
    finally:
        con.close()
    return sid


if __name__ == "__main__":
    paths = init()
    for k, v in paths.items():
        print(f"{k:9s} {v}")
    print("snapshot:", new_snapshot())
    sys.exit(0)
