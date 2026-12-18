# -*- coding: utf-8 -*-
"""回神 Resnap —— 判分单一真源。

所有函数都是纯函数：同样的输入永远给同样的输出，不读时间、不读随机、不读环境。
前端 `apps/web/src/core/scoring.js` 由 `gen_web_constants.py` 生成，逻辑必须与此一致。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Iterable, Sequence

from . import constants as C

# ---------------------------------------------------------------- 正态分布


def _norm_ppf(p: float) -> float:
    """标准正态分位函数（Acklam 近似，精度 ~1e-9）。"""
    if p <= 0.0:
        return -8.0
    if p >= 1.0:
        return 8.0
    a = [
        -3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
        1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
        6.680131188771172e01, -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
        -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00,
    ]
    d = [
        7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
        3.754408661907416e00,
    ]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def _clamp(v: float, lo: float = C.INDEX_MIN, hi: float = C.INDEX_MAX) -> float:
    return max(lo, min(hi, v))


# ---------------------------------------------------------------- d′


def d_prime(hits: int, targets: int, false_alarms: int, non_targets: int) -> float:
    """log-linear 校正后的 d′（Macmillan & Kaplan 1963）。"""
    h = (hits + 0.5) / (targets + 1)
    fa = (false_alarms + 0.5) / (non_targets + 1)
    return _norm_ppf(h) - _norm_ppf(fa)


def index_from_dp(dp: float) -> int:
    return int(round(_clamp(C.DP_CENTER + C.DP_SCALE * dp)))


# ---------------------------------------------------------------- 五维


def speed_dim(med_rt_ms: float) -> int:
    return int(round(_clamp(100.0 - (med_rt_ms - C.RT_FLOOR_MS) / C.RT_SLOPE)))


def flex_dim(switch_cost_ms: float | None) -> int | None:
    """换挡代价 → 分数。`FLEX_SCORING=False` 时永远返回 None（显示「未测」）。"""
    if not C.FLEX_SCORING or switch_cost_ms is None:
        return None
    # 占位映射：标定完成前不对外。代价 0ms → 100；每多 10ms 扣 4 分。
    return int(round(_clamp(100.0 - max(0.0, switch_cost_ms) / 10.0 * 4.0)))


@dataclass
class Trial:
    trial_index: int
    is_target: bool
    response: bool | None          # True 按了，False 没按，None 无响应
    rt_ms: float | None
    correct: bool


@dataclass
class BlockStats:
    hits: int = 0
    misses: int = 0
    false_alarms: int = 0
    correct_rejections: int = 0
    rts: list[float] = field(default_factory=list)
    hidden: int = 0
    max_gap_ms: float = 0.0

    @property
    def targets(self) -> int:
        return self.hits + self.misses

    @property
    def non_targets(self) -> int:
        return self.false_alarms + self.correct_rejections

    @property
    def acc(self) -> float:
        tot = self.targets + self.non_targets
        return (self.hits + self.correct_rejections) / tot if tot else 0.0

    @property
    def fa_rate(self) -> float:
        return self.false_alarms / self.non_targets if self.non_targets else 0.0

    @property
    def med_rt(self) -> float:
        return median(self.rts) if self.rts else 0.0


def block_stats(trials: Iterable[Trial], hidden: int = 0,
                max_gap_ms: float = 0.0) -> BlockStats:
    st = BlockStats(hidden=hidden, max_gap_ms=max_gap_ms)
    for t in trials:
        if t.is_target:
            if t.response:
                st.hits += 1
                if t.rt_ms is not None:
                    st.rts.append(t.rt_ms)
            else:
                st.misses += 1
        else:
            if t.response:
                st.false_alarms += 1
            else:
                st.correct_rejections += 1
    return st


# ---------------------------------------------------------------- 质量


def quality(st: BlockStats, valid_ratio: float, aborted: bool = False) -> str:
    """A/B/C。任何 hidden、中断、超时都直接 C。"""
    if aborted or st.hidden > 0:
        return "C"
    if st.max_gap_ms > C.QUALITY_RULES["B"]["max_gap_ms"]:
        return "C"
    if valid_ratio < C.QUALITY_RULES["B"]["min_valid_ratio"]:
        return "C"
    if st.max_gap_ms > C.QUALITY_RULES["A"]["max_gap_ms"] or \
            valid_ratio < C.QUALITY_RULES["A"]["min_valid_ratio"]:
        return "B"
    return "A"


def is_valid_day(seconds: float, q: str) -> bool:
    return seconds >= C.VALID_DAY_SECONDS and q != C.VALID_DAY_MIN_QUALITY


# ---------------------------------------------------------------- 状态词


def status_word(index: int) -> str:
    for lo, word in C.STATUS_RULES:
        if index >= lo:
            return word
    return C.STATUS_RULES[-1][1]


def dim_word(code: str, score: int | None) -> str:
    if score is None:
        return "未测"
    if score >= 76:
        return "好"
    if score >= 66:
        return "中"
    return "偏弱"


# ---------------------------------------------------------------- 结算


@dataclass
class Settlement:
    index: int
    dp: float
    status: str
    dims: dict[str, int | None]
    quality: str
    calc_ver: str = C.CALC_VERSION


def settle(st: BlockStats, *, valid_ratio: float = 1.0, aborted: bool = False,
           switch_cost_ms: float | None = None) -> Settlement:
    """把一个会话的试次算成结算卡。"""
    dp = d_prime(st.hits, st.targets, st.false_alarms, st.non_targets)
    idx = index_from_dp(dp)
    q = quality(st, valid_ratio, aborted)
    dims = {
        "wm": int(round(_clamp(st.acc * 100))),
        "ac": int(round(_clamp(100.0 - st.fa_rate * 100))),
        "spd": speed_dim(st.med_rt) if st.rts else None,
        "flex": flex_dim(switch_cost_ms),
        "mem": None,
    }
    return Settlement(index=idx, dp=round(dp, 4), status=status_word(idx),
                      dims=dims, quality=q)


# ---------------------------------------------------------------- 趋势


def trend_state(prev: Sequence[int], cur: int) -> dict:
    """MDC 4.4 + 连续 3 次同向。"""
    if not prev:
        return {"delta": None, "verdict": "first", "run": 0}
    delta = cur - prev[-1]
    if abs(delta) <= C.MDC:
        return {"delta": delta, "verdict": "flat", "run": 0}
    direction = 1 if delta > 0 else -1
    run = 1
    for a, b in zip(reversed(prev), reversed(prev[:-1])):
        if (a - b) * direction > C.MDC:   # 往回走：a 更晚、b 更早
            run += 1
        else:
            break
    return {"delta": delta, "verdict": "up" if direction > 0 else "down",
            "run": run, "confirmed": run >= C.TREND_RUN}
