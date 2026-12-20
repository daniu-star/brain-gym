# -*- coding: utf-8 -*-
"""认证、SMTP 验证码、游客转正合并、防串号隔离与历史记录管理全链路测试。"""
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def test_guest_upgrade_and_strict_session_isolation():
    c = TestClient(app)
    guest_key = _uid("anon-upg")
    # 1. 游客先玩一局
    r = c.post(
        "/games/score",
        headers={"X-Anon-Key": guest_key},
        json={"game_id": "nback", "difficulty": "normal", "score": 84.0, "accuracy": 0.9},
    )
    assert r.status_code == 200

    # 2. 游客原地注册升级
    uname = f"u_{uuid.uuid4().hex[:8]}"
    reg = c.post(
        "/auth/register",
        headers={"X-Anon-Key": guest_key},
        json={"username": uname, "password": "secret123", "guest_anon_key": guest_key},
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["upgraded_guest"] is True

    # 3. 登录后即使前端乱传另一个 X-Anon-Key，也严格只看已登录账号数据（不串号）
    other_key = _uid("anon-other")
    hist = c.get("/me/history", headers={"X-Anon-Key": other_key})
    assert hist.status_code == 200
    assert hist.json()["authenticated"] is True
    assert hist.json()["total"] == 1
    assert hist.json()["items"][0]["game_id"] == "nback"


def test_login_pending_guest_merge_and_discard():
    c1 = TestClient(app)
    uname = f"m_{uuid.uuid4().hex[:8]}"
    assert c1.post("/auth/register", json={"username": uname, "password": "pw123456"}).status_code == 201

    # 另一位浏览器先游客玩一局，再登录该账号触发 merge_guest=ask
    c2 = TestClient(app)
    gkey = _uid("anon-mrg")
    assert c2.post(
        "/games/score",
        headers={"X-Anon-Key": gkey},
        json={"game_id": "flanker", "difficulty": "easy", "score": 78.0, "accuracy": 0.85},
    ).status_code == 200

    login_r = c2.post(
        "/auth/login",
        headers={"X-Anon-Key": gkey},
        json={"identifier": uname, "password": "pw123456", "guest_anon_key": gkey, "merge_guest": "ask"},
    )
    assert login_r.status_code == 200
    pending = login_r.json()["pending_guest_merge"]
    assert pending is not None and pending["game_count"] == 1

    # 确认合并
    m_res = c2.post("/auth/merge-guest", json={"guest_anon_key": gkey, "action": "merge"})
    assert m_res.status_code == 200
    assert m_res.json()["merged"] is True
    assert m_res.json()["moved_games"] == 1

    hist = c2.get("/me/history").json()
    assert hist["total"] == 1
    assert hist["items"][0]["game_id"] == "flanker"


def test_otp_register_login_and_password_reset(monkeypatch):
    # 测试环境强制走 dev_preview，不触发真实外发邮件
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    monkeypatch.delenv("VERCEL_EMAIL_PROXY_URL", raising=False)

    c = TestClient(app)
    email = f"otp_{uuid.uuid4().hex[:8]}@example.com"
    uname = f"o_{uuid.uuid4().hex[:8]}"

    # 1. 发送注册验证码
    s1 = c.post("/auth/send-otp", json={"email": email, "purpose": "register"})
    assert s1.status_code == 200
    code1 = s1.json()["dev_code"]

    # 2. 带邮箱验证码注册
    reg = c.post(
        "/auth/register",
        json={"username": uname, "password": "oldpass123", "email": email, "otp_code": code1},
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["email_verified"] is True

    # 3. 登出并重置密码（绕过 60s 冷却用不同时间或直接验证重置流程）
    assert c.post("/auth/logout").status_code == 200
    from app.db import SessionLocal
    from app.models import EmailOtp
    from sqlalchemy import delete
    with SessionLocal() as db:
        db.execute(delete(EmailOtp).where(EmailOtp.email == email))
        db.commit()

    s2 = c.post("/auth/send-otp", json={"email": email, "purpose": "reset"})
    assert s2.status_code == 200
    code2 = s2.json()["dev_code"]

    rst = c.post(
        "/auth/reset-password",
        json={"email": email, "otp_code": code2, "new_password": "newpass456"},
    )
    assert rst.status_code == 200

    # 4. 旧密码失败，新密码成功
    c2 = TestClient(app)
    assert c2.post("/auth/login", json={"identifier": email, "password": "oldpass123"}).status_code == 401
    assert c2.post("/auth/login", json={"identifier": email, "password": "newpass456"}).status_code == 200


def test_history_delete_clear_and_account_delete():
    c = TestClient(app)
    uname = f"h_{uuid.uuid4().hex[:8]}"
    assert c.post("/auth/register", json={"username": uname, "password": "keepme123"}).status_code == 201

    for sc in (72.0, 81.0):
        assert c.post(
            "/games/score",
            json={"game_id": "stroop", "difficulty": "easy", "score": sc, "accuracy": 0.88},
        ).status_code == 200

    items = c.get("/me/history").json()["items"]
    assert len(items) == 2

    # 单条剔除
    del_id = items[0]["id"]
    assert c.delete(f"/me/history/{del_id}").status_code == 200
    assert len(c.get("/me/history").json()["items"]) == 1

    # 清空历史但保留账号与登录态
    clr = c.post("/me/clear-history")
    assert clr.status_code == 200
    assert len(c.get("/me/history").json()["items"]) == 0
    assert c.get("/auth/me").json()["authenticated"] is True

    # 注销账号：错密码 403，对密码 200 且登出
    assert c.post("/me/delete-account", json={"password": "wrong"}).status_code == 403
    assert c.post("/me/delete-account", json={"password": "keepme123"}).status_code == 200
    assert c.get("/auth/me").json()["authenticated"] is False
