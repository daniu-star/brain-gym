# -*- coding: utf-8 -*-
"""A/B 分桶：稳定、可复算、不依赖数据库自增。

三条设计取舍：
1. **按 `hash(anon_key + code)` 分桶**，不用随机数 —— 同一个用户永远落在同一臂，
   刷新页面、换设备（同一 anon_key 通过链接带入）都不会跳组。
2. **分桶在服务端算**，客户端只读结果 —— 否则改一个 localStorage 就能换组，
   数据就脏了。
3. **灰度是「开关」不是「重发版」**：先 5% 的用户看到实验臂，观察护栏没问题
   再放到 25%、50%。任何时刻都能一键回到 0%（`status='paused'`）。
"""
from __future__ import annotations

import hashlib

# 实验台账。code 是稳定标识，永不复用；改了文案要换新 code，
# 否则同一个 code 下的两批数据会被混在一起比。
EXPERIMENTS: dict[str, dict] = {
    "copy.cta": {
        "arms": ["control", "short"],
        "weights": [0.5, 0.5],
        "metric": "session_start_rate",
        "guardrails": ["invalid_answer_rate", "c_rate_share"],
        "note": "按钮文案长短对开始测量的影响",
    },
    "copy.hero": {
        "arms": ["control", "plain"],
        "weights": [0.5, 0.5],
        "metric": "landing_exit_rate",
        "guardrails": ["bounce_rate"],
        "note": "落地页主标句式的理解成本",
    },
    "fx.density": {
        "arms": ["control", "quiet"],
        "weights": [0.5, 0.5],
        "metric": "session_start_rate",
        "guardrails": ["frame_p95_ms", "complaint_rate"],
        "note": "六件效果的密度（quiet 臂关聚光灯与磁吸）",
    },
}

# 每臂最小样本量：太早看结果等于在看噪声
MIN_PER_ARM = 200


def _unit(anon_key: str, code: str) -> float:
    """稳定落在 [0,1) 的数。用 sha256，不用内置 hash（后者每进程加盐）。"""
    h = hashlib.sha256(f"{code}|{anon_key}".encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def assign(anon_key: str, code: str, gray_pct: float = 100.0) -> dict:
    """返回这一臂的名字。

    `gray_pct < 100` 时：落在灰度外的人一律 `control`（**不是不记录**），
    这样 control 组一直是「完整对照」，不会因为放量而断档。
    """
    exp = EXPERIMENTS.get(code)
    if exp is None:
        return {"code": code, "arm": "control", "reason": "unknown_experiment"}

    if gray_pct <= 0:
        return {"code": code, "arm": "control", "reason": "paused"}
    if gray_pct < 100 and _unit(anon_key, f"{code}:gray") >= gray_pct / 100:
        return {"code": code, "arm": "control", "reason": "outside_gray"}

    u = _unit(anon_key, code)
    acc = 0.0
    for arm, w in zip(exp["arms"], exp["weights"]):
        acc += w
        if u < acc:
            return {"code": code, "arm": arm, "reason": "bucketed"}
    return {"code": code, "arm": exp["arms"][-1], "reason": "fallback"}


def all_assignments(anon_key: str, gray: dict[str, float] | None = None) -> dict[str, str]:
    gray = gray or {}
    return {code: assign(anon_key, code, gray.get(code, 100.0))["arm"]
            for code in EXPERIMENTS}


def analyze(code: str, rows: list[dict]) -> dict:
    """两比例 z 检验 + 护栏检查。

    rows: `[{"arm": "control", "converted": True/False, "invalid": bool}, ...]`
    返回每臂的转化率、以及实验臂 vs 对照的 z 与 p（双侧）。
    """
    exp = EXPERIMENTS.get(code)
    if exp is None:
        return {"ok": False, "error": "unknown_experiment"}

    stats: dict[str, dict] = {
        arm: {"n": 0, "conv": 0, "invalid": 0} for arm in exp["arms"]
    }
    for r in rows:
        arm = r.get("arm")
        if arm not in stats:
            continue
        stats[arm]["n"] += 1
        stats[arm]["conv"] += 1 if r.get("converted") else 0
        stats[arm]["invalid"] += 1 if r.get("invalid") else 0

    base = exp["arms"][0]
    out = {"ok": True, "code": code, "metric": exp["metric"], "arms": {}}
    for arm, s in stats.items():
        n = s["n"]
        out["arms"][arm] = {
            "n": n,
            "rate": round(s["conv"] / n, 4) if n else 0.0,
            "invalid_rate": round(s["invalid"] / n, 4) if n else 0.0,
        }

    enough = all(s["n"] >= MIN_PER_ARM for s in stats.values())
    out["enough_sample"] = enough
    out["min_per_arm"] = MIN_PER_ARM

    if not enough:
        out["verdict"] = "样本不足，别看结论"
        return out

    p1, n1 = stats[base]["conv"] / stats[base]["n"], stats[base]["n"]
    guard = []
    for arm in exp["arms"][1:]:
        p2, n2 = stats[arm]["conv"] / stats[arm]["n"], stats[arm]["n"]
        pool = (stats[base]["conv"] + stats[arm]["conv"]) / (n1 + n2)
        se = (pool * (1 - pool) * (1 / n1 + 1 / n2)) ** 0.5
        z = (p2 - p1) / se if se else 0.0
        out["arms"][arm]["z_vs_control"] = round(z, 3)
        out["arms"][arm]["lift"] = round((p2 - p1) / p1, 4) if p1 else None
        if stats[arm]["invalid"] / stats[arm]["n"] > 0.05:
            guard.append(f"{arm} 无效作答率超 5%")
    out["guardrail_flags"] = guard
    out["verdict"] = ("护栏报警，先别放量" if guard
                      else "超过两臂最小样本，可以进入序贯判定")
    return out

# ---------------------------------------------------------------- 序贯检验
# 一直看 p 值、看到显著就停，会把假阳性率放大 3~5 倍。
# 所以给「分几次看」定一条随信息量收紧的边界：看得越早，门槛越高。
# 用 Lan-DeMets 的 O'Brien-Fleming 消耗函数 —— 它最保守，早期几乎不可能误判，
# 后期接近普通 α/2，适合「宁可多等几天」的消费级实验。

def alpha_spending(t: float, alpha: float = 0.05) -> float:
    """到信息比例 t 时，累计允许消耗的 α。"""
    from core.scoring import _norm_ppf  # 复用同一份正态分位实现

    t = max(1e-6, min(1.0, t))
    z = _norm_ppf(1 - alpha / 2)
    return 2 * (1 - _norm_cdf(z / (t ** 0.5)))


def _norm_cdf(x: float) -> float:
    from math import erf, sqrt
    return 0.5 * (1 + erf(x / sqrt(2)))


def sequential_boundary(looks: int, alpha: float = 0.05) -> list[dict]:
    """把总信息量等分成 `looks` 次查看，返回每次的 z 边界。

    `looks=1` 时就是普通的两侧 α/2 检验，和 `analyze()` 的口径一致。
    """
    from core.scoring import _norm_ppf

    looks = max(1, int(looks))
    out = []
    prev = 0.0
    for k in range(1, looks + 1):
        t = k / looks
        spent = alpha_spending(t, alpha)
        # 边界：剩余 α 两侧各一半
        remain = max(1e-9, spent - prev)
        prev = spent
        z = _norm_ppf(1 - remain / 2) if looks > 1 else _norm_ppf(1 - alpha / 2)
        out.append({"look": k, "t": round(t, 4),
                    "cum_alpha": round(spent, 5), "z_boundary": round(z, 3)})
    return out


def sequential_verdict(code: str, rows: list[dict], looks_done: int,
                       total_looks: int, alpha: float = 0.05) -> dict:
    """在当前这一次「查看」上，判断能不能停。

    三种停法：**跨过边界**（结论成立）、**护栏报警**（停，不是赢）、
    **到计划最后一次查看**（按最终 α 判，判不出就是「没有差异」）。
    """
    res = analyze(code, rows)
    if not res.get("ok"):
        return res
    exp = EXPERIMENTS[code]
    arms = exp["arms"]
    if len(arms) < 2:
        return {**res, "stop": True, "reason": "只有一个臂"}

    bounds = sequential_boundary(total_looks, alpha)
    idx = max(0, min(int(looks_done), total_looks) - 1)
    bound = bounds[idx]
    arm = arms[1]
    z = res["arms"].get(arm, {}).get("z_vs_control")
    res["sequential"] = {**bound, "looks_total": total_looks,
                         "alpha": alpha, "z_observed": z}

    if res.get("guardrail_flags"):
        res.update(stop=True, reason="护栏报警，停")
    elif z is None:
        res.update(stop=False, reason="还看不出（样本不足）")
    elif abs(z) >= bound["z_boundary"]:
        res.update(stop=True,
                   reason=f"跨过第 {bound['look']} 次边界（|z|={abs(z):.2f} ≥ {bound['z_boundary']}）")
    elif bound["look"] == total_looks:
        res.update(stop=True, reason="已到最后一次查看，按最终门槛判：没有差异")
    else:
        res.update(stop=False, reason=f"未跨边界（|z|={abs(z):.2f} < {bound['z_boundary']}），继续")
    return res
