# -*- coding: utf-8 -*-
"""1v1 擂台挑战卡与二维码接口（纯 Python segno 生成 ISO 标准 SVG 二维码，零第三方外调）。"""
from __future__ import annotations

import io
import random
import secrets
import urllib.parse
from datetime import datetime, timedelta, timezone

import segno
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import PkChallenge, PkRoom, User, utcnow
from .games import DIFFICULTY_CAPS, _display_name, calc_brain_tier

router = APIRouter(tags=["pk"])


class PkStageIn(BaseModel):
    game_id: str = Field(max_length=16)
    game_name: str = Field(max_length=24)
    score: float = Field(ge=0.0, le=100.0)
    accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    max_combo: int = Field(default=0, ge=0, le=200)


class PkCreateIn(BaseModel):
    anon_key: str | None = Field(default=None, max_length=64)
    difficulty: str = Field(default="normal", pattern=r"^(easy|normal|hard)$")
    avg_score: float = Field(ge=0.0, le=100.0)
    tier_name: str | None = Field(default=None, max_length=16)
    stages: list[PkStageIn] = Field(min_length=1, max_length=6)


class PkAcceptIn(BaseModel):
    anon_key: str | None = Field(default=None, max_length=64)
    avg_score: float = Field(ge=0.0, le=100.0)
    stages: list[PkStageIn] = Field(default_factory=list, max_length=6)


def _resolve_key(q_or_b: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or q_or_b or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


def _origin_from_request(request: Request) -> str:
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if origin.startswith("https://") or origin.startswith("http://"):
        return origin
    proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip() or request.url.scheme or "https"
    host = request.headers.get("x-forwarded-host", "").split(",", 1)[0].strip() or request.headers.get("host", "")
    if host:
        return f"{proto}://{host}".rstrip("/")
    return "https://brain-gym-nine.vercel.app"


def _serialize_pk(row: PkChallenge) -> dict:
    return {
        "slug": row.slug,
        "creator_name": row.creator_name,
        "difficulty": row.difficulty,
        "avg_score": round(float(row.avg_score), 1),
        "tier_name": row.tier_name,
        "stages": list(row.stages_json or []),
        "plays_count": int(row.plays_count or 0),
        "created_at": row.created_at.isoformat(),
    }


@router.post("/pk/challenges", status_code=201)
def create_pk_challenge(
    body: PkCreateIn,
    request: Request,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(body.anon_key, x_anon_key))
    cap = DIFFICULTY_CAPS.get(body.difficulty, 91.5)
    safe_avg = round(max(0.0, min(cap, float(body.avg_score))), 1)
    tier_name = calc_brain_tier(safe_avg)["name"]
    safe_stages = [
        {
            "game_id": s.game_id,
            "game_name": s.game_name,
            "score": round(max(0.0, min(cap, float(s.score))), 1),
            "accuracy": round(float(s.accuracy), 3),
            "max_combo": int(s.max_combo),
        }
        for s in body.stages[:3]
    ]
    slug = secrets.token_urlsafe(7).replace("-", "a").replace("_", "b")[:10]
    row = PkChallenge(
        slug=slug,
        creator_user_id=user.id,
        creator_name=_display_name(user),
        difficulty=body.difficulty,
        avg_score=safe_avg,
        tier_name=tier_name,
        stages_json=safe_stages,
        plays_count=0,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    origin = _origin_from_request(request)
    share_url = f"{origin}/#/challenge?pk={slug}"
    return {
        **_serialize_pk(row),
        "share_url": share_url,
        "qr_svg_url": f"/api/pk/{slug}/qr.svg",
    }


@router.get("/pk/challenges/{slug}")
def get_pk_challenge(slug: str, db: OrmSession = Depends(get_db)) -> dict:
    row = db.scalar(select(PkChallenge).where(PkChallenge.slug == slug.strip()))
    if row is None:
        raise HTTPException(status_code=404, detail="pk_not_found")
    return _serialize_pk(row)


@router.post("/pk/challenges/{slug}/accept")
def accept_pk_challenge(
    slug: str,
    body: PkAcceptIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    row = db.scalar(select(PkChallenge).where(PkChallenge.slug == slug.strip()))
    if row is None:
        raise HTTPException(status_code=404, detail="pk_not_found")
    challenger_name = "挑战者"
    raw_key = (x_anon_key or body.anon_key or "").strip()
    if 8 <= len(raw_key) <= 64:
        u = db.scalar(select(User).where(User.anon_key == raw_key))
        if u is not None:
            challenger_name = _display_name(u)

    cap = DIFFICULTY_CAPS.get(row.difficulty, 91.5)
    my_score = round(max(0.0, min(cap, float(body.avg_score))), 1)
    peer_score = round(float(row.avg_score), 1)
    delta = round(my_score - peer_score, 1)
    winner = "tie" if abs(delta) < 0.05 else ("challenger" if delta > 0 else "creator")

    row.plays_count = int(row.plays_count or 0) + 1
    db.commit()

    peer_map = {s["game_id"]: s for s in (row.stages_json or [])}
    my_map = {s.game_id: s for s in body.stages}
    stage_compare = []
    for gid in [s["game_id"] for s in (row.stages_json or [])]:
        ps = peer_map[gid]
        ms = my_map.get(gid)
        my_sc = round(max(0.0, min(cap, float(ms.score))), 1) if ms else None
        peer_sc = round(float(ps["score"]), 1)
        stage_compare.append({
            "game_id": gid,
            "game_name": ps["game_name"],
            "my_score": my_sc,
            "peer_score": peer_sc,
            "delta": round(my_sc - peer_sc, 1) if my_sc is not None else None,
        })

    return {
        "slug": row.slug,
        "difficulty": row.difficulty,
        "creator_name": row.creator_name,
        "creator_score": peer_score,
        "creator_tier": row.tier_name,
        "challenger_name": challenger_name,
        "challenger_score": my_score,
        "challenger_tier": calc_brain_tier(my_score)["name"],
        "delta": delta,
        "winner": winner,
        "plays_count": row.plays_count,
        "stages": stage_compare,
    }


@router.get("/pk/{slug}/qr.svg")
def pk_qr_svg(
    slug: str,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> Response:
    row = db.scalar(select(PkChallenge).where(PkChallenge.slug == slug.strip()))
    if row is None:
        raise HTTPException(status_code=404, detail="pk_not_found")
    req_origin = _origin_from_request(request)
    host = (urllib.parse.urlparse(req_origin).hostname or "").lower()
    allowed = host in ("brain-gym-nine.vercel.app", "www.jiannaofang.top", "jiannaofang.top", "localhost", "127.0.0.1") or host.endswith(".vercel.app")
    base = req_origin if allowed else "https://brain-gym-nine.vercel.app"
    target_url = f"{base}/#/challenge?pk={row.slug}"

    qr = segno.make(target_url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=6, border=3, dark="#132830", light="#fffdf8", xmldecl=False)
    return Response(
        content=buf.getvalue(),
        media_type="image/svg+xml",
        headers={"cache-control": "public, max-age=86400"},
    )


# ------------------------------------------------ Live Split-Screen 1v1 Rooms
_PK_GAMES = {"flanker": "看箭头", "switch": "切规则", "stroop": "认颜色"}
_ROOM_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class PkRoomCreateIn(BaseModel):
    anon_key: str | None = Field(default=None, max_length=64)
    game_id: str = Field(default="flanker", pattern=r"^(flanker|switch|stroop)$")
    total_trials: int = Field(default=12, ge=6, le=24)


class PkRoomJoinIn(BaseModel):
    anon_key: str | None = Field(default=None, max_length=64)


class PkRoomProgressIn(BaseModel):
    anon_key: str | None = Field(default=None, max_length=64)
    progress: int = Field(ge=0, le=30)
    score: float = Field(ge=0.0, le=100.0)
    combo: int = Field(default=0, ge=0, le=100)
    accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    done: bool = False


def _gen_room_code() -> str:
    return "".join(secrets.choice(_ROOM_CHARS) for _ in range(6))


def _serialize_room(row: PkRoom, caller_key: str = "") -> dict:
    now = utcnow()
    status = row.status
    countdown_ms = 0
    if status == "countdown" and row.countdown_at is not None:
        diff_ms = int((row.countdown_at - now).total_seconds() * 1000)
        if diff_ms <= 0:
            status = "playing"
            countdown_ms = 0
        else:
            countdown_ms = diff_ms

    my_role = None
    if caller_key:
        if caller_key == row.host_key:
            my_role = "host"
        elif row.guest_key and caller_key == row.guest_key:
            my_role = "guest"

    return {
        "code": row.code,
        "game_id": row.game_id,
        "game_name": _PK_GAMES.get(row.game_id, row.game_id),
        "total_trials": int(row.total_trials),
        "seed": int(row.seed),
        "status": status,
        "countdown_ms": countdown_ms,
        "my_role": my_role,
        "host": {
            "joined": True,
            "name": row.host_name,
            "ready": bool(row.host_ready),
            "progress": int(row.host_progress),
            "score": round(float(row.host_score), 1),
            "combo": int(row.host_combo),
            "accuracy": round(float(row.host_accuracy), 3),
            "done": bool(row.host_done),
        },
        "guest": {
            "joined": bool(row.guest_key),
            "name": row.guest_name or "等待扫码加入…",
            "ready": bool(row.guest_ready),
            "progress": int(row.guest_progress),
            "score": round(float(row.guest_score), 1),
            "combo": int(row.guest_combo),
            "accuracy": round(float(row.guest_accuracy), 3),
            "done": bool(row.guest_done),
        },
    }


def _safe_origin(request: Request) -> str:
    req_origin = _origin_from_request(request)
    host = (urllib.parse.urlparse(req_origin).hostname or "").lower()
    allowed = host in ("brain-gym-nine.vercel.app", "www.jiannaofang.top", "jiannaofang.top", "localhost", "127.0.0.1") or host.endswith(".vercel.app")
    return req_origin if allowed else "https://brain-gym-nine.vercel.app"


@router.post("/pk/rooms", status_code=201)
def create_pk_room(
    body: PkRoomCreateIn,
    request: Request,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    key = _resolve_key(body.anon_key, x_anon_key)
    user = svc.ensure_user(db, key)
    code = _gen_room_code()
    for _ in range(5):
        if db.scalar(select(PkRoom.id).where(PkRoom.code == code)) is None:
            break
        code = _gen_room_code()
    row = PkRoom(
        code=code,
        game_id=body.game_id,
        total_trials=body.total_trials,
        seed=random.randint(10000, 999999999),
        status="waiting",
        host_key=key,
        host_name=_display_name(user),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    origin = _safe_origin(request)
    return {
        **_serialize_room(row, key),
        "share_url": f"{origin}/#/pk/{code}",
        "qr_svg_url": f"/api/pk/rooms/{code}/qr.svg",
    }


@router.post("/pk/rooms/{code}/join")
def join_pk_room(
    code: str,
    body: PkRoomJoinIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    key = _resolve_key(body.anon_key, x_anon_key)
    user = svc.ensure_user(db, key)
    if key == row.host_key:
        return _serialize_room(row, key)
    if row.guest_key is None or row.guest_key == key:
        row.guest_key = key
        row.guest_name = _display_name(user)
        row.updated_at = utcnow()
        db.commit()
        db.refresh(row)
        return _serialize_room(row, key)
    raise HTTPException(status_code=409, detail="room_full")


@router.get("/pk/rooms/{code}")
def get_pk_room(
    code: str,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    caller = (x_anon_key or "").strip()
    if row.status == "countdown" and row.countdown_at is not None and utcnow() >= row.countdown_at:
        row.status = "playing"
        db.commit()
    return _serialize_room(row, caller)


@router.post("/pk/rooms/{code}/ready")
def ready_pk_room(
    code: str,
    body: PkRoomJoinIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    key = _resolve_key(body.anon_key, x_anon_key)
    if key == row.host_key:
        row.host_ready = True
    elif key == row.guest_key:
        row.guest_ready = True
    else:
        raise HTTPException(status_code=403, detail="not_in_room")
    if row.host_ready and row.guest_ready and row.status == "waiting":
        row.status = "countdown"
        row.countdown_at = utcnow() + timedelta(seconds=3)
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _serialize_room(row, key)


@router.post("/pk/rooms/{code}/progress")
def progress_pk_room(
    code: str,
    body: PkRoomProgressIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    key = _resolve_key(body.anon_key, x_anon_key)
    prog = min(int(row.total_trials), int(body.progress))
    sc = round(max(0.0, min(100.0, float(body.score))), 1)
    acc = round(max(0.0, min(1.0, float(body.accuracy))), 3)
    if key == row.host_key:
        row.host_progress = prog
        row.host_score = sc
        row.host_combo = int(body.combo)
        row.host_accuracy = acc
        row.host_done = bool(body.done) or prog >= row.total_trials
    elif key == row.guest_key:
        row.guest_progress = prog
        row.guest_score = sc
        row.guest_combo = int(body.combo)
        row.guest_accuracy = acc
        row.guest_done = bool(body.done) or prog >= row.total_trials
    else:
        raise HTTPException(status_code=403, detail="not_in_room")

    if row.host_done and row.guest_done:
        row.status = "finished"
    elif row.status in ("waiting", "countdown"):
        row.status = "playing"
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _serialize_room(row, key)


@router.post("/pk/rooms/{code}/rematch")
def rematch_pk_room(
    code: str,
    body: PkRoomJoinIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    key = _resolve_key(body.anon_key, x_anon_key)
    if key not in (row.host_key, row.guest_key):
        raise HTTPException(status_code=403, detail="not_in_room")
    row.seed = random.randint(10000, 999999999)
    row.host_progress = 0; row.host_score = 0.0; row.host_combo = 0; row.host_accuracy = 0.0; row.host_done = False
    row.guest_progress = 0; row.guest_score = 0.0; row.guest_combo = 0; row.guest_accuracy = 0.0; row.guest_done = False
    if row.host_key and row.guest_key:
        row.host_ready = True; row.guest_ready = True
        row.status = "countdown"
        row.countdown_at = utcnow() + timedelta(seconds=3)
    else:
        row.status = "waiting"
        row.countdown_at = None
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _serialize_room(row, key)


@router.get("/pk/rooms/{code}/qr.svg")
def pk_room_qr_svg(
    code: str,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> Response:
    norm = code.strip().upper()
    row = db.scalar(select(PkRoom).where(PkRoom.code == norm))
    if row is None:
        raise HTTPException(status_code=404, detail="room_not_found")
    base = _safe_origin(request)
    target_url = f"{base}/#/pk/{row.code}"
    qr = segno.make(target_url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=6, border=3, dark="#132830", light="#fffdf8", xmldecl=False)
    return Response(
        content=buf.getvalue(),
        media_type="image/svg+xml",
        headers={"cache-control": "public, max-age=86400"},
    )
