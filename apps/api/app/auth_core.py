# -*- coding: utf-8 -*-
"""认证内核：密码慢哈希、HttpOnly 会话、SMTP/代理发信、防爆破限流、游客合并与过期清理。"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import ssl
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from fastapi import HTTPException, Request, Response
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as OrmSession

from .models import (
    AiEvent, AuthAttempt, AuthSession, ChallengeRun, Covariate, EmailOtp,
    ExperimentAssignment, GameScore, MeasureSession, ProductEvent,
    Setting, ShareCard, StrategySnapshot, User, utcnow,
)
from .settings import APP_ENV, IS_VERCEL, ROOT

SESSION_COOKIE_NAME = "bg_session"
SESSION_TTL_DAYS = 14
OTP_TTL_MINUTES = 10
OTP_COOLDOWN_SECONDS = 60
OTP_HOURLY_LIMIT = 5
LOGIN_FAIL_WINDOW_MINUTES = 15
LOGIN_FAIL_LIMIT = 5

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,24}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

_DOMAIN_SMTP_DEFAULTS = {
    "qq.com": ("smtp.qq.com", 465),
    "foxmail.com": ("smtp.qq.com", 465),
    "163.com": ("smtp.163.com", 465),
    "126.com": ("smtp.126.com", 465),
    "gmail.com": ("smtp.gmail.com", 465),
    "aliyun.com": ("smtp.aliyun.com", 465),
    "exmail.qq.com": ("smtp.exmail.qq.com", 465),
    "outlook.com": ("smtp.office365.com", 587),
    "hotmail.com": ("smtp.office365.com", 587),
    "live.com": ("smtp.office365.com", 587),
}


def _load_local_env_once() -> None:
    """本地开发若存在项目根 .env，则按不覆盖原则加载 SMTP 等环境变量。"""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    try:
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except OSError:
        pass


_load_local_env_once()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_password(plain: str) -> str:
    if len(plain) < 6 or len(plain) > 128:
        raise HTTPException(status_code=422, detail="password_length_invalid")
    salt = secrets.token_bytes(16)
    iters = 200_000
    dk = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, iters)
    return f"pbkdf2_sha256${iters}${salt.hex()}${dk.hex()}"


def verify_password(plain: str, stored: str | None) -> bool:
    if not plain or not stored:
        return False
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, iters)
    return hmac.compare_digest(actual, expected)


def normalize_username(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = raw.strip()
    if not s:
        return None
    if not USERNAME_RE.match(s):
        raise HTTPException(status_code=422, detail="invalid_username")
    return s.lower()


def normalize_email(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = raw.strip().lower()
    if not s:
        return None
    if len(s) > 120 or not EMAIL_RE.match(s):
        raise HTTPException(status_code=422, detail="invalid_email")
    return s


# ------------------------------------------------------------------ Sessions
def extract_session_token(request: Request) -> str | None:
    tok = request.cookies.get(SESSION_COOKIE_NAME)
    if tok:
        return tok.strip()
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def get_session_user(db: OrmSession, token: str | None) -> User | None:
    if not token or len(token) < 16:
        return None
    now = utcnow()
    sess = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == _sha256(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )
    if sess is None:
        return None
    user = db.get(User, sess.user_id)
    if user is None:
        return None
    # 滑动续期：剩余不足 7 天时自动延长至 14 天
    if sess.expires_at - now < timedelta(days=7):
        sess.expires_at = now + timedelta(days=SESSION_TTL_DAYS)
        db.commit()
    return user


def issue_session(
    db: OrmSession,
    response: Response,
    user: User,
    user_agent: str = "",
    request: Request | None = None,
) -> str:
    raw_token = secrets.token_urlsafe(32)
    now = utcnow()
    sess = AuthSession(
        user_id=user.id,
        token_hash=_sha256(raw_token),
        user_agent=(user_agent or "")[:160],
        expires_at=now + timedelta(days=SESSION_TTL_DAYS),
    )
    user.last_login_at = now
    db.add(sess)
    db.commit()
    is_https = IS_VERCEL
    if request is not None:
        xfp = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
        if xfp == "https" or request.url.scheme == "https":
            is_https = True
        elif xfp == "http" or request.url.scheme == "http":
            is_https = IS_VERCEL
    elif APP_ENV == "prod":
        is_https = True
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=SESSION_TTL_DAYS * 86400,
        httponly=True,
        secure=is_https,
        samesite="lax",
        path="/",
    )
    return raw_token


def revoke_session(db: OrmSession, response: Response, token: str | None) -> None:
    if token:
        sess = db.scalar(select(AuthSession).where(AuthSession.token_hash == _sha256(token)))
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = utcnow()
            db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def revoke_all_user_sessions(db: OrmSession, user_id: str) -> None:
    now = utcnow()
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()


# ---------------------------------------------------------------- Rate limit
def check_login_rate_limit(db: OrmSession, scope_key: str) -> None:
    cutoff = utcnow() - timedelta(minutes=LOGIN_FAIL_WINDOW_MINUTES)
    fails = db.scalar(
        select(func.count(AuthAttempt.id)).where(
            AuthAttempt.scope_key == scope_key,
            AuthAttempt.ok.is_(False),
            AuthAttempt.created_at >= cutoff,
        )
    ) or 0
    if fails >= LOGIN_FAIL_LIMIT:
        raise HTTPException(status_code=429, detail="too_many_login_attempts")


def record_auth_attempt(db: OrmSession, scope_key: str, ok: bool) -> None:
    db.add(AuthAttempt(scope_key=scope_key, ok=ok))
    db.commit()


# ------------------------------------------------------------ SMTP / Email
def smtp_is_configured() -> bool:
    has_proxy = bool(os.environ.get("VERCEL_EMAIL_PROXY_URL", "").strip() and
                     os.environ.get("VERCEL_EMAIL_PROXY_KEY", "").strip())
    has_smtp = bool(os.environ.get("SMTP_USER", "").strip() and
                    os.environ.get("SMTP_PASSWORD", "").strip())
    return has_proxy or has_smtp


def _resolve_smtp_host_port(smtp_user: str) -> tuple[str, int]:
    host = os.environ.get("SMTP_HOST", "").strip()
    port_raw = os.environ.get("SMTP_PORT", "").strip()
    if host:
        return host, int(port_raw) if port_raw.isdigit() else 465
    domain = smtp_user.split("@", 1)[-1].lower() if "@" in smtp_user else ""
    if domain in _DOMAIN_SMTP_DEFAULTS:
        d_host, d_port = _DOMAIN_SMTP_DEFAULTS[domain]
        return d_host, int(port_raw) if port_raw.isdigit() else d_port
    return (f"smtp.{domain}" if domain else ""), int(port_raw) if port_raw.isdigit() else 465


def send_otp_email(to_email: str, code: str, purpose: str) -> dict:
    """发送 6 位邮箱验证码：优先代理或直连 SMTP；本地无 SMTP 时返回 dev 预览。"""
    purpose_cn = {
        "register": "注册账号",
        "login": "快捷登录",
        "reset": "重置密码",
        "bind": "绑定邮箱",
    }.get(purpose, "身份验证")
    from_name = os.environ.get("SMTP_FROM_NAME", "健脑房").strip() or "健脑房"
    subject = f"【{from_name}】{purpose_cn}验证码：{code}"
    text_body = (
        f"你好，你正在健脑房进行「{purpose_cn}」。\n\n"
        f"本次验证码：{code}\n"
        f"有效期 {OTP_TTL_MINUTES} 分钟，请勿向他人泄露。\n"
        f"如非本人操作，请忽略此邮件。"
    )
    html_body = (
        f"<div style='font-family:system-ui,sans-serif;max-width:480px;margin:0 auto;padding:24px;color:#14282b'>"
        f"<h2 style='margin:0 0 12px;font-size:18px'>{from_name} · {purpose_cn}</h2>"
        f"<p style='color:#49626e;font-size:14px'>请在 {OTP_TTL_MINUTES} 分钟内输入以下 6 位验证码：</p>"
        f"<div style='font-size:32px;font-weight:700;letter-spacing:8px;padding:16px 20px;"
        f"background:#f3f7f6;border-radius:12px;text-align:center;color:#0e5f5a;margin:16px 0'>{code}</div>"
        f"<p style='color:#6b8089;font-size:12px'>如非本人操作，请直接忽略本邮件。</p></div>"
    )

    proxy_url = os.environ.get("VERCEL_EMAIL_PROXY_URL", "").strip()
    proxy_key = os.environ.get("VERCEL_EMAIL_PROXY_KEY", "").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASSWORD", "").strip()

    # 1. 云端优先使用用户已配置的 Vercel Email Proxy（避免无服务器出站 SMTP 端口限制）
    if proxy_url and proxy_key and (IS_VERCEL or not smtp_user):
        payload = json.dumps({
            "to": to_email,
            "subject": subject,
            "text": text_body,
            "html": html_body,
            "from_name": from_name,
        }).encode("utf-8")
        req = urllib.request.Request(
            proxy_url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {proxy_key}",
                "X-API-Key": proxy_key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return {"delivered": True, "channel": "email_proxy"}
        except Exception as exc:  # noqa: BLE001
            if not (smtp_user and smtp_pass):
                raise HTTPException(status_code=502, detail=f"email_proxy_failed:{type(exc).__name__}")

    # 2. 直连 SMTP（支持 465 SSL 与 587 STARTTLS）
    if smtp_user and smtp_pass:
        host, port = _resolve_smtp_host_port(smtp_user)
        if not host:
            raise HTTPException(status_code=500, detail="smtp_host_missing")
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{smtp_user}>"
        msg["To"] = to_email
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        try:
            ctx = ssl.create_default_context()
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=10, context=ctx) as srv:
                    srv.login(smtp_user, smtp_pass)
                    srv.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=10) as srv:
                    srv.starttls(context=ctx)
                    srv.login(smtp_user, smtp_pass)
                    srv.send_message(msg)
            return {"delivered": True, "channel": "smtp"}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=502, detail=f"smtp_send_failed:{type(exc).__name__}")

    # 3. 本地开发/测试无 SMTP 配置时：仅在非 prod 返回预览码，方便测试
    if APP_ENV != "prod":
        return {"delivered": False, "channel": "dev_preview", "dev_code": code}
    raise HTTPException(status_code=503, detail="smtp_not_configured")


def create_email_otp(db: OrmSession, email: str, purpose: str) -> tuple[str, dict]:
    now = utcnow()
    # 60 秒冷却
    recent = db.scalar(
        select(EmailOtp)
        .where(EmailOtp.email == email, EmailOtp.created_at >= now - timedelta(seconds=OTP_COOLDOWN_SECONDS))
        .order_by(EmailOtp.created_at.desc())
        .limit(1)
    )
    if recent is not None:
        raise HTTPException(status_code=429, detail="otp_cooldown_60s")
    # 1 小时最多 5 次
    hourly = db.scalar(
        select(func.count(EmailOtp.id)).where(
            EmailOtp.email == email,
            EmailOtp.created_at >= now - timedelta(hours=1),
        )
    ) or 0
    if hourly >= OTP_HOURLY_LIMIT:
        raise HTTPException(status_code=429, detail="otp_hourly_limit")

    code = f"{secrets.randbelow(1_000_000):06d}"
    delivery = send_otp_email(email, code, purpose)
    row = EmailOtp(
        email=email,
        purpose=purpose,
        code_hash=_sha256(f"{email}:{purpose}:{code}"),
        expires_at=now + timedelta(minutes=OTP_TTL_MINUTES),
    )
    db.add(row)
    db.commit()
    return code, delivery


def verify_email_otp(db: OrmSession, email: str, purpose: str, code: str) -> None:
    clean = (code or "").strip()
    if not re.fullmatch(r"\d{6}", clean):
        raise HTTPException(status_code=400, detail="invalid_otp_code")
    now = utcnow()
    row = db.scalar(
        select(EmailOtp)
        .where(
            EmailOtp.email == email,
            EmailOtp.purpose == purpose,
            EmailOtp.consumed_at.is_(None),
            EmailOtp.expires_at > now,
        )
        .order_by(EmailOtp.created_at.desc())
        .limit(1)
    )
    if row is None:
        raise HTTPException(status_code=400, detail="otp_expired_or_missing")
    if row.attempts >= 5:
        raise HTTPException(status_code=429, detail="otp_too_many_attempts")
    expected = _sha256(f"{email}:{purpose}:{clean}")
    if not hmac.compare_digest(row.code_hash, expected):
        row.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="invalid_otp_code")
    row.consumed_at = now
    db.commit()


# ----------------------------------------------------------- Guest & Merge
def count_user_records(db: OrmSession, user_id: str) -> dict:
    games = db.scalar(select(func.count(GameScore.id)).where(GameScore.user_id == user_id)) or 0
    challenges = db.scalar(select(func.count(ChallengeRun.id)).where(ChallengeRun.user_id == user_id)) or 0
    sessions = db.scalar(
        select(func.count(MeasureSession.id)).where(
            MeasureSession.user_id == user_id,
            MeasureSession.completed_at.is_not(None),
        )
    ) or 0
    return {
        "game_count": int(games),
        "challenge_count": int(challenges),
        "session_count": int(sessions),
        "total": int(games + challenges + sessions),
    }


def merge_guest_into_user(db: OrmSession, guest: User, target: User) -> dict:
    """将游客历史数据原子归并到已登录账号，并销毁空游客壳。"""
    if guest.id == target.id or guest.account_type != "guest":
        return {"merged": False, "moved_games": 0, "moved_challenges": 0, "moved_sessions": 0}

    counts = count_user_records(db, guest.id)

    # 1. 追加类表直接改挂 user_id
    for model in (GameScore, ChallengeRun, MeasureSession, ShareCard, AiEvent, ProductEvent):
        db.execute(update(model).where(model.user_id == guest.id).values(user_id=target.id))

    # 2. 有唯一约束的表（Covariate / StrategySnapshot / ExperimentAssignment）去重迁移
    existing_covs = {
        (c.day, c.code)
        for c in db.scalars(select(Covariate).where(Covariate.user_id == target.id)).all()
    }
    for cov in db.scalars(select(Covariate).where(Covariate.user_id == guest.id)).all():
        if (cov.day, cov.code) in existing_covs:
            db.delete(cov)
        else:
            cov.user_id = target.id

    existing_strat_days = {
        s.day
        for s in db.scalars(select(StrategySnapshot).where(StrategySnapshot.user_id == target.id)).all()
    }
    for st in db.scalars(select(StrategySnapshot).where(StrategySnapshot.user_id == guest.id)).all():
        if st.day in existing_strat_days:
            db.delete(st)
        else:
            st.user_id = target.id

    existing_exp = {
        e.code
        for e in db.scalars(select(ExperimentAssignment).where(ExperimentAssignment.user_id == target.id)).all()
    }
    for exp in db.scalars(select(ExperimentAssignment).where(ExperimentAssignment.user_id == guest.id)).all():
        if exp.code in existing_exp:
            db.delete(exp)
        else:
            exp.user_id = target.id

    # 若目标账号尚无昵称，顺手继承游客昵称
    if not target.nickname and guest.nickname:
        target.nickname = guest.nickname

    db.execute(delete(Setting).where(Setting.user_id == guest.id))
    db.delete(guest)
    db.commit()
    return {
        "merged": True,
        "moved_games": counts["game_count"],
        "moved_challenges": counts["challenge_count"],
        "moved_sessions": counts["session_count"],
    }


def clear_user_history(db: OrmSession, user_id: str) -> dict:
    """清空该用户的全部训练/战报/策略/协变量记录，但完整保留账号本身与登录态。"""
    sessions = db.scalars(select(MeasureSession).where(MeasureSession.user_id == user_id)).all()
    for s in sessions:
        db.delete(s)
    deleted_games = db.execute(delete(GameScore).where(GameScore.user_id == user_id)).rowcount or 0
    deleted_chals = db.execute(delete(ChallengeRun).where(ChallengeRun.user_id == user_id)).rowcount or 0
    db.execute(delete(StrategySnapshot).where(StrategySnapshot.user_id == user_id))
    db.execute(delete(Covariate).where(Covariate.user_id == user_id))
    db.execute(delete(ShareCard).where(ShareCard.user_id == user_id))
    db.execute(delete(AiEvent).where(AiEvent.user_id == user_id))
    db.execute(delete(ProductEvent).where(ProductEvent.user_id == user_id))
    db.commit()
    return {
        "ok": True,
        "deleted_games": int(deleted_games),
        "deleted_challenges": int(deleted_chals),
        "deleted_sessions": len(sessions),
    }


def cleanup_stale_guests(db: OrmSession, retention_days: int = 30) -> int:
    """清理超期未转正且无近期活跃的游客记录（默认 30 天）。"""
    cutoff = utcnow() - timedelta(days=retention_days)
    stale_guests = db.scalars(
        select(User).where(User.account_type == "guest", User.created_at < cutoff)
    ).all()
    removed = 0
    for g in stale_guests:
        recent_play = db.scalar(
            select(GameScore.id).where(GameScore.user_id == g.id, GameScore.created_at >= cutoff).limit(1)
        )
        if recent_play is None:
            db.delete(g)
            removed += 1
    if removed:
        db.commit()
    return removed


def serialize_auth_user(user: User | None) -> dict:
    if user is None:
        return {
            "authenticated": False,
            "account_type": "guest",
            "user_id": None,
            "username": None,
            "email": None,
            "email_verified": False,
            "nickname": None,
        }
    return {
        "authenticated": user.account_type == "registered",
        "account_type": user.account_type or "guest",
        "user_id": user.id,
        "username": user.username,
        "email": user.email,
        "email_verified": bool(user.email_verified),
        "nickname": user.nickname or user.username or f"脑力玩家#{user.anon_key[-4:]}",
    }
