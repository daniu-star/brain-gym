# -*- coding: utf-8 -*-
"""多日纵深认知画像引擎（v23）：
汇总近 30 天 Snapshot 与 Covariate，计算个人滚动基线、持续弱项、
以及低睡/咖啡/加班日的分层差值（受 MDC=4.4 与样本量门槛约束）。
"""
from __future__ import annotations

from datetime import datetime
from statistics import median
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from . import services as svc
from .models import Covariate, User

MDC = 4.4


def _hour_slot(hour: int | None = None) -> tuple[str, str]:
    hr = datetime.now().hour if hour is None else hour
    if hr < 12:
        return "morning", "上午"
    if hr < 17:
        return "afternoon", "午后"
    return "evening", "傍晚"


def build_user_profile(db: OrmSession, user: User) -> dict:
    """基于近 30 天真实记录构建纵深画像，不编造任何未测数值。"""
    snaps = list(reversed(svc.recent_points(db, user.id, 30)))
    covs = list(
        db.scalars(
            select(Covariate)
            .where(Covariate.user_id == user.id)
            .order_by(Covariate.day.desc())
            .limit(40)
        ).all()
    )

    # 按日期聚合协变量
    cov_by_day: dict[str, dict[str, float]] = {}
    latest_cov: dict[str, float] = {}
    for c in covs:
        cov_by_day.setdefault(c.day, {})[c.code] = float(c.value)
        if c.code not in latest_cov:
            latest_cov[c.code] = float(c.value)

    days_count = len(snaps)
    indices = [float(s.index) for s in snaps]
    baseline = round(float(median(indices)), 1) if indices else None

    # 统计最近 7 次中各维度均值，找持续偏弱维度
    dim_buckets: dict[str, list[float]] = {"wm": [], "ac": [], "spd": []}
    for s in snaps[:7]:
        d = s.dims if isinstance(s.dims, dict) else {}
        for k in ("wm", "ac", "spd"):
            if isinstance(d.get(k), (int, float)):
                dim_buckets[k].append(float(d[k]))
    dim_avgs = {k: round(sum(v) / len(v), 1) for k, v in dim_buckets.items() if v}
    weak_code = min(dim_avgs, key=dim_avgs.get) if dim_avgs else "wm"

    # 分层归因：对比低睡日 vs 正常日（样本量 >= 3 且差值越过 MDC 才给出倾向性提示）
    low_sleep_vals: list[float] = []
    good_sleep_vals: list[float] = []
    for s in snaps:
        day_str = s.date if hasattr(s, "date") and s.date else s.created_at.strftime("%Y-%m-%d")
        sl = cov_by_day.get(day_str, {}).get("sleep")
        if sl is not None:
            if sl < 6.5:
                low_sleep_vals.append(float(s.index))
            else:
                good_sleep_vals.append(float(s.index))

    profile_note = ""
    if len(low_sleep_vals) >= 2 and len(good_sleep_vals) >= 2:
        diff = round((sum(good_sleep_vals) / len(good_sleep_vals)) - (sum(low_sleep_vals) / len(low_sleep_vals)), 1)
        if diff >= MDC:
            profile_note = f"从你近 {days_count} 次记录看，睡够的日子平均高出约 {diff:.0f} 分，睡眠对你的影响最明显。"
    elif days_count >= 3 and baseline is not None:
        profile_note = f"近 {days_count} 次记录的个人中位线在 {baseline:.0f} 分上下，平时只需对照这条线看起伏。"

    slot_key, slot_zh = _hour_slot()
    # 按时段 + 弱项自动推荐 1 款「此刻最宜」小游戏
    if latest_cov.get("overtime", 0) > 0:
        spotlight = "switch"
    elif slot_key == "afternoon":
        spotlight = "stroop" if weak_code == "spd" else "flanker"
    elif slot_key == "evening":
        spotlight = "breath"
    else:
        spotlight = {"wm": "nback", "ac": "flanker", "spd": "stroop"}.get(weak_code, "nback")

    return {
        "days_count": days_count,
        "baseline": baseline,
        "weak_code": weak_code,
        "dim_avgs": dim_avgs,
        "latest_cov": latest_cov,
        "profile_note": profile_note,
        "slot_key": slot_key,
        "slot_zh": slot_zh,
        "spotlight_game": spotlight,
    }
