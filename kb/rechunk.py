"""重建某个快照的 chunk（索引 v2 用）。

## 为什么从 bootstrap 的 chunk 重切，而不是从原文重切

对象库（`kb/objects/sha256/`）里存的是 **JATS 原始 XML**，清洗是在 `kb/fetch.py` 里
「读到内存 → 转 markdown → 立刻切块」，落盘的只有未清洗的 XML。直接从对象库重切，
会把 `<subj-group>` `<xref>` 之类的标签切进 chunk（v2 第一次就是这么翻车的：
16 053 条 claim 里混着 XML 片段，`sec_path` 还全成了 NULL）。

而 bootstrap 的 chunk 文本是干净的、`sec_path` 是当时从 JATS `<sec>` 结构里算准的。
所以正确做法是：**把 bootstrap 的 chunk 按 (doc, sec_path) 拼回小节文本，再用新规则重切**。
这样只改「怎么切」，不动「切的是什么」。

## 新规则修了什么（对照 09-EVIDENCE-AUDIT §7）

1. 分号不再当句末（`common._SENT_SPLIT` 已改）→ 「p < .01; η2 = .05」不再被劈成两句；
2. 单句/单段超长时按空白硬切（`chunk._units.push`）→ 不再有万字块；
3. `parents.build` 先判后加 → parent 不再超 1400 字；
4. 规范节名重置层级（`chunk._CANON_SEC`）→ `Introduction > Discussion` 之类 1386 条错误层级清零。

用法：
  python -m kb.rechunk --snapshot v2            # 以 bootstrap 为源重切
"""
from __future__ import annotations

import argparse
import re
import time

from . import chunk as ch
from .common import META_DB, PUBLIC_DB, connect, has_cjk, ulid
from .parents import build as build_parents

SRC_DEFAULT = "bootstrap"


def _ensure_snapshot(con_pub, con_meta, snapshot_id: str) -> None:
    row = con_meta.execute(
        "SELECT snapshot_id FROM corpus_snapshot WHERE snapshot_id=?", (snapshot_id,)
    ).fetchone()
    if row:
        return
    con_meta.execute(
        "INSERT INTO corpus_snapshot(snapshot_id,created_at,embedding_model,dim,"
        "chunker_ver,status,parent_id,n_docs,n_chunks) VALUES(?,?,?,?,?,?,?,?,?)",
        (snapshot_id, time.strftime("%Y-%m-%d %H:%M:%S"), "BAAI/bge-m3", 1024,
         "chunker-v2", "draft", SRC_DEFAULT, 0, 0),
    )
    con_meta.commit()


def _join(parts: list[str]) -> str:
    """把同小节的 fragment 拼回去。中文之间不插空格，中英交界插一个空格。"""
    out = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if not out:
            out = p
        elif has_cjk(out[-1]) and has_cjk(p[0]):
            out += p
        else:
            out += " " + p
    return out


def _merge_small(units: list[str]) -> list[str]:
    """把相邻的短单元并到 MIN_MERGE 以上（与 bootstrap 的行为保持一致）。"""
    out: list[str] = []
    buf = ""
    for u in units:
        if not buf:
            buf = u
            continue
        if len(buf) < ch.MIN_MERGE and len(buf) + len(u) <= ch.MAX_PARA:
            buf = buf + (" " if not (has_cjk(buf[-1]) and has_cjk(u[0])) else "") + u
        else:
            out.append(buf)
            buf = u
    if buf:
        out.append(buf)
    return out


_NUM = re.compile(r"^\d+(?:\.\d+)*\.?\s+")


def _norm_sec(sec: str) -> str:
    """修 bootstrap 留下的层级错位：`Background > Discussion > X` 只保留最后一个规范节名起的部分。
    顺手去掉 JATS 带出来的 "3. " / "3.5. " 编号。"""
    parts = [p.strip() for p in (sec or "").split(" > ") if p.strip()]
    parts = [_NUM.sub("", p) for p in parts]
    last = -1
    for i, p in enumerate(parts):
        if ch._CANON_SEC.match(p):
            last = i
    if last > 0:
        parts = parts[last:]
    return " > ".join(parts) or "Body"


def _kind(sec: str) -> str:
    s = (sec or "").lower()
    if re.search(r"reference|bibliograph|参考文献|acknowledg|致谢", s):
        return "ref"
    if s.startswith("abstract") or s == "摘要":
        return "abstract"
    return "claim"


def rechunk(snapshot_id: str = "v2", src: str = SRC_DEFAULT) -> dict:
    con_pub = connect(PUBLIC_DB)
    con_meta = connect(META_DB)
    _ensure_snapshot(con_pub, con_meta, snapshot_id)

    docs = [r["doc_uid"] for r in con_pub.execute(
        "SELECT DISTINCT doc_uid FROM chunk WHERE snapshot_id=? AND retired_at IS NULL",
        (src,)).fetchall()]

    con_pub.execute("DELETE FROM chunk WHERE snapshot_id=?", (snapshot_id,))
    con_pub.commit()

    t0 = time.time()
    n_chunks = 0
    for i, doc_uid in enumerate(docs, 1):
        rows = con_pub.execute(
            "SELECT sec_path, ord, text, page FROM chunk "
            "WHERE doc_uid=? AND snapshot_id=? AND retired_at IS NULL "
            "ORDER BY rowid", (doc_uid, src)).fetchall()
        secs: dict[str, list] = {}
        order: list[str] = []
        for r in rows:
            sec = _norm_sec(r["sec_path"] or "Body")
            if sec not in secs:
                secs[sec] = []
                order.append(sec)
            secs[sec].append(r)

        for sec in order:
            parts = [r["text"] for r in secs[sec]]
            page = secs[sec][0]["page"]
            text = _join(parts)
            units = _merge_small(ch._units(text))
            kind = _kind(sec)
            for j, u in enumerate(units):
                uid = ch.add_chunk(con_pub, doc_uid, u, sec_path=sec, ord=j, kind=kind,
                                   page=page, snapshot_id=snapshot_id)
                if uid:
                    n_chunks += 1
        if i % 10 == 0:
            print(f"  {i}/{len(docs)} docs, {n_chunks} chunks", flush=True)
        con_pub.commit()

    # FTS 是 external-content 表，删过行之后整表重建一次最省事也最不容易错位
    con_pub.execute("INSERT INTO chunk_fts(chunk_fts) VALUES('rebuild')")
    con_pub.commit()
    con_meta.execute(
        "UPDATE corpus_snapshot SET n_docs=?, n_chunks=?, chunker_ver=? WHERE snapshot_id=?",
        (len(docs), n_chunks, "chunker-v2", snapshot_id))
    con_meta.commit()

    st_p = build_parents(snapshot_id, reset=True)
    n_parent = st_p.get("parents", 0)
    con_pub.close()
    con_meta.close()
    return {"docs": len(docs), "chunks": n_chunks, "parents": n_parent,
            "seconds": round(time.time() - t0, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="v2")
    ap.add_argument("--src", default=SRC_DEFAULT)
    a = ap.parse_args()
    st = rechunk(a.snapshot, a.src)
    print(f"\n{st}")


if __name__ == "__main__":
    main()
