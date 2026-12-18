"""解析：DOI 元数据 → 全文文本（HTML/JATS/PDF）→ 归一化小节格式。

归一化目标格式（chunk.py 依赖它）：
    ## 小节标题
    段落…

用法：python -m kb.fetch --limit 20
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from .chunk import chunk_document
from .common import (META_DB, PUBLIC_DB, connect, has_cjk, norm_doi, put_object,
                     ulid)
from .ingest import MAILTO, UA

CORE_KEY = os.environ.get("CORE_KEY")


def _get(url: str, timeout: int = 30, accept: str = "*/*", retries: int = 2) -> tuple[bytes, dict]:
    """带退避重试。这台机器到部分域名的链路不稳（实测 WinError 10060 偶发）。"""
    last: Exception | None = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), dict(r.headers)
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            last = e
            if i < retries:
                time.sleep(1.5 * (i + 1))
    raise last if last else RuntimeError("unreachable")


# ------------------------------------------------------------------ Unpaywall

_PDF_HINT = re.compile(r"(pdf|download|fulltext|full-text|/article/file)", re.I)


def unpaywall_locations(doi: str) -> tuple[list[str], list[str], str | None]:
    """返回 (pdf 候选, landing 候选, 许可)。

    实测：大量 OA 记录没有 url_for_pdf，只有 landing_page。所以必须同时返回
    landing 候选，由调用方在落地页里找 PDF 链接——只认 url_for_pdf 会漏掉一半。
    """
    url = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={MAILTO}"
    try:
        data = json.loads(_get(url, accept="application/json")[0].decode("utf-8"))
    except Exception:
        return [], [], None
    pdfs: list[str] = []
    pages: list[str] = []
    lic = None
    locs = list(data.get("oa_locations") or [])
    best = data.get("best_oa_location")
    if best:
        locs.insert(0, best)
    for loc in locs:
        if not loc:
            continue
        if loc.get("url_for_pdf"):
            pdfs.append(loc["url_for_pdf"])
        u = loc.get("url_for_landing_page")
        if u:
            pages.append(u)
        lic = lic or loc.get("license")
    # 去重保序
    return list(dict.fromkeys(pdfs)), list(dict.fromkeys(pages)), lic


def find_pdf_on_page(page_url: str) -> tuple[bytes | None, str]:
    """在落地页里找 PDF：<a href> 里的 pdf/download，或 citation_pdf_url meta。"""
    try:
        raw, hdr = _get(page_url, timeout=12, accept="text/html,application/xhtml+xml", retries=0)
    except Exception as e:
        return None, f"page_fail:{type(e).__name__}"
    if raw.startswith(b"%PDF"):
        return raw, "page_is_pdf"
    html = raw.decode("utf-8", "replace")
    cands: list[str] = []
    m = re.search(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if m:
        cands.append(m.group(1))
    for m in re.finditer(r'href=["\']([^"\']+)["\']', html, re.I):
        href = m.group(1)
        if _PDF_HINT.search(href) and not href.lower().startswith(("mailto:", "javascript:")):
            cands.append(urllib.parse.urljoin(page_url, href))
    for c in list(dict.fromkeys(cands))[:3]:
        try:
            body, _ = _get(c, timeout=12, accept="application/pdf,*/*", retries=0)
        except Exception:
            continue
        if body.startswith(b"%PDF"):
            return body, "page_linked_pdf"
        sub = html_to_md(body)
        if sub:
            return None, "skipped_html"
    return None, "no_pdf_on_page"


# ------------------------------------------------------------------ Europe PMC

def _norm_doi(x: str | None) -> str:
    if not x:
        return ""
    x = x.strip().lower()
    x = re.sub(r"^https?://(dx\.)?doi\.org/", "", x)
    return x.rstrip(".,;")


def _title_tokens(t: str | None) -> set[str]:
    if not t:
        return set()
    t = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", " ", t.lower())
    return {w for w in t.split() if len(w) > 3}


def article_matches(xml: str, doi: str | None, title: str | None) -> tuple[bool, str]:
    """校验抓回来的全文到底是不是这篇文献。

    依据 JATS 头部的 `<article-id pub-id-type="doi">`；没有 DOI 时退回标题词重叠。
    重叠阈值 0.5：JATS 标题常有副标题差异，低于 0.5 基本可以判定不是同一篇。
    """
    want = _norm_doi(doi)
    if want:
        m = re.search(r'<article-id[^>]*pub-id-type="doi"[^>]*>\s*([^<]+?)\s*</article-id>',
                      xml, re.I)
        got = _norm_doi(m.group(1)) if m else ""
        if got:
            return (got == want), ("doi_ok" if got == want else f"doi_mismatch:{got}")
    m = re.search(r"<article-title[^>]*>(.*?)</article-title>", xml, re.S)
    got_title = re.sub(r"<[^>]+>", " ", m.group(1)) if m else ""
    a, b = _title_tokens(title), _title_tokens(got_title)
    if not a or not b:
        return True, "no_signal"     # 两边都没标题可对，放行但记账
    ov = len(a & b) / len(a)
    return ov >= 0.5, f"title_overlap:{ov:.2f}"


def epmc_fulltext(doi: str, title: str | None = None) -> tuple[str | None, str]:
    """返回 (xml_text, note)。200 不等于成功：缺全文时返回 <article type="advert">。"""
    try:
        q = urllib.parse.urlencode({"query": f'DOI:"{doi}"', "format": "json",
                                    "resultType": "core", "pageSize": "5"})
        # 超时必须压短：europepmc 这台机器上常年 TimeoutError，
        # 默认 30s×3 次会一个人吃光 75s 的单篇预算，把后面所有通道全跳过。
        data = json.loads(_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + q,
                               accept="application/json", timeout=8, retries=1)[0].decode("utf-8"))
    except Exception as e:
        return None, f"epmc_search_fail:{type(e).__name__}"
    if not ((data.get("resultList") or {}).get("result")) and title:
        # DOI 查不到时按标题模糊查一次（很多 OA 文章没登记 DOI 索引）
        try:
            t = re.sub(r"[^\\w\\s\u4e00-\u9fff]", " ", title)[:120]
            q2 = urllib.parse.urlencode({"query": f'TITLE:"{t}"', "format": "json",
                                         "resultType": "core", "pageSize": "5"})
            data = json.loads(_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                                   + q2, accept="application/json", timeout=8, retries=1)[0].decode("utf-8"))
        except Exception:
            return None, "epmc_title_search_fail"
    for r in (data.get("resultList") or {}).get("result", []):
        ids = (r.get("fullTextIdList") or {}).get("fullTextId") or []
        pmcid = next((i for i in ids if str(i).upper().startswith("PMC")), None)
        if not pmcid:
            continue
        try:
            raw, _ = _get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML",
                          accept="application/xml", timeout=40)
        except urllib.error.HTTPError as e:
            return None, f"epmc_fulltext_http_{e.code}"
        except Exception as e:
            return None, f"epmc_fulltext_{type(e).__name__}"
        head = raw[:2000].decode("utf-8", "replace")
        if "<article" not in head or 'article-type="advert"' in head:
            return None, "epmc_advert_page"
        body = raw.decode("utf-8", "replace")
        ok, why = article_matches(body, doi, title)
        if not ok:
            # 曾经踩过：DOI 命中不等于 PMCID 命中，抓到的是同刊/同批次的另一篇
            # （10.1525/collabra.203 拿到的是流感病毒 NEP 磷酸化论文），
            # 这种「抓错文」比抓不到更糟——它会让台账以为拿到了全文证据。
            continue
        return body, f"epmc:{pmcid}"
    return None, "epmc_no_pmcid"


# ------------------------------------------------------------------ PLOS

def plos_pdf(doi: str) -> bytes | None:
    if not doi.startswith("10.1371/"):
        return None
    url = f"https://journals.plos.org/plosone/article/file?id={doi}&type=printable"
    try:
        raw, hdr = _get(url, accept="application/pdf")
    except Exception:
        return None
    if not raw.startswith(b"%PDF"):
        return None
    return raw


# ------------------------------------------------- 免 key 的出版社直取
# 为什么需要这一段：Europe PMC 只覆盖有 PMC id 的（failed 里 74 篇 `epmc_no_pmcid`），
# Unpaywall 的 url_for_pdf 常常是 None（实测 MDPI 返回 `True None | https://doi.org/...`）。
# 而这几家**全 OA**，按 DOI 就能拿到全文，不需要任何 key / 额度。
# 实测（2026-12-08）：MDPI 916KB PDF、Frontiers 1.24MB HTML、PLOS 1.7MB PDF 均 200。

# ISSN 是 4+4 位（2076-3425）。写成 4+3 会匹配到 "2076-342" 然后卡在 "5" 上，
# 正则整体退化成完全不匹配——我第一次就是这么写成 `{4}-{3}` 的。
_MDPI_PDF_LINK = re.compile(r'href="(/[0-9]{4}-[0-9]{4}[0-9X]?/[^"]*?/pdf)"')


def mdpi_pdf(doi: str) -> bytes | None:
    """MDPI：doi.org 落地页里找 `/ISSN/卷/期/篇/pdf`，再取 PDF。

    不能直接用 `https://www.mdpi.com/resolver?doi=`（实测 404）。
    """
    if not doi.startswith("10.3390/"):
        return None
    try:
        page, _ = _get(f"https://doi.org/{doi}", accept="text/html")
    except Exception:
        return None
    m = _MDPI_PDF_LINK.search(page.decode("utf-8", "ignore"))
    if not m:
        return None
    try:
        raw, _ = _get("https://www.mdpi.com" + m.group(1), accept="application/pdf")
    except Exception:
        return None
    return raw if raw.startswith(b"%PDF") else None


def frontiers_html(doi: str) -> str | None:
    """Frontiers：`/articles/{doi}/full` 是完整正文 HTML（`/pdf` 会 IncompleteRead）。"""
    if not doi.startswith("10.3389/"):
        return None
    try:
        raw, _ = _get(f"https://www.frontiersin.org/articles/{doi}/full",
                      accept="text/html")
    except Exception:
        return None
    md = html_to_md(raw)
    return md or None


def bmc_pdf(doi: str) -> bytes | None:
    """BMC / Springer Open：`link.springer.com/content/pdf/{doi}.pdf`。

    实测部分 DOI 404（Springer 只对部分刊开直链），失败就交给下游兜底。
    """
    if not doi.startswith("10.1186/"):
        return None
    try:
        raw, _ = _get(f"https://link.springer.com/content/pdf/{doi}.pdf",
                      accept="application/pdf")
    except Exception:
        return None
    return raw if raw.startswith(b"%PDF") else None


# ------------------------------------------------------------------ 解析

_JATS_SEC = re.compile(r"<sec\b[^>]*>(.*?)</sec>", re.S)
_JATS_TITLE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.S)
_JATS_P = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t\u00a0]+")


def openalex_pdfs(doi: str, *, limit: int = 4) -> list[str]:
    """OpenAlex 各位置的 pdf 直链（免费、无需 key）。

    为什么单独一条通道：publisher 直取只覆盖 MDPI/Frontiers/BMC 这三家，
    而 failed 里剩下的是 Elsevier/APA/T&F 闭源刊——出版社站点不给，但
    作者仓库/预印本常常给。OpenAlex 的 `locations` 把这些位置都列出来了
    （Liverpool 机构库、OSF、PsyArXiv、PMC…），比 Unpaywall 的
    `url_for_pdf`（经常是 null）好用得多。

    OSF 的 landing page（`https://osf.io/9efqd`）不能直接当 PDF 用，
    统一改写成 `/download` 再取。
    """
    from urllib.parse import quote
    api = ("https://api.openalex.org/works/doi:" + quote(doi)
           + "?select=best_oa_location,locations")
    try:
        raw, _ = _get(api, accept="application/json")
    except Exception:
        return []
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return []

    urls: list[str] = []
    locs = [d.get("best_oa_location")] + list(d.get("locations") or [])
    for loc in locs:
        if not loc:
            continue
        pdf = loc.get("pdf_url")
        if pdf and pdf not in urls:
            urls.append(pdf)
        land = (loc.get("landing_page_url") or "").rstrip("/")
        if land.startswith("https://osf.io/") and "/download" not in land:
            cand = land + "/download"
            if cand not in urls:
                urls.append(cand)
    return urls[:limit]


def _clean(s: str) -> str:
    s = _TAG.sub(" ", s)
    s = (s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
          .replace("&#x2019;", "'").replace("&quot;", '"'))
    return _WS.sub(" ", s).strip()


def jats_to_md(xml: str) -> str:
    """JATS → `## 小节标题` + 段落。

    用 lxml 做**真正的层级遍历**：只有 sec 里的直属 p 归该 sec，
    嵌套 sec 的标题带完整路径（父 > 子），避免所有段落被挂到第一个标题下。
    """
    from lxml import etree

    try:
        root = etree.fromstring(xml.encode("utf-8"))
    except Exception:
        return ""

    def txt(el) -> str:
        return _WS.sub(" ", "".join(el.itertext())).strip()

    out: list[str] = []

    def emit(level: int, title: str) -> None:
        if title:
            out.append("#" * min(level + 2, 4) + " " + title)

    def walk(el, path: list[str], level: int) -> None:
        if level > 6:
            return
        for child in el:
            tag = etree.QName(child).localname if isinstance(child.tag, str) else ""
            if tag == "sec":
                t_el = child.find("title")
                title = txt(t_el) if t_el is not None else ""
                sub = path + ([title] if title else [])
                emit(level, title)
                # 直属段落（不含嵌套 sec 里的）
                for p in child.findall("p"):
                    body = txt(p)
                    if len(body) > 30:
                        out.append(body)
                for tw in child.findall("table-wrap"):
                    cap = tw.find("caption")
                    body = txt(cap) if cap is not None else ""
                    if len(body) > 20:
                        out.append("【表】" + body)
                walk(child, sub, level + 1)
            elif tag == "p":
                body = txt(child)
                if len(body) > 30:
                    out.append(body)
            elif tag in ("fig", "table-wrap"):
                cap = child.find("caption")
                body = txt(cap) if cap is not None else ""
                if len(body) > 20:
                    out.append("【图表】" + body)
            elif tag in ("ref-list", "ack", "back", "fn-group"):
                title = "References" if tag == "ref-list" else ("Acknowledgements" if tag == "ack" else "")
                emit(level, title)
                for p in child.iter():
                    if isinstance(p.tag, str) and etree.QName(p).localname == "mixed-citation":
                        body = txt(p)
                        if len(body) > 25:
                            out.append(body)
            elif tag in ("abstract",):
                t_el = child.find("title")
                emit(level, txt(t_el) if t_el is not None else "Abstract")
                for p in child.findall("p"):
                    body = txt(p)
                    if len(body) > 25:
                        out.append(body)

    body_el = root.find(".//body")
    abs_el = root.find(".//abstract")
    if abs_el is not None:
        walk(abs_el, ["Abstract"], 0)
    if body_el is not None:
        walk(body_el, [], 0)

    md = "\n\n".join(out)
    return md if len(md) > 500 else ""


_H_HINT = re.compile(
    r"^(abstract|introduction|background|method|methods|materials|results?|discussion|"
    r"conclusions?|references|limitations?|摘要|引言|前言|方法|结果|讨论|结论|参考文献)$", re.I)


def pdf_to_md(raw: bytes) -> str:
    """双栏按 x 中位线切列，页眉页脚剔除，连字符断词合并。"""
    try:
        import fitz  # PyMuPDF
    except Exception:
        return ""
    doc = fitz.open(stream=raw, filetype="pdf")
    parts: list[str] = []
    lines_all: list[str] = []
    for page in doc:
        H = page.rect.height
        blocks = page.get_text("blocks") or []
        mid = page.rect.width / 2
        left, right, full = [], [], []
        for b in blocks:
            x0, y0, x1, y1, text = b[0], b[1], b[2], b[3], b[4]
            t = _WS.sub(" ", (text or "").replace("\n", " ")).strip()
            if not t:
                continue
            if y0 < 0.06 * H or y1 > 0.94 * H:  # 页眉页脚
                if len(t) < 90:
                    continue
            if x1 <= mid * 1.02:
                left.append((y0, t))
            elif x0 >= mid * 0.98:
                right.append((y0, t))
            else:
                full.append((y0, t))
        for y, t in sorted(full):
            parts.append(t)
        for col in (left, right):
            for y, t in sorted(col):
                parts.append(t)
        lines_all.extend(t for _, t in sorted(full))
    doc.close()
    text = "\n".join(parts)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    # 粗粒度小节识别：单独成行且命中标题词
    out: list[str] = []
    for line in text.splitlines():
        t = line.strip()
        if 3 <= len(t) <= 60 and _H_HINT.match(t):
            out.append("## " + t)
        else:
            out.append(t)
    md = "\n\n".join(x for x in out if x)
    return md if len(md) > 1500 else ""


def html_to_md(raw: bytes) -> str:
    try:
        from bs4 import BeautifulSoup
    except Exception:
        return ""
    try:
        html = raw.decode("utf-8", "replace")
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
            tag.decompose()
        root = soup.find("article") or soup.find("main") or soup.body or soup
        out: list[str] = []
        for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
            t = el.get_text(" ", strip=True)
            if not t or len(t) < 25:
                continue
            if el.name.startswith("h"):
                out.append("## " + t)
            else:
                out.append(t)
        md = "\n\n".join(out)
        return md if len(md) > 1500 else ""
    except Exception:
        return ""


def parse_failure(md: str) -> str | None:
    body = re.sub(r"[#\s]", "", md or "")
    if len(body) < 1500:
        return "too_short"
    if body.count("\ufffd") / max(len(body), 1) > 0.03:
        return "mojibake"
    return None


# ------------------------------------------------------------------ 主流程

DOC_BUDGET_S = 75          # 单篇总时限：超时就标 failed，宁可下一轮再来


def fetch_one(con, row) -> str:
    t_start = time.time()
    doc_uid, doi = row["doc_uid"], row["doi"]
    if not doi:
        return "no_doi"
    notes: list[str] = []
    md = ""
    raw_obj: bytes | None = None

    xml, note = epmc_fulltext(doi, row['title'])
    notes.append(note)
    if xml:
        md = jats_to_md(xml)
        if md:
            raw_obj = xml.encode("utf-8")

    if not md:
        pdf = plos_pdf(doi)
        if pdf:
            md = pdf_to_md(pdf)
            raw_obj = raw_obj or pdf
            notes.append("plos_pdf")

    # 机构库/预印本：出版社不给的闭源刊，作者仓库常常给（OpenAlex 免费列出）
    if not md and time.time() - t_start < DOC_BUDGET_S:
        for pu in openalex_pdfs(doi):
            if time.time() - t_start > DOC_BUDGET_S:
                break
            try:
                raw, _ = _get(pu, accept="application/pdf,*/*")
            except Exception:
                continue
            if raw.startswith(b"%PDF"):
                md = pdf_to_md(raw)
                if md:
                    raw_obj = raw
                    notes.append("openalex_pdf")
                    break

    # 出版社直取：不需要 key，覆盖 failed 里最大的一批（10.3390/10.3389/10.1186）
    if not md and time.time() - t_start < DOC_BUDGET_S:
        for name, fn, kind in (("mdpi_pdf", mdpi_pdf, "pdf"),
                               ("bmc_pdf", bmc_pdf, "pdf"),
                               ("frontiers_html", frontiers_html, "html")):
            try:
                got_obj = fn(doi)
            except Exception:
                got_obj = None
            if not got_obj:
                continue
            md = pdf_to_md(got_obj) if kind == "pdf" else got_obj
            if md:
                raw_obj = raw_obj or (got_obj if isinstance(got_obj, bytes)
                                      else md.encode("utf-8"))
                notes.append(name)
                break

    if not md:
        pdfs, pages, lic = unpaywall_locations(doi)
        got = False
        for pu in pdfs[:2]:
            if time.time() - t_start > DOC_BUDGET_S:
                break
            try:
                raw, _ = _get(pu, accept="application/pdf,*/*")
            except Exception:
                continue
            if raw.startswith(b"%PDF"):
                md = pdf_to_md(raw)
                if md:
                    raw_obj, got = raw, True
                    notes.append("unpaywall_pdf")
                    break
        if not md and time.time() - t_start < DOC_BUDGET_S:
            for pu in pages[:3]:
                raw, why = find_pdf_on_page(pu)
                if raw:
                    md = pdf_to_md(raw)
                    if md:
                        raw_obj, got = raw, True
                        notes.append(f"landing_pdf:{why}")
                        break
        if not got and lic:
            notes.append(f"upw_lic:{lic}")

    if not md:
        con.execute("UPDATE doc SET fulltext_status='failed', parse_note=? WHERE doc_uid=?",
                    (";".join(notes)[:300], doc_uid))
        return "failed"

    bad = parse_failure(md)
    if bad:
        con.execute("UPDATE doc SET fulltext_status='failed', parse_note=? WHERE doc_uid=?",
                    (f"{bad};" + ";".join(notes)[:280], doc_uid))
        return bad

    sha = put_object(raw_obj or md.encode("utf-8"))
    con.execute("UPDATE doc SET content_hash=? WHERE doc_uid=?", (sha, doc_uid))
    # 清掉旧 chunk（重跑幂等）
    con.execute("DELETE FROM chunk_fts WHERE rowid IN (SELECT rowid FROM chunk WHERE doc_uid=? AND kind!='abstract')", (doc_uid,))
    con.execute("DELETE FROM chunk WHERE doc_uid=? AND kind!='abstract'", (doc_uid,))
    n = chunk_document(con, doc_uid, md, evidence_level=row["evidence_level"],
                       snapshot_id=row["snapshot_id"] if "snapshot_id" in row.keys() else "bootstrap")
    con.execute("UPDATE doc SET fulltext_status='full', parse_note=? WHERE doc_uid=?",
                ((";".join(notes) + f";chunks={n}")[:300], doc_uid))
    return f"full:{n}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--doi-prefix", default=None,
                    help="只跑某些 DOI 前缀，逗号分隔，如 10.3390,10.3389")
    a = ap.parse_args()

    con = connect(PUBLIC_DB)
    try:
        where = "fulltext_status IN ('abstract_only','failed')"
        if not a.retry_failed:
            where = "fulltext_status='abstract_only'"
        params: list = []
        if a.doi_prefix:
            pre = [x.strip() for x in a.doi_prefix.split(",") if x.strip()]
            where += " AND (" + " OR ".join("doi LIKE ?" for _ in pre) + ")"
            params += [p + "%" for p in pre]
        rows = con.execute(
            f"SELECT * FROM doc WHERE {where} AND doi IS NOT NULL "
            "ORDER BY evidence_level ASC, cited_by_count DESC, year DESC LIMIT ?",
            (*params, a.limit),
        ).fetchall()

        ok = fail = 0
        for r in rows:
            try:
                st = fetch_one(con, r)
            except Exception as e:                      # 单篇异常不拖垮整批
                st = f"error:{type(e).__name__}"
                con.execute("UPDATE doc SET fulltext_status='failed', parse_note=?"
                            " WHERE doc_uid=?", (st, r["doc_uid"]))
            con.commit()
            ok += st.startswith("full")
            fail += not st.startswith("full")
            print(f"  {(r['title'] or '')[:56]:56s} -> {st}", flush=True)
            time.sleep(0.35)
        print(f"全文成功 {ok} / 失败 {fail}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
