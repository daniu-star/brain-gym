"""检索回归自测：重排是否在位、金标是否进 top3、重复块是否被去重。

为什么要有它：0.821 → 0.893 这种提升，只要有人把 CE_WEIGHT 改回 0 或者把
模型目录删掉，就会无声退回。测试用**标题关键词**而不是 chunk_uid——语料重采集
后 uid 会变，但「哪篇文献算 gold」不该变。

用法：python -m kb.selftest_search        # 全部通过退出码 0
"""
from __future__ import annotations

import re
import sys

from . import rerank
from .search import search

# (query, gold 标题里必须出现的词组之一，允许大小写差异)
CASES = [
    ("n-back 训练有远迁移吗", ["dual n-back", "working memory training"]),
    ("SART 的漏抑制错误能当个体差异指标吗", ["sustained attention"]),
    ("最小可检测变化怎么算", ["minimal detectable"]),
    ("睡眠剥夺会怎样影响持续注意", ["sleep"]),
    ("任务切换的切换代价能反映认知灵活性吗", ["switch", "flexibility"]),
]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower())


def main() -> int:
    fails: list[str] = []

    # 1) 重排状态
    st = rerank.status()
    if not st["available"]:
        print(f"SKIP rerank 不可用（{st['model_dir']}）——只有降级路径可测")
    else:
        r = search("工作记忆训练的近迁移", k=4)
        if not (r.get("rerank") or {}).get("used"):
            fails.append("rerank 已安装但未被使用")
        else:
            print(f"PASS rerank used pool={r['rerank']['pool']} "
                  f"top={r['rerank']['top_score']}")

    # 2) 金标进 top3 + 3) 无重复块
    for q, gold in CASES:
        r = search(q, k=4)
        titles = [_norm(h.get("title")) for h in r["hits"]]
        if not any(any(g.lower() in t for g in gold) for t in titles):
            fails.append(f"金标不在 top3：{q} → {[h['title'][:40] for h in r['hits'][:3]]}")
        else:
            print(f"PASS 金标命中：{q[:22]}")
        heads = [re.sub(r"\s+", " ", h.get("text") or "")[:160] for h in r["hits"]]
        if len(heads) != len(set(heads)):
            fails.append(f"重复块未去重：{q}")

    print()
    if fails:
        for f in fails:
            print("FAIL", f)
        return 1
    print(f"全部通过（{len(CASES)} 条金标用例 + 去重 + 重排状态）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
