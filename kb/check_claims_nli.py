"""台账支撑校验：每条 claim 的来源，真的支持这句话吗？

台账（kb_meta.sqlite3）里 claim_sources 记录「哪个 claim 由哪段原文支撑」。
之前这件事只靠人工读一遍——人工会累、会想「差不多就是说这个」。
这一步用多语言 NLI 模型判一次：前提 = 原文，假设 = claim 陈述。

    python -m kb.check_claims_nli            # 表格
    python -m kb.check_claims_nli --json     # 机器可读
    python -m kb.check_claims_nli --min 0.7  # 提高门槛

**陈述先拆成原子句**（按 。；; 切），任一句被原文支持即算 SUPPORTS。
这条来自实测：一条陈述里塞了「结论 + 但仍有争议」两个断言时，整句 NLI 会判
NEUTRAL 0.975，而原子句单独判是 ENTAILMENT 0.998——问题不在模型，在陈述写成了复合句。

判定：
  entailment >= min   → SUPPORTS
  contradiction >= min → CONTRADICTS
  其他                → NEUTRAL

只有 relation='direct' 的条目是硬要求：direct 应当 SUPPORTS。
partial 只提示（它的语义就是「只支持一部分」）。
任一 direct 不 SUPPORTS，退出码 1——可以挂进 CI / 发布门禁。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from .common import META_DB, PUBLIC_DB, connect
from . import nli


def load_pairs() -> list[dict]:
    meta = connect(META_DB)
    pub = connect(PUBLIC_DB)
    rows = meta.execute(
        "SELECT cs.claim_id, cs.chunk_uid, cs.relation, cs.quote, "
        "       c.statement, c.status, c.strength "
        "FROM claim_sources cs JOIN claims c ON c.claim_id = cs.claim_id "
        "ORDER BY cs.claim_id, cs.relation, cs.chunk_uid").fetchall()
    out = []
    for r in rows:
        ch = pub.execute("SELECT text FROM chunk WHERE chunk_uid = ?",
                         (r["chunk_uid"],)).fetchone()
        text = ch["text"] if ch else ""
        out.append({
            "claim_id": r["claim_id"],
            "chunk_uid": r["chunk_uid"],
            "relation": r["relation"],
            "status": r["status"],
            "strength": r["strength"],
            "statement": r["statement"],
            "quote": r["quote"],
            "chunk_len": len(text),
            "quote_verified": bool(text) and r["quote"].strip() in text,
            # 前提用「被引用的那句话」，不是整段 chunk：整段里往往还写着别的主张
            # （甚至相反的结论），会把 NLI 稀释成 neutral。
            "premise": (r["quote"] or text)[:1200],
        })
    return out


ATOM = re.compile(r"[。；;]\s*")


def atoms(statement: str) -> list[str]:
    """把复合陈述拆成原子句；拆不出就返回原句。"""
    parts = [p.strip() for p in ATOM.split(statement or "") if p.strip()]
    return parts or [statement]


def run(min_thr: float = 0.60) -> tuple[list[dict], int]:
    pairs = load_pairs()
    if not pairs:
        return [], 0
    flat = [(p["premise"], a) for p in pairs for a in atoms(p["statement"])]
    preds = nli.classify_many(flat) or []
    it = iter(preds)
    per_pair = []
    for p in pairs:
        per_pair.append([next(it, None) for _ in atoms(p["statement"])])
    preds = per_pair
    fails = 0
    for p, group in zip(pairs, preds):
        group = [g for g in group if g]
        if not group:
            p.update(verdict="UNKNOWN", entailment=None, contradiction=None)
            if p["relation"] == "direct":
                fails += 1
            continue
        best_e = max(g["entailment"] for g in group)
        best_c = max(g["contradiction"] for g in group)
        p.update(entailment=best_e, contradiction=best_c,
                 atoms=len(group))
        if best_c >= min_thr and best_e < min_thr:
            p["verdict"] = "CONTRADICTS"
        elif best_e >= min_thr:
            p["verdict"] = "SUPPORTS"
        else:
            p["verdict"] = "NEUTRAL"
        if p["relation"] == "direct" and p["verdict"] != "SUPPORTS":
            fails += 1
    return pairs, fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="校验台账 claim 是否被来源原文支持")
    ap.add_argument("--min", type=float, default=0.60, help="判定阈值（默认 0.60）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    a = ap.parse_args(argv)

    if not nli.available():
        print("NLI 模型不可用：", json.dumps(nli.status(), ensure_ascii=False))
        return 2

    rows, fails = run(a.min)
    if a.json:
        print(json.dumps({"threshold": a.min, "fails": fails, "rows": rows},
                         ensure_ascii=False, indent=2))
        return 1 if fails else 0

    w = 22
    print(f"{'claim':<{w}} {'rel':<8} {'entail':>6} {'contra':>6}  verdict    quote")
    print("-" * 88)
    for r in rows:
        e = "-" if r["entailment"] is None else f"{r['entailment']:.2f}"
        c = "-" if r["contradiction"] is None else f"{r['contradiction']:.2f}"
        q = "ok" if r["quote_verified"] else "!!NOT-IN-CHUNK"
        flag = r["verdict"]
        if r["relation"] == "direct" and flag != "SUPPORTS":
            flag += "  <<< FAIL"
        print(f"{r['claim_id']:<{w}} {r['relation']:<8} {e:>6} {c:>6}  {flag:<10} {q}")

    hard = [r for r in rows if r["relation"] == "direct"]
    print("-" * 88)
    print(f"direct {len(hard)} 条，失败 {fails} 条；阈值 {a.min}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
