"""台账：常量 / 对外表述 / 来源，以及构建门禁。

三条硬规则（见 00-MEETING §3、01-SPEC §9）：
1. 任何常量缺 status（或关联 claim 无 status）→ 门禁失败
2. 任何 supported claim 必须至少 1 条 direct 来源，且来源 chunk 必须存在
3. 任何 license_rank>=2 的 chunk 不得进入 claim_sources

用法：
  python -m kb.ledger seed      # 写入初始台账（含 MDC 不自洽的登记）
  python -m kb.ledger check     # 门禁
  python -m kb.ledger export    # 导出 evidence.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .common import KB_ROOT, META_DB, PUBLIC_DB, connect

EXPORT_PATH = os.path.join(KB_ROOT, "manifests", "evidence.json")

# 证据等级序（A 最好）。strength 与来源等级必须同序或更弱：
# 一条 claim 若来源只是 C 级（横断面/综述转述），它自己就不能标 A。
# doc.evidence_level 存的是 "1".."4"（1=A），claims.strength 存的是 "A".."D"，
# 两套写法必须归一后再比，否则 "A" 和 "1" 会被当成不同等级误报。
_LVL = {"A": 1, "B": 2, "C": 3, "D": 4, "1": 1, "2": 2, "3": 3, "4": 4}
_LETTER = {"1": "A", "2": "B", "3": "C", "4": "D",
           "A": "A", "B": "B", "C": "C", "D": "D"}

# 初始台账。nature 区分「推导 / 工程 / 产品选择」，避免给推导值编出处。
CONSTANTS = [
    # key, value, scale, nature, formula_ref, owner, note
    ("SE_SINGLE", "1.6", "tscore", "derived",
     "SE = SD_TIMES_SCORE / sqrt(k)?  待定：当前按五维 T 分（mean50/SD10）估计",
     "算法组", "尺度必须显式声明；d′ 尺度下约 0.4–0.6"),
    ("MDC95", "4.4", "tscore", "derived",
     "MDC95 = 1.96 * sqrt(2) * SEM ；SEM = SD * sqrt(1 - ICC)", "算法组",
     "按 SE=1.6 尺度算出；与 LAMBDA 所用 se=0.5 冲突，待 A 方案重算为 1.39"),
    ("LAMBDA", "0.71", "ratio", "derived",
     "lambda = tau^2 / (tau^2 + se^2)，tau^2=0.6，se=0.5", "算法组",
     "按 se=0.5 尺度；与 MDC95 尺度冲突"),
    ("Z80", "1.28", "none", "derived",
     "中央 80% 区间 = ±1.2816 sigma（双侧，正态）", "算法组",
     "这是展示用 80% CI 的 z 值，不是 80% power（后者约 2.8）"),
    ("TARGET_ACCURACY", "0.80", "ratio", "product_choice",
     "p(1-p) 在 p=0.8 时为 0.16，为最大值的 64%", "算法组",
     "仅作 n-back / 任务切换的难度锚点；SART 需约 0.9 GO，SDMT 不可自适应，PAL 有天花板"),
    ("TIMING_BUDGET_MS", "16.7", "ms", "engineering",
     "1000 / 60", "客户端组",
     "60Hz 下单帧量化步长，不是端到端误差上限（真实另含显示/输入延迟 10–30ms）"),
    ("WEIGHTS", "wm.25,att.25,speed.20,flex.15,epi.15", "ratio", "product_choice",
     "", "产品组", "文献无「认知权重」定论，属产品自定；不得引外部文献作支撑"),
]

# claim_id, const_key, statement, forbidden, scope, status, strength, layer
#
# strength 是「这条表述的证据等级」，不是「我们多想说这句话」。
# 2026-12-07 体检（docs/kb/09-EVIDENCE-AUDIT.md §2）把三条 A 级降级：
#   C-NEAR-TRANSFER C  —— 来源是 C 级综述里的二手转述（Schwaighofer 2015 原文不在库）
#   C-MDC           C  —— 来源是 C 级横断面论文里的方法学一句话；应补 Weir 2005 / Lexell 2005
#   C-NBACK-FAR     C  —— 唯一 direct 来源是 Introduction 里的二手转述（含数字引文标记）；
#                        该文自身结论是 null（"we set ourselves up for null findings"），
#                        不能拿它给「n-back 有近迁移」背书。
# 补到 A 级需要「A 级文献原文入库 + 非二手」。在那之前，产品侧只能用 C/B 的措辞。
CLAIMS = [
    ("C-NEAR-TRANSFER", None,
     "工作记忆训练对近迁移（短时记忆与工作记忆成分）有即时且持续的效果。",
     "能提升智力 / 能变聪明 / 全脑开发",
     "健康成年人 · 本类任务及相似任务", "supported", "C", "public"),
    ("C-FAR-TRANSFER", None,
     "远迁移（到未训练能力或日常智力表现）目前证据不一致，我们不作为承诺。",
     "训练后智力提升 / 记忆力全面增强",
     "健康成年人", "supported", "A", "public"),
    ("C-PRACTICE-EFFECT", None,
     "重复做同一测评会有练习效应，所以复测间隔与平行版本是必要的。",
     "分数涨了就是变强了", "全部用户", "assumed", "C", "public"),
    # 2026-12-09 新增：产品内核是「恢复」，但台账此前没有一条关于恢复/睡眠。
    # 先立 assumed，禁掉因果句式；补到 OA 直接来源后再升 supported。
    ("C-RECOVERY", None,
     "睡眠与休息影响当天的认知表现，但个体差异大，我们只把它当作状态提示，不据此判断能力变化。",
     "睡少了所以变笨 / 熬夜导致记忆力下降 / 睡眠不足造成认知衰退 / 早起能提高智力",
     "全部用户", "assumed", "C", "public"),
    ("C-MDC", "MDC95",
     "SEM 与 MDC 可用于区分真实变化与随机测量误差。",
     "涨 1 分就是进步", "全部用户", "supported", "C", "public"),
    ("C-TIMING", "TIMING_BUDGET_MS",
     "反应时测量受浏览器渲染节拍限制，单帧量化步长约 16.7ms（60Hz）。",
     "毫秒级精确 / 医疗级精度", "Web 端", "assumed", "C", "public"),
    ("C-NBACK-FAR", None,
     "n-back 训练可以提升 n-back 成绩并近迁移到相似工作记忆任务。",
     "n-back 提升流体智力", "健康成年人", "supported", "C", "public"),
    ("C-SART-INDEX", None,
     "持续注意任务的主要指标是漏抑制试次比例，且受速度—准确性权衡影响。",
     "SART 分数等于专注力", "健康成年人", "assumed", "C", "public"),
    ("C-WEIGHTS", "WEIGHTS",
     "五维权重是本产品的设计选择，用于合成脑力余额的展示口径。",
     "科学证明工作记忆占认知 25%", "内部", "assumed", "D", "internal"),
    ("C-LAMBDA", "LAMBDA",
     "个体内可靠度收缩系数按 tau^2/(tau^2+se^2) 估计。",
     "", "内部", "assumed", "D", "internal"),
    ("C-DIAGNOSIS", None,
     "",  # 无允许表述 = 永不说
     "诊断 / 治疗 / 预防 / 阿尔茨海默 / ADHD / 抑郁 / 治愈",
     "全部", "unsupported", "D", "public"),
]


# claim → 语料内的真实来源。quote 必须是 chunk.text 的字面子串（写入前校验）。
# relation: direct = 该句直接支撑 claim；partial = 只支撑其中一部分。
SOURCES = [
    ("C-NEAR-TRANSFER", "01M95ABV4ZDHMZ6T8T1H", "direct",
     "A meta-analysis (Schwaighofer et al. 2015) showed that training of working memory "
     "yielded both immediate and sustained near-transfer effects to both short-term memory "
     "and working memory components."),
    ("C-FAR-TRANSFER", "01M9590TG9NW858G66FP", "direct",
     "Previous syntheses characterized these effects as predominantly task- or "
     "domain-specific, with limited evidence of far transfer"),
    ("C-MDC", "01M956EC26BSTB1YVDEK", "direct",
     "One way of differentiating between real change and random measurement error is "
     "through the utilization of the statistics of standard error of measurement (SEM) "
     "and minimal detectable change (MDC)."),
    ("C-NBACK-FAR", "01M954KN2S8J0PT0HQ84", "direct",
     "Studies reporting performance gains in tasks such as digit span and reading span "
     "[6\u20138, 10,12] after dual n-back training suggest that training increases ability "
     "not only on the trained task (i.e., practice effects), but also on untrained, "
     "closely related tasks (near transfer effects)."),
    ("C-SART-INDEX", "01M9576T2RV2R4F0VH5H", "partial",
     "A threshold may exist where the prepotent motor response becomes more pronounced, "
     "leading to the disproportionate increase in response speed and commission errors."),
    ("C-SART-INDEX", "01M953X37GMK20V5HMDW", "partial",
     "As Go-stimuli proportion increased, reaction times decreased while both commission "
     "errors and self-reported task-related thoughts increased."),
]


def seed() -> None:
    meta = connect(META_DB)
    pub = connect(PUBLIC_DB)
    try:
        for c in CONSTANTS:
            meta.execute(
                "INSERT INTO constants(const_key,value,scale,nature,formula_ref,owner,note)"
                " VALUES (?,?,?,?,?,?,?) ON CONFLICT(const_key) DO UPDATE SET"
                " value=excluded.value, scale=excluded.scale, nature=excluded.nature,"
                " formula_ref=excluded.formula_ref, owner=excluded.owner, note=excluded.note",
                c)
        for cid, ck, st, fb, sc, status, strength, layer in CLAIMS:
            meta.execute(
                "INSERT INTO claims(claim_id,const_key,statement,forbidden,scope,status,"
                "strength,layer) VALUES (?,?,?,?,?,?,?,?)"
                " ON CONFLICT(claim_id) DO UPDATE SET const_key=excluded.const_key,"
                " statement=excluded.statement, forbidden=excluded.forbidden,"
                " scope=excluded.scope, status=excluded.status,"
                " strength=excluded.strength, layer=excluded.layer",
                (cid, ck, st, fb, sc, status, strength, layer))
        linked = 0
        for cid, uid, rel, quote in SOURCES:
            row = pub.execute("SELECT text FROM chunk WHERE chunk_uid=?", (uid,)).fetchone()
            if row is None:
                print(f"!! chunk 不存在: {uid}")
                continue
            if quote not in (row["text"] or ""):
                print(f"!! quote 不是原文子串: {cid} {uid}")
                continue
            meta.execute(
                "INSERT INTO claim_sources(claim_id,chunk_uid,relation,quote)"
                " VALUES (?,?,?,?) ON CONFLICT(claim_id,chunk_uid) DO UPDATE SET"
                " relation=excluded.relation, quote=excluded.quote",
                (cid, uid, rel, quote))
            linked += 1
        meta.commit()
        print(f"claim_sources {linked}")
        n_c = meta.execute("SELECT COUNT(*) FROM constants").fetchone()[0]
        n_k = meta.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        print(f"constants {n_c} / claims {n_k}")
    finally:
        meta.close()
        pub.close()


def errors() -> list[str]:
    """跑一遍门禁，返回全部错误行（空列表 = 通过）。

    check() 与自测都调它，避免两处逻辑各写一遍、慢慢漂开。
    """
    meta = connect(META_DB)
    pub = connect(PUBLIC_DB)
    errs: list[str] = []
    try:
        # 1) 常量必须有 value / nature / 推导必须有 formula_ref
        for r in meta.execute("SELECT * FROM constants").fetchall():
            if not r["value"]:
                errs.append(f"[const] {r['const_key']} 缺 value")
            if r["nature"] not in ("derived", "engineering", "product_choice", "convention"):
                errs.append(f"[const] {r['const_key']} nature 非法: {r['nature']}")
            if r["nature"] == "derived" and not (r["formula_ref"] or "").strip():
                errs.append(f"[const] {r['const_key']} 是推导值但缺 formula_ref")

        # 2) claim 必须有 status；supported 必须有 ≥1 direct 来源且 chunk 存在
        for r in meta.execute("SELECT * FROM claims").fetchall():
            cid, status, strength = r["claim_id"], r["status"], r["strength"]
            if status not in ("supported", "assumed", "unsupported"):
                errs.append(f"[claim] {cid} status 非法: {status}")
                continue
            srcs = meta.execute(
                "SELECT * FROM claim_sources WHERE claim_id=?", (cid,)).fetchall()
            if status == "supported":
                n_direct = sum(1 for s in srcs if s["relation"] == "direct")
                if n_direct < 1:
                    errs.append(f"[claim] {cid} status=supported 但无 direct 来源")
                docs: set[str] = set()
                levels: list[str] = []
                n_secondhand = 0
                for s in srcs:
                    row = pub.execute(
                        "SELECT c.chunk_uid, c.retired_at, c.is_secondhand, d.license_rank,"
                        " d.evidence_level, d.doc_uid"
                        " FROM chunk c JOIN doc d ON d.doc_uid=c.doc_uid"
                        " WHERE c.chunk_uid=?", (s["chunk_uid"],)).fetchone()
                    if row is None:
                        errs.append(f"[claim] {cid} 来源 chunk 不存在: {s['chunk_uid']}")
                        continue
                    if row["license_rank"] >= 2:
                        errs.append(
                            f"[claim] {cid} 引用了不可外引来源(license_rank="
                            f"{row['license_rank']}): {s['chunk_uid']}")
                    elif row["retired_at"]:
                        errs.append(f"[claim] {cid} 引用了已退役 chunk: {s['chunk_uid']}")
                    if s["relation"] == "direct":
                        docs.add(row["doc_uid"])
                        # 列是 INTEGER，必须先转字符串再查表，否则 "A" 与 3 永远不可比
                        levels.append(str(row["evidence_level"] or "4").strip())
                        n_secondhand += 1 if row["is_secondhand"] else 0

                # 规则 A：strength 不得高于来源等级（三条 A 级 claim 就是这么挂的）
                best = min(levels, key=lambda x: _LVL.get(x, 9)) if levels else None
                best_l = _LETTER.get(best, best) if best else None
                if best and _LVL.get(strength, 9) < _LVL.get(best, 9):
                    errs.append(
                        f"[claim] {cid} strength={strength} 高于来源证据等级 {best_l}"
                        f"（{', '.join(sorted(docs))}）")

                # 规则 B：二手转述不能单独撑起 A/B 级表述
                if strength in ("A", "B") and n_direct and n_secondhand == n_direct:
                    errs.append(f"[claim] {cid} strength={strength} 但 direct 来源全是二手转述")

                # 规则 C：同一篇文档的多条来源按 1 篇算，A 级要么 ≥2 篇要么有 A 级文献
                if strength == "A" and len(docs) < 2 and best_l != "A":
                    errs.append(
                        f"[claim] {cid} strength=A 但独立来源仅 {len(docs)} 篇且无 A 级文献")
            if status == "unsupported" and r["statement"]:
                errs.append(f"[claim] {cid} 标 unsupported 却写了允许表述")

        # 3) 常量与 claim 的交叉：product_choice 不得声称有文献支撑
        for r in meta.execute(
                "SELECT c.const_key, c.nature, k.claim_id, k.status, k.strength"
                " FROM constants c JOIN claims k ON k.const_key=c.const_key").fetchall():
            if r["nature"] == "product_choice" and r["status"] == "supported" \
                    and r["strength"] in ("A", "B"):
                errs.append(
                    f"[cross] {r['claim_id']} 把产品自选常量标成了 A/B 级有据")

        return errs
    finally:
        meta.close()
        pub.close()


def check(verbose: bool = True) -> int:
    """打印门禁结果并返回失败条数。0 = 通过。"""
    errs = errors()
    if verbose:
        if errs:
            print(f"门禁失败 {len(errs)} 条：")
            for e in errs:
                print("  -", e)
        else:
            print("门禁通过")
    return len(errs)


def export() -> None:
    meta = connect(META_DB)
    pub = connect(PUBLIC_DB)
    try:
        out = {"generated_at": __import__("datetime").datetime.utcnow()
               .isoformat(timespec="seconds"), "constants": {}, "claims": []}
        for r in meta.execute("SELECT * FROM constants").fetchall():
            out["constants"][r["const_key"]] = {
                "value": r["value"], "scale": r["scale"], "nature": r["nature"],
                "formula_ref": r["formula_ref"], "note": r["note"],
            }
        for r in meta.execute("SELECT * FROM claims ORDER BY claim_id").fetchall():
            srcs = []
            # claim_sources 在 meta 库，chunk/doc 在 public 库，只能两段查再拼
            for s in meta.execute(
                    "SELECT * FROM claim_sources WHERE claim_id=?"
                    " ORDER BY relation", (r["claim_id"],)).fetchall():
                c = pub.execute(
                    "SELECT c.chunk_uid, c.page, c.sec_path, c.evidence_level,"
                    " d.title, d.doi, d.year, d.journal, d.license_rank"
                    " FROM chunk c JOIN doc d ON d.doc_uid=c.doc_uid"
                    " WHERE c.chunk_uid=?", (s["chunk_uid"],)).fetchone()
                if c is None:
                    srcs.append({
                        "chunk_uid": s["chunk_uid"], "relation": s["relation"],
                        "quote": s["quote"], "missing": True,
                    })
                    continue
                srcs.append({
                    "chunk_uid": c["chunk_uid"], "relation": s["relation"],
                    "quote": s["quote"], "title": c["title"], "doi": c["doi"],
                    "year": c["year"], "journal": c["journal"],
                    "page": c["page"], "sec_path": c["sec_path"],
                    "license_rank": c["license_rank"],
                    "level": "ABCD"[max(0, min(3, (c["evidence_level"] or 4) - 1))],
                })
            out["claims"].append({
                "id": r["claim_id"], "const_key": r["const_key"],
                "statement": r["statement"], "forbidden": r["forbidden"],
                "scope": r["scope"], "status": r["status"],
                "strength": r["strength"], "layer": r["layer"],
                "sources": srcs,
            })
        os.makedirs(os.path.dirname(EXPORT_PATH), exist_ok=True)
        with open(EXPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("export ->", EXPORT_PATH)
    finally:
        meta.close()
        pub.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["seed", "check", "export"])
    a = ap.parse_args()
    if a.cmd == "seed":
        seed()
    elif a.cmd == "check":
        sys.exit(1 if check() else 0)
    else:
        export()


if __name__ == "__main__":
    main()
