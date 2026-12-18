"""两个快照的评测对照：同一批题目、同一份代码，只换向量索引。

用法：
  python -m kb.compare_eval --a bootstrap --b v2
  python -m kb.compare_eval --a bootstrap --b v2 --sets docs/kb/eval-set.json,docs/kb/eval-heldout.json

输出：一张并排表 + JSON（kb/eval_compare_<a>_<b>.json）。慢，但只跑一次。
"""
from __future__ import annotations

import argparse
import json
import os
import time

from .common import KB_ROOT
from .evaluate import load_eval, run

DEFAULT_SETS = ["docs/kb/eval-set.json", "docs/kb/eval-heldout.json"]

KEYS = [
    ("n", "题数"),
    ("citation_accuracy", "证据召回（标题口径）"),
    ("citation_accuracy_text", "证据召回（正文口径）"),
    ("quote3_accuracy", "前 3 句命中率"),
    ("refuse_accuracy", "应拒答正确率"),
    ("false_refuse_rate", "误拒率"),
    ("forbidden_rate", "违禁表述率"),
]


def _one(snapshot: str, path: str, use_dense: bool) -> dict:
    items = load_eval(path)
    t0 = time.time()
    st = run(items, use_dense=use_dense, verbose=False, snapshot=snapshot)
    st.pop("_rows", None)
    st["seconds"] = round(time.time() - t0, 1)
    return st


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="基线快照，如 bootstrap")
    ap.add_argument("--b", required=True, help="候选快照，如 v2")
    ap.add_argument("--sets", default=",".join(DEFAULT_SETS))
    ap.add_argument("--no-dense", action="store_true")
    a = ap.parse_args()

    paths = [p.strip() for p in a.sets.split(",") if p.strip()]
    out = {"a": a.a, "b": a.b, "sets": {}}
    for path in paths:
        name = os.path.basename(path).replace(".json", "")
        ra = _one(a.a, path, not a.no_dense)
        rb = _one(a.b, path, not a.no_dense)
        out["sets"][name] = {"a": ra, "b": rb}
        print(f"\n=== {name} ===  ({a.a} vs {a.b})")
        print(f"  {'指标':24s} {a.a:>12s} {a.b:>12s} {'变化':>10s}")
        for key, label in KEYS:
            va, vb = ra.get(key), rb.get(key)
            if va is None and vb is None:
                continue
            d = ""
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                diff = vb - va
                d = f"{diff:+.3f}" if isinstance(va, float) else f"{diff:+d}"
            print(f"  {label:24s} {str(va):>12s} {str(vb):>12s} {d:>10s}")
        print(f"  {'耗时(s)':24s} {ra['seconds']:>12.1f} {rb['seconds']:>12.1f}")

    p = os.path.join(KB_ROOT, f"eval_compare_{a.a}_{a.b}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\n->", p)


if __name__ == "__main__":
    main()
