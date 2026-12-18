"""按当前 `_SECONDHAND` 规则重算存量 chunk 的 is_secondhand（原地 UPDATE，不碰索引）。

为什么需要它：`is_secondhand` 是在 `add_chunk()` 入库时算好写死的，规则一改，
老数据不会自己更新。而门禁的「二手来源不能单独支撑 A/B 级表述」依赖这个标记——
标记错了，门禁就是瞎的（体检报告 §2：1747 条带引用的 chunk 只标出 71 条）。

只改这一列，不改 `text`/`seg_text`，所以**不需要重建索引**。
用法：
    python -m kb.reflag_secondhand            # 看差异
    python -m kb.reflag_secondhand --apply    # 落库
"""
from __future__ import annotations

import argparse
import sys

from .chunk import _SECONDHAND
from .common import PUBLIC_DB, connect


def main() -> None:
    ap = argparse.ArgumentParser(description="重算 is_secondhand")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = connect(PUBLIC_DB)
    try:
        rows = con.execute(
            "SELECT chunk_uid, is_secondhand, text FROM chunk WHERE kind='claim'").fetchall()
        turn_on, turn_off = [], []
        for r in rows:
            want = 1 if _SECONDHAND.search(r["text"] or "") else 0
            if want and not r["is_secondhand"]:
                turn_on.append(r["chunk_uid"])
            elif not want and r["is_secondhand"]:
                turn_off.append(r["chunk_uid"])
        print(f"claim chunk {len(rows)}：新标二手 {len(turn_on)}，"
              f"撤销旧标记 {len(turn_off)}")
        if args.apply:
            con.executemany("UPDATE chunk SET is_secondhand=1 WHERE chunk_uid=?",
                            [(u,) for u in turn_on])
            con.executemany("UPDATE chunk SET is_secondhand=0 WHERE chunk_uid=?",
                            [(u,) for u in turn_off])
            con.commit()
            n = con.execute("SELECT COUNT(*) FROM chunk WHERE is_secondhand=1").fetchone()[0]
            print(f"已更新；全库 is_secondhand=1 共 {n} 条")
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
