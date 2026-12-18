"""增量补索引：只编码「库里 live 但没有向量」的 chunk，追加进已有索引。

为什么不用 `kb.index` 重建：它按 `doc_uid, ord` 取全表再按长度重排，
中途新增 chunk 会**打乱 `done.npy` 的续跑位置**，向量和 meta 就错位了。
而且 19133 条全量重编码要 1–2 小时，只为补 8978 条不值得。

做法：读现有 vectors/meta → 丢掉已 retire 的 → 只对新 chunk 编码 → 原子写回
（先写 .tmp 再 replace，避免中途死掉留下半个索引）。

用法：
    python -m kb.index_append --snapshot bootstrap
    python -m kb.index_append --snapshot bootstrap --batch 32
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

from .common import IDX_DIR, PUBLIC_DB, connect

MODEL = "BAAI/bge-m3"


def _load_existing(d: str) -> tuple[np.ndarray | None, list[str]]:
    vp, mp = os.path.join(d, "vectors.f32.npy"), os.path.join(d, "meta.jsonl")
    if not (os.path.exists(vp) and os.path.exists(mp)):
        return None, []
    vecs = np.load(vp)
    uids = [json.loads(line)["chunk_uid"]
            for line in open(mp, encoding="utf-8") if line.strip()]
    if vecs.shape[0] != len(uids):
        print(f"[warn] 索引自身不一致 {vecs.shape[0]} vs {len(uids)}，将全量重建",
              file=sys.stderr)
        return None, []
    return vecs, uids


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="bootstrap")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0, help="只补前 N 条（调试用）")
    a = ap.parse_args()

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    con = connect(PUBLIC_DB)
    try:
        live = {r["chunk_uid"]: r["text"] for r in con.execute(
            "SELECT chunk_uid, text FROM chunk "
            "WHERE snapshot_id=? AND retired_at IS NULL", (a.snapshot,))}
    finally:
        con.close()

    d = os.path.join(IDX_DIR, a.snapshot)
    os.makedirs(d, exist_ok=True)
    vecs, uids = _load_existing(d)

    if vecs is None:
        print("没有可复用的索引，改用 kb.index 全量重建", file=sys.stderr)
        return

    # 丢掉已 retire 的（它们还在 meta 里，会让检索返回不存在的块）
    keep = [i for i, u in enumerate(uids) if u in live]
    dropped = len(uids) - len(keep)
    vecs = vecs[keep]
    uids = [uids[i] for i in keep]

    todo = [u for u in live if u not in set(uids)]
    if a.limit:
        todo = todo[: a.limit]
    print(f"live={len(live)} 已有={len(uids)} 丢弃={dropped} 待补={len(todo)}", flush=True)
    if not todo:
        print("无需补索引")
        return

    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(os.cpu_count() or 4)
    print(f"加载模型 {a.model} ...", flush=True)
    t0 = time.time()
    m = SentenceTransformer(a.model, device="cpu")
    m.max_seq_length = 512
    dim = int(m.get_sentence_embedding_dimension() or 1024)

    # 和 kb.index 同一个理由：一次 encode 内部才按长度排序，所以要**全局按长度排**
    todo.sort(key=lambda u: len(live[u]))
    SLICE = 512
    new_vecs = np.zeros((len(todo), dim), dtype="float32")
    for i in range(0, len(todo), SLICE):
        part = todo[i:i + SLICE]
        e = m.encode([live[u] for u in part], batch_size=a.batch,
                     normalize_embeddings=True, convert_to_numpy=True,
                     show_progress_bar=False)
        new_vecs[i:i + len(part)] = e.astype("float32")
        done = i + len(part)
        rate = done / max(time.time() - t0, 1e-6)
        print(f"  {done}/{len(todo)}  {rate:.2f} chunk/s  "
              f"eta {(len(todo)-done)/max(rate,1e-6)/60:.1f}min", flush=True)

    out_vecs = np.vstack([vecs, new_vecs]) if vecs.size else new_vecs
    out_uids = uids + todo
    assert out_vecs.shape[0] == len(out_uids)

    vp = os.path.join(d, "vectors.f32.npy")
    mp_tmp = os.path.join(d, "meta.jsonl.tmp")
    np.save(vp + ".tmp.npy", out_vecs)
    with open(mp_tmp, "w", encoding="utf-8") as f:
        for u in out_uids:
            f.write(json.dumps({"chunk_uid": u}, ensure_ascii=False) + "\n")
    os.replace(vp + ".tmp.npy", vp)
    os.replace(mp_tmp, os.path.join(d, "meta.jsonl"))

    meta_p = os.path.join(d, "index.json")
    meta = {}
    if os.path.exists(meta_p):
        try:
            meta = json.load(open(meta_p, encoding="utf-8"))
        except Exception:
            meta = {}
    meta.update({"snapshot_id": a.snapshot, "model": a.model, "dim": dim,
                 "n": len(out_uids),
                 "appended_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "appended": len(todo)})
    json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"完成：{len(out_uids)} 条（+{len(todo)}，-{dropped}），"
          f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
