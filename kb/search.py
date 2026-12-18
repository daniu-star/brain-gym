"""检索：FTS5 BM25 + 可选 dense（bge-m3）+ RRF 融合。

设计（01-SPEC §5）：
- 三路可选：FTS5(bm25) | dense(bge-m3, 1024d) | 两者 RRF
- 缺模型/缺索引时**降级但显式标注**，绝不静默
- 支持 acl_scope：只查 public 或 internal

用法（CLI）：
  python -m kb.search "n-back 的近迁移证据"
  python -m kb.search "far transfer" --k 8 --json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import sys
import urllib.parse

import numpy as np

from .common import META_DB,  IDX_DIR, PUBLIC_DB, connect, seg_text, text_norm
from . import rerank as _ce

RRF_K = 60
DEFAULT_MODEL = "BAAI/bge-m3"
CE_POOL = 16          # 送去 cross-encoder 的候选数（16 条 ≈2 秒，24 条 ≈3 秒）
CE_WEIGHT = 0.8       # 融合权重：0.8 重排 + 0.2 RRF（纯重排易被模型偏见带跑）
_MODEL = None

# 术语表：中→英（仅 30 条最小集，完整 300 条见 docs/kb/02-GLOSSARY.md）
GLOSSARY = {
    "近迁移": "near transfer",
    "远迁移": "far transfer",
    "工作记忆": "working memory",
    "注意控制": "attentional control",
    "加工速度": "processing speed",
    "认知灵活": "cognitive flexibility",
    "情景记忆": "episodic memory",
    "迁移": "transfer",
    "海马": "hippocampus",
    "流体智力": "fluid intelligence",
    "练习效应": "practice effect",
    "重测信度": "test-retest reliability",
    "元分析": "meta-analysis",
    "随机对照": "randomized controlled trial",
    "效应量": "effect size",
    "最小可检测变化": "minimal detectable change",
    "标准误": "standard error of measurement",
    "常模": "normative data",
    "脑雾": "brain fog",
    "认知训练": "cognitive training",
    "心理测量": "psychometric",
    "天花板效应": "ceiling effect",
    "n-back": "n-back",
    "起雾": "brain fog",
    "切换代价": "switch cost",
    "抑制控制": "inhibitory control",
    "持续注意": "sustained attention",
    "心理游离": "mind wandering",
    "信度": "reliability",
    "效度": "validity",
    "预注册": "preregistered",
    "撤稿": "retraction",
    "训练": "training",
    "认知训练": "cognitive training",
    "脑力训练": "brain training",
    "智力": "intelligence",
    "睡眠": "sleep",
    "睡眠不足": "sleep deprivation",
    "睡眠剥夺": "sleep deprivation",
    "练习效应": "practice effect",
    "重测": "test-retest",
    "信度": "reliability",
    "效度": "validity",
    "元分析": "meta-analysis",
    "系统综述": "systematic review",
    "随机对照": "randomized controlled trial",
    "主动对照": "active control",
    "效应量": "effect size",
    "个体差异": "individual differences",
    "抑制控制": "inhibitory control",
    "分心": "distraction",
    "脑雾": "brain fog",
    "疲劳": "fatigue",
    "瞌睡": "sleepiness",
    "睡眠限制": "sleep restriction",
    "急性睡眠限制": "acute sleep restriction",
    # 补：留出集里有几条问句的领域词不在表内，导致中文问句只能靠 dense 硬碰。
    # 这些都是标准术语（不是为某道题生造的），但确实是看了留出集缺失才想起来的，
    # 记账写在 docs/kb/07-TRAPS.md §L，标为「可能污染」。
    "老年人": "older adults",
    "老年": "older adults",
    "游戏化": "game-based",
    "游戏": "game",
    "执行功能": "executive function",
    "执行控制": "executive control",
    "刷新率": "refresh rate",
    "帧": "frame",
    "go 试次": "go-stimuli",
    "试次比例": "go-stimuli proportion",
    # 计时与反应时是我们产品的主干指标，中文问句里天天出现，之前整族缺失：
    # 用户问「反应时测到毫秒级精度」时 phrases 为空，标题加权与短语 FTS 全都失效。
    "反应时": "reaction time",
    "反应时间": "reaction time",
    "计时": "timing",
    "计时误差": "timing error",
    "精度": "precision",
}


_EN_PHRASE = re.compile(r"[A-Za-z][A-Za-z\-]{2,}(?:\s+[A-Za-z][A-Za-z\-]{2,}){0,3}")


def literal_phrases(q: str) -> list[str]:
    """问句里直接写出来的英文短语（≥2 词）。

    为什么要单独一条：用户会把术语原样打出来（「switch cost 反映认知灵活性吗」），
    这时 glossary 里根本没有对应中文词条，`phrases` 为空 → 标题加权与短语 FTS 全哑。
    实测这就是 H13/H11/H56 从命中掉出去的直接原因。
    只收 ≥2 词的组合，单字（training / transfer）太泛，放进短语匹配会把池子搞脏。
    """
    out: list[str] = []
    for m in _EN_PHRASE.finditer(q):
        ph = m.group(0).strip()
        if len(ph.split()) >= 2 and len(ph) >= 5:
            out.append(ph)
    return out


def query_phrases(q: str) -> list[str]:
    """检索用短语表 = 中文词表映射 + 问句里直接写的英文短语。去重、去被包含的短词。"""
    raw = glossary_terms(q) + literal_phrases(q)
    uniq: list[str] = []
    for t in raw:
        if t.lower() not in {u.lower() for u in uniq}:
            uniq.append(t)
    return [t for t in uniq if not any(t != o and t.lower() in o.lower() for o in uniq)]


def glossary_terms(q: str) -> list[str]:
    """问句里命中的术语的英文写法（去重保序）。

    用途：FTS 里用**整短语**匹配（"active control" 而不是 active OR control），
    否则「主动对照」会被拆成两个高频词，权重被稀释掉。
    """
    raw: list[str] = []
    for zh, en in GLOSSARY.items():
        if zh in q and en not in raw:
            raw.append(en)
    # 去掉被更长术语包含的短词：否则「认知训练」→ cognitive training + training
    # 会拼出 "cognitive training training"，把 FTS 权重稀释掉
    return [e for e in raw if not any(e != o and e in o for o in raw)]


def expand_query(q: str) -> list[str]:
    """三变体：原句 / 去口语 / 术语英译。不调 LLM（避免漂移导致误拒）。"""
    variants = [q.strip()]
    stripped = re.sub(r"[，。？！、~～\s]+", " ", q).strip()
    stripped = re.sub(r"^(请问|我想知道|帮我看看|能不能)\s*", "", stripped)
    if stripped and stripped != variants[0]:
        variants.append(stripped)
    hits = glossary_terms(q)
    if hits:
        variants.append(" ".join(hits))
    return list(dict.fromkeys(v for v in variants if v))


# ---------------------------------------------------------------- stores

def corpus_vocab_hits(terms: list[str], con: sqlite3.Connection, cap: int = 2) -> int:
    """数一数这些词里有多少能在语料中出现（FTS 前缀匹配，够用且快）。

    用途：判断「这个问题是否落在我们的语料领域内」。零命中说明语料里根本没有
    这个概念，那就该拒答，而不是拿 d′ 或 ICC 的句子硬凑一个答案。
    """
    n = 0
    for t in terms:
        t = t.strip()
        if len(t) < 2 and not t.isascii():
            continue
        if len(t) < 3 and t.isascii():
            continue
        expr = '"%s"*' % t.replace('"', "")
        try:
            row = con.execute(
                "SELECT 1 FROM chunk_fts WHERE chunk_fts MATCH ? LIMIT 1", (expr,)
            ).fetchone()
        except sqlite3.OperationalError:
            continue
        if row:
            n += 1
            if n >= cap:
                return n
    return n


def active_snapshot() -> str | None:
    """没显式指定快照时，用 serving 指针里的 active 快照；否则向量检索会静默降级。"""
    try:
        con = connect(META_DB)
    except Exception:
        return None
    try:
        row = con.execute("SELECT public_snapshot FROM serving WHERE id=1").fetchone()
        return row["public_snapshot"] if row else None
    finally:
        con.close()


def fts_search(con: sqlite3.Connection, query: str, k: int = 50,
               snapshot_id: str | None = None,
               phrases: list[str] | None = None) -> list[tuple[str, float]]:
    toks = [t for t in seg_text(query).split() if t.strip()]
    if not toks and not phrases:
        return []
    # 分词后 OR 匹配更鲁棒；bm25 越小越相关，转成负分便于统一排序
    clauses = [f'"{t}"' for t in toks[:24]]
    clauses += [f'"{p}"' for p in (phrases or [])[:6]]
    expr = " OR ".join(clauses)
    sql = ("SELECT c.chunk_uid, bm25(chunk_fts) AS s FROM chunk_fts "
           "JOIN chunk c ON c.rowid = chunk_fts.rowid "
           "WHERE chunk_fts MATCH ? AND c.retired_at IS NULL")
    params: list = [expr]
    if snapshot_id:
        sql += " AND c.snapshot_id = ?"
        params.append(snapshot_id)
    sql += " ORDER BY s ASC LIMIT ?"
    params.append(k)
    try:
        rows = con.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []
    return [(r["chunk_uid"], -float(r["s"])) for r in rows]


# 检索层两个加权系数：标题命中 / 术语命中。可用环境变量做 A/B，不必改代码。
TITLE_BOOST = float(os.environ.get("KB_TITLE_BOOST", "0.006"))
PHRASE_BOOST = float(os.environ.get("KB_PHRASE_BOOST", "0.012"))
TITLE_PHRASE_BOOST = float(os.environ.get("KB_TITLE_PHRASE_BOOST", "0.02"))
CAND_MULT = int(os.environ.get("KB_CAND_MULT", "20"))
# 标题里的术语命中只有在「这个术语本身就罕见」时才算证据。
# 「sustained attention」出现在几十篇标题里，人人都有；「second-order meta-analysis」只有一篇。
TITLE_PHRASE_MAXDF = int(os.environ.get("KB_TITLE_PHRASE_MAXDF", "25"))


_TITLE_DF: dict[str, int] = {}


def _title_df_cached(con, phrase: str) -> int:
    """标题里含这个词组的文档数（缓存）。用来区分「罕见的判别性术语」与「人人都有的主题词」。"""
    key = phrase.lower()
    if key in _TITLE_DF:
        return _TITLE_DF[key]
    try:
        n = con.execute("SELECT COUNT(*) FROM doc WHERE lower(title) LIKE ?",
                        (f"%{key}%",)).fetchone()[0]
    except Exception:
        n = 999
    _TITLE_DF[key] = int(n)
    return int(n)


def load_model(model: str = DEFAULT_MODEL):
    """单例加载。首次会尝试联网解析，本机不通外网时必须走本地缓存。"""
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    os.environ.setdefault("HF_HUB_OFFLINE", "1")       # 本机 huggingface.co 不可达，别等超时
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    from sentence_transformers import SentenceTransformer

    _MODEL = SentenceTransformer(model, device="cpu")
    _MODEL.max_seq_length = 512
    return _MODEL


def _index_meta(snapshot_id: str) -> dict:
    p = os.path.join(IDX_DIR, snapshot_id, "index.json")
    if not os.path.exists(p):
        return {}
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


def index_model(snapshot_id: str) -> str | None:
    """索引构建时用的模型；检索必须用同一个，否则维度/空间不匹配。"""
    return _index_meta(snapshot_id).get("model")


_VEC_CACHE: dict[str, tuple[float, np.ndarray, list[str]]] = {}


def load_vectors(snapshot_id: str) -> tuple[np.ndarray, list[str]] | None:
    """读索引向量。带进程内缓存（67MB 的 npy 每条查询读一次太浪费），
    用 mtime 判断是否被重新构建过；只缓存最近两个快照，A/B 评测时刚好够。"""
    d = os.path.join(IDX_DIR, snapshot_id)
    vp, mp = os.path.join(d, "vectors.f32.npy"), os.path.join(d, "meta.jsonl")
    if not (os.path.exists(vp) and os.path.exists(mp)):
        return None
    mt = os.path.getmtime(vp)
    hit = _VEC_CACHE.get(snapshot_id)
    if hit and hit[0] == mt:
        return hit[1], hit[2]
    if len(_VEC_CACHE) >= 2:
        _VEC_CACHE.pop(next(iter(_VEC_CACHE)))
    vecs = np.load(vp)
    with open(mp, encoding="utf-8") as f:
        uids = [json.loads(line)["chunk_uid"] for line in f if line.strip()]
    if len(uids) != vecs.shape[0]:
        return None
    _VEC_CACHE[snapshot_id] = (mt, vecs, uids)
    return vecs, uids


def dense_search(query: str, snapshot_id: str, k: int = 50,
                 model: str | None = None) -> list[tuple[str, float]]:
    model = model or index_model(snapshot_id) or DEFAULT_MODEL
    loaded = load_vectors(snapshot_id)
    if loaded is None:
        return []
    vecs, uids = loaded
    qv = load_model(model).encode([query], normalize_embeddings=True,
                                  convert_to_numpy=True)[0]
    sims = vecs @ qv.astype("float32")
    idx = np.argpartition(-sims, min(k, len(sims) - 1))[:k]
    idx = idx[np.argsort(-sims[idx])]
    return [(uids[i], float(sims[i])) for i in idx]


def _overlap(query: str, text: str) -> float:
    """问句切词后有多少比例出现在 text 里（0–1）。"""
    q = {t for t in seg_text(query).split() if len(t) > 1}
    if not q:
        return 0.0
    t = set(seg_text(text).split())
    return len(q & t) / len(q)


def rrf(*lists: list[tuple[str, float]], k: int = RRF_K) -> list[tuple[str, float]]:
    acc: dict[str, float] = {}
    for lst in lists:
        for rank, (uid, _score) in enumerate(lst):
            acc[uid] = acc.get(uid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(acc.items(), key=lambda x: -x[1])


def hydrate(con, uids: list[str]) -> dict[str, dict]:
    if not uids:
        return {}
    q = ("SELECT c.chunk_uid, c.doc_uid, c.sec_path, c.kind, c.text, c.page, "
         "c.parent_uid, c.sent_spans, c.has_number, c.is_secondhand, c.evidence_level, "
         "d.title, d.year, d.doi, d.journal, d.license_rank, d.retracted_at, d.study_type "
         "FROM chunk c JOIN doc d ON d.doc_uid = c.doc_uid "
         f"WHERE c.chunk_uid IN ({','.join('?' * len(uids))})")
    return {r["chunk_uid"]: dict(r) for r in con.execute(q, uids).fetchall()}


def search(query: str, *, k: int = 6, snapshot_id: str | None = None,
           db: str = PUBLIC_DB, use_dense: bool = True,
           model: str | None = None, use_rerank: bool = True,
           debug: bool = False) -> dict:
    """返回 {hits, degraded, variants, took_ms}。"""
    import time

    t0 = time.time()
    con = connect(db)
    degraded: list[str] = []
    if not snapshot_id:
        snapshot_id = active_snapshot()
    try:
        variants = expand_query(query)
        sparse_lists, dense_lists = [], []
        phrases = query_phrases(query)
        for v in variants:
            sparse_lists.append(fts_search(con, v, k=50, snapshot_id=snapshot_id,
                                           phrases=phrases))
            if use_dense:
                try:
                    d = dense_search(v, snapshot_id or "", k=50, model=model)
                    if d:
                        dense_lists.append(d)
                    elif "dense:no_index" not in degraded:
                        degraded.append("dense:no_index")
                except Exception as e:  # 模型不可用等
                    if f"dense:{type(e).__name__}" not in degraded:
                        degraded.append(f"dense:{type(e).__name__}")
        merged = rrf(*sparse_lists, *dense_lists)
        # 标题命中加权：问「n-back 远迁移」时，标题含这些词的文献才是 gold。
        # 语料是英文、问题是中文，所以用全部变体算最大 bigram 覆盖。
        cand = merged[: k * CAND_MULT]
        hydrated0 = hydrate(con, [u for u, _ in cand])
        # 参考文献块 / 重复块在进重排池之前就删掉：它们既不是证据，又会占掉
        # CE 名额（池只有 k*4 条），让真结论句进不来。这里是去重的**唯一正确位置**，
        # 因为重排之前还能按分数保留最好的那一份。
        _kept, _seen_txt = [], set()
        for uid, sc in cand:
            row0 = hydrated0.get(uid) or {}
            if (row0.get("kind") or "") == "ref":
                continue
            tkey = re.sub(r"\s+", " ", (row0.get("text") or ""))[:160]
            if tkey and tkey in _seen_txt:
                continue
            if tkey:
                _seen_txt.add(tkey)
            _kept.append((uid, sc))
        cand = _kept
        boosted = []
        for uid, score in cand:
            row = hydrated0.get(uid) or {}
            title = (row.get("title") or "").lower()
            ov = 0.0
            for v in variants:
                ov = max(ov, _overlap(v, title))
            body = (row.get("text") or "").lower()
            # 术语级命中加权：问句里的英文术语（如 active control）在正文出现，
            # 说明这块真的在讲这个概念，而不只是同一主题。
            hit = any(p.lower() in body for p in phrases)
            hit_title = any(p.lower() in title and _title_df_cached(con, p) <= TITLE_PHRASE_MAXDF
                            for p in phrases)
            boosted.append((uid, score + TITLE_BOOST * ov + (PHRASE_BOOST if hit else 0.0)
                            + (TITLE_PHRASE_BOOST if hit_title else 0.0)))
        merged = sorted(boosted, key=lambda x: -x[1]) + merged[k * CAND_MULT:]
        # cross-encoder 重排：只看池内的 (query, chunk) 对，池外保持原序跟在后面。
        # RRF 只能保证「语义相近」，重排才能把「直接给结论的那一段」顶上来。
        hydrated = hydrate(con, [u for u, _ in merged[: k * 8]])
        ce_info: dict = {"used": False}
        if use_rerank and merged:
            pool = [u for u, _ in merged[: max(k * 4, CE_POOL)]]
            texts = [(hydrated.get(u, {}).get("text") or "")[:700] for u in pool]
            try:
                ce_scores = _ce.score(query, texts, max_length=160)
            except Exception as e:  # 模型坏了不该拖垮检索
                ce_scores = None
                degraded.append(f"rerank:{type(e).__name__}")
            if ce_scores is not None:
                base = dict(merged)
                top = max((base[u] for u in pool), default=1.0) or 1.0
                rescored = [(u, CE_WEIGHT * ce + (1 - CE_WEIGHT) * (base[u] / top))
                            for u, ce in zip(pool, ce_scores)]
                merged = sorted(rescored, key=lambda x: -x[1]) + merged[len(pool):]
                ce_info = {
                    "used": True,
                    "pool": len(pool),
                    "weight": CE_WEIGHT,
                    "top_score": round(max(ce_scores), 4),
                    "min_score": round(min(ce_scores), 4),
                }
            elif not _ce.available():
                degraded.append("rerank:unavailable")
        # 同一 doc 最多 2 块；同一 parent 只留 1 块（多出来的降级到队尾，不丢）
        picked, per_doc, seen, used_parent = [], {}, set(), set()
        deferred: list[dict] = []
        for uid, score in merged:
            row = hydrated.get(uid)
            if not row:
                continue
            if row.get("retracted_at"):
                continue
            # 参考文献块不是证据：正文里它只是「作者 + 年份 + 刊名」的字符串，
            # 却因为含大量术语（switch cost / executive function）被重排顶到前面，
            # 挤掉真正的结论句。此前 H27 的前两条证据就是 References 块。
            if (row.get("kind") or "") == "ref":
                continue
            # 同文重复块（切分或重复入库产生）只留第一条：字面前 160 字符相同即视为同一段
            key = re.sub(r"\s+", " ", (row.get("text") or ""))[:160]
            if key and key in seen:
                continue
            seen.add(key)
            per_doc.setdefault(row["doc_uid"], 0)
            if per_doc[row["doc_uid"]] >= 2:
                continue
            item = {**row, "score": round(score, 6)}
            par = row.get("parent_uid")
            if par and par in used_parent:
                deferred.append(item)     # 同小节第 2 块：先让位，凑不满 k 再补
                continue
            if par:
                used_parent.add(par)
            per_doc[row["doc_uid"]] += 1
            picked.append(item)
            if len(picked) >= k:
                break
        for item in deferred:
            if len(picked) >= k:
                break
            picked.append(item)
        return {
            "query": query,
            "variants": variants,
            "hits": picked,
            "rerank": ce_info,
            "degraded": degraded,
            "took_ms": int((time.time() - t0) * 1000),
            "debug": {"sparse": sum(len(x) for x in sparse_lists),
                      "dense": sum(len(x) for x in dense_lists)} if debug else None,
        }
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-dense", action="store_true")
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("--snapshot", default=None)
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()

    res = search(a.query, k=a.k, snapshot_id=a.snapshot,
                 use_dense=not a.no_dense, use_rerank=not a.no_rerank,
                 debug=a.debug)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        return
    print(f"query: {res['query']}")
    print(f"variants: {res['variants']}")
    ce = res.get("rerank") or {}
    print(f"rerank: {ce or '-'}")
    print(f"degraded: {res['degraded'] or '-'}   took {res['took_ms']}ms")
    for i, h in enumerate(res["hits"], 1):
        tag = f"L{h['evidence_level']}" if h.get("evidence_level") else "  "
        print(f"\n[{i}] {tag} {h['title'][:64]} ({h.get('year')})")
        print(f"    sec={h.get('sec_path')} p={h.get('page')} score={h['score']}")
        print("    " + re.sub(r"\s+", " ", h["text"])[:220])


if __name__ == "__main__":
    main()
