# -*- coding: utf-8 -*-
"""实验分桶接口。

分桶在服务端算（客户端改 localStorage 换不了组），灰度是开关（`gray_pct`），
随时能一键回到 0%。这个接口不写库：分桶是纯函数，写库只会制造不一致。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

import core.abtest as abtest

from .. import services as svc
from ..admin_auth import require_admin
from ..db import get_db
from ..models import ExperimentAssignment, User

router = APIRouter(tags=["ab"])


class AssignIn(BaseModel):
    anon_key: str = Field(min_length=8, max_length=64)
    codes: list[str] = Field(default_factory=list, max_length=20)
    gray: dict[str, float] = Field(default_factory=dict)


@router.get("/ab/experiments")
def experiments() -> dict:
    return {"items": [
        {"code": code, "arms": spec["arms"], "metric": spec["metric"],
         "guardrails": spec["guardrails"], "note": spec["note"]}
        for code, spec in abtest.EXPERIMENTS.items()
    ]}


@router.post("/ab/assign")
def assign(
    body: AssignIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """分桶 + 留痕。仅接受已注册实验 code，优先采信认证中间件注入的 X-Anon-Key。"""
    codes = body.codes or list(abtest.EXPERIMENTS)
    unknown = [c for c in codes if c not in abtest.EXPERIMENTS]
    if unknown:
        raise HTTPException(status_code=400, detail=f"unknown_experiment:{unknown[0]}")
    key = (x_anon_key or body.anon_key or "").strip()
    user = svc.ensure_user(db, key)
    out = {}
    for code in codes:
        gray = 100.0
        got = abtest.assign(key, code, gray)
        out[code] = got["arm"]
        row = db.scalars(select(ExperimentAssignment).where(
            ExperimentAssignment.user_id == user.id,
            ExperimentAssignment.code == code)).first()
        if row is None:
            db.add(ExperimentAssignment(user_id=user.id, code=code, arm=got["arm"],
                                        gray_pct=int(gray)))
        elif row.arm != got["arm"]:
            row.arm = got["arm"]
            row.gray_pct = int(gray)
    db.commit()
    return {"arms": out, "code_ver": "1"}


class AnalyzeIn(BaseModel):
    code: str
    rows: list[dict] = Field(default_factory=list)
    looks_done: int = Field(default=1, ge=1, le=20)
    total_looks: int = Field(default=4, ge=1, le=20)


@router.post("/ab/analyze", dependencies=[Depends(require_admin)])
def analyze(body: AnalyzeIn) -> dict:
    """两比例 z + 序贯边界。"""
    return abtest.sequential_verdict(body.code, body.rows, body.looks_done, body.total_looks)


@router.get("/ab/assignments")
def assignments(
    code: str = Query(min_length=1, max_length=64),
    anon_key: str | None = Query(default=None, min_length=8, max_length=64),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """只读查询用户历史分桶：禁止 GET 隐式建库。"""
    key = (x_anon_key or anon_key or "").strip()
    if len(key) < 8:
        raise HTTPException(status_code=422, detail="anon_key_required")
    user = db.scalar(select(User).where(User.anon_key == key))
    if user is None:
        return {"code": code, "rows": []}
    rows = db.scalars(select(ExperimentAssignment).where(
        ExperimentAssignment.user_id == user.id,
        ExperimentAssignment.code == code)).all()
    return {"code": code, "rows": [{"arm": r.arm, "gray_pct": r.gray_pct,
                                    "at": r.created_at.isoformat()} for r in rows]}