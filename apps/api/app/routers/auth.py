# -*- coding: utf-8 -*-
"""账号认证、SMTP 验证码、游客无缝转正合并、以及个人历史记录管理接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from .. import auth_core as ac
from .. import services as svc
from ..db import get_db
from ..models import GameScore, User
from .games import GAME_CATALOG

router = APIRouter(tags=["auth"])


class SendOtpIn(BaseModel):
    email: str = Field(max_length=120)
    purpose: str = Field(default="register", pattern=r"^(register|login|reset|bind)$")


class RegisterIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)
    email: str | None = Field(default=None, max_length=120)
    otp_code: str | None = Field(default=None, max_length=12)
    nickname: str | None = Field(default=None, max_length=32)
    guest_anon_key: str | None = Field(default=None, max_length=64)


class LoginIn(BaseModel):
    identifier: str = Field(max_length=120)
    password: str | None = Field(default=None, max_length=128)
    otp_code: str | None = Field(default=None, max_length=12)
    guest_anon_key: str | None = Field(default=None, max_length=64)
    merge_guest: str = Field(default="ask", pattern=r"^(ask|merge|discard)$")


class MergeGuestIn(BaseModel):
    guest_anon_key: str = Field(min_length=8, max_length=64)
    action: str = Field(pattern=r"^(merge|discard)$")


class ResetPasswordIn(BaseModel):
    email: str = Field(max_length=120)
    otp_code: str = Field(max_length=12)
    new_password: str = Field(max_length=128)


class DeleteAccountIn(BaseModel):
    password: str | None = Field(default=None, max_length=128)
    confirm: str | None = Field(default=None, max_length=32)


def _current_user_or_guest(
    request: Request,
    db: OrmSession,
    x_anon_key: str | None,
) -> tuple[User | None, bool]:
    token = ac.extract_session_token(request)
    auth_user = ac.get_session_user(db, token)
    if auth_user is not None:
        return auth_user, True
    raw_anon = (x_anon_key or "").strip()
    if 8 <= len(raw_anon) <= 64:
        guest = db.scalar(select(User).where(User.anon_key == raw_anon))
        return guest, False
    return None, False


@router.get("/auth/me")
def auth_me(
    request: Request,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user, is_auth = _current_user_or_guest(request, db, x_anon_key)
    info = ac.serialize_auth_user(user)
    info["authenticated"] = is_auth
    info["smtp_enabled"] = ac.smtp_is_configured()
    counts = ac.count_user_records(db, user.id) if user is not None else {
        "game_count": 0, "challenge_count": 0, "session_count": 0, "total": 0,
    }
    info["records"] = counts
    return info


@router.get("/auth/check-username")
def check_username(
    username: str = Query(default="", max_length=64),
    db: OrmSession = Depends(get_db),
) -> dict:
    raw = (username or "").strip()
    if not raw or not ac.USERNAME_RE.match(raw):
        return {"available": False, "username": None, "reason": "invalid_username"}
    norm = raw.lower()
    exists = db.scalar(select(User.id).where(User.username == norm)) is not None
    return {
        "available": not exists,
        "username": norm,
        "reason": "username_taken" if exists else None,
    }


@router.post("/auth/send-otp")
def send_otp(body: SendOtpIn, db: OrmSession = Depends(get_db)) -> dict:
    email = ac.normalize_email(body.email)
    if email is None:
        raise HTTPException(status_code=422, detail="invalid_email")
    existing = db.scalar(select(User).where(User.email == email))
    if body.purpose == "register" and existing is not None:
        raise HTTPException(status_code=409, detail="email_already_registered")
    if body.purpose in ("login", "reset") and existing is None:
        raise HTTPException(status_code=404, detail="email_not_registered")

    _, delivery = ac.create_email_otp(db, email, body.purpose)
    out = {
        "ok": True,
        "email": email,
        "purpose": body.purpose,
        "ttl_minutes": ac.OTP_TTL_MINUTES,
        "channel": delivery.get("channel", "smtp"),
    }
    if "dev_code" in delivery:
        out["dev_code"] = delivery["dev_code"]
    return out


@router.post("/auth/register", status_code=201)
def register(
    body: RegisterIn,
    request: Request,
    response: Response,
    x_guest_anon_key: str | None = Header(default=None, alias="X-Guest-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    username = ac.normalize_username(body.username)
    if username is None:
        raise HTTPException(status_code=422, detail="invalid_username")
    email = ac.normalize_email(body.email)

    if db.scalar(select(User).where(User.username == username)) is not None:
        raise HTTPException(status_code=409, detail="username_taken")
    if email and db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="email_already_registered")

    email_verified = False
    if email:
        if body.otp_code:
            ac.verify_email_otp(db, email, "register", body.otp_code)
            email_verified = True
        elif ac.smtp_is_configured():
            raise HTTPException(status_code=400, detail="otp_required_for_email")

    pw_hash = ac.hash_password(body.password)
    nick = (body.nickname or "").strip()[:24] or username
    guest_key = (body.guest_anon_key or x_guest_anon_key or "").strip()

    # 若本机存在未注册游客档，原地升级为正式账号，100% 无缝继承历史成绩
    user = None
    upgraded_guest = False
    if 8 <= len(guest_key) <= 64:
        cand = db.scalar(select(User).where(User.anon_key == guest_key))
        if cand is not None and cand.account_type == "guest":
            user = cand
            upgraded_guest = True

    if user is None:
        user = User(anon_key=f"usr-{ac.secrets.token_hex(12)}")
        db.add(user)

    user.account_type = "registered"
    user.username = username
    user.email = email
    user.email_verified = email_verified
    user.password_hash = pw_hash
    user.nickname = nick
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        msg = str(exc).lower()
        if "email" in msg:
            raise HTTPException(status_code=409, detail="email_already_registered") from exc
        raise HTTPException(status_code=409, detail="username_taken") from exc
    db.refresh(user)

    raw_token = ac.issue_session(db, response, user, request.headers.get("user-agent", ""), request=request)
    out = {
        "ok": True,
        "upgraded_guest": upgraded_guest,
        "user": ac.serialize_auth_user(user),
    }
    if (request.headers.get("x-client-platform") or "").strip().lower() == "miniprogram":
        out["access_token"] = raw_token
    return out


@router.post("/auth/login")
def login(
    body: LoginIn,
    request: Request,
    response: Response,
    x_guest_anon_key: str | None = Header(default=None, alias="X-Guest-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    ident = body.identifier.strip().lower()
    if len(ident) < 3:
        raise HTTPException(status_code=422, detail="invalid_username")
    scope_key = f"login:{ident}"
    ac.check_login_rate_limit(db, scope_key)

    user = db.scalar(
        select(User).where(
            User.account_type == "registered",
            or_(User.username == ident, User.email == ident),
        )
    )
    if user is None:
        ac.record_auth_attempt(db, scope_key, ok=False)
        raise HTTPException(status_code=401, detail="invalid_credentials")

    if body.otp_code:
        if not user.email or ident != user.email:
            ac.record_auth_attempt(db, scope_key, ok=False)
            raise HTTPException(status_code=400, detail="otp_requires_email")
        try:
            ac.verify_email_otp(db, user.email, "login", body.otp_code)
            user.email_verified = True
        except HTTPException:
            ac.record_auth_attempt(db, scope_key, ok=False)
            raise
    else:
        if not body.password or not ac.verify_password(body.password, user.password_hash):
            ac.record_auth_attempt(db, scope_key, ok=False)
            raise HTTPException(status_code=401, detail="invalid_credentials")

    ac.record_auth_attempt(db, scope_key, ok=True)
    raw_token = ac.issue_session(db, response, user, request.headers.get("user-agent", ""), request=request)

    # 检查本机是否有独立的游客历史记录待合并
    guest_key = (body.guest_anon_key or x_guest_anon_key or "").strip()
    pending_merge = None
    merge_result = None
    if 8 <= len(guest_key) <= 64 and guest_key != user.anon_key:
        guest = db.scalar(select(User).where(User.anon_key == guest_key, User.account_type == "guest"))
        if guest is not None:
            g_counts = ac.count_user_records(db, guest.id)
            if g_counts["total"] > 0:
                if body.merge_guest == "merge":
                    merge_result = ac.merge_guest_into_user(db, guest, user)
                elif body.merge_guest == "discard":
                    db.delete(guest)
                    db.commit()
                    merge_result = {"merged": False, "discarded": True}
                else:
                    pending_merge = {"guest_anon_key": guest_key, **g_counts}
            else:
                db.delete(guest)
                db.commit()

    out = {
        "ok": True,
        "user": ac.serialize_auth_user(user),
        "pending_guest_merge": pending_merge,
        "merge_result": merge_result,
    }
    if (request.headers.get("x-client-platform") or "").strip().lower() == "miniprogram":
        out["access_token"] = raw_token
    return out


@router.post("/auth/merge-guest")
def merge_guest(
    body: MergeGuestIn,
    request: Request,
    db: OrmSession = Depends(get_db),
) -> dict:
    user = ac.get_session_user(db, ac.extract_session_token(request))
    if user is None:
        raise HTTPException(status_code=401, detail="login_required")
    guest = db.scalar(
        select(User).where(User.anon_key == body.guest_anon_key.strip(), User.account_type == "guest")
    )
    if guest is None or guest.id == user.id:
        return {"ok": True, "merged": False, "reason": "no_guest_records"}
    if body.action == "discard":
        db.delete(guest)
        db.commit()
        return {"ok": True, "merged": False, "discarded": True}
    res = ac.merge_guest_into_user(db, guest, user)
    return {"ok": True, **res}


@router.post("/auth/reset-password")
def reset_password(
    body: ResetPasswordIn,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
) -> dict:
    email = ac.normalize_email(body.email)
    if email is None:
        raise HTTPException(status_code=422, detail="invalid_email")
    user = db.scalar(select(User).where(User.email == email, User.account_type == "registered"))
    if user is None:
        raise HTTPException(status_code=404, detail="email_not_registered")
    ac.verify_email_otp(db, email, "reset", body.otp_code)
    user.password_hash = ac.hash_password(body.new_password)
    user.email_verified = True
    db.commit()
    ac.revoke_all_user_sessions(db, user.id)
    ac.issue_session(db, response, user, request.headers.get("user-agent", ""), request=request)
    return {"ok": True, "user": ac.serialize_auth_user(user)}


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
) -> dict:
    ac.revoke_session(db, response, ac.extract_session_token(request))
    return {"ok": True}


# --------------------------------------------------- Personal History Rules
@router.get("/me/history")
def list_history(
    request: Request,
    game: str = Query(default="all", max_length=16),
    limit: int = Query(default=40, ge=1, le=200),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user, is_auth = _current_user_or_guest(request, db, x_anon_key)
    if user is None:
        return {"authenticated": False, "items": [], "total": 0}
    stmt = select(GameScore).where(GameScore.user_id == user.id)
    if game != "all" and game in GAME_CATALOG:
        stmt = stmt.where(GameScore.game_id == game)
    rows = db.scalars(stmt.order_by(GameScore.created_at.desc()).limit(limit)).all()
    items = [
        {
            "id": r.id,
            "game_id": r.game_id,
            "game_name": GAME_CATALOG.get(r.game_id, {}).get("name", r.game_id),
            "difficulty": r.difficulty,
            "score": round(float(r.score), 1),
            "accuracy": round(float(r.accuracy), 4),
            "avg_rt_ms": round(float(r.avg_rt_ms), 1) if r.avg_rt_ms is not None else None,
            "percentile": round(float(r.percentile), 1),
            "is_pb": bool(r.is_pb),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
    return {"authenticated": is_auth, "items": items, "total": len(items)}


@router.delete("/me/history/{score_id}")
def delete_history_item(
    score_id: int,
    request: Request,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user, _ = _current_user_or_guest(request, db, x_anon_key)
    if user is None:
        raise HTTPException(status_code=401, detail="user_required")
    row = db.get(GameScore, score_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="history_item_not_found")
    db.delete(row)
    db.commit()
    return {"ok": True, "deleted_id": score_id}


@router.post("/me/clear-history")
def clear_history(
    request: Request,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user, _ = _current_user_or_guest(request, db, x_anon_key)
    if user is None:
        return {"ok": True, "deleted_games": 0, "deleted_challenges": 0, "deleted_sessions": 0}
    return ac.clear_user_history(db, user.id)


@router.post("/me/delete-account")
def delete_account(
    body: DeleteAccountIn,
    request: Request,
    response: Response,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    user, is_auth = _current_user_or_guest(request, db, x_anon_key)
    if user is None:
        ac.revoke_session(db, response, ac.extract_session_token(request))
        return {"ok": True, "deleted": False}
    if is_auth and user.password_hash:
        if not body.password or not ac.verify_password(body.password, user.password_hash):
            raise HTTPException(status_code=403, detail="password_confirm_failed")
    elif body.confirm != "DELETE":
        raise HTTPException(status_code=400, detail="confirm_delete_required")

    ac.clear_user_history(db, user.id)
    ac.revoke_all_user_sessions(db, user.id)
    db.delete(user)
    db.commit()
    response.delete_cookie(key=ac.SESSION_COOKIE_NAME, path="/")
    return {"ok": True, "deleted": True}
