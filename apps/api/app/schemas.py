# -*- coding: utf-8 -*-
"""请求/响应模型。字段命名与 PRD §8.4 的 26 接口一致。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Health(BaseModel):
    ok: bool
    version: str
    env: str
    db: str
    calc_version: str
    spec_versions: dict[str, str]
    # 红线口径：no_model 是「没有 BYOK 入口」的样本数（不进 attempted 分母，但必须可见，
    # 否则 attempted 恒 0 会让失败率永远显示 100% 的假绿）。
    no_model: int = 0
    ai: dict = Field(default_factory=dict)


class AnonAuth(BaseModel):
    anon_key: str = Field(min_length=8, max_length=64)
    tz: str = "Asia/Shanghai"


class UserOut(BaseModel):
    user_id: str
    consent_at: datetime | None = None


class SessionIn(BaseModel):
    mod: str = Field(pattern="^(nback|flanker|switch)$")
    kind: str = Field(default="measure", pattern="^(measure|train)$")
    anon_key: str | None = None
    fast: bool = False          # ?fast=1 的等价物：12 试次冒烟闭环


class TrialIn(BaseModel):
    block_index: int = Field(ge=0, le=7)
    trial_index: int = Field(ge=0, le=127)
    is_target: bool = False
    response: bool = False
    rt_ms: float | None = Field(default=None, ge=0, le=60000)
    gap_ms: float | None = Field(default=None, ge=0, le=600000)
    hidden: bool = False
    # 多任务扩展字段（Flanker / Switch）
    pressed_key: str | None = Field(default=None, max_length=16)
    congruent: bool | None = None
    direction: int | None = None
    rule: str | None = Field(default=None, max_length=16)
    switched: bool | None = None


class TrialsIn(BaseModel):
    trials: list[TrialIn] = Field(min_length=1, max_length=512)
    # 兼容把匿名 key 放在 body 里的调用方；query/header 也可以（见 main.py）。
    anon_key: str | None = Field(default=None, max_length=64)


class SessionOut(BaseModel):
    session_id: str
    mod: str
    kind: str = "measure"
    seed: int
    sequence: list
    sequence_hash: str
    spec_version: str
    fast: bool
    expires_at: datetime | None
    received_trials: int = 0


class TrialAck(BaseModel):
    received: int
    accepted: int
    duplicated: int
    total: int


class DimScore(BaseModel):
    code: str
    label: str
    score: int | None
    word: str | None


class SettleOut(BaseModel):
    session_id: str
    index: int
    dp: float
    status: str
    quality: str
    dims: list[DimScore]
    calc_ver: str
    completed_at: datetime
    # 「一天只取第一次」：同一天第二次结算时，index/status/dims 是当天第一次的；
    # 下面四个字段让结算页能显示「上次 · M 月 D 日」与真实差值。
    prev_index: int | None = None
    prev_date: str | None = None
    delta: int | None = None
    no: int | None = None


class TrendPoint(BaseModel):
    date: str
    index: int
    quality: str
    status: str


class TrendOut(BaseModel):
    range: int
    points: list[TrendPoint]
    delta: int | None
    state: str


class ShareCardIn(BaseModel):
    anon_key: str = Field(min_length=8, max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    # 兼容旧客户端字段（服务端严格忽略，一律从真实有效测量快照读取，禁止客户端伪造）
    index: int | None = Field(default=None, ge=0, le=100)
    status: str | None = Field(default=None, max_length=16)
    date: str | None = Field(default=None, max_length=16)


class ShareCardOut(BaseModel):
    slug: str
    url: str


class ShareCardView(BaseModel):
    index: int
    status: str
    date: str
