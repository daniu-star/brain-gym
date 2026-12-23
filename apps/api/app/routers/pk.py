# -*- coding: utf-8 -*-
"""1v1 擂台挑战卡与二维码接口（纯 Python segno 生成 ISO 标准 SVG 二维码，零第三方外调）。"""
from __future__ import annotations

import io
import secrets
import urllib.parse

import segno
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import PkChallenge, User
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
