"""把索引压缩成只含 live chunk——不重新编码，只做 O(n) 切片。

为什么需要：`kb/dedupe` 清掉重复块后，`vectors.f32.npy` 里仍有它们的行。
检索靠 `hydrate()` 过滤能挡住，但候选池按 `k*CAND_MULT` 取名次时，
死行会白占名额（和重复块挤占候选池是同一个病）。

读 meta.jsonl 的 chunk_uid，与库里 live 集合求交，按原顺序切片向量，
原子写回。向量本身不动，所以不需要 GPU、不需要 2 小时重编码。
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np

from .common import IDX_DIR, PUBLIC_DB, connect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="bootstrap")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    d = __import__("pathlib").Path(IDX_DIR) / a.snapshot
    meta_p, vec_p, info_p = d / "meta.jsonl", d / "vectors.f32.npy", d / "index.json"
    metas = [json.loads(l)["chunk_uid"] for l in meta_p.open(encoding="utf-8") if l.strip()]
    vecs = np.load(vec_p)

    con = connect(PUBLIC_DB)
    live = {r[0] for r in con.execute(
        "SELECT chunk_uid FROM chunk WHERE retired_at IS NULL AND snapshot_id=?", (a.snapshot,))}
    con.close()

    keep = [i for i, u in enumerate(metas) if u in live]
    stale = len(metas) - len(keep)
    print(f"索引 {len(metas)} 条 / live {len(live)} 条 / 保留 {len(keep)} 条 / 剔除 {stale} 条")
    missing = len(live) - len(keep)
    if missing:
        print(f"⚠ live 里有 {missing} 条没有向量，压缩后仍然缺（应改跑 index_append）")
    if a.dry_run or stale == 0:
        return

    t0 = time.time()
    new_vec = vecs[np.asarray(keep, dtype=np.int64)]
    tmp_v = d / ".tmp.vectors.npy"
    np.save(tmp_v, new_vec)
    os.replace(tmp_v, vec_p)

    tmp_m = d / ".tmp.meta.jsonl"
    with tmp_m.open("w", encoding="utf-8") as f:
        for i in keep:
            f.write(json.dumps({"chunk_uid": metas[i]}, ensure_ascii=False) + "\n")
    os.replace(tmp_m, meta_p)

    info = json.loads(info_p.read_text(encoding="utf-8"))
    info.update({"n": len(keep), "compacted_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "compacted_removed": stale, "compacted_seconds": round(time.time() - t0, 1)})
    info_p.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"完成：{len(keep)} 条 / {new_vec.shape} / {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
