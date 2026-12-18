"""建向量索引：为某个快照的所有 live chunk 编码，落 index/<snapshot>/。

用法：
  python -m kb.index --snapshot <id>            # 编码该快照全部 chunk
  python -m kb.index --snapshot <id> --limit 500
  python -m kb.index --serve                    # 编码后把快照设为线上

CPU 实测 7.7 chunk/s（batch_size=8, bge-m3）。3 万 chunk ≈ 65 分钟。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

from .common import IDX_DIR, META_DB, PUBLIC_DB, connect

MODEL = "BAAI/bge-m3"
DIM = 1024  # 由所选模型覆盖
BATCH = 8


def build(snapshot_id: str, limit: int | None = None, model: str = MODEL,
          kinds: str | None = None) -> tuple[int, int]:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(os.cpu_count() or 4)

    t0 = time.time()
    con = connect(PUBLIC_DB)
    try:
        sql = ("SELECT chunk_uid, text FROM chunk WHERE snapshot_id=? AND retired_at IS NULL")
        if kinds:
            ks = [k.strip() for k in kinds.split(",") if k.strip()]
            sql += " AND kind IN (%s)" % ",".join("?" * len(ks))
        sql += " ORDER BY doc_uid, ord"
        if limit:
            sql += f" LIMIT {int(limit)}"
        rows = con.execute(sql, (snapshot_id, *(ks if kinds else ()))).fetchall()
    finally:
        con.close()

    if not rows:
        print("该快照没有 chunk；先跑 ingest/fetch，或换一个 snapshot_id")
        return 0, 0

    global DIM
    print(f"加载模型 {model} ...", flush=True)
    m = SentenceTransformer(model, device="cpu")
    m.max_seq_length = 512
    DIM = int(m.get_sentence_embedding_dimension() or DIM)
    texts = [r["text"] for r in rows]
    vecs = np.zeros((len(texts), DIM), dtype="float32")
    t1 = time.time()
    d0 = os.path.join(IDX_DIR, snapshot_id)
    os.makedirs(d0, exist_ok=True)

    # 按长度排序再切片编码：sentence-transformers 只在「一次 encode 调用内部」按长度排序，
    # 手动按 8 条切段会让每段都 pad 到本段最长句，实测慢 8.6 倍（0.31 vs 2.69 chunk/s）。
    order = np.argsort(np.array([len(t) for t in texts]), kind="stable")
    SLICE = 512
    part_path = os.path.join(d0, "vectors.f32.npy")
    done_path = os.path.join(d0, "done.npy")
    done = 0
    if os.path.exists(part_path) and os.path.exists(done_path):
        try:
            prev = np.load(part_path)
            if prev.shape == vecs.shape:
                vecs = prev
                done = int(np.load(done_path))
                print(f"  resume from {done}/{len(texts)}", flush=True)
        except Exception:
            done = 0
    start = done - (done % SLICE)
    for i in range(start, len(order), SLICE):
        idx = order[i : i + SLICE]
        e = m.encode([texts[j] for j in idx], batch_size=BATCH,
                     normalize_embeddings=True, convert_to_numpy=True,
                     show_progress_bar=False)
        vecs[idx] = e.astype("float32")
        n_done = min(i + SLICE, len(order))
        rate = n_done / max(time.time() - t1, 1e-6)
        eta = (len(order) - n_done) / max(rate, 1e-6) / 3600
        print(f"  {n_done}/{len(texts)}  {rate:.2f} chunk/s  eta {eta:.1f}h", flush=True)
        np.save(part_path, vecs)
        np.save(done_path, np.array(n_done))
    n_done = len(order)

    d = os.path.join(IDX_DIR, snapshot_id)
    os.makedirs(d, exist_ok=True)
    np.save(os.path.join(d, "vectors.f32.npy"), vecs[:n_done])
    with open(os.path.join(d, "meta.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({"chunk_uid": r["chunk_uid"]}, ensure_ascii=False) + "\n")
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"snapshot_id": snapshot_id, "model": model, "dim": DIM,
                   "n": len(rows), "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "seconds": round(time.time() - t0, 1)}, f, ensure_ascii=False, indent=2)
    print(f"索引完成 {len(rows)} 条 / {time.time()-t0:.0f}s -> {d}")
    return len(rows), int(time.time() - t0)


def activate(snapshot_id: str) -> None:
    con = connect(META_DB)
    try:
        con.execute("UPDATE corpus_snapshot SET status='retired' WHERE status='active'")
        con.execute("UPDATE corpus_snapshot SET status='active' WHERE snapshot_id=?",
                    (snapshot_id,))
        con.execute("UPDATE serving SET public_snapshot=?, updated_at=datetime('now') WHERE id=1",
                    (snapshot_id,))
        con.commit()
    finally:
        con.close()
    print("active ->", snapshot_id)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", required=False)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--model", default=None, help="覆盖默认 embedding 模型")
    ap.add_argument("--batch", type=int, default=None)
    ap.add_argument("--kinds", default=None, help="只索引这些 kind，逗号分隔，如 claim,abstract")
    a = ap.parse_args()
    if not a.snapshot:
        ap.error("需要 --snapshot")
    global BATCH
    if a.batch:
        BATCH = a.batch
    n, sec = build(a.snapshot, a.limit, a.model or MODEL, a.kinds)
    if n and a.serve:
        activate(a.snapshot)


if __name__ == "__main__":
    main()
