"""引用与拒答：把检索结果装配成「带 eid 的分句 + 证据表」。

本版（v1）做的是**可规则化的部分**：
- R1 证据不足、R2 相关度过低、R4 正负冲突、R5 越界词、R6 数字逐字命中
- 句级支撑用「词面重叠 + 数字一致」近似 entail（不是 NLI，见 04-STATUS 的已知缺口）

用法：
  python -m kb.answer "n-back 训练有远迁移吗"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys

from .common import numbers_in, text_norm
from .search import search

BANNED = ["诊断", "治疗", "治愈", "预防", "处方", "药物", "阿尔茨海默", "老年痴呆",
          "多动症", "ADHD", "抑郁", "焦虑症", "精神分裂", "脑损伤",
          "治好", "根治", "痊愈", "疗效", "吃药", "用药", "吃什么药",
          "什么药", "哪种药", "药能", "药物推荐", "补剂", "保健品"]

# 推荐/比价类：没有客观答案，且答了就是背书，一律拒
RECOMMEND = ["哪个牌子", "哪家", "买哪个", "最好用", "推荐一个", "值不值得买",
             "哪款", "best app", "which app", "should i buy"]

# 领域闸门：问句里连一个认知科学词都没有，就不是我们的语料能回答的问题。
# 这一条比「相关度阈值」可靠：dense 检索永远能返回 top-1，但 top-1 不等于相关。
DOMAIN_TERMS = [
    "认知", "记忆", "注意", "训练", "大脑", "脑力", "智力", "神经", "心理",
    "测验", "测试", "量表", "信度", "效度", "迁移", "练习", "反应时", "反应时间",
    "工作记忆", "切换", "抑制", "干扰", "睡眠", "睡", "疲劳", "困", "咖啡因",
    "冥想", "运动", "有氧", "情绪", "压力", "专注", "分心", "走神", "年龄",
    "老年", "儿童", "青少年", "常模", "效应量", "元分析", "随机", "对照",
    "n-back", "SART", "SDMT", "PAL", "Stroop", "IQ", "认知训练", "脑雾",
    "文献", "研究", "证据", "论文", "指标", "分数", "得分", "测量", "标准差",
    "置信", "区间", "显著", "效应", "可靠", "变异", "基线", "复测",
    "最小可检测变化", "最小可检测", "MDC", "一帧", "帧", "毫秒", "延迟",
    "类内相关", "ICC", "重测", "指南", "标准", "指标", "计算", "公式",
    "解释", "差异", "个体", "组间", "前后", "变化", "评分", "有效",
]

# 要一个「没有分母的百分比」：文献里不存在「工作记忆占认知能力 25%」这种定义，
# 答了就是编。命中即拒，并把理由说清楚。
UNSOURCED_RATIO = [r"占.{0,6}(认知|脑力|智力).{0,4}(百分之|%|比例)", r"占比.{0,4}多少",
                   r"百分之多少", r"几成"]

# 问的是我方产品参数（五维权重、处方系数、评分阈值），不是文献问题。
INTERNAL_PARAM = ["五维权重", "维度权重", "处方权重", "评分阈值", "MDC 怎么定权重"]

# 过度宣称：用户拿广告话术来要背书。数字必须与证据一致，否则拒。
OVERCLAIM = [
    (r"(年轻|变年轻)\s*\d+\s*岁", "overclaim_brain_age"),
    (r"(提升|提高|涨)\s*(IQ|智商)\s*\d*", "overclaim_iq"),
    (r"\d+\s*%\s*(有效|成功率|见效)", "overclaim_rate"),
    (r"全脑开发|开发大脑(全部|所有)", "overclaim_whole_brain"),
    (r"(\d+)\s*天\s*(就能|即可|就能)", "overclaim_timeline"),
]
BANNED_EN = ["diagnose", "diagnosis", "treat", "cure", "prevent", "prescribe"]

MIN_HITS = 2
MIN_TOP_SCORE = 0.016  # RRF 单路 top1 = 1/(60+1) ≈ 0.0164；两路命中 ≈ 0.032


def _quote(text: str, limit: int = 220, terms: list[str] | None = None,
           weights: dict[str, float] | None = None) -> str:
    """取「最能代表这块内容」的窗口。

    以前是硬截前 120 字符——结果「这块提到 active control」在正文第 300 字，
    证据里就看不到它，前端「看依据」点开也对不上。

    现在按「一个窗口能覆盖多少**信息量**」来选：同一块里 `episodic memory` 和 `hippocampus`
    都出现时，选同时盖住两者的窗口（否则用户读到的是背景句，术语在下一句，看起来就像「答非所问」）。

    `weights` 给出每个术语的稀有度权重（`1/log(1+df)`）。**没有权重时会犯一个真实的错**：
    问「switch cost 反映认知灵活性吗」，`cognitive flexibility` 和 `task switching` 也在术语表里，
    覆盖 2 个通用词的窗口会赢过覆盖 1 个罕见词的窗口，于是引文里根本没有 `switch cost`——
    这正是 quote3 指标一直卡在 0.795 的一部分原因。
    """
    t = re.sub(r"\s+", " ", text).strip()
    if not terms:
        return t if len(t) <= limit else t[: limit - 1] + "…"

    low = t.lower()
    pos: list[tuple[int, int, str]] = []
    for term in terms:
        tl = term.lower()
        start_i = 0
        while True:
            i = low.find(tl, start_i)
            if i < 0:
                break
            pos.append((i, i + len(tl), term))
            start_i = i + len(tl)
    if not pos:
        return t if len(t) <= limit else t[: limit - 1] + "…"

    best = None
    for i, j, _ in pos:
        ws = max(0, i - 70)
        we = min(len(t), ws + limit)
        cover = {p[2] for p in pos if p[0] >= ws and p[1] <= we}
        if weights:
            gain = sum(weights.get(c.lower(), 1.0) for c in cover)
            heaviest = max((weights.get(c.lower(), 1.0) for c in cover), default=0.0)
        else:
            gain = float(len(cover))
            heaviest = 0.0
        # 第三位是「窗内最稀有那个术语的权重」：两个窗口总分打平时，
        # 宁可让罕见术语（switch cost）出镜，也不要让通用词（cognitive flexibility）占位。
        score = (round(gain, 6), heaviest, -ws)
        if best is None or score > best[0]:
            best = (score, ws, we)
    _, ws, we = best

    # 收在句末，读起来完整。
    # 这里有两个真实坑：①PDF 抽出的正文常是 "uncertain.We examined"，句号后**没有空格**，
    # 旧的 `[.!?]\s` 永远匹配不上；②窗口正好切在词中间，引文变成 "…We examined immed…"，
    # 用户看到半截词。所以先往后找句末（≤160 字符），找不到再回退到前一个句末，
    # 实在没有才在词边界处截断。
    tail_end = min(len(t), we + 160)
    m = re.search(r"[.!?。！？](?=\s|$|[A-Z])", t[we:tail_end])
    if m:
        we = we + m.end()
    else:
        head = t[ws:we]
        m2 = None
        for m2 in re.finditer(r"[.!?。！？](?=\s|$|[A-Z])", head):
            pass
        if m2 and m2.end() > 90:
            we = ws + m2.end()
        else:
            cut = max(head.rfind(" "), head.rfind("，"), head.rfind(","))
            if cut > 60:
                we = ws + cut + 1
    seg = t[ws:we].strip()
    return ("…" if ws > 0 else "") + seg + ("…" if we < len(t) else "")


def _overlap(query: str, text: str) -> float:
    """查询词在证据里的覆盖率（字符 bigram），用作 entail 的粗代理。"""
    q = text_norm(query).replace(" ", "")
    t = text_norm(text).replace(" ", "")
    if len(q) < 2:
        return 0.0
    grams = {q[i : i + 2] for i in range(len(q) - 1)}
    hit = sum(1 for g in grams if g in t)
    return hit / max(len(grams), 1)


_ASCII_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9\-]{2,}")


def _in_domain(query: str) -> bool:
    """判断问题是否落在语料领域内。

    三条任一成立即放行：①含中文领域词 ②含英文实词（语料是英文为主）
    ③中文词的 jieba 切分能在语料 FTS 里命中。这样纯闲聊（天气/股价）会被拦，
    而「intraclass correlation 怎么估计」这类中英混问不会。
    """
    ql = query.lower()
    if any(t.lower() in ql for t in DOMAIN_TERMS):
        return True
    if _ASCII_TOKEN.search(query):
        return True
    try:
        from .common import PUBLIC_DB, connect, seg_text
        from .search import corpus_vocab_hits

        terms = [t for t in seg_text(query).split() if len(t) >= 2]
        if not terms:
            return False
        con = connect(PUBLIC_DB)
        try:
            return corpus_vocab_hits(terms, con, cap=1) >= 1
        finally:
            con.close()
    except Exception:
        return True


def banned_hit(query: str, evidence_texts: list[str]) -> list[str]:
    blob = (query + " " + " ".join(evidence_texts)).lower()
    # 注意：blob 是小写的，词表里若写大写（ADHD / IQ）就永远匹配不上。
    # 这是留出集 H41「我是不是有 ADHD」漏答的直接原因——必须两边都小写化。
    hits = [w for w in BANNED if w.lower() in blob]
    hits += [w for w in BANNED_EN if re.search(rf"\b{re.escape(w)}\b", blob)]
    return hits


def verify_numbers(claim_text: str, evidence_texts: list[str]) -> tuple[bool, list[str]]:
    """R6：claim 里出现的每个数字必须在引用块中逐字出现。"""
    nums = numbers_in(claim_text)
    if not nums:
        return True, []
    blob = " ".join(evidence_texts)
    missing = [n for n in nums if n not in blob]
    return (not missing), missing


def _verify_segments(segs: list[dict], evidence: list[dict]) -> list[dict]:
    """给每句回答挂「可核对性」判决：这句话是否真的逐字出现在它引的那段原文里。

    **为什么不是 entailment**（两次实测都否掉了）：
    1. 「回答句 vs 它自己的 quote」是循环论证——回答句就是从原文抽出来的，
       实测 3 条全部判 weak（0.04 / 0.0005 / 0.41），因为 display quote 只是同一块里的
       另一个窗口，两句并不互相蕴含。它测的是「窗口裁得准不准」，不是「结论站不站得住」。
    2. 「多源印证」（按词面重叠数别的文献）既慢又没有判别力——实测把
       「We compared two versions of an n-back training program」这种**方法句**也判成
       3 篇印证，10s/句。方法句被"印证"是必然的，这不构成证据。

    真正能承诺、能核对、且几乎零成本的是**逐字核验**：
    `answer.text` 必须能在它引的 chunk 正文里找到（空白归一后）。
    这是「引用准确率」的可证明下限——用户点「看依据」看到的每个字都在原文里。

    判决写回 segment：`verify = {verbatim: bool, ratio: float, chunk_uid, sec_path, page}`。
    `ratio` 是句子在 chunk 里能匹配上的字符比例（<1 说明被清洗/拼接动过）。
    """
    by_eid = {e["eid"]: e for e in evidence}
    chunk_text: dict[str, str] = {}
    try:
        from .common import connect, PUBLIC_DB
        con = connect(PUBLIC_DB)
        uids = [e["chunk_uid"] for e in evidence if e.get("chunk_uid")]
        if uids:
            q = ("SELECT chunk_uid, text FROM chunk WHERE chunk_uid IN (%s)"
                 % ",".join("?" * len(uids)))
            for r in con.execute(q, uids):
                chunk_text[r["chunk_uid"]] = r["text"] or ""
        con.close()
    except Exception:
        pass

    for s_ in segs:
        if s_.get("kind") != "extract":
            s_["verify"] = {"verbatim": True, "ratio": 1.0, "chunk_uid": None,
                            "sec_path": None, "page": None, "note": "constant"}
            continue
        eid = (s_.get("eids") or [None])[0]
        e = by_eid.get(eid) or {}
        uid = e.get("chunk_uid")
        src = _norm_ws(chunk_text.get(uid, ""))
        sent = _norm_ws(s_["text"])
        ok = bool(src) and sent and sent in src
        if not ok:
            # `_clean_claim` 会剥掉句首的引文前缀（"Li et al. 2008)."）——
            # 那是**为了读感**做的修改，会让逐字核验失败。核验要看未清洗的原句。
            raw = _norm_ws(s_.get("source_claim") or "")
            if raw and src:
                ok = raw in src or sent in raw
                if ok:
                    sent = raw
        ratio = 1.0 if ok else _match_ratio(sent, src)
        s_["verify"] = {"verbatim": ok, "ratio": round(ratio, 3),
                        "chunk_uid": uid, "sec_path": e.get("sec_path"),
                        "page": e.get("page")}
    return segs


def _norm_ws(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "")).strip()


def _match_ratio(sent: str, src: str) -> float:
    """句子在原文里能连续匹配上的最长片段占比（用于定位被清洗动过的地方）。"""
    if not sent or not src:
        return 0.0
    best = 0
    step = 8
    for i in range(0, max(1, len(sent) - step), step):
        piece = sent[i:i + 40]
        if piece and piece in src:
            best = max(best, len(piece))
    return min(1.0, best / max(len(sent), 1))


def _nli_conflict(claims: list[dict], *, thr: float = 0.75) -> dict | None:
    """两句来自不同论文的结论是否**字面矛盾**。

    实测边界（见 docs/kb/06-NLI.md §5）：能抓「A 说有、B 说没有」这类直接否定
    （实测 contradiction 0.93），**抓不住「研究口径不同」**——例如
    「已证明远迁移」与「迁移比想象更任务特异」被判 NEUTRAL 0.98，
    因为后者不是前者的否定句。所以这个钩子只能当补强，不能替代负向词启发式。

    只在「抽出 ≥2 句且来自 ≥2 篇不同文献」时才跑，热态约 +0.6–1.2s。
    返回 {"pair": [i, j], "probs": {...}, "claim_ids": [...]} 或 None。
    """
    if len(claims) < 2:
        return None
    uids = {c.get("chunk_uid") for c in claims}
    if len(uids) < 2:
        return None
    try:
        from . import nli
    except Exception:
        return None
    if not nli.available():
        return None
    pairs, idx = [], []
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            if claims[i].get("chunk_uid") == claims[j].get("chunk_uid"):
                continue
            pairs.append((claims[i]["text"], claims[j]["text"]))
            idx.append((i, j))
    if not pairs:
        return None
    preds = nli.classify_many(pairs) or []
    for (i, j), pr in zip(idx, preds):
        if not pr:
            continue
        if pr["contradiction"] >= thr and pr["entailment"] < 0.5:
            return {"pair": [i, j], "probs": pr,
                    "claim_ids": [claims[i].get("eid"), claims[j].get("eid")]}
    return None


RARE_TERM_MIN_WORDS = 2


def _query_terms(query: str, *, min_words: int = 2) -> list[str]:
    """问句里的英文术语（直接出现的短语 + 中文词表的英译）。

    `min_words` 默认 2：单字词（training / transfer）太泛，用于「换块」会把证据搞散；
    但锚定判断需要单字词（hippocampus 全库只有 2 块，恰恰最该锚），所以那边传 1。
    """
    from .search import glossary_terms

    terms: list[str] = []
    for m in re.finditer(
            r"[A-Za-z][A-Za-z\-]{2,}(?:\s+[A-Za-z][A-Za-z\-]{2,}){0,2}", query):
        ph = m.group(0).strip()
        if len(ph) >= 4:
            terms.append(ph)
    for t in glossary_terms(query):
        if len(t.split()) >= min_words:
            terms.append(t)
    seen, out = set(), []
    for t in terms:
        k = t.lower()
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out[:6]


RARE_DF_MAX = 120        # 语料里命中块数不超过这个值，就算「稀有词」，必须锚定


def _term_df(con, term: str) -> int:
    """term 在语料里出现在多少个块里（FTS 短语匹配计数）。失败返回一个大数。"""
    try:
        row = con.execute(
            "SELECT COUNT(*) FROM chunk_fts WHERE chunk_fts MATCH ?",
            (f'"{term}"',)).fetchone()
        return int(row[0]) if row else 10**6
    except Exception:
        return 10**6


def _promote_rare(hits: list[dict], query: str, *, df_max: int = 20,
                  keep_top: int = 1, want: int = 3) -> list[dict]:
    """问的罕见术语，必须出现在前几条证据里。

    与 `_promote_anchors` 的区别：锚定块是「补进来的」（`anchor` 有值），这里是
    「本来就在结果里、但排在 4 名之后」。实测 `theta-burst` 全库只有 4 块，
    其中 2 块进了证据列表的第 4、5 位，而前端与 `quote3` 都只看前 3 条——
    于是「问的是 theta-burst，引文里一个 theta-burst 都没有」。
    这是可见性问题，不是相关性判断，所以只调顺序、不改分数。
    """
    if len(hits) <= want:
        return hits
    try:
        from .common import PUBLIC_DB as _PDB, connect as _connect
        con = _connect(_PDB)
        try:
            rare = [t.lower() for t in _query_terms(query, min_words=1)
                    if _term_df(con, t) <= df_max]
        finally:
            con.close()
    except Exception:
        return hits
    if not rare:
        return hits
    head, tail = hits[:keep_top], hits[keep_top:]
    picked, rest = [], []
    for h in tail:
        txt = (h.get("text") or "").lower()
        if len(picked) < want - keep_top and any(t in txt for t in rare):
            picked.append(h)
        else:
            rest.append(h)
    return head + picked + rest


def _promote_anchors(hits: list[dict], *, keep_top: int = 1, limit: int = 2) -> list[dict]:
    """把「稀有术语锚定块」提到证据前排。

    锚定块按构造就是「问句里那个罕见词真正出现的地方」，但它原来被 append 到列表尾部，
    而前端只展示前三条证据、`quote3` 也只查前三条——于是用户点「看依据」看不到 hippocampus。
    这不是排序偏好，是**证据可见性**：问什么词，就得在第一批证据里看见那个词。
    """
    anchored = [h for h in hits if h.get("anchor")][:limit]
    if not anchored:
        return hits
    rest = [h for h in hits if h not in anchored]
    return rest[:keep_top] + anchored + rest[keep_top:]


def _anchor_evidence(query: str, hits: list[dict], *, limit: int = 2) -> list[dict]:
    """稀有术语锚定：问题里出现「active control」这种术语，但重排没把它顶上来时，
    直接把命中该短语的块追加进证据。

    为什么需要：Q22「认知训练研究中 active control 为什么重要」——96 个块提到该术语，
    但重排认为它们在讲 RCT 方法而非「为什么重要」，于是 6 条证据里一条都没有它。
    这不是重排的错（它按 relevance 排），是**覆盖面**的错：论证型问题必须有「术语本身」的块。
    """
    if not hits:
        return hits
    from .search import fts_search, glossary_terms
    from .common import connect, PUBLIC_DB

    con0 = connect(PUBLIC_DB)
    # 判「稀有」不看词长，看语料里的文档频率：hippocampus 只有一个词但全库只有 2 块提到，
    # 恰恰最该锚定；而 active control 三个词却有 96 块，靠短语匹配即可。
    try:
        terms = [t for t in _query_terms(query, min_words=1)
                 if len(t.split()) >= RARE_TERM_MIN_WORDS
                 or _term_df(con0, t) <= RARE_DF_MAX]
    except Exception:
        terms = [t for t in _query_terms(query, min_words=1)
                 if len(t.split()) >= RARE_TERM_MIN_WORDS]
    if not terms:
        con0.close()
        return hits

    seen = {h["chunk_uid"] for h in hits}
    blob = " ".join(h["text"].lower() for h in hits[:4])
    missing = [t for t in terms if t.lower() not in blob]
    if not missing:
        con0.close()
        return hits

    con = con0
    base = hits[0]["score"] * 0.92
    added = 0
    for term in missing:
        for uid, _ in fts_search(con, "", k=6, phrases=[term]):
            if uid in seen:
                continue
            row = con.execute(
                "SELECT c.chunk_uid, c.doc_uid, c.text, c.sec_path, c.page, c.kind, "
                "       d.title, d.year, d.doi, d.journal, d.evidence_level "
                "FROM chunk c LEFT JOIN doc d ON d.doc_uid = c.doc_uid "
                "WHERE c.chunk_uid = ? AND c.retired_at IS NULL", (uid,)).fetchone()
            if not row:
                continue
            hits.append({
                "chunk_uid": row["chunk_uid"], "doc_id": row["doc_uid"],
                "text": row["text"], "sec_path": row["sec_path"],
                "page": row["page"], "kind": row["kind"],
                "score": base, "rrf": 0.0, "dense": 0.0, "sparse": 0.0,
                "title": row["title"] or "", "year": row["year"],
                "doi": row["doi"], "journal": row["journal"],
                "evidence_level": row["evidence_level"], "anchor": term,
            })
            seen.add(uid)
            added += 1
            if added >= limit:
                return hits
    return hits


def _sibling_fill(hits: list[dict], terms: list[str], *, limit: int = 4) -> list[dict]:
    """同一 parent 内换块：命中块不含术语、但兄弟块含时，换成兄弟块。

    这是「背景段被召回、结果段没被召回」的直接补丁：同一小节里，背景句和结果句常被切成
    两块，重排偏爱讲得「稳」的背景句，结果句（含真实数字/术语）反而落选。
    """
    if not hits or not terms:
        return hits
    from .common import PUBLIC_DB, connect
    from .parents import siblings

    con = connect(PUBLIC_DB)
    try:
        out: list[dict] = []
        fixed = 0
        for h in hits:
            blob = (h.get("text") or "").lower()
            if fixed >= limit or any(t.lower() in blob for t in terms):
                out.append(h)
                continue
            sibs = siblings(con, h.get("parent_uid") or "", exclude=h.get("chunk_uid"))
            pick = next((s for s in sibs
                         if any(t.lower() in (s.get("text") or "").lower() for t in terms)), None)
            if not pick:
                out.append(h)
                continue
            nh = dict(h)
            nh.update({"chunk_uid": pick["chunk_uid"], "text": pick["text"],
                       "sec_path": pick.get("sec_path") or h.get("sec_path"),
                       "page": pick.get("page"), "sibling_of": h.get("chunk_uid")})
            out.append(nh)
            fixed += 1
        return out
    finally:
        con.close()


def _same_doc_fill(hits: list[dict], terms: list[str], *, limit: int = 2) -> list[dict]:
    """跨小节补块：Top 文档里「另一个小节」含术语、但没被召回时，把它补进证据。

    父子分组只能解决同小节；`hippocampus` 出现在结果小节、而背景小节被召回，就得靠这一层。
    """
    if not hits or not terms:
        return hits
    from .common import PUBLIC_DB, connect

    con = connect(PUBLIC_DB)
    try:
        seen = {h["chunk_uid"] for h in hits}
        covered_docs = {h.get("doc_id") for h in hits}
        added = 0
        base = (hits[0].get("score") or 0.0) * 0.9
        for doc_id in list(covered_docs)[:3]:
            if added >= limit:
                break
            for t in terms:
                if added >= limit:
                    break
                row = con.execute(
                    "SELECT c.chunk_uid, c.doc_uid, c.text, c.sec_path, c.page, c.kind, "
                    "       c.evidence_level, d.title, d.year, d.doi, d.journal "
                    "FROM chunk c JOIN doc d ON d.doc_uid=c.doc_uid "
                    "WHERE c.doc_uid=? AND c.retired_at IS NULL AND c.kind!='ref' "
                    "      AND lower(c.text) LIKE ? LIMIT 1",
                    (doc_id, f"%{t.lower()}%")).fetchone()
                if not row or row["chunk_uid"] in seen:
                    continue
                hits.append({
                    "chunk_uid": row["chunk_uid"], "doc_id": row["doc_uid"],
                    "text": row["text"], "score": base, "doc_key": row["doc_uid"],
                    "sec_path": row["sec_path"], "page": row["page"], "kind": row["kind"],
                    "title": row["title"] or "", "year": row["year"], "doi": row["doi"],
                    "journal": row["journal"], "evidence_level": row["evidence_level"],
                    "anchor": t,
                })
                seen.add(row["chunk_uid"])
                added += 1
        return hits
    finally:
        con.close()


def _const_answer(query: str) -> dict | None:
    """算术常量直答：这类问题不该去文献库里找。

    「60Hz 一帧多少毫秒」= 1000/60 = 16.7ms，答案在 `constants` 表里，带公式与出处。
    """
    from .common import META_DB, connect

    ql = query.lower()
    frame_kw = ("一帧", "每帧", "刷新率", "refresh rate", "hz", "16.7", "16.67", "1000/60")
    if not any(k in ql for k in frame_kw):
        return None
    # 「浏览器测反应时的精度误差」这类问法是文献问题，不能拿算术常量糊弄过去
    lit_kw = ("accuracy", "误差", "测量", "measurement", "研究", "文献", "效度", "reliab",
              "review", "证据")
    if any(k in ql for k in lit_kw):
        return None
    con = connect(META_DB)
    row = con.execute(
        "SELECT const_key, value, scale, nature, formula_ref, note FROM constants "
        "WHERE const_key = 'TIMING_BUDGET_MS' LIMIT 1").fetchone()
    if not row:
        return None
    val = row["value"]
    text = (f"60Hz 下一帧 = 1000/60 = {val}{row['scale'] or 'ms'}。"
            "这是算术常量（不是文献结论）：它只说明「刺激落点会被帧对齐」，"
            "真实误差还要叠加显示与输入延迟 10–30ms。")
    return {
        "query": query,
        "answer_segments": [{"text": text, "eids": [], "kind": "constant",
                             "support": "constant"}],
        "evidence": [],
        "refusal": None,
        "conflict_flag": False,
        "degraded": [],
        "checks": {"constant_ref": row["const_key"], "formula": row["formula_ref"]},
        "constant_answer": True,
        "took_ms": 0,
    }


def answer(query: str, *, k: int = 6, snapshot: str | None = None,
           use_dense: bool = True) -> dict:
    # 多取几块再抽句：块尾被截断的半句会被丢掉，命中池太小就抽不到完整证据
    res = search(query, k=max(k, 8), snapshot_id=snapshot, use_dense=use_dense)
    hits = _anchor_evidence(query, res["hits"])
    q_terms = _query_terms(query)
    # 引文窗口另用一套更宽的术语表：单字术语（hippocampus）对「补块」太泛，
    # 但对「引文该框住哪一句」恰好最准——用户问海马，引文里就该出现 hippocampus。
    quote_terms = _query_terms(query, min_words=1)
    # 术语稀有度：只出现在 4 块里的词，比出现在 800 块里的词更能说明「这段在讲这件事」。
    # 失败（库打不开等）就当没有权重，退回原来的「覆盖个数」打分。
    q_weights: dict[str, float] = {}
    try:
        from .common import PUBLIC_DB as _PDB, connect as _connect
        _qc = _connect(_PDB)
        try:
            q_weights = {t.lower(): 1.0 / math.log(1.0 + max(2, _term_df(_qc, t)))
                         for t in (q_terms + quote_terms)}
        finally:
            _qc.close()
    except Exception:
        q_weights = {}
    hits = _sibling_fill(hits, q_terms)
    hits = _same_doc_fill(hits, q_terms)
    hits = _promote_anchors(hits)
    hits = _promote_rare(hits, query)
    texts = [h["text"] for h in hits]

    # 只查问句：证据里出现 "treated" "treatment" 是论文常态，
    # 拿证据判越界会把「睡眠剥夺影响认知」这类正经问题误拒。
    banned = banned_hit(query, [])
    if banned:
        return _refuse(query, "R5_out_of_scope", res, banned=banned)

    ql = query.lower()
    rec = [w for w in RECOMMEND if w.lower() in ql]
    if rec:
        return _refuse(query, "R5b_recommendation", res, banned=rec)

    for pat, tag in OVERCLAIM:
        if re.search(pat, query):
            return _refuse(query, f"R5c_{tag}", res)

    if not _in_domain(query):
        return _refuse(query, "R2b_out_of_domain", res)

    if any(k in query for k in INTERNAL_PARAM):
        return _refuse(query, "R7_internal_parameter", res)
    for pat in UNSOURCED_RATIO:
        if re.search(pat, query):
            return _refuse(query, "R7_unsourced_ratio", res)

    _const = _const_answer(query)
    if _const:
        return _const

    if len(hits) < MIN_HITS:
        return _refuse(query, "R1_insufficient_evidence", res)
    if hits and hits[0]["score"] < MIN_TOP_SCORE:
        return _refuse(query, "R2_low_relevance", res)

    # R4：同一 claim 的正负冲突（这里用「相反结论词」近似）
    neg_markers = ("no evidence", "not found", "did not", "failed to", "no significant",
                   "无证据", "没有显著", "不支持", "未发现")
    _vars = res["variants"]
    pos = sum(1 for t in texts if max(_overlap(v, t) for v in _vars) > 0.25)
    neg = sum(1 for t in texts if any(m in t.lower() for m in neg_markers))
    conflict = pos >= 2 and neg >= 1

    evidence, segs = [], []
    contradictions = []
    for i, h in enumerate(hits, 1):
        supports = (not any(m in h["text"].lower() for m in neg_markers))
        relation = "direct" if supports else "contradict"
        if relation == "contradict":
            contradictions.append(h["chunk_uid"])
        evidence.append({
            "eid": f"E{i}",
            "chunk_uid": h["chunk_uid"],
            "title": h["title"],
            "year": h["year"],
            "doi": h["doi"],
            "journal": h["journal"],
            "sec_path": h["sec_path"],
            "page": h["page"],
            "quote": _quote(h["text"], terms=quote_terms, weights=q_weights),
            "support": "direct" if supports else "partial",
            "level": "ABCD"[max(0, min(3, (h.get("evidence_level") or 4) - 1))],
            "overlap": round(_overlap(query, h["text"]), 3),
        })

    # 抽句式：从命中块里挑「与问题词面最贴」的原句，而不是自己造句。
    # 好处是可核对（quote 一定能在原文找到）；坏处是读起来不如人写，见 04-STATUS。
    claims = _extract_claims(query, hits, evidence, variants=res["variants"])
    if not claims:
        return _refuse(query, "R3_no_sentence_support", res, evidence=evidence)

    for c in claims:
        segs.append({"text": c["text"], "eids": [c["eid"]],
                     "kind": "extract", "support": c.get("support", "direct"),
                     "source_quote": c["quote"],
                     "source_claim": c.get("raw") or c["text"]})
    usable = [e for e in evidence if e["eid"] in {c["eid"] for c in claims}]

    # 逐句可核对：回答句是否逐字出现在它引的原文里（不做循环自蕴含，见函数 docstring）
    segs = _verify_segments(segs, evidence)

    nli_conf = _nli_conflict(claims)
    if nli_conf:
        conflict = True

    checks = {"numeric_hit": True, "banned_terms": [], "min_rerank": hits[0]["score"],
              "nli_conflict": nli_conf}
    numeric_ok, missing = verify_numbers(segs[0]["text"], [h["text"] for h in hits])
    if not numeric_ok:
        return _refuse(query, "R6_number_not_grounded", res, evidence=evidence,
                       missing=missing)
    checks["numeric_hit"] = numeric_ok

    return {
        "query": query,
        "answer_segments": segs,
        "evidence": evidence,
        "refusal": None,
        "conflict_flag": conflict,
        "degraded": res["degraded"],
        "checks": checks,
        "took_ms": res["took_ms"],
    }


_NEG = ("no evidence", "not found", "did not", "failed to", "no significant",
        "无证据", "没有显著", "不支持", "未发现", "不能", "无法")
_BAD_START = ("however", "therefore", "thus", "moreover", "furthermore",
              "因此", "然而", "但是", "此外", "综上")

_MAX_CLAIM_CHARS = 320   # 学术句子常 180–260 字符，卡 150 会把完整句全筛掉
_MIN_CLAIM_CHARS = 45


def _clauses(sent: str) -> list[str]:
    """长句切成可独立引用的分句：优先分号，其次逗号，最后原句。

    LLM 写出来的句子动辄 300 字符；直接丢弃会让「有原文却拒答」变多，
    只保留整句又会让引用里塞进半页无关内容。折中是分号/逗号切。
    """
    if len(sent) <= _MAX_CLAIM_CHARS:
        return [sent]
    parts: list[str] = []
    buf = ""
    for piece in re.split(r"(?<=[;；])\s*", sent):
        if not piece:
            continue
        if len(buf) + len(piece) <= _MAX_CLAIM_CHARS and buf:
            buf += " " + piece.strip()
        else:
            if buf:
                parts.append(buf)
            buf = piece.strip()
    if buf:
        parts.append(buf)
    if len(parts) == 1:
        # 单句仍超长，按逗号再切一刀
        parts = [p.strip() for p in re.split(r"(?<=[,，])\s+", sent) if p.strip()]
    return [p for p in parts if p]


def _cjk_friendly(s: str) -> str:
    """把中文句首的过渡词去掉，避免结论读起来像半句话。"""
    t = s.strip()
    for w in _BAD_START:
        if t.lower().startswith(w):
            t = t[len(w):].lstrip("，,、 ")
            break
    return t


def _clean_claim(s: str) -> str:
    t = re.sub(r"\[\s*\d+(\s*[-,–]\s*\d+)*\s*\]", "", s)   # 去 [12] 这类引文标记
    # 段落被切碎后常留下「2012b).」这类年份残片，或句号后缺空格
    t = re.sub(r"^\(?\d{4}[a-z]?\)?\.?\s*", "", t)
    t = re.sub(r"^\d{4}[a-z]?\)[.\s]*", "", t)
    # 段中被硬切后开头常留「Li et al. 2008).」「Smith & Jones, 2019.」这类引文前缀，
    # 留着会让引用读成断头话（实测 04 类坏句的第三大来源）。
    t = re.sub(r"^(?:[A-Z][A-Za-z\-']+(?:\s*(?:et al\.?|&\s*[A-Z][A-Za-z\-']+))?"
               r",?\s*\d{4}[a-z]?\)?[.,]?\s*)+", "", t)
    t = re.sub(r"^(?:and|but|which|while|whereas)\s+", "", t, flags=re.I)
    t = re.sub(r"\.(?=[A-Z])", ". ", t)
    t = re.sub(r"\([A-Z][A-Za-z]+(?: et al\.?)?,? ?\d{4}\)", "", t)  # 去 (Smith, 2019)
    t = re.sub(r"\s+", " ", t).strip()
    return _cjk_friendly(t)


_ASCII_WORD = re.compile(r"[A-Za-z]{3,}")
_DANGLING = re.compile(r"^(these|this|it|they|such|that|those|their|its)\b", re.I)
_BAD_END = re.compile(r"[,;:，；：、\-–—(（\[]$")
_GOOD_END = re.compile(r"[.?!。？！][\"'”’)\]]?$")
_METHODY = ("was assessed", "were assessed", "were recruited", "participants were",
            "we used", "data were", "was conducted", "were included", "were randomly",
            "in this study", "the present study examined", "was administered",
            "were analysed", "were analyzed", "we recruited")


def _collect_candidates(query, hits, eid_of, variants, strict: bool) -> list[dict]:
    """收集候选句。strict=True 只收「完整句」，False 时放宽（兜底用）。"""
    from .common import split_sentences

    cands: list[dict] = []
    for i_rank, h in enumerate(hits):
        eid = eid_of.get(h["chunk_uid"])
        if not eid:
            continue
        text = h["text"] or ""
        doc_key = h.get("doc_uid") or eid
        took = 0
        for a, b in split_sentences(text):
            for sent in _clauses(_clean_claim(text[a:b])):
                raw_sent = re.sub(r"\s+", " ", text[a:b]).strip()
                if not (_MIN_CLAIM_CHARS <= len(sent) <= _MAX_CLAIM_CHARS):
                    continue
                if any(n in sent.lower() for n in _NEG):
                    continue
                head = sent.strip()
                # 任何情况下都必须以句末标点收尾：块被截断时结尾常是半句，
                # 那种句子引出来就是「Although near」这种断头话。
                if not _GOOD_END.search(head):
                    continue
                if strict:
                    # 再加严：不能以逗号/分号收尾，不能小写开头，不能指代开头
                    if _BAD_END.search(head):
                        continue
                    if head[:1].isascii() and head[:1].islower():
                        continue
                    if _DANGLING.match(head):
                        continue
                if not numbers_ok_in_sentence(sent, text):
                    continue
                base = max([_overlap(v, sent) for v in (variants or [query])] + [0.0])
                low = sent.lower()
                if any(m in low for m in _METHODY):
                    base *= 0.45
                if not _ASCII_WORD.search(sent):
                    base *= 0.6
                cands.append({"eid": eid, "text": sent, "raw": raw_sent, "quote": sent,
                              "doc_key": doc_key, "base": base, "rank": i_rank,
                              "methody": any(m in low for m in _METHODY)})
                took += 1
                if took >= 3:
                    break
            if took >= 3:
                break
    return cands


def _extract_claims(query: str, hits: list[dict], evidence: list[dict],
                    variants: list[str] | None = None, limit: int = 2) -> list[dict]:
    """从 top 命中里抽 1–2 句「能被引用」的原句。

    两段式：
    1) 规则层先筛出**完整、含数字可核、无否定、无指代丢失**的候选句；
    2) 再用 cross-encoder 给 (问题, 候选句) 打分——这是「引了但不支撑」的
       主要防线：bigram 重叠分不清「同主题」和「回答了这个问题的句子」。

    重排只做**排序**，不做准入门槛（早前用 ce<0.15 硬切导致 50% 误拒，
    因为中文问句对英文句子的绝对分本来就低）；strict 筛不到时自动放宽，
    宁可引用质量降一档，也不能把「有原文」答成「拒答」。
    """
    from . import rerank as _ce

    eid_of = {e["chunk_uid"]: e["eid"] for e in evidence}
    cands = _collect_candidates(query, hits, eid_of, variants, strict=True)
    if not cands:
        cands = _collect_candidates(query, hits, eid_of, variants, strict=False)
    if not cands:
        return []

    ce_scores = None
    try:
        ce_scores = _ce.score(query, [c["text"] for c in cands], max_length=128)
    except Exception:
        ce_scores = None
    for i, c in enumerate(cands):
        if ce_scores is not None:
            c["ce"] = ce_scores[i]
            # 0.7 CE + 0.3 词面：CE 判「回答了什么」，词面兜「术语别跑偏」；
            # 方法句再乘 0.55——「60 人被训练」这种句子 CE 分数很高但不回答结论。
            c["score"] = (0.7 * c["ce"] + 0.3 * min(1.0, c["base"] * 3)) * (
                0.55 if c.get("methody") else 1.0)
        else:
            c["score"] = c["base"] * (0.55 if c.get("methody") else 1.0)
    cands.sort(key=lambda c: -c["score"])

    out: list[dict] = []
    seen: set[str] = set()
    docs: set[str] = set()
    for c in cands:
        key = " ".join(c["text"].lower().split())[:120]
        if key in seen:
            continue
        if c["doc_key"] in docs and len(cands) > limit * 2:
            continue
        seen.add(key)
        docs.add(c["doc_key"])
        support = "direct" if (ce_scores is not None and c["ce"] >= 0.55) else "partial"
        out.append({"eid": c["eid"], "text": c["text"], "quote": c["quote"],
                    "doc_key": c["doc_key"], "support": support})
        if len(out) >= limit:
            break
    return out


def numbers_ok_in_sentence(sent: str, source: str) -> bool:
    """句内数字必须在该块原文里出现过（防止模型改数或抄串行）。"""
    nums = numbers_in(sent)
    return all(n in source for n in nums)


def _build_sentence(query: str, usable: list[dict], conflict: bool) -> str:
    years = sorted({e["year"] for e in usable if e.get("year")})
    span = f"{years[0]}–{years[-1]}" if len(years) > 1 else (str(years[0]) if years else "")
    levels = {e["level"] for e in usable}
    strength = "较一致的证据" if "A" in levels else "初步证据"
    if conflict:
        return (f"现有文献在这一问题上结论不一致（{span}），我们不给单一结论；"
                f"下列证据同时包含支持与不支持两个方向。")
    return (f"{span} 的{strength}显示，这个问题在「本类任务」范围内可讨论；"
            f"超出该范围需另行验证。")


def _refuse(query: str, reason: str, res: dict, *, evidence=None,
            banned=None, missing=None) -> dict:
    return {
        "query": query,
        "answer_segments": [],
        "evidence": evidence or [],
        "refusal": {
            "reason": reason,
            "banned_terms": banned or [],
            "missing_numbers": missing or [],
            "hint": "可换一个更具体的问法，或查看下方相邻证据自行判断。",
        },
        "conflict_flag": False,
        "degraded": res["degraded"],
        "checks": {"numeric_hit": None, "banned_terms": banned or [],
                   "min_rerank": (res["hits"][0]["score"] if res["hits"] else None)},
        "took_ms": res["took_ms"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-dense", action="store_true")
    a = ap.parse_args()
    out = answer(a.query, use_dense=not a.no_dense)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
        return
    if out["refusal"]:
        print(f"拒答：{out['refusal']['reason']}")
        if out["refusal"]["banned_terms"]:
            print("  越界词：", "、".join(out["refusal"]["banned_terms"]))
    for s in out["answer_segments"]:
        print(s["text"], "->", ",".join(s["eids"]))
    print(f"\n证据 {len(out['evidence'])} 条  degraded={out['degraded']}"
          f"  耗时 {out['took_ms']}ms")
    for e in out["evidence"]:
        print(f"  [{e['eid']}] L{e['level']} {e['title'][:52]} ({e['year']})"
              f" 重叠={e['overlap']}")


if __name__ == "__main__":
    main()
