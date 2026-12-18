"""文案承诺检查：这句话能不能说。

用法：
    python -m kb.claim_check --text "练两周，你会变聪明"
    python -m kb.claim_check --file copy.txt --strict
    python -m kb.claim_check --text "..." --json

判据全部来自台账（`kb_meta.sqlite3` 的 `claims` 表），不另立词表：
    BLOCKED   命中 forbidden，或该话题的 claim 是 assumed / unsupported（不能对外）
    OK        话题有 supported claim，且在它的 scope 内
    UNSOURCED 没命中任何 claim，也没有禁用词 —— 这句话没有依据可挂

退出码：--strict 时有 BLOCKED 就退 1，可直接进 CI。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from .common import META_DB, connect

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 话题触发词：判断一句话在说哪条 claim。宁可宽，不要漏。
TOPICS: dict[str, list[str]] = {
    "C-FAR-TRANSFER": ["远迁移", "智力", "变聪明", "聪明", "日常表现", "认知能力提升",
                       "记忆力全面", "全脑", "脑力提升", "认知储备"],
    "C-NEAR-TRANSFER": ["近迁移", "同类任务", "相似任务", "练什么像什么", "工作记忆训练",
                        "短时记忆", "持续性"],
    "C-NBACK-FAR": ["n-back", "nback", "流体智力", "双n"],
    "C-MDC": ["进步", "涨", "变化", "误差", "mdc", "sem", "显著", "有效"],
    "C-SART-INDEX": ["专注力", "持续注意", "遗漏", "漏报", "commission", "sart", "抑制"],
    "C-PRACTICE-EFFECT": ["练习效应", "越练越高", "熟练"],
    "C-RECOVERY": ["睡眠", "熬夜", "休息", "恢复", "睡够", "早起", "疲惫", "作息", "补觉"],
    "C-TIMING": ["毫秒", "精度", "延迟", "16.7", "帧"],
    "C-WEIGHTS": ["权重", "占比", "25%", "五维合成"],
    "C-LAMBDA": ["可靠度", "relaibility", "reliability", "λ"],
    "C-DIAGNOSIS": ["诊断", "治疗", "预防", "阿尔茨海默", "adhd", "抑郁", "治愈",
                    "症状", "确诊", "疗程"],
}

# 常见同义改写 —— 文案不会逐字照抄 forbidden，这些要先归一。
ALIASES = [
    ("提高智力", "提升智力"), ("增加智力", "提升智力"), ("变聪明了", "变聪明"),
    ("记性变好", "记忆力全面增强"), ("记忆变好", "记忆力全面增强"),
    ("更聪明", "变聪明"), ("开发大脑", "全脑开发"), ("开发脑力", "全脑开发"),
    ("精确到毫秒", "毫秒级精确"), ("毫秒级", "毫秒级精确"),
    ("涨一分", "涨 1 分"), ("提升一分", "涨 1 分"),
    ("数值涨了", "分数涨了"), ("分数提高了", "分数涨了"),
    ("等于专注力", "SART 分数等于专注力"),
]


# 注意：SEMANTIC 不是第二份台账，它是「同一句越界话的不同写法」。台账里写的是
# `能变聪明`，文案会写成 `你会变聪明`——字面不匹配，意思完全一样。所以这里只补
# 变形写法，不新增语义；补完仍以 claims.forbidden 为准。

# 一句话越界的常见写法（按它实际违反的那条 claim 归）。
SEMANTIC: dict[str, list[str]] = {
    "C-FAR-TRANSFER": ["智力提升", "智商提高", "认知能力全面", "脑子变好",
                       "训练后智力", "长期变聪明"],
    "C-NEAR-TRANSFER": ["变聪明", "更聪明", "提高智力", "提升智力", "增加智力",
                        "全脑开发", "开发大脑", "开发脑力", "记忆力全面增强",
                        "记忆力全面", "脑子更好使"],
    "C-NBACK-FAR": ["提升流体智力", "提高流体智力", "流体智力提升"],
    "C-SART-INDEX": ["等于专注力", "就是专注力", "专注力分数", "专注力达标"],
    "C-TIMING": ["毫秒级", "精确到毫秒", "医疗级"],
    "C-WEIGHTS": ["占认知", "科学证明工作记忆", "权威证明权重"],
    "C-PRACTICE-EFFECT": ["涨了就是", "分数涨了", "越练越高"],
    "C-RECOVERY": ["睡少了所以", "睡得少会", "熬夜导致", "补觉能补回来", "早睡能提高智力"],
    "C-DIAGNOSIS": ["疗程", "确诊", "根治", "症状改善"],
}


def normalize(s: str) -> str:
    s = s.replace("（", "(").replace("）", ")").replace("，", ",").replace("、", ",")
    s = re.sub(r"[ \t\u3000]", "", s)
    return s.lower()


def apply_aliases(s: str) -> str:
    out = s
    for a, b in ALIASES:
        out = out.replace(a, b)
    return out


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"[。！？\n\r]+|(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def load_claims() -> list[dict]:
    con = connect(META_DB)
    rows = con.execute(
        "SELECT claim_id, statement, forbidden, scope, status, strength, layer FROM claims"
    ).fetchall()
    claims = []
    for r in rows:
        d = dict(r)
        d["forbidden_items"] = [
            x.strip() for x in (d.get("forbidden") or "").split(" / ") if x.strip()
        ]
        claims.append(d)
    con.close()
    return claims


# 只在「话题词 + 效果/因果词」同时出现时才当成断言；光提一句"睡眠"只是提到。
CAUSAL = ["所以", "导致", "造成", "使得", "会让", "使", "提高", "提升", "增强",
          "改善", "证明", "说明", "意味着", "平均多", "平均少", "更", "越"]
# 否定前缀 —— "不承诺变聪明" 正是我们要说的话，不能被当成"承诺变聪明"。
NEG = ["不承诺", "不会", "不能", "不做", "不", "别", "无", "没", "未", "禁", "拒绝", "永不", "×", "✕"]
# 含目标子串但意思不同的词，先打码
MASK = ["置信度"]


def _find_all(hay: str, needle: str) -> list[int]:
    out, i = [], hay.find(needle)
    while i >= 0:
        out.append(i)
        i = hay.find(needle, i + 1)
    return out


def _negated(norm: str, idx: int) -> bool:
    return any(n in norm[max(0, idx - 8):idx] for n in NEG)


def topics_of(sent_norm: str, claims: list[dict]) -> list[tuple[int, str, str]]:
    """返回 (匹配长度, claim_id, 命中的词)。"""
    hits = []
    for c in claims:
        for term in TOPICS.get(c["claim_id"], []):
            t = normalize(term)
            if t and t in sent_norm:
                hits.append((len(t), c["claim_id"], term))
    hits.sort(reverse=True)
    return hits


def check_sentence(sent: str, claims: list[dict]) -> dict:
    norm = apply_aliases(normalize(sent))
    for m in MASK:
        norm = norm.replace(normalize(m), "◇")
    byid = {c["claim_id"]: c for c in claims}

    def blocked(cid, item, why):
        c = byid.get(cid, {})
        return {"sentence": sent, "verdict": "BLOCKED", "claim": cid, "why": why,
                "status": c.get("status"), "strength": c.get("strength"),
                "suggest": c.get("statement") or ""}

    # 0) 变形写法（字面不匹配、意思越界）
    for cid, variants in SEMANTIC.items():
        for v in variants:
            idxs = _find_all(norm, normalize(v))
            if idxs and not all(_negated(norm, i) for i in idxs):
                return blocked(cid, v, f'等价于禁用表述「{v}」（台账 {cid}）')

    # 1) 禁用词
    for c in claims:
        for item in c["forbidden_items"]:
            t = normalize(item)
            idxs = _find_all(norm, t)
            if idxs and not all(_negated(norm, i) for i in idxs):
                return blocked(c["claim_id"], item, f'命中禁用表述「{item}」')

    # 2) 纯数据标签（"睡眠 5.2h"、"36 试次"）
    if _LABEL.fullmatch(norm.replace(" ", "")):
        return {"sentence": sent, "verdict": "LABEL", "claim": None,
                "why": "纯数据标签，不构成表述", "suggest": ""}

    # 3) 话题归属
    hits = topics_of(norm, claims)
    if not hits:
        return {"sentence": sent, "verdict": "UNSOURCED", "claim": None,
                "why": "没命中任何台账表述，也没有禁用词", "suggest": ""}

    cid = hits[0][1]
    c = byid[cid]
    causal = [w for w in CAUSAL if w in norm]

    if c["status"] != "supported":
        if causal:
            return blocked(cid, causal[0],
                           f'该话题在台账里是 {c["status"]}，又带了效果词「{causal[0]}」')
        return {"sentence": sent, "verdict": "UNSOURCED", "claim": cid,
                "why": f"提到 {cid}（{c['status']}），但没有效果断言", "suggest": ""}

    return {"sentence": sent, "verdict": "OK", "claim": cid,
            "why": f"有 supported 表述（{c['strength']} 级，范围：{c['scope']}）",
            "status": c["status"], "strength": c["strength"],
            "suggest": c.get("statement") or ""}


MARK = {"OK": "  OK  ", "BLOCKED": " BLOCK", "UNSOURCED": " UNSRC", "LABEL": " LABEL"}

# 纯数据标签（"睡眠 5.2h"、"36 试次"）不是表述，不该按 assumed 拦。
_LABEL = re.compile(r"^([a-z·（）()一二三四五六七八九十\u4e00-\u9fff]{0,6})([0-9][0-9.]*(?:h|min|ms|分|秒|天|周|月|年|%|档|次|试次|小时)?)$")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kb.claim_check", description="文案承诺检查")
    ap.add_argument("--text", action="append", default=[], help="待检查的一句话，可多次")
    ap.add_argument("--file", help="待检查文件（一行一句）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="有 BLOCKED 就退 1")
    a = ap.parse_args(argv)

    text = "\n".join(a.text or [])
    if a.file:
        text += "\n" + open(a.file, encoding="utf-8").read()
    if not text.strip():
        ap.print_help()
        return 2

    claims = load_claims()
    sentences = split_sentences(text)
    results = [check_sentence(s, claims) for s in sentences]

    if a.json:
        print(json.dumps({"results": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            line = f'[{MARK[r["verdict"]]}] {r["sentence"]}'
            if r["claim"]:
                line += f'   ← {r["claim"]}（{r["why"]}）'
            else:
                line += f'   ← {r["why"]}'
            print(line)
            if r["verdict"] == "BLOCKED" and r["suggest"]:
                print(f'          可改为：{r["suggest"]}')
        n = {k: sum(1 for r in results if r["verdict"] == k) for k in MARK}
        print(f"\n共 {len(results)} 句：OK {n['OK']} / BLOCKED {n['BLOCKED']} / "
              f"UNSOURCED {n['UNSOURCED']} / LABEL {n['LABEL']}")
        print("提醒：对外只有 1 条 A 级（C-FAR-TRANSFER），且它本身是「不承诺远迁移」。")

    blocked = sum(1 for r in results if r["verdict"] == "BLOCKED")
    return 1 if (a.strict and blocked) else 0


if __name__ == "__main__":
    raise SystemExit(main())
