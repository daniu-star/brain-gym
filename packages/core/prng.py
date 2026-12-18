# -*- coding: utf-8 -*-
"""回神 Resnap —— 确定性随机与序列生成。

`seed` 由服务端 HMAC 派生，客户端只渲染不生成；
`sequence_hash` 用于「同 seed 复算必须一致」的门禁。
"""
from __future__ import annotations

import hashlib
import hmac

from . import constants as C

PCG_MULT = 6364136223846793005
PCG_INC = 1442695040888963407
MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1


class PCG32:
    """PCG-XSH-RR 32 位。状态与输出都可复现。"""

    __slots__ = ("state", "inc")

    def __init__(self, seed: int, stream: int = 0xda3e39cb94b95bdb):
        self.state = 0
        self.inc = ((stream << 1) | 1) & MASK64
        self.next_u32()
        self.state = (self.state + (seed & MASK64)) & MASK64
        self.next_u32()

    def next_u32(self) -> int:
        old = self.state
        self.state = (old * PCG_MULT + self.inc) & MASK64
        xorshifted = (((old >> 18) ^ old) >> 27) & MASK32
        rot = old >> 59
        return ((xorshifted >> rot) | (xorshifted << ((-rot) & 31))) & MASK32

    def random(self) -> float:
        return self.next_u32() / 4294967296.0

    def choice(self, seq):
        return seq[int(self.random() * len(seq))]

    def shuffle(self, seq: list) -> list:
        for i in range(len(seq) - 1, 0, -1):
            j = int(self.random() * (i + 1))
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def derive_seed(secret: str, user_id: str, session_id: str, mod: str) -> int:
    msg = f"{user_id}|{session_id}|{mod}".encode()
    return int.from_bytes(hmac.new(secret.encode(), msg, hashlib.sha256).digest()[:8], "big")


def sequence_hash(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:32]


# ---------------------------------------------------------------- 序列构造


def build_nback(seed: int, *, blocks: int, trials_per_block: int,
                n: int = C.NBACK["n"], target_rate: float = C.NBACK["target_rate"]) -> list[dict]:
    """n-back 序列：返回每段每试次 {is_target, stim, rt_deadline_ms}。"""
    rng = PCG32(seed)
    stims = ["circle", "triangle", "square", "cross", "diamond"]
    out = []
    for b in range(blocks):
        target_flags = [False] * trials_per_block
        need = int(round(trials_per_block * target_rate))
        # 先随机撒靶，再回填非靶，保证间隔
        idxs = list(range(n, trials_per_block))
        rng.shuffle(idxs)
        for i in idxs[:need]:
            target_flags[i] = True
        seq = []
        for i in range(trials_per_block):
            if target_flags[i]:
                seq.append(seq[i - n])
            else:
                cand = [s for s in stims if seq[i - n] != s] if i >= n else stims
                seq.append(rng.choice(cand))
        out.append({
            "block_index": b,
            "trials": [
                {"trial_index": i, "is_target": target_flags[i], "stim": seq[i],
                 "stimulus_ms": C.NBACK["stimulus_ms"], "isi_ms": C.NBACK["isi_ms"]}
                for i in range(trials_per_block)
            ],
        })
    return out


def build_flanker(seed: int, trials: int = C.FLANKER["trials"]) -> list[dict]:
    rng = PCG32(seed, stream=7)
    n_con = int(round(trials * C.FLANKER["congruent_ratio"]))
    flags = [True] * n_con + [False] * (trials - n_con)
    rng.shuffle(flags)
    out = []
    for i, con in enumerate(flags):
        direction = 1 if rng.random() < 0.5 else -1
        out.append({
            "trial_index": i,
            "congruent": con,
            "direction": direction,
            "stimulus_ms": C.FLANKER["stimulus_ms"],
            "iti_ms": C.FLANKER["iti_ms"],
        })
    return out


def build_switch(seed: int, blocks: int = C.SWITCH["blocks"],
                 trials_per_block: int = C.SWITCH["trials_per_block"]) -> list[dict]:
    rng = PCG32(seed, stream=11)
    rules = ["color", "shape"]
    colors = ["red", "blue"]
    shapes = ["circle", "square"]
    out = []
    for b in range(blocks):
        rule = rules[b % len(rules)]
        trials = []
        for i in range(trials_per_block):
            switched = i > 0 and rng.random() < C.SWITCH["switch_rate"]
            if switched:
                rule = rules[1 - rules.index(rule)]
            color = colors[0] if rng.random() < 0.5 else colors[1]
            shape = shapes[0] if rng.random() < 0.5 else shapes[1]
            trials.append({
                "trial_index": i,
                "rule": rule,
                "switched": switched,
                "color": color,
                "shape": shape,
                "cue_lead_ms": C.SWITCH["cue_lead_ms"],
                "isi_ms": C.SWITCH["isi_ms"],
            })
        out.append({"block_index": b, "rule": rules[b % len(rules)], "trials": trials})
    return out


def public_sequence(mod: str, seq: list) -> list:
    """下发给客户端的公开序列：剥离 nback 的 is_target 答案字段，防止 DevTools 裸看答案。"""
    if mod != "nback":
        return seq
    return [
        {
            "block_index": blk["block_index"],
            "trials": [{k: v for k, v in tr.items() if k != "is_target"} for tr in blk["trials"]],
        }
        for blk in seq
    ]


BUILDERS = {"nback": build_nback, "flanker": build_flanker, "switch": build_switch}


def build_sequence(mod: str, seed: int, **kw) -> tuple[list, str]:
    """返回 (序列, sequence_hash)。"""
    b = BUILDERS[mod]
    seq = b(seed, **kw) if kw else b(seed)
    h = sequence_hash(mod, seed, C.SPEC_VERSIONS[mod], repr(seq))
    return seq, h
