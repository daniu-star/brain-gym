# -*- coding: utf-8 -*-
"""账户、设置、全量导出、彻底删号、协变量、周报（v26）。
安全升级：
- 全接口优先支持 X-Anon-Key Header（同时向下兼容 anon_key Query/Body）。
- POST /me/export 完整导出 GameScore / ChallengeRun / StrategySnapshot / ProductEvent。
- DELETE /me 级联真删全部业务表（含 GameScore 榜单记录、ChallengeRun、StrategySnapshot、ProductEvent）。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session as OrmSession

import core.constants as C
import core.scoring as S

from .. import services as svc
from ..admin_auth import require_admin
from ..db import get_db
from ..models import (AiEvent, ChallengeRun, ContentModule, Covariate, ExperimentAssignment,
                      GameScore, MeasureSession, PlanDayLog, ProductEvent, ScoreSnapshot, Setting,
                      ShareCard, StrategySnapshot, TrainingPlan, TrialRecord, User, UserProfile)
from ..plan_engine import serialize_profile

router = APIRouter(tags=["me"])

COV_CODES = ("sleep", "coffee", "train", "overtime")


def _resolve_key(q_or_b: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or q_or_b or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


class SettingsIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    notify: bool | None = None
    intake: dict | None = None
    ai: dict | None = None


class ExportIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)


class CovIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    code: str = Field(pattern=r"^(sleep|coffee|train|overtime)$")
    value: float = Field(ge=0, le=1000)


def _user(db: OrmSession, anon_key: str) -> User:
    return svc.ensure_user(db, anon_key)


def _setting(db: OrmSession, user: User) -> Setting:
    row = db.get(Setting, user.id)
    if row is None:
        row = Setting(user_id=user.id, notify=False,
                      intake={"sleep": True, "coffee": True, "train": True, "overtime": True},
                      ai={"enabled": True})
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("/me")
def me(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    st = _setting(db, user)
    sessions = db.scalar(
        select(MeasureSession).where(MeasureSession.user_id == user.id,
                                     MeasureSession.kind == "measure",
                                     MeasureSession.completed_at.is_not(None)).order_by(
            MeasureSession.completed_at.desc()).limit(1)
    )
    return {
        "user_id": user.id,
        "anon_key": user.anon_key,
        "nickname": user.nickname,
        "created_at": user.created_at.isoformat(),
        "consent_at": user.consent_at.isoformat() if user.consent_at else None,
        "tz": user.tz,
        "settings": {"notify": st.notify, "intake": st.intake, "ai": st.ai},
        "profile": serialize_profile(prof_row),
        "training_plans": [{
            "id": p.id, "title": p.title, "goal": p.goal, "status": p.status,
            "duration_days": p.duration_days, "start_date": p.start_date,
            "baseline_score": p.baseline_score, "created_at": p.created_at.isoformat(),
        } for p in t_plans],
        "last_session_at": sessions.completed_at.isoformat() if sessions else None,
        "calc_ver": C.CALC_VERSION,
    }


@router.put("/me/settings")
def put_settings(
    body: SettingsIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(body.anon_key, x_anon_key))
    st = _setting(db, user)
    if body.notify is not None:
        st.notify = body.notify
    if body.intake is not None:
        st.intake = {**st.intake, **body.intake}
    if body.ai is not None:
        st.ai = {**st.ai, **body.ai}
    db.commit()
    return {"ok": True, "settings": {"notify": st.notify, "intake": st.intake, "ai": st.ai}}


@router.post("/me/export")
def export(
    body: ExportIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """全量导出：包含会话、试次、游戏成绩、三关战报、策略快照、协变量、分享卡与行为事件。"""
    user = _user(db, _resolve_key(body.anon_key, x_anon_key))
    st = _setting(db, user)
    sessions = db.scalars(
        select(MeasureSession).where(MeasureSession.user_id == user.id)
        .order_by(MeasureSession.started_at.asc())
    ).all()
    measure_ids = {s.id for s in sessions if s.kind == "measure"}
    snaps = [n for n in db.scalars(
        select(ScoreSnapshot).join(MeasureSession, MeasureSession.id == ScoreSnapshot.session_id)
        .where(MeasureSession.user_id == user.id)
        .order_by(ScoreSnapshot.created_at.asc())
    ).all() if n.session_id in measure_ids]
    trials = [t for t in db.scalars(
        select(TrialRecord).join(MeasureSession, MeasureSession.id == TrialRecord.session_id)
        .where(MeasureSession.user_id == user.id)
    ).all() if t.session_id in measure_ids]
    covs = db.scalars(select(Covariate).where(Covariate.user_id == user.id)).all()
    cards = db.scalars(
        select(ShareCard).where(ShareCard.user_id == user.id)
        .order_by(ShareCard.created_at.asc())
    ).all()
    events = db.scalars(
        select(AiEvent).where(AiEvent.user_id == user.id)
        .order_by(AiEvent.created_at.asc())
    ).all()
    assignments = db.scalars(
        select(ExperimentAssignment).where(ExperimentAssignment.user_id == user.id)
        .order_by(ExperimentAssignment.created_at.asc())
    ).all()
    game_scores = db.scalars(
        select(GameScore).where(GameScore.user_id == user.id)
        .order_by(GameScore.created_at.asc())
    ).all()
    challenge_runs = db.scalars(
        select(ChallengeRun).where(ChallengeRun.user_id == user.id)
        .order_by(ChallengeRun.created_at.asc())
    ).all()
    strategy_snaps = db.scalars(
        select(StrategySnapshot).where(StrategySnapshot.user_id == user.id)
        .order_by(StrategySnapshot.day.asc())
    ).all()
    product_events = db.scalars(
        select(ProductEvent).where(ProductEvent.user_id == user.id)
        .order_by(ProductEvent.created_at.asc())
    ).all()
    prof_row = db.get(UserProfile, user.id)
    t_plans = db.scalars(
        select(TrainingPlan).where(TrainingPlan.user_id == user.id)
        .order_by(TrainingPlan.created_at.asc())
    ).all()
    train_sessions = [s for s in sessions if s.kind != "measure"]

    snap_by_sid = {n.session_id: n for n in snaps}
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "calc_ver": C.CALC_VERSION,
        "spec_versions": dict(C.SPEC_VERSIONS),
        "note": "这是你的全部数据。分数不随算法升级而改写；改算法时新增 calc_ver。",
        "user": {"user_id": user.id, "nickname": user.nickname, "created_at": user.created_at.isoformat(),
                 "tz": user.tz,
                 "consent_at": user.consent_at.isoformat() if user.consent_at else None},
        "settings": {"notify": st.notify, "intake": st.intake, "ai": st.ai},
        "profile": serialize_profile(prof_row),
        "training_plans": [{
            "id": p.id, "title": p.title, "goal": p.goal, "status": p.status,
            "duration_days": p.duration_days, "start_date": p.start_date,
            "baseline_score": p.baseline_score, "created_at": p.created_at.isoformat(),
        } for p in t_plans],
        "sessions": [{
            "id": s.id, "mod": s.mod, "kind": s.kind, "fast": s.fast,
            "seed": s.seed, "sequence_hash": s.sequence_hash,
            "started_at": s.started_at.isoformat(),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "quality": snap_by_sid[s.id].quality if s.id in snap_by_sid else None,
        } for s in sessions if s.kind == "measure"],
        "train_sessions": [{
            "id": s.id, "mod": s.mod, "kind": s.kind, "fast": s.fast,
            "started_at": s.started_at.isoformat(),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        } for s in train_sessions],
        "scores": [{
            "session_id": n.session_id, "index": n.index, "dp": n.dp,
            "status": n.status, "quality": n.quality, "dims": n.dims,
            "calc_ver": n.calc_ver, "created_at": n.created_at.isoformat(),
        } for n in snaps],
        "game_scores": [{
            "id": g.id, "game_id": g.game_id, "difficulty": g.difficulty,
            "score": g.score, "accuracy": g.accuracy, "avg_rt_ms": g.avg_rt_ms,
            "max_combo": g.max_combo, "duration_sec": g.duration_sec,
            "percentile": g.percentile, "is_pb": g.is_pb, "meta": g.meta,
            "created_at": g.created_at.isoformat(),
        } for g in game_scores],
        "challenge_runs": [{
            "id": r.id, "difficulty": r.difficulty, "avg_score": r.avg_score,
            "tier_name": r.tier_name, "percentile": r.percentile,
            "stages": r.stages_json, "created_at": r.created_at.isoformat(),
        } for r in challenge_runs],
        "strategy_snapshots": [{
            "day": s.day, "index": s.index, "weak_code": s.weak_code,
            "headline": s.headline, "created_at": s.created_at.isoformat(),
        } for s in strategy_snaps],
        "trials": [{
            "session_id": t.session_id, "block_index": t.block_index,
            "trial_index": t.trial_index, "is_target": t.is_target,
            "response": t.response, "rt_ms": t.rt_ms, "correct": t.correct,
            "gap_ms": t.gap_ms, "hidden": t.hidden,
        } for t in trials],
        "covariates": [{"day": c.day, "code": c.code, "value": c.value} for c in covs],
        "share_cards": [{
            "slug": c.slug, "index": c.index, "status": c.status, "date": c.date,
            "created_at": c.created_at.isoformat(),
        } for c in cards],
        "ai_events": [{
            "role": e.role, "source": e.source, "ok": e.ok, "problems": e.problems,
            "latency_ms": e.latency_ms, "created_at": e.created_at.isoformat(),
        } for e in events],
        "ab_assignments": [{
            "code": a.code, "arm": a.arm, "gray_pct": a.gray_pct,
            "created_at": a.created_at.isoformat(),
        } for a in assignments],
        "product_events": [{
            "name": pe.name, "props": pe.props, "created_at": pe.created_at.isoformat(),
        } for pe in product_events],
    }


@router.delete("/me")
def delete_me(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """彻底删号：清理全部子表（含 GameScore 榜单、ChallengeRun、StrategySnapshot、ProductEvent）。"""
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    session_ids = [s.id for s in db.scalars(
        select(MeasureSession).where(MeasureSession.user_id == user.id))]
    if session_ids:
        db.execute(delete(TrialRecord).where(TrialRecord.session_id.in_(session_ids)))
        db.execute(delete(ScoreSnapshot).where(ScoreSnapshot.session_id.in_(session_ids)))
        db.execute(delete(MeasureSession).where(MeasureSession.id.in_(session_ids)))
    del_games = db.execute(delete(GameScore).where(GameScore.user_id == user.id)).rowcount or 0
    db.execute(delete(ChallengeRun).where(ChallengeRun.user_id == user.id))
    db.execute(delete(StrategySnapshot).where(StrategySnapshot.user_id == user.id))
    db.execute(delete(ProductEvent).where(ProductEvent.user_id == user.id))
    db.execute(delete(Covariate).where(Covariate.user_id == user.id))
    db.execute(delete(ShareCard).where(ShareCard.user_id == user.id))
    db.execute(delete(AiEvent).where(AiEvent.user_id == user.id))
    db.execute(delete(ExperimentAssignment).where(ExperimentAssignment.user_id == user.id))
    db.execute(delete(PlanDayLog).where(PlanDayLog.user_id == user.id))
    db.execute(delete(TrainingPlan).where(TrainingPlan.user_id == user.id))
    db.execute(delete(UserProfile).where(UserProfile.user_id == user.id))
    db.execute(delete(Setting).where(Setting.user_id == user.id))
    db.delete(user)
    db.commit()
    return {
        "ok": True,
        "deleted_sessions": len(session_ids),
        "deleted_game_scores": int(del_games),
        "note": "云端全部记录与排行榜数据已彻底清除；浏览器本地缓存请一并清掉。",
    }


@router.get("/me/covariates")
def list_cov(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    days: int = 30,
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    tz = svc._tz(user.tz)
    since_day = (date.fromisoformat(svc.local_day(svc.utcnow(), user.tz)) - timedelta(days=max(1, min(days, 90)))).isoformat()
    rows = db.scalars(
        select(Covariate).where(Covariate.user_id == user.id, Covariate.day >= since_day)
        .order_by(Covariate.day)
    ).all()
    return {"days": days, "count": len(rows),
            "items": [{"day": r.day, "code": r.code, "value": r.value} for r in rows],
            "codes": list(COV_CODES)}


@router.post("/me/covariates")
def put_cov(
    body: CovIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(body.anon_key, x_anon_key))
    row = db.scalars(
        select(Covariate).where(Covariate.user_id == user.id, Covariate.day == body.day,
                                Covariate.code == body.code)
    ).first()
    if row is None:
        row = Covariate(user_id=user.id, day=body.day, code=body.code, value=body.value)
        db.add(row)
    else:
        row.value = body.value
    db.commit()
    return {"ok": True, "day": body.day, "code": body.code, "value": row.value}


@router.delete("/me/covariates/{code}")
def del_cov(
    code: str,
    day: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    db.execute(delete(Covariate).where(Covariate.user_id == user.id,
                                       Covariate.day == day, Covariate.code == code))
    db.commit()
    return {"ok": True}


@router.post("/me/consent")
def post_consent(
    body: ExportIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(body.anon_key, x_anon_key))
    if user.consent_at is None:
        user.consent_at = datetime.now(timezone.utc)
        db.commit()
    return {"ok": True, "consent_at": user.consent_at.isoformat()}


@router.put("/me/notify")
def put_notify(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    on: bool = True,
    db: OrmSession = Depends(get_db),
) -> dict:
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    st = _setting(db, user)
    st.notify = on
    db.commit()
    return {"ok": True, "notify": st.notify,
            "note": "只在你主动打开时提醒。"}


@router.get("/me/reports/{kind}")
def report(
    kind: str,
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    days: int = 30,
    db: OrmSession = Depends(get_db),
) -> dict:
    if kind not in ("week", "month"):
        raise HTTPException(status_code=404, detail="没有这种报告")
    user = _user(db, _resolve_key(anon_key, x_anon_key))
    span = 7 if kind == "week" else max(7, min(days, 90))
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=span)
    snaps = db.scalars(
        select(ScoreSnapshot).join(MeasureSession,
                                   MeasureSession.id == ScoreSnapshot.session_id)
        .where(MeasureSession.user_id == user.id,
               MeasureSession.kind == "measure",
               MeasureSession.completed_at.is_not(None),
               ScoreSnapshot.created_at >= since)
        .order_by(ScoreSnapshot.created_at)
    ).all()

    tz = svc._tz(user.tz)
    valid = svc.day_first([s for s in snaps if s.quality != "C"], tz)
    dims_trend = {}
    for code, _label in C.DIMS:
        vals = [s.dims.get(code) for s in valid if s.dims.get(code) is not None]
        dims_trend[code] = {"n": len(vals),
                            "first": vals[0] if vals else None,
                            "last": vals[-1] if vals else None,
                            "delta": (vals[-1] - vals[0]) if len(vals) > 1 else None}

    # 融合 v29 GameScore 主流程：无旧 MeasureSession 时自动聚合游戏记录生成周报/月报
    measured_count = len(snaps)
    valid_days = len(valid)
    invalid_count = len(snaps) - len([s for s in snaps if s.quality != "C"])
    first_idx = valid[0].index if valid else None
    last_idx = valid[-1].index if valid else None
    total_delta = (valid[-1].index - valid[0].index) if len(valid) > 1 else None
    notable = []
    if len(valid) >= 2:
        cur = valid[-1].index
        ts = S.trend_state([s.index for s in valid[:-1]], cur)
        notable.append({"kind": "trend", **ts})

    if not valid:
        g_rows = list(
            db.scalars(
                select(GameScore)
                .where(GameScore.user_id == user.id, GameScore.created_at >= since)
                .order_by(GameScore.created_at.asc())
            ).all()
        )
        if g_rows:
            measured_count = len(g_rows)
            invalid_count = 0
            g_map = {"nback": "wm", "flanker": "ac", "switch": "ac", "breath": "ac", "stroop": "spd", "trail": "spd"}
            day_all: dict[str, list[float]] = {}
            day_dims: dict[str, dict[str, list[float]]] = {c: {} for c, _ in C.DIMS}
            for gr in g_rows:
                d_str = svc.local_day(gr.created_at, user.tz)
                day_all.setdefault(d_str, []).append(float(gr.score))
                dc = g_map.get(gr.game_id)
                if dc:
                    day_dims[dc].setdefault(d_str, []).append(float(gr.score))
            days_sorted = sorted(day_all.keys())
            valid_days = len(days_sorted)
            daily_idx = [int(round(sum(day_all[d]) / len(day_all[d]))) for d in days_sorted]
            first_idx = daily_idx[0]
            last_idx = daily_idx[-1]
            total_delta = (last_idx - first_idx) if len(daily_idx) > 1 else None
            for code, _label in C.DIMS:
                dd = day_dims[code]
                ds = sorted(dd.keys())
                vals = [int(round(sum(dd[d]) / len(dd[d]))) for d in ds]
                dims_trend[code] = {
                    "n": len(vals),
                    "first": vals[0] if vals else None,
                    "last": vals[-1] if vals else None,
                    "delta": (vals[-1] - vals[0]) if len(vals) > 1 else None,
                }
            if len(daily_idx) >= 2:
                ts = S.trend_state(daily_idx[:-1], daily_idx[-1])
                notable.append({"kind": "trend", **ts})

    return {
        "kind": kind,
        "span_days": span,
        "measured_sessions": measured_count,
        "valid_days": valid_days,
        "invalid_sessions": invalid_count,
        "first_index": first_idx,
        "last_index": last_idx,
        "delta": total_delta,
        "dims": dims_trend,
        "notable": notable,
        "mdc": C.MDC,
        "note": "差值小于 4.4 一律按「还没变化」处理；中途断过的会话不计入。",
    }


@router.get("/admin/modules", dependencies=[Depends(require_admin)])
def modules(db: OrmSession = Depends(get_db)) -> dict:
    rows = db.scalars(select(ContentModule)).all()
    if not rows:
        seeds = [("evidence", True, "策略与依据页"), ("ai", True, "AI 核验室"),
                 ("report", True, "周期报告"), ("share", True, "分享卡")]
        for code, on, note in seeds:
            db.add(ContentModule(code=code, on=on, note=note))
        db.commit()
        rows = db.scalars(select(ContentModule)).all()
    return {"items": [{"code": r.code, "on": r.on, "note": r.note} for r in rows]}


@router.post("/admin/modules", dependencies=[Depends(require_admin)])
def set_module(code: str = Query(min_length=2), on: bool = True,
               db: OrmSession = Depends(get_db)) -> dict:
    row = db.get(ContentModule, code)
    if row is None:
        row = ContentModule(code=code, on=on, note="")
        db.add(row)
    else:
        row.on = on
    db.commit()
    return {"ok": True, "code": row.code, "on": row.on}
