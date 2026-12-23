# -*- coding: utf-8 -*-
"""回神 Resnap API。

只做三件事：把序列发出去、把试次收回来、把分数算出来。
分数计算与序列生成全部在 packages/core 里，后端只是搬运与持久化。
"""
from __future__ import annotations

import hmac
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

import core.constants as C
import core.scoring as S

from . import services as svc
from .admin_auth import ensure_token, require_admin
from .db import get_db, init_db
from .routers import evidence as evidence_router
from .routers import share as share_router
from .routers import ai as ai_router
from .routers import ab as ab_router
from .routers import auth as auth_router
from .routers import me as me_router
from .routers import games as games_router
from .routers import insights as insights_router
from .routers import pk as pk_router
from .routers import plan as plan_router
from . import auth_core as ac
from .db import SessionLocal
from .models import AiEvent, GameScore, IdempotencyRecord, MeasureSession, ProductEvent, ScoreSnapshot, User
from .schemas import (AnonAuth, DimScore, Health, SessionIn, SessionOut, SettleOut,
                      TrialAck, TrialsIn, TrendOut, TrendPoint, UserOut)
from .settings import API_VERSION, APP_ENV, CORS_ORIGINS, validate_runtime_config


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_runtime_config()
    init_db()
    ensure_token()
    yield


class _SessionIdentityMiddleware:
    """已登录会话强制覆盖 X-Anon-Key 为认证账号身份，并将浏览器原游客键透传到 X-Guest-Anon-Key。"""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            headers = list(scope.get("headers") or [])
            token = None
            raw_anon = None
            for k, v in headers:
                kl = k.lower()
                if kl == b"cookie":
                    for part in v.decode("latin-1").split(";"):
                        part = part.strip()
                        if part.startswith(f"{ac.SESSION_COOKIE_NAME}="):
                            token = part.split("=", 1)[1].strip()
                            break
                elif kl == b"authorization" and not token:
                    val = v.decode("latin-1").strip()
                    if val.lower().startswith("bearer "):
                        token = val[7:].strip()
                elif kl == b"x-anon-key":
                    raw_anon = v.decode("latin-1").strip()

            if token:
                db = SessionLocal()
                try:
                    auth_user = ac.get_session_user(db, token)
                finally:
                    db.close()
                if auth_user is not None:
                    new_headers = [(k, v) for k, v in headers if k.lower() not in (b"x-anon-key", b"x-guest-anon-key")]
                    new_headers.append((b"x-anon-key", auth_user.anon_key.encode("latin-1")))
                    if raw_anon and raw_anon != auth_user.anon_key:
                        new_headers.append((b"x-guest-anon-key", raw_anon.encode("latin-1")))
                    scope = dict(scope)
                    scope["headers"] = new_headers
        await self.inner(scope, receive, send)


app = FastAPI(title="Resnap API", version=API_VERSION, lifespan=lifespan)
app.include_router(auth_router.router)
app.include_router(evidence_router.router)
app.include_router(share_router.router)
app.include_router(ai_router.router)
app.include_router(ab_router.router)
app.include_router(me_router.router)
app.include_router(games_router.router)
app.include_router(insights_router.router)
app.include_router(pk_router.router)
app.include_router(plan_router.router)
app.add_middleware(_SessionIdentityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------- health / user
@app.get("/health", response_model=Health)
def health(db: OrmSession = Depends(get_db)) -> Health:
    db_ok = "ok"
    counts: dict[str, int] = {}
    try:
        db.execute(select(User.id).limit(1))
        rows = db.execute(select(AiEvent.source, func.count()).group_by(AiEvent.source)).all()
        counts = {str(src or "unknown"): int(n) for src, n in rows}
    except Exception:  # noqa: BLE001
        db_ok = "down"
    attempted = counts.get("model", 0) + counts.get("blocked", 0) + counts.get("failed", 0)
    bad = counts.get("blocked", 0) + counts.get("failed", 0)
    rate = round(bad / attempted, 4) if attempted else None
    ai = {
        "attempted": attempted,
        "blocked": bad,
        "failed": counts.get("failed", 0),
        "no_model": counts.get("no_model", 0),
        "rule": counts.get("rule", 0),
        "rule_suspect": counts.get("rule_suspect", 0),
        "failure_rate": rate,
        "red_line": 0.01,
        "min_sample": 20,
        "over_red_line": bool(rate is not None and rate > 0.01 and attempted >= 20),
    }
    return Health(ok=db_ok == "ok", version=API_VERSION, env=APP_ENV, db=db_ok,
                  calc_version=C.CALC_VERSION, spec_versions=dict(C.SPEC_VERSIONS),
                  no_model=counts.get("no_model", 0), ai=ai)


@app.post("/auth/anon", response_model=UserOut)
def auth_anon(body: AnonAuth, db: OrmSession = Depends(get_db)) -> UserOut:
    user = svc.ensure_user(db, body.anon_key, body.tz)
    return UserOut(user_id=user.id, consent_at=user.consent_at)


def _user(db: OrmSession, anon_key: str | None) -> User:
    if not anon_key:
        raise HTTPException(status_code=400, detail="anon_key_required")
    return svc.ensure_user(db, anon_key)


# ------------------------------------------------------------------- sessions
@app.post("/sessions", response_model=SessionOut, status_code=201)
def create_session(body: SessionIn,
                   x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
                   db: OrmSession = Depends(get_db)) -> SessionOut:
    if body.fast and APP_ENV == "prod":
        raise HTTPException(status_code=400, detail="fast_not_allowed_in_prod")
    if idempotency_key:
        cached = db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.key == idempotency_key[:128],
            IdempotencyRecord.method == "POST",
            IdempotencyRecord.path == "/sessions",
        ))
        if cached is not None:
            return SessionOut(**cached.body)
    user = _user(db, x_anon_key or body.anon_key)
    sess, seq = svc.create_session(db, user, body.mod, body.fast, body.kind)
    out = SessionOut(
        session_id=sess.id, mod=sess.mod, kind=sess.kind, seed=sess.seed, sequence=seq,
        sequence_hash=sess.sequence_hash,
        spec_version=str(C.SPEC_VERSIONS.get(sess.mod, C.CALC_VERSION)),
        fast=sess.fast, expires_at=sess.expires_at,
    )
    if idempotency_key:
        try:
            db.add(IdempotencyRecord(
                key=idempotency_key[:128], method="POST", path="/sessions",
                status_code=201, body=out.model_dump(mode="json"),
            ))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    return out


def _get_session(db: OrmSession, session_id: str) -> MeasureSession:
    sess = db.get(MeasureSession, session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="session_not_found")
    return sess


def _given_key(anon_key: str | None, x_anon_key: str | None) -> str:
    """认证中间件覆写的 X-Anon-Key 优先级必须高于 Query/Body anon_key，防止越权绕过。"""
    return (x_anon_key or anon_key or "").strip()


def _authorize_session(db: OrmSession, sess: MeasureSession, given_key: str) -> None:
    """最小归属校验：请求带的匿名 key 必须等于会话所属用户的 anon_key。

    顺序固定为「先 404 后 401/403」：会话 id 不存在时不泄露存在性；
    会话存在但缺 key → 401，key 不匹配 → 403。
    """
    if not given_key:
        raise HTTPException(status_code=401, detail="anon_key_required")
    owner = db.get(User, sess.user_id)
    if owner is None or not hmac.compare_digest(given_key.encode("utf-8"),
                                                 owner.anon_key.encode("utf-8")):
        raise HTTPException(status_code=403, detail="session_forbidden")


@app.get("/sessions/{session_id}", response_model=SessionOut)
def read_session(session_id: str,
                 anon_key: str | None = Query(default=None, max_length=64),
                 x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
                 db: OrmSession = Depends(get_db)) -> SessionOut:
    sess = _get_session(db, session_id)
    _authorize_session(db, sess, _given_key(anon_key, x_anon_key))
    _, seq = _resequence(sess)
    return SessionOut(
        session_id=sess.id, mod=sess.mod, kind=sess.kind, seed=sess.seed, sequence=seq,
        sequence_hash=sess.sequence_hash,
        spec_version=str(C.SPEC_VERSIONS.get(sess.mod, C.CALC_VERSION)),
        fast=sess.fast, expires_at=sess.expires_at,
        received_trials=len(sess.trials),
    )


def _resequence(sess: MeasureSession):
    """用同样的 seed 复算序列——服务端不存序列本体，只存 seed + hash。"""
    from .services import build_params  # 局部导入，避免循环

    import core.prng as P

    seq, h = P.build_sequence(sess.mod, sess.seed, **build_params(sess.mod, sess.fast, sess.kind))
    if h != sess.sequence_hash:  # 序列算法变了才会发生
        raise HTTPException(status_code=409, detail="sequence_hash_mismatch")
    return sess, P.public_sequence(sess.mod, seq)


@app.post("/sessions/{session_id}/trials", response_model=TrialAck)
def post_trials(session_id: str, body: TrialsIn,
                anon_key: str | None = Query(default=None, max_length=64),
                x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
                db: OrmSession = Depends(get_db)) -> TrialAck:
    sess = _get_session(db, session_id)
    _authorize_session(db, sess, _given_key(anon_key or body.anon_key, x_anon_key))
    try:
        accepted, dup, total = svc.ingest_trials(db, sess, body.trials)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TrialAck(received=len(body.trials), accepted=accepted,
                    duplicated=dup, total=total)


@app.post("/sessions/{session_id}/complete", response_model=SettleOut)
def complete(session_id: str,
             anon_key: str | None = Query(default=None, max_length=64),
             x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
             db: OrmSession = Depends(get_db)) -> SettleOut:
    sess = _get_session(db, session_id)
    _authorize_session(db, sess, _given_key(anon_key, x_anon_key))
    try:
        snap = svc.settle_session(db, sess)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _settle_out(db, sess, snap)


@app.post("/sessions/{session_id}/abandon", response_model=SettleOut)
def abandon(session_id: str,
            anon_key: str | None = Query(default=None, max_length=64),
            x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
            db: OrmSession = Depends(get_db)) -> SettleOut:
    sess = _get_session(db, session_id)
    _authorize_session(db, sess, _given_key(anon_key, x_anon_key))
    try:
        snap = svc.settle_session(db, sess, aborted=True)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _settle_out(db, sess, snap)


def _settle_out(db: OrmSession, sess: MeasureSession, own_snap: ScoreSnapshot) -> SettleOut:
    """结算响应：测量会话统一按「当天第一次有效」展示（与 /me/today、/ai、trend 同源）。

    - 当天第一次有效会话：index 就是它自己；
    - 当天第二次及以后：index/status/dims 取当天第一次，另给 no/prev_index/prev_date/delta，
      结算页因此和主页、趋势一致（不会出现 83 vs 61）；
    - C 级 / 中途放弃：保留这次自己的 C 结果；prev 仍取该日之前最近的有效日；
    - 训练会话：不参与「一天一次」的测量口径，直接返回自己的结果，prev/no 为空。
    """
    snap = own_snap
    prev = None
    prev_day = None
    no = None
    user = db.get(User, sess.user_id)
    if user is not None and sess.kind == "measure":
        ctx = svc.day_context(db, user, own_snap.created_at)
        prev = ctx["prev"]
        prev_day = ctx["prev_day"]
        if not sess.aborted and own_snap.quality != "C" and ctx["snap"] is not None:
            snap = ctx["snap"]
            no = ctx["no"]
    dims = [
        DimScore(code=code, label=label, score=snap.dims.get(code),
                 word=S.dim_word(code, snap.dims.get(code)))
        for code, label in C.DIMS
    ]
    delta = None
    if not sess.aborted and snap.quality != "C" and prev is not None and snap.index is not None:
        delta = snap.index - prev.index
    return SettleOut(session_id=sess.id, index=snap.index, dp=snap.dp,
                     status=snap.status, quality=snap.quality, dims=dims,
                     calc_ver=snap.calc_ver,
                     completed_at=sess.completed_at or own_snap.created_at,
                     prev_index=prev.index if prev is not None else None,
                     prev_date=prev_day,
                     delta=delta,
                     no=no)


@app.get("/me/today")
def my_today(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """今天屏只读查询：融合正式测量与游戏成绩，用户不存在时返回空态，禁止 GET 隐式建库。"""
    key = (x_anon_key or anon_key or "").strip()
    if len(key) < 8:
        raise HTTPException(status_code=422, detail="anon_key_required")
    user = db.scalar(select(User).where(User.anon_key == key))
    if user is None:
        return {
            "index": None, "status": None,
            "dims": {"wm": None, "ac": None, "spd": None, "flex": None, "mem": None},
            "quality": None, "week": [], "week_count": 0, "lastSessionAt": None,
            "plan": {"task": "nback", "minutes": 3, "label": "先做短的"},
            "demo": False,
        }
    last = svc.today_point(db, user)
    snaps = svc.recent_points(db, user.id, 7)
    week = [s.index for s in snaps]
    if last is not None:
        return {
            "index": last.index,
            "status": last.status,
            "dims": last.dims,
            "quality": last.quality,
            "week": week,
            "week_count": len(week),
            "lastSessionAt": last.created_at.isoformat(),
            "plan": {"task": "nback", "minutes": 3, "label": "再冲一次三关"},
            "demo": False,
        }
    # 融合 GameScore：任意玩一局游戏立即与 /me/trend、/games/profile 同源
    g_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
            .limit(24)
        ).all()
    )
    if g_rows:
        g_map = {"nback": "wm", "flanker": "ac", "switch": "ac", "breath": "ac", "stroop": "spd", "trail": "spd"}
        dim_vals: dict[str, list[float]] = {"wm": [], "ac": [], "spd": []}
        day_buckets: dict[str, list[float]] = {}
        for g in g_rows:
            dcode = g_map.get(g.game_id)
            if dcode:
                dim_vals[dcode].append(float(g.score))
            day_buckets.setdefault(svc.local_day(g.created_at, user.tz), []).append(float(g.score))
        idx = round(sum(float(r.score) for r in g_rows[:6]) / min(6, len(g_rows)), 1)
        g_week = [round(sum(vs) / len(vs), 1) for _, vs in sorted(day_buckets.items())[-7:]]
        return {
            "index": idx,
            "status": S.status_word(idx),
            "dims": {
                "wm": round(sum(dim_vals["wm"][:3]) / len(dim_vals["wm"][:3]), 1) if dim_vals["wm"] else None,
                "ac": round(sum(dim_vals["ac"][:3]) / len(dim_vals["ac"][:3]), 1) if dim_vals["ac"] else None,
                "spd": round(sum(dim_vals["spd"][:3]) / len(dim_vals["spd"][:3]), 1) if dim_vals["spd"] else None,
                "flex": None,
                "mem": None,
            },
            "quality": "A",
            "week": g_week,
            "week_count": len(g_week),
            "lastSessionAt": g_rows[0].created_at.isoformat(),
            "plan": {"task": "nback", "minutes": 3, "label": "再冲一次三关"},
            "demo": False,
        }
    return {
        "index": None,
        "status": None,
        "dims": {"wm": None, "ac": None, "spd": None, "flex": None, "mem": None},
        "quality": None,
        "week": week,
        "week_count": len(week),
        "lastSessionAt": None,
        "plan": {"task": "nback", "minutes": 3, "label": "先做短的"},
        "demo": False,
    }


@app.get("/sessions/{session_id}/result", response_model=SettleOut)
def session_result(session_id: str,
                   anon_key: str | None = Query(default=None, max_length=64),
                   x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
                   db: OrmSession = Depends(get_db)) -> SettleOut:
    """按会话 id 取结算（深链 /result/:id 用）。未结算返回 404；必须带会话 owner 的 key。"""
    sess = _get_session(db, session_id)
    _authorize_session(db, sess, _given_key(anon_key, x_anon_key))
    if sess.score is None:
        raise HTTPException(status_code=404, detail="not_settled")
    return _settle_out(db, sess, sess.score)


# ---------------------------------------------------------------------- trend
@app.get("/me/trend", response_model=TrendOut)
def trend(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    range: int | None = Query(default=None, ge=1, le=90),
    days: int | None = Query(default=None, ge=1, le=90),
    db: OrmSession = Depends(get_db),
) -> TrendOut:
    """趋势点：最近 range 个自然日（含今天；前端发 range=30），一天一个点。"""
    key = (x_anon_key or anon_key or "").strip()
    if len(key) < 8:
        raise HTTPException(status_code=422, detail="anon_key_required")
    window = range if range is not None else (days if days is not None else 30)
    user = db.scalar(select(User).where(User.anon_key == key))
    if user is None:
        return TrendOut(range=window, points=[], delta=None, state="first")
    snaps = svc.recent_points(db, user.id, window)
    by_day: dict[str, TrendPoint] = {
        svc.local_day(s.created_at, user.tz): TrendPoint(
            date=svc.local_day(s.created_at, user.tz),
            index=s.index,
            quality=s.quality,
            status=s.status,
        )
        for s in snaps
    }
    # 融合全量 GameScore：任意玩一局游戏立即点亮 30 天趋势曲线
    game_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
            .limit(window * 6)
        ).all()
    )
    g_buckets: dict[str, list[float]] = {}
    for g in game_rows:
        d = svc.local_day(g.created_at, user.tz)
        if d not in by_day:
            g_buckets.setdefault(d, []).append(float(g.score))
    for d, vals in g_buckets.items():
        avg_s = int(round(sum(vals) / len(vals)))
        by_day[d] = TrendPoint(date=d, index=avg_s, quality="A", status=S.status_word(avg_s))

    points = [by_day[d] for d in sorted(by_day.keys())[-window:]]
    values = [p.index for p in points]
    state = S.trend_state(values[:-1], values[-1]) if values else {"delta": None, "verdict": "first"}
    return TrendOut(range=window, points=points, delta=state.get("delta"),
                    state=str(state.get("verdict")))


@app.post("/events", status_code=202)
def post_event(
    body: dict,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """轻量匿名行为事件上报（零 PII），供产品漏斗与 A/B 统计使用。"""
    name = str(body.get("name") or "").strip()[:64]
    if not name:
        raise HTTPException(status_code=400, detail="event_name_required")
    anon = str(x_anon_key or body.get("anon_key") or "").strip()
    user = db.scalar(select(User).where(User.anon_key == anon)) if len(anon) >= 8 else None
    props = body.get("props") if isinstance(body.get("props"), dict) else {}
    db.add(ProductEvent(user_id=user.id if user else None, name=name, props=props))
    db.commit()
    return {"ok": True}


@app.get("/admin/funnel", dependencies=[Depends(require_admin)])
def admin_funnel(db: OrmSession = Depends(get_db)) -> dict:
    """匿名核心漏斗计数（运维专用）。"""
    rows = db.execute(select(ProductEvent.name, func.count(ProductEvent.id))
                      .group_by(ProductEvent.name)).all()
    return {"counts": {str(n): int(c) for n, c in rows}}