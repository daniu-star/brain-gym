"""切分与入库 chunk。

规则（见 01-SPEC §4）：
- 单元=段落；>600 字按句切；相邻 <180 字且同小节合并
- 不跨小节；参考文献/致谢独立成块
- 中文 200–400 字 / 英文 120–250 词；不做字符重叠
- 每块存 sent_spans（相对本块的字符偏移），供 claim 级定位
"""
from __future__ import annotations

import json
import re

from .common import (META_DB, connect, has_cjk, numbers_in, seg_text,
                     split_sentences, text_norm, ulid)

CJK_TARGET = (200, 400)
EN_TARGET = (120, 250)
MAX_PARA = 600
MIN_MERGE = 180

_SEC_LINE = re.compile(r"^(#{1,4})\s+(.*)$")
# 规范节名：命中就把层级重置回顶层（见 chunk_document 里的注释）
_CANON_SEC = re.compile(
    r"^(abstract|summary|introduction|background|related work|"
    r"materials? and methods?|methods?|methodology|participants|measures?|procedure|"
    r"results?|results? and discussion|discussion|general discussion|conclusions?|"
    r"limitations?|implications?|future (?:work|directions)|"
    r"references?|bibliography|acknowledg\w*|appendix|supplementary)\b", re.I)
_REF_HEAD = re.compile(r"^(references|reference list|bibliography|参考文献|致谢|acknowledg)", re.I)
# 「这句是在转述别人的研究，还是它自己在报结果？」
# 旧版只有 5 个英文短语，实测 1747 条带引用的 chunk 里只标出 71 条（体检报告 §2）。
# 认知论文最常用的其实是四种句式，这里都补上：
#   ① 明确的作者-年份："(Smith et al., 2019)" / "Smith et al. (2019)"
#   ② 被动态转述："has been shown / have been reported"
#   ③ 综述性归因："studies have shown / meta-analyses suggest / for a review"
#   ④ 数字引文标记："[6–8, 10,12]"
_SECONDHAND = re.compile(
    r"(previous studies?|prior (?:work|studies|research)|earlier (?:research|studies)|"
    r"研究者(?:发现|指出|认为)|已有研究|前人研究|according to|as reported by|"
    r"(?:studies|research|evidence|work|findings)\s+(?:have|has)\s+"
    r"(?:shown|found|reported|demonstrated|suggested)|"
    r"(?:has|have)\s+been\s+(?:shown|reported|demonstrated|found)|"
    r"it\s+is\s+(?:well\s+)?(?:established|known|documented)|"
    r"(?:meta-analys\w+|systematic reviews?|reviews?)\s+(?:have\s+)?"
    r"(?:shown|found|suggest|indicate)|for\s+a\s+review|reviewed\s+in|"
    r"\([A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.?|and\s+[A-Z][A-Za-z\-]+))?,?\s*"
    r"(?:19|20)\d{2}[a-z]?\)|"
    r"[A-Z][A-Za-z\-]+\s+(?:et\s+al\.?|and\s+[A-Z][A-Za-z\-]+)\s*"
    r"\((?:19|20)\d{2}[a-z]?\)|"
    r"\[\d+(?:\s*[–\-,]\s*\d+)*\])", re.I)


def add_chunk(con, doc_uid: str, text: str, *, sec_path: str | None = None, ord: int = 0,
              kind: str = "claim", page: int | None = None,
              evidence_level: int | None = None, snapshot_id: str = "bootstrap",
              is_secondhand: int | None = None) -> str | None:
    """写一个 chunk + 同步 FTS。空文本返回 None。"""
    body = (text or "").strip()
    if len(body) < 40:
        return None
    uid = ulid()
    tn = text_norm(body)
    if is_secondhand is None:
        is_secondhand = 1 if _SECONDHAND.search(body) else 0
    con.execute(
        "INSERT INTO chunk(chunk_uid,doc_uid,snapshot_id,sec_path,ord,kind,text,text_norm,"
        "seg_text,page,sent_spans,evidence_level,has_number,is_secondhand)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (uid, doc_uid, snapshot_id, sec_path, ord, kind, body, tn, seg_text(body),
         page, json.dumps(split_sentences(body)), evidence_level,
         1 if numbers_in(body) else 0, is_secondhand),
    )
    rowid = con.execute("SELECT rowid FROM chunk WHERE chunk_uid=?", (uid,)).fetchone()[0]
    con.execute("INSERT INTO chunk_fts(rowid, text_norm, seg_text) VALUES (?,?,?)",
                (rowid, tn, seg_text(body)))
    return uid


def _units(text: str) -> list[str]:
    """段落切分；超长段落按句切到 <MAX_PARA，单句本身超长时按空白硬切。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out: list[str] = []

    def push(s: str) -> None:
        """单句/单段本身超过 MAX_PARA 时硬切，避免出现几万字的巨型 chunk。"""
        s = s.strip()
        while len(s) > MAX_PARA:
            cut = s.rfind(" ", 0, MAX_PARA)
            if cut < MAX_PARA // 2:
                cut = MAX_PARA
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if s:
            out.append(s)

    for p in paras:
        if len(p) <= MAX_PARA:
            out.append(p)
            continue
        buf = ""
        for a, b in split_sentences(p):
            s = p[a:b]
            if len(buf) + len(s) > MAX_PARA and buf:
                out.append(buf.strip())
                buf = ""
            if len(s) > MAX_PARA:
                if buf:
                    out.append(buf.strip())
                    buf = ""
                push(s)
                continue
            buf += s
        if buf.strip():
            out.append(buf.strip())
    return out


def _merge(units: list[str], lo: int, hi: int) -> list[str]:
    """把过短单元与邻居合并到 [lo, hi] 区间内。"""
    merged: list[str] = []
    buf = ""
    for u in units:
        cand = (buf + "\n\n" + u).strip() if buf else u
        if buf and (len(cand) > hi or len(buf) >= lo):
            merged.append(buf)
            buf = u
        else:
            buf = cand
    if buf:
        if merged and len(buf) < lo:
            merged[-1] = merged[-1] + "\n\n" + buf
        else:
            merged.append(buf)
    return merged


def chunk_document(con, doc_uid: str, text: str, *, evidence_level: int | None = None,
                   snapshot_id: str = "bootstrap") -> int:
    """把一篇全文按小节切成 chunk，返回写入数。

    输入约定：`## ` / `### ` 开头的行为小节标题（parse 阶段已把 PDF/HTML 归一化为此形式）。
    """
    lo, hi = CJK_TARGET if has_cjk(text) else EN_TARGET
    sections: list[tuple[str, list[str]]] = []
    cur_title = ""
    cur: list[str] = []
    stack: list[str] = []

    def flush():
        if cur:
            sections.append((cur_title, list(cur)))
        cur.clear()

    for line in (text or "").splitlines():
        m = _SEC_LINE.match(line)
        if m:
            flush()
            lvl = len(m.group(1))
            title = m.group(2).strip()
            # 解析结果里层级常是错的（`Introduction > Discussion` 406 块、`Method > Results` 30 块，
            # 因为正文里的 `### Discussion` 被挂到了没被识别的 `## Introduction` 下面）。
            # 规范节名一律回到顶层，不做父子拼接——这比修 51 篇的解析更稳。
            if _CANON_SEC.match(title):
                stack = [title]
            else:
                stack = stack[: lvl - 1] + [title]
            cur_title = " > ".join(stack)
            continue
        if line.strip():
            cur.append(line)
    flush()

    if not sections:
        sections = [("", _units(text))]

    ord_ = 0
    written = 0
    for title, lines in sections:
        body = "\n".join(lines)
        last = (title or "").split(" > ")[-1]
        is_ref = bool(_REF_HEAD.match(last)) or bool(_REF_HEAD.match(body[:60]))
        kind = "ref" if is_ref else "claim"
        units = _units(body)
        if not is_ref:
            units = _merge(units, lo, hi)
        for u in units:
            if add_chunk(con, doc_uid, u, sec_path=title or None, ord=ord_, kind=kind,
                         evidence_level=evidence_level, snapshot_id=snapshot_id):
                written += 1
                ord_ += 1
    return written


def update_counts(snapshot_id: str) -> None:
    """刷新快照的 doc/chunk 计数。"""
    meta = connect(META_DB)
    try:
        row = meta.execute("SELECT parent_id FROM corpus_snapshot WHERE snapshot_id=?",
                           (snapshot_id,)).fetchone()
        meta.execute("UPDATE corpus_snapshot SET n_docs=?, n_chunks=? WHERE snapshot_id=?",
                     (0, 0, snapshot_id))
        meta.commit()
    finally:
        meta.close()
