"""NLI（自然语言推理）：判断一段原文对一句话是「支持 / 中立 / 矛盾」。

为什么需要它：检索和重排只能回答「这段像不像在谈这个话题」，回答不了
「这段话是否支持这个结论」。0.893 → 0.95 的缺口，以及「引了但不支撑」
这个最容易被用户抓到的错误，都卡在这里。

用法（两组前提—假设）：
    nli.classify("Switch cost reflects poorer performance on switch trials.",
                 "Task switching is effortful.")
    -> {"entailment": 0.93, "neutral": 0.06, "contradiction": 0.01}

注意：这是**中文问题 + 英文原文**的场景，模型用 multilingual NLI
(MoritzLaurer/mDeBERTa-v3-base-mnli-xnli)，不要用纯英文模型。
"""
from __future__ import annotations

import json
import os
import threading

from .common import KB_ROOT

MODEL_DIR = os.path.join(KB_ROOT, "models", "mdeberta-xnli")

_lock = threading.Lock()
_state: dict = {"tok": None, "model": None, "failed": None, "labels": None}


def available() -> bool:
    if _state["failed"]:
        return False
    return (os.path.isdir(MODEL_DIR)
            and os.path.exists(os.path.join(MODEL_DIR, "model.safetensors"))
            and os.path.getsize(os.path.join(MODEL_DIR, "model.safetensors")) > 100_000_000)


def _labels() -> list[str]:
    if _state["labels"] is None:
        try:
            cfg = json.load(open(os.path.join(MODEL_DIR, "config.json"),
                                 encoding="utf-8"))
            m = cfg.get("id2label") or {}
            _state["labels"] = [m.get(str(i), m.get(i, f"LABEL_{i}")).lower()
                                for i in range(len(m) or 3)]
        except Exception:
            _state["labels"] = ["entailment", "neutral", "contradiction"]
    return _state["labels"]


def _load():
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
        except Exception as e:
            _state["failed"] = f"{type(e).__name__}: {e}"
            return None, None


def classify_many(pairs: list[tuple[str, str]], *, max_length: int = 256
                  ) -> list[dict] | None:
    """pairs = [(premise, hypothesis), ...] → 每对的三个概率。"""
    if not pairs or not available():
        return None
    tok, model = _load()
    if model is None:
        return None
    import torch

    labels = _labels()
    prem = [p for p, _ in pairs]
    hyp = [h for _, h in pairs]
    with torch.no_grad():
        enc = tok(prem, hyp, padding=True, truncation=True,
                  max_length=max_length, return_tensors="pt")
        probs = torch.softmax(model(**enc).logits, dim=-1).tolist()
    out = []
    for row in probs:
        d = {labels[i] if i < len(labels) else f"label{i}": round(p, 4)
             for i, p in enumerate(row)}
        out.append({"entailment": d.get("entailment", 0.0),
                    "neutral": d.get("neutral", 0.0),
                    "contradiction": d.get("contradiction", 0.0)})
    return out


def classify(premise: str, hypothesis: str, *, max_length: int = 256) -> dict | None:
    r = classify_many([(premise, hypothesis)], max_length=max_length)
    return r[0] if r else None


def relation(quote: str, claim: str, *, thr: float = 0.60) -> str:
    """三分类：entailed / contradicted / neutral（模型不可用时返回 unknown）。"""
    r = classify(quote, claim)
    if not r:
        return "unknown"
    if r["contradiction"] >= thr:
        return "contradicted"
    if r["entailment"] >= thr:
        return "entailed"
    return "neutral"


def status() -> dict:
    sz = 0
    p = os.path.join(MODEL_DIR, "model.safetensors")
    if os.path.exists(p):
        sz = os.path.getsize(p)
    return {"available": available(), "model_dir": MODEL_DIR, "bytes": sz,
            "failed": _state["failed"], "loaded": _state["model"] is not None}
