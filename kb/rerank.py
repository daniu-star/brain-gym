"""Cross-encoder 重排（bge-reranker-base）。

为什么需要它：第一阶段是 bi-encoder + BM25 的 RRF，只能保证「语义相近」，
分不清「同一主题的综述」和「直接给结论的原始研究」。重排模型看的是
(query, 段落) 这一对，能把真正回答问题的段落顶上来。

设计取舍：
- 只对候选池（默认 24 条）重排，不碰全库；
- 截断 256 token：chunk 中位长度约 500 字符，256 token 足够覆盖论点句；
- 模型缺失时**不报错**，返回 None，调用方退回 RRF 顺序（离线也能跑）；
- 懒加载 + 单例，首次调用约 3–5 秒，之后每问 +0.3–1 秒（CPU）。
"""
from __future__ import annotations

import os
import threading

from .common import KB_ROOT

MODEL_DIR = os.path.join(KB_ROOT, "models", "bge-reranker-base")

_lock = threading.Lock()
_state: dict = {"tok": None, "model": None, "failed": None}


def available() -> bool:
    if _state["failed"]:
        return False
    return os.path.isdir(MODEL_DIR) and os.path.exists(
        os.path.join(MODEL_DIR, "model.safetensors"))


def _load():
    """返回 (tokenizer, model)；失败则记下原因并返回 (None, None)。"""
    with _lock:
        if _state["model"] is not None:
            return _state["tok"], _state["model"]
        if _state["failed"]:
            return None, None
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            torch.set_num_threads(min(8, os.cpu_count() or 4))
            tok = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(
                MODEL_DIR, local_files_only=True)
            model.eval()
            _state.update(tok=tok, model=model)
            return tok, model
        except Exception as e:  # 模型不完整/依赖缺失都不该中断检索
            _state["failed"] = f"{type(e).__name__}: {e}"
            return None, None


def score(query: str, texts: list[str], *, max_length: int = 256) -> list[float] | None:
    """给每个 (query, text) 打分，返回 0–1 的相关度；模型不可用返回 None。"""
    if not texts or not available():
        return None
    tok, model = _load()
    if model is None:
        return None
    import torch

    with torch.no_grad():
        enc = tok([query] * len(texts), texts, padding=True, truncation=True,
                  max_length=max_length, return_tensors="pt")
        logits = model(**enc).logits.view(-1)
        probs = torch.sigmoid(logits)
    return [float(x) for x in probs]


def status() -> dict:
    return {
        "available": available(),
        "model_dir": MODEL_DIR,
        "failed": _state["failed"],
        "loaded": _state["model"] is not None,
    }
