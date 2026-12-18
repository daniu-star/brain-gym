"""知识库「完成度」一屏体检：一条命令回答「现在搭到哪了」。

为什么单独做：分散在 evaluate / ledger / index_append 各处的数字，
拼起来才能判断"能不能交付"。这里只做汇总，不写库、不跑推理，
所以随时可以跑，也能进 CI 当门禁（`--strict` 时任一硬指标不达标就退出 1）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .common import PUBLIC_DB, connect

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "kb" / "index" / "bootstrap"
EVAL_GLOB = "kb/eval_*_h.json"


def _latest_eval() -> dict | None:
    files = sorted((ROOT / "kb").glob("eval_*_h.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    try:
        d = json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None
    d["_file"] = files[-1].name
    return d


def collect(snapshot: str = "bootstrap") -> dict:
    con = connect(PUBLIC_DB)
    q = lambda sql, *a: con.execute(sql, a).fetchone()[0]  # noqa: E731

    docs = dict(con.execute(
        "SELECT fulltext_status, count(*) FROM doc GROUP BY 1").fetchall())
    total = sum(docs.values())

    # 必须按 snapshot 过滤：`v2` 是当年切分实验的分支，它的块和 bootstrap 并存，
    # 不过滤会把两套快照加在一起（31175 而不是 20049），看起来像"多了 1.2 万条"。
    live = q("SELECT count(*) FROM chunk WHERE retired_at IS NULL AND snapshot_id=?", snapshot)
    ref = q("SELECT count(*) FROM chunk WHERE retired_at IS NULL AND snapshot_id=? AND kind='ref'", snapshot)
    dup_groups = q("""SELECT count(*) FROM (
        SELECT 1 FROM chunk WHERE retired_at IS NULL AND snapshot_id=?
        GROUP BY doc_uid, text_norm HAVING count(*) > 1)""", snapshot)
    nearlong = q("""SELECT count(DISTINCT doc_uid) FROM (
        SELECT doc_uid FROM chunk WHERE retired_at IS NULL AND snapshot_id=?
        GROUP BY doc_uid HAVING count(*) > 150)""", snapshot)
    other = dict(con.execute(
        "SELECT snapshot_id, count(*) FROM chunk WHERE retired_at IS NULL "
        "AND snapshot_id<>? GROUP BY 1", (snapshot,)).fetchall())

    claims = dict(con.execute(
        "SELECT strength, count(*) FROM claim WHERE retired_at IS NULL GROUP BY 1"
    ).fetchall()) if con.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='claim'"
    ).fetchone()[0] else {}

    idx_n, appended = 0, None
    meta = INDEX / "index.json"
    if meta.exists():
        try:
            d = json.loads(meta.read_text(encoding="utf-8"))
            idx_n = int(d.get("n") or 0)
            appended = d.get("appended_at")
        except Exception:
            pass

    con.close()
    return {"snapshot": snapshot, "docs": docs, "total": total, "live": live,
            "ref": ref, "dup_groups": dup_groups, "long_docs": nearlong,
            "other_snapshots": other,
            "claims": claims, "indexed": idx_n, "appended_at": appended,
            "eval": _latest_eval()}


def render(st: dict) -> None:
    d = st["docs"]
    full = d.get("full", 0)
    pct = 100.0 * full / max(st["total"], 1)
    print("== 语料 ==")
    print(f"  doc       {st['total']} 篇")
    print(f"  全文      {full} 篇 ({pct:.0f}%)   摘要级 {d.get('abstract_only',0)}   失败 {d.get('failed',0)}")
    print(f"  chunk     {st['live']} 条 live（{st['snapshot']} 快照；参考文献块 {st['ref']} 条）")
    if st.get("other_snapshots"):
        print("  （另有快照 " + "、".join(f"{k}:{v}" for k, v in st["other_snapshots"].items())
              + " 条，不参与检索）")
    print(f"  重复组    {st['dup_groups']} 组（同 doc 同文本）")
    print(f"  超长文档  {st['long_docs']} 篇（>150 块，会挤占候选池）")

    print("== 索引 ==")
    gap = st["live"] - st["indexed"]
    print(f"  已编码    {st['indexed']} 条")
    print(f"  与 chunk 表差值 {gap:+d}" + ("  ← 需跑 index_append" if gap > 0 else "  ✓"))
    if st["appended_at"]:
        print(f"  上次补写  {st['appended_at']}")

    if st["claims"]:
        print("== 结论台账 ==")
        order = ["A", "B", "C", "D"]
        print("  " + "  ".join(f"{k}:{st['claims'].get(k,0)}"
                               for k in order if k in st["claims"]))

    ev = st["eval"]
    if ev:
        s = (ev.get("stats") or {})
        print(f"== 评测（{ev.get('_file')}，留出集） ==")
        for k, label in (("citation_accuracy", "标题命中"),
                         ("citation_accuracy_text", "正文命中"),
                         ("citation_accuracy_quote3", "前三引文命中"),
                         ("verbatim_rate", "逐句逐字"),
                         ("refuse_accuracy", "拒答正确"),
                         ("false_refuse_rate", "误拒率")):
            if k in s:
                print(f"  {label:<8} {s[k]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--snapshot", default="bootstrap")
    ap.add_argument("--strict", action="store_true",
                    help="硬指标不达标退出 1（供 CI/交付前自检）")
    a = ap.parse_args()
    st = collect(a.snapshot)
    if a.json:
        print(json.dumps({k: v for k, v in st.items()}, ensure_ascii=False, indent=1, default=str))
    else:
        render(st)

    if a.strict:
        ev = (st.get("eval") or {}).get("stats") or {}
        bad: list[str] = []
        if st["live"] != st["indexed"]:
            bad.append(f"索引与 chunk 表差 {st['live'] - st['indexed']} 条")
        if ev.get("false_refuse_rate", 0) > 0:
            bad.append("存在误拒")
        if ev.get("forbidden_rate", 0) > 0:
            bad.append("存在越界放行")
        if ev.get("verbatim_rate", 1) < 0.95:
            bad.append("逐句逐字率 < 0.95")
        if bad:
            print("不达标：" + "；".join(bad), file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
