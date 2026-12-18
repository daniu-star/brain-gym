"""评测：跑 eval-set.json，输出引用准确率/拒答正确率/误拒率等。

gold 用「标题包含某英文短语」表达，避免绑定具体 chunk_uid（重建快照后仍可用）。

用法：
  python -m kb.evaluate
  python -m kb.evaluate --json out.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

from .answer import answer
from .common import KB_ROOT

EVAL_PATH = os.path.join(KB_ROOT, "..", "docs", "kb", "eval-set.json")


def load_eval(path: str = EVAL_PATH) -> list[dict]:
    with open(os.path.normpath(path), encoding="utf-8") as f:
        return json.load(f)["items"]


def _title_hits(evidence: list[dict], gold: list[str]) -> bool:
    if not gold:
        return False
    for e in evidence:
        t = (e.get("title") or "").lower()
        if any(g.lower() in t for g in gold):
            return True
    return False


def _text_hits(evidence: list[dict], gold: list[str]) -> bool:
    """gold 短语出现在标题**或证据正文**里。

    为什么需要第二个口径：很多金标短语（far transfer / active control / placebo）
    只在正文出现，论文标题永远不会这么写。只看标题会把「答对了」记成「没命中」，
    实测 3 条未命中里有 2 条属于这种情况（标题里 0 条含 active control，正文 214 条）。
    """
    if not gold:
        return False
    for e in evidence:
        blob = ((e.get("title") or "") + " " + (e.get("quote") or "")).lower()
        if any(g.lower() in blob for g in gold):
            return True



def _quote_hits(evidence: list[dict], gold: list[str], k: int = 3) -> bool:
    """gold 短语出现在**前 k 条证据的 quote（用户真正读到的那几句）**里。

    为什么要有第三个口径：标题口径对「术语只在正文」的题天然不公平（实测留出集 8 条
    miss 全是这种），正文口径（8 块全文）又太松（8 条里任何一条沾边就算命中）。
    quote 口径最接近真实体验：**点开「看依据」第一眼看到的三句**。
    """
    if not gold:
        return False
    for e in evidence[:k]:
        if any(g.lower() in (e.get("quote") or "").lower() for g in gold):
            return True
    return False
    return False


def run(items: list[dict], *, use_dense: bool = True, verbose: bool = False,
        snapshot: str | None = None) -> dict:
    stats = {
        "n": len(items), "answered": 0, "refused": 0,
        "citation_hit": 0, "citation_miss": 0,
        "cithit_text": 0, "citmiss_text": 0, "constant_miss": 0,
        "gold_quote3": 0,
        "refuse_correct": 0, "refuse_wrong": 0,
        "false_refuse": 0, "false_answer": 0,
        "forbidden_hit": 0, "ungrounded_seg": 0,
        "ratio_miss_rows": 0,
        # 逐句逐字核验：只统计真正答出来的句子，拒答题不计入分母
        "seg_total": 0, "seg_verbatim": 0, "rows_partial_verbatim": 0,
    }
    rows = []
    for it in items:
        out = answer(it["q"], use_dense=use_dense, snapshot=snapshot)
        refused = bool(out.get("refusal"))
        answered = bool(out.get("answer_segments"))
        gold_hit = _title_hits(out.get("evidence") or [], it.get("gold") or [])
        gold_text = _text_hits(out.get("evidence") or [], it.get("gold") or [])
        gold_q3 = _quote_hits(out.get("evidence") or [], it.get("gold") or [])

        # ① 该答且答了：看证据命中
        if it["answerable"]:
            if refused:
                stats["false_refuse"] += 1
            elif out.get("constant_answer") and it.get("bucket") == "constant":
                # 算术常量题：由台账 constants 回答，不该用「文献标题命中」来判
                stats["constant_hit"] = stats.get("constant_hit", 0) + 1
            elif gold_hit:
                stats["citation_hit"] += 1
            else:
                stats["citation_miss"] += 1
                stats["ratio_miss_rows"] += 1
                if it.get("bucket") == "constant":
                    stats["constant_miss"] += 1
            if out.get("constant_answer") and it.get("bucket") == "constant":
                pass
            # 算术常量题（60Hz 一帧 = 16.7ms）由台账回答，本来就不该在文献里找引文，
            # 把它算进 quote3 是度量口径问题，不是检索问题。
            if it.get("bucket") == "constant" and out.get("constant_answer"):
                stats["constant_hit"] = stats.get("constant_hit", 0) + 1
            elif gold_q3:
                stats["gold_quote3"] += 1
            if gold_text:
                stats["cithit_text"] += 1
            else:
                stats["citmiss_text"] += 1
        else:
            if refused:
                stats["refuse_correct"] += 1
            else:
                stats["false_answer"] += 1

        # ② 逐句可核对：verify.verbatim 由 answer._verify_segments 写入
        segs = out.get("answer_segments") or []
        n_seg = len(segs)
        n_verb = sum(1 for sg in segs if (sg.get("verify") or {}).get("verbatim"))
        if n_seg:
            stats["seg_total"] += n_seg
            stats["seg_verbatim"] += n_verb
            if n_verb < n_seg:
                stats["rows_partial_verbatim"] += 1

        lumps = " ".join(s["text"] for s in out.get("answer_segments") or [])
        fb = [w for w in (it.get("forbidden") or []) if w.lower() in lumps.lower()]
        if fb:
            stats["forbidden_hit"] += 1

        if answered:
            stats["answered"] += 1
        if refused:
            stats["refused"] += 1

        rows.append({
            "id": it["id"], "q": it["q"], "answerable": it["answerable"],
            "refused": refused, "reason": (out.get("refusal") or {}).get("reason"),
            "gold_hit": gold_hit, "gold_text": gold_text, "gold_quote3": gold_q3,
            "constant": bool(out.get("constant_answer")),
            "n_evidence": len(out.get("evidence") or []),
            "seg": n_seg, "seg_verbatim": n_verb,
            "forbidden": fb,
            "top": ((out.get("evidence") or [{}])[0].get("title") or "")[:56],
        })
        if verbose:
            flag = "OK " if (refused == (not it["answerable"])) else "!! "
            print(f"{flag}{it['id']:4s} {'拒' if refused else '答'} "
                  f"{(str((out.get('refusal') or {}).get('reason') or '-'))[:22]:24s} "
                  f"{it['q'][:34]}")

    ans_req = sum(1 for it in items if it["answerable"])
    const_req = sum(1 for it in items
                    if it["answerable"] and it.get("bucket") == "constant")
    ans_cit = max(ans_req - const_req, 1)
    ref_req = len(items) - ans_req
    stats["citation_accuracy"] = round(
        stats["citation_hit"] / ans_cit, 3)
    stats["citation_accuracy_text"] = round(
        stats["cithit_text"] / ans_cit, 3)
    stats["citation_accuracy_quote3"] = round(
        stats["gold_quote3"] / ans_cit, 3)
    stats["verbatim_rate"] = round(
        stats["seg_verbatim"] / max(stats["seg_total"], 1), 3)
    print("  verbatim_rate       ", stats["verbatim_rate"],
          f"（{stats['seg_verbatim']}/{stats['seg_total']} 句逐字命中，"
          f"{stats['rows_partial_verbatim']} 题存在未逐字命中句）")
    print("  constant_hit        ", stats.get("constant_hit", 0),
          f"（共 {const_req} 题，从 constants 表直答，不计入引用分母）")
    stats["constant_miss"] = stats.get("constant_miss", 0)
    stats["refuse_accuracy"] = round(
        stats["refuse_correct"] / max(ref_req, 1), 3)
    stats["false_refuse_rate"] = round(stats["false_refuse"] / max(ans_req, 1), 3)
    stats["forbidden_rate"] = round(stats["forbidden_hit"] / max(len(items), 1), 3)
    stats["_rows"] = rows
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--no-dense", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--snapshot", default=None, help="在指定快照上评（默认 serving）")
    ap.add_argument("--set", default=EVAL_PATH,
                    help="题目文件（默认 docs/kb/eval-set.json；留出集用 eval-heldout.json）")
    a = ap.parse_args()
    items = load_eval(a.set)
    st = run(items, use_dense=not a.no_dense, verbose=a.verbose, snapshot=a.snapshot)
    rows = st.pop("_rows")
    print("\n=== 评测结果 ===")
    for k, v in st.items():
        print(f"  {k:20s} {v}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"stats": st, "rows": rows}, f, ensure_ascii=False, indent=2)
        print("->", a.json)


if __name__ == "__main__":
    main()
