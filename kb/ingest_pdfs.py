"""把人工下载的 PDF 灌进库里——给"有机构权限的人"用的补洞通道。

用法：把 PDF 丢进 `docs/kb/papers/`，然后
    python -m kb.ingest_pdfs
    python -m kb.index_append --snapshot bootstrap   # 必须，否则新块只有 FTS

匹配顺序：
1. PDF 正文前 4000 字符里的 DOI（最可靠，`10.xxxx/...`）；
2. 文件名的 DOI；
3. 标题指纹（`title_fp`，去标点小写）与库内 title 的前 60 字符比对。

写入沿用 `kb.fetch.fetch_one()` 的落地逻辑（删旧非摘要块 → `chunk_document` →
`fulltext_status='full'`），所以重跑幂等，且不会搞出两套块。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from .common import PUBLIC_DB, connect
from .chunk import chunk_document
from .fetch import pdf_to_md, parse_failure, put_object

_DOI = re.compile(r"10\.\d{4,9}/[^\s\"'<>()\[\]，。；]+", re.I)


def _norm_doi(x: str) -> str:
    """DOI 归一：去前缀、去补充材料后缀（`/s1.`）、去尾部标点。"""
    x = x.strip().rstrip(".,;")
    x = re.sub(r"^https?://(dx\.)?doi\.org/", "", x, flags=re.I)
    x = re.sub(r"/(s\d+|pdf|full|epub|abstract)$", "", x, flags=re.I)
    return x.lower()


def _title_key(t: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", (t or "").lower())[:60]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="docs/kb/papers")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    root = Path(a.dir)
    pdfs = sorted(root.glob("**/*.pdf"))
    print(f"扫描 {root}：{len(pdfs)} 个 PDF")
    if not pdfs:
        print("把论文 PDF 放进这个目录再跑一次即可。")
        return

    con = connect(PUBLIC_DB)
    docs = con.execute("SELECT doc_uid, doi, title, evidence_level, fulltext_status FROM doc").fetchall()
    by_doi = {(_norm_doi(d["doi"])): d for d in docs if d["doi"]}
    by_title = {_title_key(d["title"]): d for d in docs}

    ok = bad = skip = 0
    for p in pdfs:
        raw = p.read_bytes()
        if not raw.startswith(b"%PDF"):
            print(f" 跳过（不是 PDF）：{p.name}")
            skip += 1
            continue
        md = pdf_to_md(raw)
        if not md:
            print(f" 解析失败：{p.name}")
            bad += 1
            continue
        why = parse_failure(md)
        if why:
            print(f" 解析质量不过关（{why}）：{p.name}")
            bad += 1
            continue

        hit = None
        # 顺序有讲究：DOI 在参考文献里也会出现，扫全文容易撞上"别人的 DOI"。
        # 所以先看页眉（前 3000 字符），再看文件名，再看标题，最后才扫全文。
        flat = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", md[:20000].lower())
        for m in _DOI.finditer(md[:3000]):
            d = by_doi.get(_norm_doi(m.group(0)))
            if d:
                hit, matched = d, "页眉 DOI"
                break

        if not hit:
            for m in _DOI.finditer(p.name):
                d = by_doi.get(_norm_doi(m.group(0)))
                if d:
                    hit, matched = d, "文件名 DOI"
                    break

        if not hit:
            # 出版社 PDF 首页常带 "Article"/"Review" 前缀，
            # 所以用「库内标题前 40 字符是否出现在 PDF 归一文本里」判断
            for d in docs:
                key = _title_key(d["title"])[:40]
                if len(key) >= 30 and key in flat:
                    hit, matched = d, "标题指纹"
                    break

        if not hit:
            for m in _DOI.finditer(md):
                d = by_doi.get(_norm_doi(m.group(0)))
                if d:
                    hit, matched = d, "全文 DOI（可能是参考文献，已降级）"
                    break

        if not hit:
            print(f" 库里没这题，跳过：{p.name}")
            skip += 1
            continue
        if a.dry_run:
            print(f" [dry] {matched} → {hit['fulltext_status']} {hit['doi']} {p.name}")
            ok += 1
            continue

        con.execute("DELETE FROM chunk_fts WHERE rowid IN "
                    "(SELECT rowid FROM chunk WHERE doc_uid=? AND kind!='abstract')", (hit["doc_uid"],))
        con.execute("DELETE FROM chunk WHERE doc_uid=? AND kind!='abstract'", (hit["doc_uid"],))
        n = chunk_document(con, hit["doc_uid"], md, evidence_level=hit["evidence_level"],
                           snapshot_id="bootstrap")
        sha = put_object(raw)
        con.execute("UPDATE doc SET fulltext_status='full', content_hash=?, parse_note=? WHERE doc_uid=?",
                    (sha, f"manual_pdf:{p.name};chunks={n}", hit["doc_uid"]))
        con.commit()
        print(f" 入库（{matched}）{p.name} → {n} 块")
        ok += 1

    con.close()
    print(f"\n成功 {ok} / 失败 {bad} / 跳过 {skip}")
    if ok and not a.dry_run:
        print("下一步必须跑：python -m kb.index_append --snapshot bootstrap")


if __name__ == "__main__":
    main()
