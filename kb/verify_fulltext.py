"""体检：抓回来的全文到底是不是这篇文献。

背景：Europe PMC 的 `DOI:"..."` 检索有时会返回同批次/同刊的另一篇（真实事故：
`10.1525/collabra.203`「Near and Far Transfer…二阶元分析」抓回来的是流感病毒 NEP 磷酸化论文），
而 `epmc_fulltext()` 过去只校验根元素，不校验内容 → 库里出现「标题是 A、正文是 B」的 full 文档，
台账与检索都会把它当成真证据。这比抓不到更危险。

做法（可逆、不删数据）：
1. 对每个 `fulltext_status='full'` 的文档，取前 5 块文本，算**标题词召回**；
2. 召回 < 阈值（默认 0.35）判 `suspect`；
3. `--apply` 时把它的 chunk 打上 `retired_at`（检索默认过滤），doc 改 `fulltext_status='failed'`、
   `parse_note` 记 `wrong_article:<召回率>`。原始文本仍在库里，可随时撤销。

用法：
    python -m kb.verify_fulltext              # 只看
    python -m kb.verify_fulltext --apply      # 落库
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request

from .common import PUBLIC_DB, connect, ulid

STOP = {"the", "and", "for", "with", "from", "that", "this", "are", "was", "were",
        "study", "effect", "effects", "cognitive", "training", "memory", "attention"}


def _tokens(s: str | None) -> set[str]:
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", " ", (s or "").lower())
    return {w for w in s.split() if len(w) > 3 and w not in STOP}


def _epmc_title(pmcid: str) -> str | None:
    """按 PMCID 反查 Europe PMC 的元数据标题。用于识破「DOI 对、PMCID 错」。"""
    expr = f"PMCID:{pmcid}"
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
           + urllib.parse.urlencode({"query": expr, "format": "json",
                                     "resultType": "core", "pageSize": "1"}))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ResnapBot/0.1 (+kb)"})
        data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
        res = (data.get("resultList") or {}).get("result") or []
        return res[0].get("title") if res else None
    except Exception:
        return None


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def survey(threshold: float = 0.35, limit: int | None = None) -> list[dict]:
    con = connect(PUBLIC_DB)
    try:
        docs = list(con.execute(
            "SELECT doc_uid, title, doi, parse_note FROM doc "
            "WHERE fulltext_status='full' ORDER BY doc_uid"))
        if limit:
            docs = docs[:limit]
        out = []
        for d in docs:
            rows = con.execute(
                "SELECT text FROM chunk WHERE doc_uid=? AND retired_at IS NULL LIMIT 5",
                (d["doc_uid"],)).fetchall()
            body = " ".join((r["text"] or "") for r in rows)
            want = _tokens(d["title"])
            if not want or not body:
                continue
            got = _tokens(body)
            hit = len(want & got) / len(want)

            # 主判据：拿 stored title 与「该 PMCID 在 Europe PMC 里的标题」比。
            # 词召回会被高频学术词糊住（实测错抓那篇的召回是 1.00），Jaccard 才分得开。
            m = re.search(r"epmc:(PMC\d+)", d["parse_note"] or "")
            jac, epmc_title = None, None
            if m:
                epmc_title = _epmc_title(m.group(1))
                time.sleep(0.15)
                if epmc_title:
                    jac = round(_jaccard(want, _tokens(epmc_title)), 3)
            suspect = (jac is not None and jac < 0.35) or (jac is None and hit < threshold)
            out.append({"doc_uid": d["doc_uid"], "title": d["title"],
                        "doi": d["doi"], "note": d["parse_note"],
                        "recall": round(hit, 3), "title_jaccard": jac,
                        "epmc_title": epmc_title, "suspect": suspect})
        return out
    finally:
        con.close()


def apply_fix(items: list[dict]) -> int:
    con = connect(PUBLIC_DB)
    try:
        n = 0
        for it in items:
            if not it["suspect"]:
                continue
            ts = ulid()
            con.execute("UPDATE chunk SET retired_at=? WHERE doc_uid=? AND retired_at IS NULL",
                        (ts, it["doc_uid"]))
            con.execute(
                "UPDATE doc SET fulltext_status='failed', parse_note=? WHERE doc_uid=?",
                (f"wrong_article:{it['recall']};" + (it["note"] or "")[:120], it["doc_uid"]))
            n += 1
        con.commit()
        return n
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="全文与标题一致性体检")
    ap.add_argument("--threshold", type=float, default=0.35)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    items = survey(args.threshold, args.limit)
    bad = [i for i in items if i["suspect"]]
    print(f"检查 {len(items)} 篇 full，可疑 {len(bad)} 篇（阈值 {args.threshold}）")
    for i in sorted(bad, key=lambda x: (x.get("title_jaccard") or 1.0))[:20]:
        print(f"  jac={i.get('title_jaccard')}  {(i['title'] or '')[:50]}")
        if i.get("epmc_title"):
            print(f"        PMC 实际标题：{i['epmc_title'][:70]}")
    if args.apply:
        n = apply_fix(items)
        print(f"已下线 {n} 篇（chunk 打 retired_at，doc 标 failed）")


if __name__ == "__main__":
    sys.exit(main())
