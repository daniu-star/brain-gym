# -*- coding: utf-8 -*-
"""个人深度洞察 API（黄金认知时段热力图 + N-of-1 生活对照 + 六维叠加雷达 + 7 天补短板处方）。"""
from __future__ import annotations

from datetime import date, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import Covariate, GameScore
from .games import GAME_CATALOG

router = APIRouter(tags=["insights"])

_WINDOWS = [
    ("morning", "晨光", "05–11", range(5, 11)),
    ("noon", "午后", "11–17", range(11, 17)),
    ("dusk", "暮色", "17–21", range(17, 21)),
    ("night", "夜色", "21–05", list(range(21, 24)) + list(range(0, 5))),
]

_NOF1_RULES = [
    {
        "code": "sleep",
        "label": "睡眠",
        "high_label": "睡满 ≥7h",
        "low_label": "不足 <7h",
        "split": lambda v: v >= 7.0,
        "quick_high": 7.5,
        "quick_low": 5.5,
        "tip_pos": "睡足后你的得分更稳，重要任务尽量排在睡好后的上午。",
        "tip_neg": "当前样本下睡少波动更大，建议今晚优先补眠 30–60 分钟。",
    },
    {
        "code": "coffee",
        "label": "咖啡",
        "high_label": "多杯 ≥2",
        "low_label": "克制 ≤1",
        "split": lambda v: v >= 2.0,
        "quick_high": 2.0,
        "quick_low": 1.0,
        "tip_pos": "适量咖啡有助于短期提神，尽量控制在 14:00 前饮用。",
        "tip_neg": "咖啡偏多时注意午后心率与晚间睡眠质量。",
    },
    {
        "code": "train",
        "label": "运动",
        "high_label": "有运动",
        "low_label": "未运动",
        "split": lambda v: v >= 1.0,
        "quick_high": 1.0,
        "quick_low": 0.0,
        "tip_pos": "有运动的日子脑力状态通常更在线，保持轻量快走或拉伸即可。",
        "tip_neg": "久坐会拉低警觉度，午后起身快走 10 分钟就能回神。",
    },
    {
        "code": "overtime",
        "label": "加班",
        "high_label": "加班 ≥2h",
        "low_label": "正常 <2h",
        "split": lambda v: v >= 2.0,
        "quick_high": 2.5,
        "quick_low": 0.0,
        "tip_pos": "高负荷工作后仍保持输出，记得穿插 45 秒深呼吸降噪。",
        "tip_neg": "连续加班容易拖累抗干扰与反应时，收工后减少睡前刷屏。",
    },
]

_GAME_ORDER = ["nback", "flanker", "switch", "breath", "stroop", "trail"]
_RX_FOCUS = {
    "nback": ("工作记忆刷新", "听会切窗不易忘"),
    "flanker": ("注意抗干扰", "滤掉弹窗与嘈杂"),
    "switch": ("规则灵活切换", "任务换挡不卡壳"),
    "breath": ("迷走神经放松", "降噪稳住心率节奏"),
    "stroop": ("冲动抑制唤醒", "打断午后走神惯性"),
    "trail": ("视空间扫描", "放松盯屏视觉疲劳"),
}


def _resolve_key(q_or_b: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or q_or_b or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


def _local_hour(dt, tz_name: str) -> int:
    tz = svc._tz(tz_name)
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(tz).hour


@router.get("/me/insights")
def get_insights(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    tz_name = user.tz or "Asia/Shanghai"
    today_iso = svc.local_day(svc.utcnow(), tz_name)
    since_60d = svc._window_start_utc(svc._tz(tz_name), 60)
    since_7d_iso = (date.fromisoformat(today_iso) - timedelta(days=6)).isoformat()
    since_60d_iso = (date.fromisoformat(today_iso) - timedelta(days=60)).isoformat()

    g_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id, GameScore.created_at >= since_60d)
            .order_by(GameScore.created_at.desc())
        ).all()
    )
    cov_rows = list(
        db.scalars(
            select(Covariate)
            .where(Covariate.user_id == user.id, Covariate.day >= since_60d_iso)
            .order_by(Covariate.day.desc())
        ).all()
    )

    # 1. 昼夜节律 / 黄金认知时段热力图
    hour_buckets: dict[int, list[GameScore]] = {h: [] for h in range(24)}
    win_buckets: dict[str, list[GameScore]] = {k: [] for k, _, _, _ in _WINDOWS}
    day_scores: dict[str, list[float]] = {}
    day_rts: dict[str, list[float]] = {}
    by_game_all: dict[str, list[GameScore]] = {gid: [] for gid in _GAME_ORDER}
    by_game_7d: dict[str, list[float]] = {gid: [] for gid in _GAME_ORDER}

    for r in g_rows:
        ld = svc.local_day(r.created_at, tz_name)
        hr = _local_hour(r.created_at, tz_name)
        hour_buckets[hr].append(r)
        for wk, _, _, hrs in _WINDOWS:
            if hr in hrs:
                win_buckets[wk].append(r)
                break
        day_scores.setdefault(ld, []).append(float(r.score))
        if r.avg_rt_ms is not None and r.avg_rt_ms > 0:
            day_rts.setdefault(ld, []).append(float(r.avg_rt_ms))
        if r.game_id in by_game_all:
            by_game_all[r.game_id].append(r)
            if ld >= since_7d_iso:
                by_game_7d[r.game_id].append(float(r.score))

    windows_out = []
    populated_windows = []
    for wk, label, span_str, _ in _WINDOWS:
        rows = win_buckets[wk]
        cnt = len(rows)
        avg_sc = round(sum(float(x.score) for x in rows) / cnt, 1) if cnt else None
        rts = [float(x.avg_rt_ms) for x in rows if x.avg_rt_ms is not None and x.avg_rt_ms > 0]
        avg_rt = round(sum(rts) / len(rts), 0) if rts else None
        item = {
            "id": wk,
            "label": label,
            "range": span_str,
            "count": cnt,
            "avg_score": avg_sc,
            "avg_rt_ms": avg_rt,
        }
        windows_out.append(item)
        if cnt:
            populated_windows.append(item)

    best_win = None
    weak_win = None
    if len(populated_windows) >= 2:
        sorted_w = sorted(populated_windows, key=lambda x: x["avg_score"] or 0, reverse=True)
        best_win = sorted_w[0]["id"]
        weak_win = sorted_w[-1]["id"]
    elif len(populated_windows) == 1:
        best_win = populated_windows[0]["id"]

    hours_out = []
    for h in range(24):
        rows = hour_buckets[h]
        cnt = len(rows)
        avg_sc = round(sum(float(x.score) for x in rows) / cnt, 1) if cnt else None
        hours_out.append({"hour": h, "count": cnt, "avg_score": avg_sc})

    # 2. N-of-1 个人生活对照（严格只对比同日显式打卡的样本，零伪造）
    cov_by_code_day: dict[str, dict[str, float]] = {}
    today_covs: dict[str, float] = {}
    cov_days_set: set[str] = set()
    for c in cov_rows:
        cov_by_code_day.setdefault(c.code, {})[c.day] = float(c.value)
        cov_days_set.add(c.day)
        if c.day == today_iso:
            today_covs[c.code] = float(c.value)

    n_of_1_out = []
    for rule in _NOF1_RULES:
        code = rule["code"]
        day_vals = cov_by_code_day.get(code, {})
        high_sc, low_sc, high_rt, low_rt = [], [], [], []
        for ld, cv in day_vals.items():
            if ld not in day_scores:
                continue
            d_sc = sum(day_scores[ld]) / len(day_scores[ld])
            d_rt = (sum(day_rts[ld]) / len(day_rts[ld])) if ld in day_rts else None
            if rule["split"](cv):
                high_sc.append(d_sc)
                if d_rt is not None:
                    high_rt.append(d_rt)
            else:
                low_sc.append(d_sc)
                if d_rt is not None:
                    low_rt.append(d_rt)

        unlocked = len(high_sc) >= 1 and len(low_sc) >= 1
        high_avg = round(sum(high_sc) / len(high_sc), 1) if high_sc else None
        low_avg = round(sum(low_sc) / len(low_sc), 1) if low_sc else None
        delta_sc = round(high_avg - low_avg, 1) if unlocked and high_avg is not None and low_avg is not None else None
        high_rt_avg = round(sum(high_rt) / len(high_rt), 0) if high_rt else None
        low_rt_avg = round(sum(low_rt) / len(low_rt), 0) if low_rt else None
        delta_rt = round(high_rt_avg - low_rt_avg, 0) if (high_rt_avg is not None and low_rt_avg is not None) else None

        n_of_1_out.append({
            "code": code,
            "label": rule["label"],
            "high_label": rule["high_label"],
            "low_label": rule["low_label"],
            "quick_high": rule["quick_high"],
            "quick_low": rule["quick_low"],
            "today_value": today_covs.get(code),
            "high_days": len(high_sc),
            "low_days": len(low_sc),
            "high_avg": high_avg,
            "low_avg": low_avg,
            "delta_score": delta_sc,
            "delta_rt_ms": delta_rt,
            "unlocked": unlocked,
            "note": (
                (rule["tip_pos"] if (delta_sc or 0) >= 0 else rule["tip_neg"])
                if unlocked
                else f"已匹配 {len(high_sc) + len(low_sc)} 天，各记满 1 天高低两组即可解锁对照"
            ),
        })

    # 3. 六维叠加雷达（当前最新 vs 近 7 天均值 vs 常模基线 mu）
    radar_out = []
    for gid in _GAME_ORDER:
        meta = GAME_CATALOG[gid]
        rows = by_game_all[gid]
        cur_sc = round(float(rows[0].score), 1) if rows else None
        avg_7d = round(sum(by_game_7d[gid]) / len(by_game_7d[gid]), 1) if by_game_7d[gid] else None
        radar_out.append({
            "game_id": gid,
            "name": meta["name"],
            "brain": meta["brain"],
            "dim": meta["dim"],
            "href": meta["href"],
            "current": cur_sc,
            "avg_7d": avg_7d,
            "norm_mu": float(meta["mu"]),
            "plays": len(rows),
        })

    # 4. 7 天补短板微训练处方
    played = [r for r in radar_out if r["current"] is not None]
    unplayed = [r for r in radar_out if r["current"] is None]
    played_sorted = sorted(played, key=lambda x: x["current"] or 0)
    priority_ids: list[str] = []
    for item in played_sorted[:2]:
        priority_ids.append(item["game_id"])
    for item in unplayed:
        if len(priority_ids) >= 3:
            break
        priority_ids.append(item["game_id"])
    if not priority_ids:
        priority_ids = ["nback", "flanker", "stroop"]

    focus_seq = [
        priority_ids[0],
        priority_ids[1 % len(priority_ids)],
        "breath",
        priority_ids[0],
        priority_ids[2 % len(priority_ids)],
        "trail" if "trail" not in priority_ids[:2] else "switch",
        "challenge",
    ]
    rx_7d = []
    for i, gid in enumerate(focus_seq, start=1):
        if gid == "challenge":
            rx_7d.append({
                "day": i,
                "game_id": "challenge",
                "title": "第 7 天 · 三关复测验收",
                "minutes": 3,
                "reason": "用连闯检验本周提升是否超过 ±4.4 分波动门槛",
                "href": "#/challenge",
            })
        else:
            meta = GAME_CATALOG[gid]
            focus_name, focus_effect = _RX_FOCUS[gid]
            is_weak = gid == priority_ids[0] and bool(played)
            rx_7d.append({
                "day": i,
                "game_id": gid,
                "title": f"第 {i} 天 · {meta['name']}{'（短板加固）' if is_weak else ''}",
                "minutes": 2,
                "reason": f"{focus_name}：{focus_effect}",
                "href": meta["href"],
            })

    return {
        "tz": tz_name,
        "today": today_iso,
        "summary": {
            "total_games": len(g_rows),
            "active_days": len(day_scores),
            "covariate_days": len(cov_days_set),
            "today_covariates": today_covs,
        },
        "circadian": {
            "has_enough": len(g_rows) >= 2,
            "best_window": best_win,
            "weak_window": weak_win,
            "windows": windows_out,
            "hours": hours_out,
        },
        "n_of_1": n_of_1_out,
        "radar": radar_out,
        "rx_7d": rx_7d,
        "weakest_game": played_sorted[0] if played_sorted else None,
    }
