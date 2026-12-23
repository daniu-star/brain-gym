# -*- coding: utf-8 -*-
"""个人特征画像与 Keep 式长期健脑方案接口（v39）。"""
from __future__ import annotations

from datetime import date, timedelta
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import Covariate, GameScore, PlanDayLog, TrainingPlan, UserProfile, utcnow
from ..plan_engine import (
    AGE_GROUPS,
    GENDERS,
    GOALS,
    PAIN_POINTS,
    ROLE_SCENES,
    catalog_meta,
    generate_plan_payload,
    serialize_profile,
)

router = APIRouter(tags=["plan"])


def _resolve_key(q_or_b: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or q_or_b or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


class ProfileIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    age_group: str = Field(default="26_35", pattern=r"^(u18|18_25|26_35|36_45|46_59|60p)$")
    birth_year: int | None = Field(default=None, ge=1920, le=2020)
    gender: str = Field(default="prefer_not", pattern=r"^(male|female|prefer_not)$")
    role_scene: str = Field(default="office", pattern=r"^(student|office|manager|creative|senior)$")
    primary_goal: str = Field(default="focus", pattern=r"^(focus|memory|speed|calm|vitality)$")
    daily_minutes: int = Field(default=6, ge=2, le=30)
    weekly_days: int = Field(default=5, ge=2, le=7)
    pain_points: list[str] = Field(default_factory=list, max_length=8)
    elder_ui: bool = False
    cycle_care: bool = False


class PlanCreateIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    duration_days: int = Field(default=28)
    profile: ProfileIn | None = None


class PlanDayCheckIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    offline_habit_done: bool | None = None
    mark_done: bool | None = None
    adapt_recovery: bool | None = None


class PlanAdaptIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    action: str = Field(pattern=r"^(recovery|shift_missed)$")
    reason: str | None = Field(default=None, max_length=160)


def _user_baseline(db: OrmSession, user_id: str) -> tuple[float | None, dict]:
    rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user_id)
            .order_by(GameScore.created_at.desc())
            .limit(40)
        ).all()
    )
    if not rows:
        return None, {}
    by_game: dict[str, float] = {}
    for r in rows:
        if r.game_id not in by_game:
            by_game[r.game_id] = round(float(r.score), 1)
    avg = round(sum(by_game.values()) / len(by_game), 1) if by_game else None
    return avg, by_game


def _upsert_profile(db: OrmSession, user_id: str, body: ProfileIn) -> UserProfile:
    clean_pains = [p for p in body.pain_points if p in PAIN_POINTS]
    row = db.get(UserProfile, user_id)
    if row is None:
        row = UserProfile(user_id=user_id)
        db.add(row)
    row.age_group = body.age_group
    row.birth_year = body.birth_year
    row.gender = body.gender
    row.role_scene = body.role_scene
    row.primary_goal = body.primary_goal
    row.daily_minutes = body.daily_minutes
    row.weekly_days = body.weekly_days
    row.pain_points_json = clean_pains
    row.elder_ui = bool(body.elder_ui)
    row.cycle_care = bool(body.cycle_care)
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return row


def _hydrate_plan(db: OrmSession, user, plan: TrainingPlan, profile_row: UserProfile | None) -> dict:
    tz_name = user.tz or "Asia/Shanghai"
    today_iso = svc.local_day(utcnow(), tz_name)
    try:
        delta = (date.fromisoformat(today_iso) - date.fromisoformat(plan.start_date)).days + 1
    except ValueError:
        delta = 1
    today_idx = max(1, min(int(plan.duration_days), delta))

    logs = list(
        db.scalars(
            select(PlanDayLog)
            .where(PlanDayLog.plan_id == plan.id)
            .order_by(PlanDayLog.day_index.asc())
        ).all()
    )
    log_by_day = {int(l.day_index): l for l in logs}

    schedule = list(plan.schedule_json or [])
    hydrated_days = []
    completed_days = 0
    habits_done = 0
    week_actual_scores: dict[int, list[float]] = {}

    for item in schedule:
        d_idx = int(item["day_index"])
        lg = log_by_day.get(d_idx)
        status = lg.status if lg else "pending"
        habit_ok = bool(lg.offline_habit_done) if lg else False
        done_games = list(lg.completed_games_json or []) if lg else []
        d_score = float(lg.day_score) if (lg and lg.day_score is not None) else None
        if status in ("done", "adapted_recovery"):
            completed_days += 1
        if habit_ok:
            habits_done += 1
        if d_score is not None:
            week_actual_scores.setdefault(int(item["week"]), []).append(d_score)
        hydrated_days.append({
            **item,
            "status": status,
            "offline_habit_done": habit_ok,
            "completed_games": done_games,
            "day_score": d_score,
            "adapt_reason": lg.adapt_reason if lg else None,
            "is_today": d_idx == today_idx,
        })

    # 融合真实游戏分数按周叠加到预期曲线上
    proj = dict(plan.projection_json or {})
    curve = []
    for pt in proj.get("curve", []):
        wk = int(pt.get("week", 0))
        if wk == 0:
            actual = plan.baseline_score
        else:
            vals = week_actual_scores.get(wk) or []
            actual = round(sum(vals) / len(vals), 1) if vals else None
        curve.append({**pt, "actual": actual})
    proj["curve"] = curve

    today_session = next((d for d in hydrated_days if d["day_index"] == today_idx), hydrated_days[0] if hydrated_days else None)
    completion_pct = round((completed_days / max(1, int(plan.duration_days))) * 100)

    # 检测今日协变量（低睡 / 加班 / 生理节律）给出 Keep 式智能调课建议
    cov_rows = list(
        db.scalars(
            select(Covariate).where(Covariate.user_id == user.id, Covariate.day == today_iso)
        ).all()
    )
    today_covs = {c.code: float(c.value) for c in cov_rows}
    smart_adapt = {"recommended": False, "trigger": None, "reason": ""}
    if today_session and today_session["status"] == "pending" and not today_session.get("is_rest_day"):
        sl = today_covs.get("sleep")
        ot = today_covs.get("overtime")
        if sl is not None and sl < 6.5:
            smart_adapt = {
                "recommended": True,
                "trigger": "low_sleep",
                "reason": f"检测到今日睡眠偏少（{sl:g} 小时），建议一键切换「深呼吸 + 轻唤醒」恢复课，不耗脑也不断卡。",
            }
        elif ot is not None and ot >= 2.0:
            smart_adapt = {
                "recommended": True,
                "trigger": "overtime",
                "reason": f"检测到今日加班/会议负荷较高（{ot:g} 小时），建议切为降噪恢复课，保住明日清晰度。",
            }
        elif profile_row and profile_row.cycle_care and sl is not None and sl < 7.0:
            smart_adapt = {
                "recommended": True,
                "trigger": "cycle_care",
                "reason": "生理节律关怀生效：今日可一键切为柔和恢复课，轻松保持训练连贯性。",
            }

    # 统计过去未完成的缺课天数（支持 Keep 式一键顺延无痛续练）
    missed_days = [d["day_index"] for d in hydrated_days if d["day_index"] < today_idx and d["status"] == "pending"]

    return {
        "has_plan": True,
        "profile": serialize_profile(profile_row),
        "plan": {
            "id": plan.id,
            "title": plan.title,
            "goal": plan.goal,
            "goal_label": GOALS.get(plan.goal, GOALS["focus"])["label"],
            "status": plan.status,
            "duration_days": int(plan.duration_days),
            "weekly_days": int(plan.weekly_days),
            "daily_minutes": int(plan.daily_minutes),
            "start_date": plan.start_date,
            "baseline_score": plan.baseline_score,
            "phases": list(plan.phases_json or []),
            "projection": proj,
        },
        "today_index": today_idx,
        "today_date": today_iso,
        "today_session": today_session,
        "smart_adapt": smart_adapt,
        "missed_days_count": len(missed_days),
        "days": hydrated_days,
        "stats": {
            "completed_days": completed_days,
            "total_days": int(plan.duration_days),
            "completion_pct": completion_pct,
            "habits_done": habits_done,
        },
    }


@router.get("/me/profile")
def get_profile(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    row = db.get(UserProfile, user.id)
    return {
        "profile": serialize_profile(row),
        "catalog": catalog_meta(),
    }


@router.put("/me/profile")
def put_profile(
    body: ProfileIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    row = _upsert_profile(db, user.id, body)
    return {"ok": True, "profile": serialize_profile(row)}


@router.post("/me/plan/preview")
def preview_plan(
    body: PlanCreateIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    prof_dict = body.profile.model_dump() if body.profile else serialize_profile(db.get(UserProfile, user.id))
    base_score, base_dims = _user_baseline(db, user.id)
    today_iso = svc.local_day(utcnow(), user.tz or "Asia/Shanghai")
    dur = body.duration_days if body.duration_days in (14, 28, 56) else 28
    payload = generate_plan_payload(prof_dict, dur, base_score, base_dims, today_iso)
    return {
        "preview": payload,
        "first_day": payload["schedule"][0] if payload["schedule"] else None,
    }


@router.post("/me/plan", status_code=201)
def create_plan(
    body: PlanCreateIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    if body.profile is not None:
        prof_row = _upsert_profile(db, user.id, body.profile)
    else:
        prof_row = db.get(UserProfile, user.id)
        if prof_row is None:
            prof_row = _upsert_profile(db, user.id, ProfileIn())

    prof_dict = serialize_profile(prof_row)
    base_score, base_dims = _user_baseline(db, user.id)
    today_iso = svc.local_day(utcnow(), user.tz or "Asia/Shanghai")
    dur = body.duration_days if body.duration_days in (14, 28, 56) else 28
    payload = generate_plan_payload(prof_dict, dur, base_score, base_dims, today_iso)

    # 归档旧的生效方案
    olds = db.scalars(
        select(TrainingPlan).where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
    ).all()
    for old in olds:
        old.status = "archived"

    plan = TrainingPlan(
        user_id=user.id,
        status="active",
        title=payload["title"],
        goal=payload["goal"],
        duration_days=dur,
        weekly_days=payload["weekly_days"],
        daily_minutes=payload["daily_minutes"],
        start_date=payload["start_date"],
        baseline_score=base_score,
        baseline_dims_json=base_dims,
        projection_json=payload["projection"],
        phases_json=payload["phases"],
        schedule_json=payload["schedule"],
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return _hydrate_plan(db, user, plan, prof_row)


@router.get("/me/plan/current")
def get_current_plan(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    prof_row = db.get(UserProfile, user.id)
    plan = db.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    if plan is None:
        return {
            "has_plan": False,
            "profile": serialize_profile(prof_row),
            "catalog": catalog_meta(),
        }
    return _hydrate_plan(db, user, plan, prof_row)


@router.post("/me/plan/days/{day_index}/check")
def check_plan_day(
    day_index: int,
    body: PlanDayCheckIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    plan = db.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="no_active_plan")
    if day_index < 1 or day_index > int(plan.duration_days):
        raise HTTPException(status_code=422, detail="invalid_day_index")

    today_iso = svc.local_day(utcnow(), user.tz or "Asia/Shanghai")
    log = db.scalar(
        select(PlanDayLog).where(PlanDayLog.plan_id == plan.id, PlanDayLog.day_index == day_index)
    )
    if log is None:
        log = PlanDayLog(
            plan_id=plan.id,
            user_id=user.id,
            day_index=day_index,
            plan_date=today_iso,
            status="pending",
            completed_games_json=[],
        )
        db.add(log)

    if body.offline_habit_done is not None:
        log.offline_habit_done = bool(body.offline_habit_done)
    if body.adapt_recovery:
        log.status = "adapted_recovery"
        log.adapt_reason = "已切换为轻量恢复课（深呼吸降噪 + 实操微习惯），保住连续节奏不断档"
        log.completed_at = utcnow()
    elif body.mark_done is not None:
        log.status = "done" if body.mark_done else "pending"
        log.completed_at = utcnow() if body.mark_done else None

    log.updated_at = utcnow()
    db.commit()
    prof_row = db.get(UserProfile, user.id)
    return _hydrate_plan(db, user, plan, prof_row)


@router.post("/me/plan/adapt")
def adapt_plan(
    body: PlanAdaptIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """Keep 式智能调课：一键切为轻量恢复课，或把错过的未完成课表无痛顺延到今天。"""
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    plan = db.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="no_active_plan")

    tz_name = user.tz or "Asia/Shanghai"
    today_iso = svc.local_day(utcnow(), tz_name)
    today_dt = date.fromisoformat(today_iso)
    try:
        start_dt = date.fromisoformat(plan.start_date)
        today_idx = max(1, min(int(plan.duration_days), (today_dt - start_dt).days + 1))
    except ValueError:
        start_dt = today_dt
        today_idx = 1

    if body.action == "recovery":
        log = db.scalar(
            select(PlanDayLog).where(PlanDayLog.plan_id == plan.id, PlanDayLog.day_index == today_idx)
        )
        if log is None:
            log = PlanDayLog(
                plan_id=plan.id,
                user_id=user.id,
                day_index=today_idx,
                plan_date=today_iso,
                status="adapted_recovery",
                completed_games_json=[],
            )
            db.add(log)
        log.status = "adapted_recovery"
        log.adapt_reason = (body.reason or "").strip() or "已智能降载为轻量恢复课（深呼吸降噪 + 轻唤醒），保住节奏不断档"
        log.completed_at = utcnow()
        log.updated_at = utcnow()
        # 同步替换今日课表的游戏包为轻量恢复组合
        sched = [dict(x) for x in (plan.schedule_json or [])]
        for item in sched:
            if int(item.get("day_index", 0)) == today_idx:
                item["focus_label"] = "智能恢复课"
                item["est_minutes"] = 2
                item["games"] = [
                    {"game_id": "breath", "name": "深呼吸", "brain": "自主降噪 · 迷走神经", "difficulty": "easy", "minutes": 1, "href": "#/train/breath"},
                    {"game_id": "stroop", "name": "认颜色", "brain": "轻量唤醒 · 低压档", "difficulty": "easy", "minutes": 1, "href": "#/train/stroop"},
                ]
                break
        plan.schedule_json = sched
        plan.updated_at = utcnow()
        db.commit()

    elif body.action == "shift_missed":
        logs = db.scalars(select(PlanDayLog).where(PlanDayLog.plan_id == plan.id)).all()
        done_set = {int(l.day_index) for l in logs if l.status in ("done", "adapted_recovery")}
        missed = [d for d in range(1, today_idx) if d not in done_set]
        if missed:
            target_day = missed[0]
            new_start = today_dt - timedelta(days=target_day - 1)
            plan.start_date = new_start.isoformat()
            sched = [dict(x) for x in (plan.schedule_json or [])]
            for item in sched:
                d_idx = int(item.get("day_index", 1))
                item["plan_date"] = (new_start + timedelta(days=d_idx - 1)).isoformat()
            plan.schedule_json = sched
            plan.updated_at = utcnow()
            db.commit()

    prof_row = db.get(UserProfile, user.id)
    return _hydrate_plan(db, user, plan, prof_row)
