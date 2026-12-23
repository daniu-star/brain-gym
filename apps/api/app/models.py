# -*- coding: utf-8 -*-
"""数据表：用户 / 会话 / 试次 / 结算快照 / 游戏成绩 / 三关战报 / 策略快照。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String,
                        UniqueConstraint, Index)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    """统一 naive UTC，确保 SQLite 与 PostgreSQL 16 DateTime 列行为一致。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "user"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    anon_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    nickname: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    tz: Mapped[str] = mapped_column(String(64), default="Asia/Shanghai")
    account_type: Mapped[str] = mapped_column(String(16), default="guest", index=True)
    username: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), unique=True, index=True, nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AuthSession(Base):
    """服务端会话表：HttpOnly Cookie 凭据映射，退出或改密即刻吊销。"""
    __tablename__ = "auth_session"
    __table_args__ = (Index("ix_auth_session_user", "user_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_agent: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class EmailOtp(Base):
    """邮箱 6 位验证码表：支持注册验证、免密登录、密码重置。"""
    __tablename__ = "email_otp"
    __table_args__ = (Index("ix_email_otp_lookup", "email", "purpose", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(120), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class AuthAttempt(Base):
    """登录与验证码频率风控表：防暴力破解与邮箱轰炸。"""
    __tablename__ = "auth_attempt"
    __table_args__ = (Index("ix_auth_attempt_scope", "scope_key", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope_key: Mapped[str] = mapped_column(String(128))
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MeasureSession(Base):
    __tablename__ = "session"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    mod: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(8), default="measure")
    seed: Mapped[int] = mapped_column(BigInteger)
    sequence_hash: Mapped[str] = mapped_column(String(64))
    spec_versions: Mapped[dict] = mapped_column(JSON, default=dict)
    fast: Mapped[bool] = mapped_column(Boolean, default=False)
    aborted: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    trials: Mapped[list["TrialRecord"]] = relationship(back_populates="session",
                                                      cascade="all, delete-orphan")
    score: Mapped["ScoreSnapshot | None"] = relationship(back_populates="session",
                                                         uselist=False,
                                                         cascade="all, delete-orphan")


class TrialRecord(Base):
    __tablename__ = "trial_record"
    __table_args__ = (
        UniqueConstraint("session_id", "block_index", "trial_index", name="uq_trial"),
        Index("ix_trial_session", "session_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    block_index: Mapped[int] = mapped_column(Integer)
    trial_index: Mapped[int] = mapped_column(Integer)
    is_target: Mapped[bool] = mapped_column(Boolean)
    response: Mapped[bool] = mapped_column(Boolean)
    rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    correct: Mapped[bool] = mapped_column(Boolean)
    gap_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    session: Mapped[MeasureSession] = relationship(back_populates="trials")


class ScoreSnapshot(Base):
    __tablename__ = "score_snapshot"
    __table_args__ = (
        Index("ix_score_session", "session_id"),
        UniqueConstraint("session_id", "calc_ver", name="uq_score_session_ver"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    index: Mapped[int] = mapped_column(Integer)
    dp: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(8))
    quality: Mapped[str] = mapped_column(String(2))
    dims: Mapped[dict] = mapped_column(JSON, default=dict)
    calc_ver: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    session: Mapped[MeasureSession] = relationship(back_populates="score")


class ShareCard(Base):
    __tablename__ = "share_card"
    __table_args__ = (Index("ix_share_user", "user_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"))
    index: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(8))
    date: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    __tablename__ = "setting"

    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"),
                                         primary_key=True)
    notify: Mapped[bool] = mapped_column(Boolean, default=False)
    intake: Mapped[dict] = mapped_column(JSON, default=dict)
    ai: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Covariate(Base):
    __tablename__ = "covariate"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    day: Mapped[str] = mapped_column(String(10))
    code: Mapped[str] = mapped_column(String(16))
    value: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("user_id", "day", "code", name="uq_cov_day"),)


class ContentModule(Base):
    __tablename__ = "content_module"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    on: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class AiEvent(Base):
    __tablename__ = "ai_event"
    __table_args__ = (Index("ix_ai_event_created", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    problems: Mapped[list] = mapped_column(JSON, default=list)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ExperimentAssignment(Base):
    __tablename__ = "experiment_assignment"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_exp_user_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(32))
    arm: Mapped[str] = mapped_column(String(32))
    gray_pct: Mapped[int] = mapped_column(Integer, default=100)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_record"
    __table_args__ = (UniqueConstraint("key", "method", "path", name="uq_idem_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), index=True)
    method: Mapped[str] = mapped_column(String(16))
    path: Mapped[str] = mapped_column(String(200))
    status_code: Mapped[int] = mapped_column(Integer)
    body: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ProductEvent(Base):
    __tablename__ = "product_event"
    __table_args__ = (Index("ix_event_name_created", "name", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"),
                                                index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    props: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GameScore(Base):
    """统一游戏成绩记录表：支持服务端验算、难度分层常模、冲突/切换代价诊断与榜单。"""
    __tablename__ = "game_score"
    __table_args__ = (
        Index("ix_gscore_user_game", "user_id", "game_id"),
        Index("ix_gscore_game_score", "game_id", "score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    game_id: Mapped[str] = mapped_column(String(16), index=True)
    difficulty: Mapped[str] = mapped_column(String(12), default="easy")
    score: Mapped[float] = mapped_column(Float)
    accuracy: Mapped[float] = mapped_column(Float, default=1.0)
    avg_rt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_combo: Mapped[int] = mapped_column(Integer, default=0)
    duration_sec: Mapped[int] = mapped_column(Integer, default=60)
    percentile: Mapped[float] = mapped_column(Float, default=50.0)
    is_pb: Mapped[bool] = mapped_column(Boolean, default=False)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class ChallengeRun(Base):
    """每日三关连闯战报持久化表：刷新或换机不丢综合战报。"""
    __tablename__ = "challenge_run"
    __table_args__ = (Index("ix_chal_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    difficulty: Mapped[str] = mapped_column(String(12), default="normal")
    avg_score: Mapped[float] = mapped_column(Float)
    tier_name: Mapped[str] = mapped_column(String(16), default="初醒")
    percentile: Mapped[float] = mapped_column(Float, default=50.0)
    stages_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StrategySnapshot(Base):
    """每日个性化策略历史快照表：支持历史复盘与完整数据导出。"""
    __tablename__ = "strategy_snapshot"
    __table_args__ = (
        UniqueConstraint("user_id", "day", name="uq_strategy_user_day"),
        Index("ix_strategy_user_day", "user_id", "day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    day: Mapped[str] = mapped_column(String(10))
    index: Mapped[float | None] = mapped_column(Float, nullable=True)
    weak_code: Mapped[str] = mapped_column(String(16), default="wm")
    headline: Mapped[str] = mapped_column(String(160), default="")
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PkChallenge(Base):
    """1v1 擂台挑战房间：好友扫码打开 /#/challenge?pk={slug} 锁定同难度比拼。"""
    __tablename__ = "pk_challenge"
    __table_args__ = (Index("ix_pk_creator_created", "creator_user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    creator_user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"))
    creator_name: Mapped[str] = mapped_column(String(32), default="脑力玩家")
    difficulty: Mapped[str] = mapped_column(String(12), default="normal")
    avg_score: Mapped[float] = mapped_column(Float)
    tier_name: Mapped[str] = mapped_column(String(16), default="锐焦")
    stages_json: Mapped[list] = mapped_column(JSON, default=list)
    plays_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PkRoom(Base):
    """实时 1v1 分屏擂台房间：双方同 seed 同题竞速，轮询实时互见进度。"""
    __tablename__ = "pk_room"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    game_id: Mapped[str] = mapped_column(String(16), default="flanker")
    total_trials: Mapped[int] = mapped_column(Integer, default=12)
    seed: Mapped[int] = mapped_column(BigInteger, default=42)
    status: Mapped[str] = mapped_column(String(16), default="waiting")
    countdown_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    host_key: Mapped[str] = mapped_column(String(64), default="")
    host_name: Mapped[str] = mapped_column(String(32), default="房主")
    host_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    host_progress: Mapped[int] = mapped_column(Integer, default=0)
    host_score: Mapped[float] = mapped_column(Float, default=0.0)
    host_combo: Mapped[int] = mapped_column(Integer, default=0)
    host_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    host_done: Mapped[bool] = mapped_column(Boolean, default=False)

    guest_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    guest_name: Mapped[str | None] = mapped_column(String(32), nullable=True)
    guest_ready: Mapped[bool] = mapped_column(Boolean, default=False)
    guest_progress: Mapped[int] = mapped_column(Integer, default=0)
    guest_score: Mapped[float] = mapped_column(Float, default=0.0)
    guest_combo: Mapped[int] = mapped_column(Integer, default=0)
    guest_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    guest_done: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class UserProfile(Base):
    """用户特征画像表：支撑分龄常模、可实操健脑推荐与 Keep 式长期方案定制。"""
    __tablename__ = "user_profile"

    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=True)
    age_group: Mapped[str] = mapped_column(String(16), default="26_35")
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str] = mapped_column(String(16), default="prefer_not")
    role_scene: Mapped[str] = mapped_column(String(24), default="office")
    primary_goal: Mapped[str] = mapped_column(String(24), default="focus")
    daily_minutes: Mapped[int] = mapped_column(Integer, default=6)
    weekly_days: Mapped[int] = mapped_column(Integer, default=5)
    pain_points_json: Mapped[list] = mapped_column(JSON, default=list)
    elder_ui: Mapped[bool] = mapped_column(Boolean, default=False)
    cycle_care: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class TrainingPlan(Base):
    """Keep 式多周渐进健脑方案表（支持 14 / 28 / 56 天周期与预期提升轨）。"""
    __tablename__ = "training_plan"
    __table_args__ = (Index("ix_tplan_user_status", "user_id", "status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="active")
    title: Mapped[str] = mapped_column(String(120), default="28 天专属健脑方案")
    goal: Mapped[str] = mapped_column(String(24), default="focus")
    duration_days: Mapped[int] = mapped_column(Integer, default=28)
    weekly_days: Mapped[int] = mapped_column(Integer, default=5)
    daily_minutes: Mapped[int] = mapped_column(Integer, default=6)
    start_date: Mapped[str] = mapped_column(String(10))
    baseline_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_dims_json: Mapped[dict] = mapped_column(JSON, default=dict)
    projection_json: Mapped[dict] = mapped_column(JSON, default=dict)
    phases_json: Mapped[list] = mapped_column(JSON, default=list)
    schedule_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class PlanDayLog(Base):
    """长期方案每日执行打卡与动态调课日志。"""
    __tablename__ = "plan_day_log"
    __table_args__ = (
        UniqueConstraint("plan_id", "day_index", name="uq_plan_day_idx"),
        Index("ix_plog_user_plan", "user_id", "plan_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("training_plan.id", ondelete="CASCADE"))
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id", ondelete="CASCADE"))
    day_index: Mapped[int] = mapped_column(Integer)
    plan_date: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    completed_games_json: Mapped[list] = mapped_column(JSON, default=list)
    offline_habit_done: Mapped[bool] = mapped_column(Boolean, default=False)
    day_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    adapt_reason: Mapped[str | None] = mapped_column(String(180), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
