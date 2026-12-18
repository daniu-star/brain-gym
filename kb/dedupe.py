"""清掉"同一文档里一模一样的块"，只留一份。

为什么必须清：检索候选池是 `k*4` 的固定名额，重复块会把名额吃光，
短文档（只有 4 条 abstract 的经典文献）永远排不进来——实测 H13 就是这么丢的。
查询期去重能兜住结果，但兜不住"池子被占"这个事实，所以要在库里清一遍。

保留哪一份（顺序即优先级）：
1. `kind='claim'` 优于 `abstract` 优于 `ref`——claim 是切分后的正文句，抽象块带 `<b>` 标签；
2. `sec_path` 非空且不是 `References` 的优先（参考文献块不应代表正文）；
3. `ord` 小的优先；
4. `chunk_uid` 字典序小的优先（ULID，等价于时间稳定）。

会同步改写 `claim_sources.chunk_uid`（在 META_DB），否则台账会指向已 retire 的块。
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from .common import META_DB, PUBLIC_DB, connect

_KIND_RANK = {"claim": 0, "abstract": 1, "ref": 2}


def _rank(row) -> tuple:
    kind = (row["kind"] or "")
    sec = (row["sec_path"] or "")
    bad_sec = 1 if (not sec or "References" in sec) else 0
    return (_KIND_RANK.get(kind, 3), bad_sec, row["ord"] or 0, row["chunk_uid"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="bootstrap")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    con = connect(PUBLIC_DB)
    rows = con.execute(
        "SELECT chunk_uid, doc_uid, kind, sec_path, ord, text_norm "
        "FROM chunk WHERE retired_at IS NULL AND snapshot_id=? "
        "ORDER BY doc_uid, text_norm", (a.snapshot,)).fetchall()

    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["doc_uid"], r["text_norm"]), []).append(r)

    dup = {k: v for k, v in groups.items() if len(v) > 1}
    extra = sum(len(v) - 1 for v in dup.values())
    print(f"live={len(rows)} 组={len(groups)} 重复组={len(dup)} 可删={extra}")
    if a.dry_run:
        sample = list(dup.values())[:3]
        for g in sample:
            print(" 示例:", g[0]["doc_uid"], len(g), "份",
                  [(x["kind"], x["ord"], (x["sec_path"] or "")[:18]) for x in g])
            print("   留:", _rank(sorted(g, key=_rank)[0])[-1])
        return

    if not dup:
        print("nothing to do")
        return

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    keep_map: dict[str, str] = {}      # retired_uid -> keeper_uid
    retired = 0
    for g in dup.values():
        ordered = sorted(g, key=_rank)
        keeper = ordered[0]["chunk_uid"]
        for x in ordered[1:]:
            keep_map[x["chunk_uid"]] = keeper
            con.execute("UPDATE chunk SET retired_at=? WHERE chunk_uid=?", (now, x["chunk_uid"]))
            retired += 1
    con.commit()

    # 台账里的来源要跟着搬，否则 claim 指向已 retire 的块
    moved = 0
    if keep_map:
        m = connect(META_DB)
        for old, new in keep_map.items():
            cur = m.execute("UPDATE claim_sources SET chunk_uid=? WHERE chunk_uid=?", (new, old))
            moved += cur.rowcount or 0
        m.commit()
        m.close()

    print(f"已 retire {retired} 条；claim_sources 改指 {moved} 条")
    print(f"剩下 live: {con.execute('SELECT count(*) FROM chunk WHERE retired_at IS NULL AND snapshot_id=?', (a.snapshot,)).fetchone()[0]}")
    con.close()


if __name__ == "__main__":
    main()
