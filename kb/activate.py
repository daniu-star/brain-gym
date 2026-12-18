"""切换线上快照（serving 指针一行 UPDATE，秒级生效）。

用法：
  python -m kb.activate --show              # 看当前线上快照
  python -m kb.activate --snapshot v2       # 切到 v2
  python -m kb.activate --snapshot bootstrap # 回滚

只改 kb_meta.sqlite3 的 serving 表；不动任何数据，随时可切回。
"""
from __future__ import annotations

import argparse
import json

from .common import META_DB, connect


def current() -> str | None:
    con = connect(META_DB)
    try:
        row = con.execute("SELECT public_snapshot FROM serving WHERE id=1").fetchone()
    finally:
        con.close()
    return row[0] if row else None


def info(snapshot: str) -> dict:
    """读取某快照的索引元数据，用来确认「切过去之后真的是它」。"""
    con = connect(META_DB)
    try:
        row = con.execute(
            "SELECT snapshot_id, n_docs, n_chunks, status FROM corpus_snapshot WHERE snapshot_id=?",
            (snapshot,),
        ).fetchone()
    finally:
        con.close()
    return dict(zip(["snapshot_id", "n_docs", "n_chunks", "status"], row)) if row else {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    cur = current()
    if a.show or not a.snapshot:
        print(f"serving = {cur}")
        if cur:
            print(json.dumps(info(cur), ensure_ascii=False))
        return

    from .index import activate

    activate(a.snapshot)
    print(f"serving: {cur} -> {current()}")
    print(json.dumps(info(a.snapshot), ensure_ascii=False))


if __name__ == "__main__":
    main()
