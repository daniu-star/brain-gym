"""父子切分：把已有 chunk 归拢成 parent（小节级上下文），retrieval 命中 child，交付时给 parent。

为什么需要父子两层（01-SPEC §4.2）：
- child（200–400 字）适合向量与 FTS：语义集中，噪声少；
- parent（≤1400 字的连续小节）才是人读得懂的上下文：一句话单独拎出来常常缺主语；
- 只做 child 会「背景段被召回、结果段没召回」；只做 parent 会让向量摊薄成主题词。

这个模块不重新切分正文，只**在现有 child 之上补一层 parent**：
1. 按 (doc_uid, sec_path) 分组，同组内按 ord 顺序累加，超过 PARENT_MAX 就断开；
2. 写 parent 行，并把 child 的 parent_uid 填上。

用法：
    python -m kb.parents build --snapshot bootstrap    # 建 parent 并回填 child.parent_uid
    python -m kb.parents stats --snapshot bootstrap
"""
from __future__ import annotations

import argparse
import sys

from .common import PUBLIC_DB, connect, ulid

PARENT_MAX = 1400      # 一个 parent 的字数上限
PARENT_MIN = 200       # 短于这个数就和下一段并进同一个 parent（避免一句一个 parent）

DDL = [
    """
    CREATE TABLE IF NOT EXISTS parent (
      parent_uid   TEXT PRIMARY KEY,
      doc_uid      TEXT NOT NULL,
      snapshot_id  TEXT NOT NULL,
      sec_path     TEXT,
      ord          INTEGER NOT NULL,
      kind         TEXT,
      text         TEXT NOT NULL,
      page         INTEGER,
      n_children   INTEGER DEFAULT 0
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_parent_doc ON parent(doc_uid, snapshot_id)",
    "CREATE INDEX IF NOT EXISTS ix_parent_snap ON parent(snapshot_id)",
]


def ensure_schema(con) -> None:
    for ddl in DDL:
        con.execute(ddl)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(chunk)")}
    if "parent_uid" not in cols:
        con.execute("ALTER TABLE chunk ADD COLUMN parent_uid TEXT")
    con.execute("CREATE INDEX IF NOT EXISTS ix_chunk_parent ON chunk(parent_uid)")
    con.commit()


def build(snapshot_id: str = "bootstrap", *, reset: bool = True) -> dict:
    """为快照里的每个 (doc, sec_path) 建 parent，并回填 child.parent_uid。"""
    con = connect(PUBLIC_DB)
    try:
        ensure_schema(con)
        if reset:
            con.execute("UPDATE chunk SET parent_uid=NULL WHERE snapshot_id=?", (snapshot_id,))
            con.execute("DELETE FROM parent WHERE snapshot_id=?", (snapshot_id,))

        docs = [r["doc_uid"] for r in con.execute(
            "SELECT DISTINCT doc_uid FROM chunk WHERE snapshot_id=? ORDER BY doc_uid",
            (snapshot_id,))]
        n_parent = n_child = 0
        for doc in docs:
            rows = list(con.execute(
                "SELECT chunk_uid, sec_path, ord, kind, text, page FROM chunk "
                "WHERE doc_uid=? AND snapshot_id=? AND retired_at IS NULL "
                "AND kind!='ref' ORDER BY ord", (doc, snapshot_id)))
            group: list[dict] = []
            pord = 0

            def flush():
                nonlocal n_parent, n_child, pord
                if not group:
                    return
                body = "\n\n".join(g["text"] for g in group)
                if len(body) < 40:
                    group.clear()
                    return
                puid = ulid()
                con.execute(
                    "INSERT INTO parent(parent_uid,doc_uid,snapshot_id,sec_path,ord,kind,text,page,n_children)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (puid, doc, snapshot_id, group[0]["sec_path"], pord,
                     group[0]["kind"], body, group[0]["page"], len(group)))
                con.executemany("UPDATE chunk SET parent_uid=? WHERE chunk_uid=?",
                                [(puid, g["chunk_uid"]) for g in group])
                n_parent += 1
                n_child += len(group)
                pord += 1
                group.clear()

            for r in rows:
                # 小节变了就断开
                if group and r["sec_path"] != group[0]["sec_path"]:
                    flush()
                new_len = len(r["text"])
                size = sum(len(g["text"]) for g in group)
                # 先判后加：早前是「先 append 再判超」，于是 73.8% 的 parent 超过上限、最长 23330 字。
                if group and size + new_len > PARENT_MAX:
                    flush()
                group.append(dict(r))
            flush()

        con.commit()
        return {"snapshot": snapshot_id, "docs": len(docs),
                "parents": n_parent, "children": n_child}
    finally:
        con.close()


def stats(snapshot_id: str = "bootstrap") -> dict:
    con = connect(PUBLIC_DB)
    try:
        ensure_schema(con)
        p = con.execute("SELECT COUNT(*) FROM parent WHERE snapshot_id=?", (snapshot_id,)).fetchone()[0]
        c = con.execute("SELECT COUNT(*) FROM chunk WHERE snapshot_id=? AND kind!='ref'",
                        (snapshot_id,)).fetchone()[0]
        linked = con.execute(
            "SELECT COUNT(*) FROM chunk WHERE snapshot_id=? AND parent_uid IS NOT NULL",
            (snapshot_id,)).fetchone()[0]
        avg = con.execute(
            "SELECT AVG(LENGTH(text)), AVG(n_children) FROM parent WHERE snapshot_id=?",
            (snapshot_id,)).fetchone()
        return {"parents": p, "children": c, "linked": linked,
                "avg_parent_chars": round(avg[0] or 0),
                "avg_children_per_parent": round(avg[1] or 0, 2)}
    finally:
        con.close()


def siblings(con, parent_uid: str, exclude: str | None = None) -> list[dict]:
    """同一 parent 下的兄弟 chunk（按 ord）。用于「同小节里换个块」的补救。"""
    if not parent_uid:
        return []
    sql = ("SELECT chunk_uid, doc_uid, text, sec_path, page, ord FROM chunk "
           "WHERE parent_uid=? AND retired_at IS NULL")
    args: list = [parent_uid]
    if exclude:
        sql += " AND chunk_uid!=?"
        args.append(exclude)
    sql += " ORDER BY ord"
    return [dict(r) for r in con.execute(sql, args)]


def main() -> None:
    ap = argparse.ArgumentParser(description="父子切分：parent 归拢与统计")
    ap.add_argument("cmd", choices=["build", "stats"])
    ap.add_argument("--snapshot", default="bootstrap")
    ap.add_argument("--no-reset", action="store_true")
    args = ap.parse_args()
    if args.cmd == "build":
        print(build(args.snapshot, reset=not args.no_reset))
    print(stats(args.snapshot))


if __name__ == "__main__":
    sys.exit(main())
