"""发现与入库：OpenAlex / Europe PMC → doc 表。

用法：
  python -m kb.ingest --query "near transfer cognitive training" --limit 20
  python -m kb.ingest --seed          # 用内置的 18 个主题跑一批
  python -m kb.ingest --doi 10.1037/a0029082

设计要点：
- 只写 doc 元数据，全文留待 fetch 阶段；本文件不抓 PDF。
- 幂等：doi 归一化后唯一；无 doi 用 title_fp。
- OpenAlex 已按请求计费（$0.0001/次），所以 select 只取需要的字段。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from .common import (META_DB, PUBLIC_DB, connect, norm_doi, put_object,
                     title_fingerprint, ulid)

MAILTO = os.environ.get("KB_MAILTO", "kb@resnap.app")
OA_KEY = os.environ.get("OPENALEX_KEY")  # 可选；无 key 受 $0.10/日限制
UA = f"ResnapKB/0.1 (mailto:{MAILTO})"

SELECT = ("id,doi,display_name,publication_year,authorships,primary_location,"
          "best_oa_location,type,abstract_inverted_index,cited_by_count")

# 18 个主题（对应采集组的检索主题表），英文检索词
SEEDS = [
    "near transfer cognitive training",
    "far transfer fluid intelligence training",
    "n-back working memory training",
    "n-back reliability practice effects",
    "sustained attention to response task",
    "mind wandering sustained attention",
    "symbol digit modalities test",
    "processing speed cognitive aging",
    "task switching executive control",
    "unity diversity executive functions",
    "paired associates learning memory",
    "minimal detectable change measurement",
    "intraclass correlation standard error of measurement",
    "statistical power effect size",
    "computerized cognitive testing validity",
    "Chinese version neuropsychological test normative",
    "brain training controversy",
    "cognitive training application healthy adults",
]


def _get(url: str, timeout: int = 25) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def invert_abstract(inv: dict | None) -> str:
    """OpenAlex 摘要以倒排索引给出，需还原成文本。"""
    if not inv:
        return ""
    pairs: list[tuple[int, str]] = []
    for word, positions in inv.items():
        for p in positions:
            pairs.append((p, word))
    pairs.sort()
    return " ".join(w for _, w in pairs)


def _classify(oa_type: str | None, title: str) -> tuple[str, int]:
    t = (title or "").lower()
    if "meta-analysis" in t or "meta analysis" in t:
        return "meta-analysis", 1
    if "systematic review" in t:
        return "review", 1
    if "randomized" in t or "randomised" in t or "rct" in t:
        return "rct", 2
    if "longitudinal" in t:
        return "longitudinal", 2
    if "review" in t:
        return "review", 2
    if oa_type == "preprint" or "preprint" in t:
        return "preprint", 3
    if oa_type in ("article", "journal-article"):
        return "cross-sectional", 3
    return "opinion", 4


def _license_rank(lic: str | None, is_oa: bool = False) -> tuple[str, int]:
    """无明确许可但确为 OA：按 01-SPEC §7 归 rank 2（free-to-read），不是 rank 3。"""
    if not lic:
        return ("oa-unknown", 2) if is_oa else ("unknown", 3)
    s = lic.lower()
    if any(k in s for k in ("cc0", "public-domain", "publicdomain")):
        return "CC0", 1
    if "by-sa" in s:
        return "CC-BY-SA", 1
    if "by-nc" in s or "by-nd" in s:
        return "CC-BY-NC" if "by-nc" in s else "CC-BY-ND", 2
    if re_by(s):
        return "CC-BY", 1
    if "elsevier" in s or "springer" in s or "wiley" in s:
        return "publisher-specific", 2
    return "unknown", 3


def re_by(s: str) -> bool:
    import re

    return bool(re.search(r"\bcc[- ]by\b(?![- ](nc|nd|sa))", s))


def upsert_doc(con, rec: dict) -> tuple[str, bool]:
    """返回 (doc_uid, created)。按 doi → title_fp 去重。"""
    doi = norm_doi(rec.get("doi"))
    fp = title_fingerprint(rec["title"])

    row = None
    if doi:
        row = con.execute("SELECT doc_uid FROM doc WHERE doi=?", (doi,)).fetchone()
    if row is None:
        row = con.execute("SELECT doc_uid FROM doc WHERE title_fp=?", (fp,)).fetchone()
    if row is not None:
        return row["doc_uid"], False

    uid = ulid()
    con.execute(
        "INSERT INTO doc(doc_uid,doi,title,title_fp,year,journal,authors,study_type,"
        "evidence_level,license,license_rank,source_url,oa_url,retrieved_at,"
        "fulltext_status,parse_note,cited_by_count)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            uid, doi, rec["title"], fp, rec.get("year"), rec.get("journal"),
            rec.get("authors"), rec["study_type"], rec["evidence_level"],
            rec["license"], rec["license_rank"], rec.get("source_url"),
            rec.get("oa_url"), datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "abstract_only", rec.get("note"), rec.get("cited_by_count") or 0,
        ),
    )
    # 摘要单独落 chunk（kind=abstract），使"只有摘要"的文献也能被检索但不能被当 claim
    if rec.get("abstract"):
        from .chunk import add_chunk

        add_chunk(con, uid, rec["abstract"], sec_path="Abstract", ord=0,
                  kind="abstract", page=None, evidence_level=rec["evidence_level"],
                  snapshot_id=rec.get("snapshot_id", "bootstrap"))
    return uid, True


def from_openalex(work: dict, snapshot_id: str) -> dict:
    oa = work.get("best_oa_location") or {}
    prim = (work.get("primary_location") or {}).get("source") or {}
    title = (work.get("display_name") or "").strip() or "(untitled)"
    stype, level = _classify(work.get("type"), title)
    lic, rank = _license_rank(oa.get("license"), bool(oa))
    authors = "; ".join(
        ((a.get("author") or {}).get("display_name") or "")
        for a in (work.get("authorships") or [])[:12]
    ).strip("; ")
    return {
        "doi": work.get("doi"),
        "title": title,
        "year": work.get("publication_year"),
        "journal": prim.get("display_name"),
        "authors": authors,
        "study_type": stype,
        "evidence_level": level,
        "license": lic,
        "license_rank": rank,
        "source_url": work.get("id"),
        "oa_url": oa.get("pdf_url") or oa.get("landing_page_url"),
        "abstract": invert_abstract(work.get("abstract_inverted_index")),
        "note": None,
        "cited_by_count": work.get("cited_by_count") or 0,
        "snapshot_id": snapshot_id,
    }


def search_openalex(query: str, limit: int = 25, snapshot_id: str = "bootstrap") -> list[dict]:
    params = {
        "filter": f"display_name.search:{query},type:article|review",
        "per-page": str(min(limit, 200)),
        "select": SELECT,
        "mailto": MAILTO,
    }
    if OA_KEY:
        params["api_key"] = OA_KEY
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    data = _get(url)
    return [from_openalex(w, snapshot_id) for w in data.get("results", [])]


def fetch_openalex_by_doi(doi: str, snapshot_id: str = "bootstrap") -> dict | None:
    url = f"https://api.openalex.org/works/doi:{doi}?select={SELECT}&mailto={MAILTO}"
    if OA_KEY:
        url += f"&api_key={OA_KEY}"
    try:
        return from_openalex(_get(url), snapshot_id)
    except Exception as e:  # 404 / 网络
        print(f"  ! {doi}: {e}", file=sys.stderr)
        return None


def search_epmc(query: str, limit: int = 25) -> list[dict]:
    params = {
        "query": f'{query} AND SRC:MED',
        "format": "json",
        "resultType": "core",
        "pageSize": str(min(limit, 1000)),
    }
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(params)
    data = _get(url)
    out = []
    for r in (data.get("resultList") or {}).get("result", []):
        title = (r.get("title") or "").strip()
        if not title:
            continue
        stype, level = _classify(r.get("pubType"), title)
        pmc_ids = (r.get("fullTextIdList") or {}).get("fullTextId") or []
        has_pmc = any(str(i).upper().startswith("PMC") for i in pmc_ids)
        lic, rank = _license_rank(r.get("license"), has_pmc or r.get("isOpenAccess") == "Y")
        out.append({
            "doi": r.get("doi"),
            "title": title,
            "year": int(r["pubYear"]) if str(r.get("pubYear", "")).isdigit() else None,
            "journal": (r.get("journalInfo") or {}).get("journal", {}).get("title"),
            "authors": "; ".join(a.get("fullName", "") for a in
                                 ((r.get("authorList") or {}).get("author") or [])[:12]),
            "study_type": stype,
            "evidence_level": level,
            "license": lic,
            "license_rank": rank,
            "source_url": f"https://europepmc.org/article/MED/{r.get('pmid')}" if r.get("pmid") else None,
            "_meta_source": "epmc",
            "oa_url": ((r.get("fullTextUrlList") or {}).get("fullTextUrl") or [{}])[0].get("url"),
            "abstract": (r.get("abstractText") or "")[:4000],
            "note": None,
            "cited_by_count": r.get("citedByCount") or 0,
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--query")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--doi")
    ap.add_argument("--limit", type=int, default=15)
    ap.add_argument("--source", default="openalex", choices=["openalex", "epmc"])
    ap.add_argument("--snapshot", default="bootstrap")
    a = ap.parse_args()

    con = connect(PUBLIC_DB)
    created = dup = 0
    try:
        recs: list[dict] = []
        if a.doi:
            r = fetch_openalex_by_doi(norm_doi(a.doi) or a.doi, a.snapshot)
            recs = [r] if r else []
        elif a.seed:
            for q in SEEDS:
                print(f"[seed] {q}")
                try:
                    got = (search_openalex(q, a.limit, a.snapshot) if a.source == "openalex"
                           else search_epmc(q, a.limit))
                except Exception as e:
                    print(f"  ! {e}", file=sys.stderr)
                    continue
                recs.extend(got)
                time.sleep(0.6)
        elif a.query:
            recs = (search_openalex(a.query, a.limit, a.snapshot) if a.source == "openalex"
                    else search_epmc(a.query, a.limit))
        else:
            ap.error("需要 --query / --seed / --doi 之一")

        for r in recs:
            _, isnew = upsert_doc(con, r)
            created += isnew
            dup += (not isnew)
        con.commit()
    finally:
        con.close()

    print(f"新增 {created} 篇，去重跳过 {dup} 篇")


if __name__ == "__main__":
    main()
