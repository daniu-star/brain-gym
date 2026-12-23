# -*- coding: utf-8 -*-
"""v30 联席评审修复回归测试：计分防作弊、KB 零命中安全、GameScore 融合、header 优先鉴权、BYOK 重定向拦截。"""
from __future__ import annotations

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.routers.ai import _NoRedirectHandler, _search_kb_claims


def test_v30_search_kb_claims_returns_empty_on_no_match():
    """零命中不得回退到 rows[:2] 泄露无关禁忌条目（如 C-DIAGNOSIS）。"""
    res = _search_kb_claims("xyzzyqwertylol完全无关的随机字符串99999")
    assert res == []


def test_v30_nback_zero_hits_and_null_rt_penalized():
    """N-back 零命中不得白拿高分；无 RT 时速度分不得白送 +4。"""
    client = TestClient(app)
    hdr = {"X-Anon-Key": "anon-v30-nback-zero-01"}
    r = client.post("/games/score", headers=hdr, json={
        "game_id": "nback",
        "difficulty": "normal",
        "score": 88.0,
        "accuracy": 0.58,
        "avg_rt_ms": None,
        "max_combo": 0,
        "duration_sec": 35,
        "trials": [
            {"hit": True, "correct_reject": True, "is_target": False, "rt_ms": None}
            for _ in range(10)
        ] + [
            {"hit": False, "is_target": True, "rt_ms": None}
            for _ in range(4)
        ],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["score"] <= 32.0


def test_v30_trail_hints_used_penalized():
    """连连看使用大量提示时必须扣分并封顶 70。"""
    client = TestClient(app)
    hdr = {"X-Anon-Key": "anon-v30-trail-hints-01"}
    r = client.post("/games/score", headers=hdr, json={
        "game_id": "trail",
        "difficulty": "hard",
        "score": 95.0,
        "accuracy": 1.0,
        "avg_rt_ms": 420.0,
        "max_combo": 16,
        "duration_sec": 28,
        "telemetry": {"hints_used": 4, "completed": 16, "total": 16, "completion_ratio": 1.0},
    })
    assert r.status_code == 200
    assert r.json()["score"] <= 70.0


def test_v30_header_priority_and_gamescore_fusion_across_reports_ai_share():
    """X-Anon-Key 应优先于 query/body anon_key；GameScore 应融合进 AI 事实、周报、分享卡。"""
    client = TestClient(app)
    real_anon = "anon-v30-fusion-owner-01"
    other_anon = "anon-v30-other-spoof-02"
    hdr = {"X-Anon-Key": real_anon}

    rs = client.post("/games/score", headers=hdr, json={
        "game_id": "flanker",
        "difficulty": "normal",
        "score": 84.0,
        "accuracy": 0.93,
        "avg_rt_ms": 430.0,
        "max_combo": 9,
        "duration_sec": 30,
    })
    assert rs.status_code == 200

    # AI facts 即使传入了伪造 body anon_key，仍以 X-Anon-Key 为准且能读取 GameScore
    rf = client.post("/me/ai/facts", json={"anon_key": other_anon, "role": "explainer"}, headers=hdr)
    assert rf.status_code == 200
    facts_data = rf.json()["facts"]
    assert any(item.get("kind") == "index" and item.get("value") is not None for item in facts_data.get("items", []))

    # 周报从 GameScore 融合数据
    rw = client.get("/me/reports/week", headers=hdr)
    assert rw.status_code == 200
    rwd = rw.json()
    assert rwd.get("first_index") == 84
    assert rwd.get("dims", {}).get("ac", {}).get("n", 0) >= 1

    # 分享卡也能从 GameScore 生成（不再要求 legacy MeasureSession）
    rc = client.post("/share/cards", headers=hdr, json={"anon_key": other_anon})
    assert rc.status_code == 200
    assert rc.json().get("slug")


def test_v30_byok_no_redirect_handler_blocks_302():
    """_NoRedirectHandler 必须拦截 301/302/307/308 防止 SSRF 跳转绕过。"""
    handler = _NoRedirectHandler()
    with pytest.raises(HTTPException) as exc:
        handler.redirect_request(None, None, 302, "Found", {}, "http://127.0.0.1/secret")
    assert exc.value.status_code == 400


def test_v31_auth_validation_never_returns_pydantic_object_array_and_check_username():
    """登录/注册/OTP 参数错误必须返回语义字符串而非 Pydantic dict 数组（杜绝 [object Object]）。"""
    client = TestClient(app)

    # 1. 短用户名 / 普通用户名请求 OTP -> 字符串 invalid_email（非 list）
    for bad_email in ("abc", "zhangsan", ""):
        r = client.post("/auth/send-otp", json={"email": bad_email, "purpose": "login"})
        assert r.status_code == 422
        assert isinstance(r.json()["detail"], str)
        assert r.json()["detail"] == "invalid_email"

    # 2. 注册短用户名 / 中文用户名 / 短密码 -> 字符串错误码
    r_u = client.post("/auth/register", json={"username": "a", "password": "Password1"})
    assert r_u.status_code == 422 and r_u.json()["detail"] == "invalid_username"
    r_zh = client.post("/auth/register", json={"username": "陈俊良", "password": "Password1"})
    assert r_zh.status_code == 422 and r_zh.json()["detail"] == "invalid_username"
    r_p = client.post("/auth/register", json={"username": "fresh_v31_pwtest", "password": "123"})
    assert r_p.status_code == 422 and r_p.json()["detail"] == "password_length_invalid"

    # 3. check-username 实时检测 + 注册后变为不可用 + 再次注册 409 username_taken
    uname = "v31_check_user_01"
    c0 = client.get("/auth/check-username", params={"username": "a"})
    assert c0.status_code == 200 and c0.json()["available"] is False and c0.json()["reason"] == "invalid_username"

    c1 = client.get("/auth/check-username", params={"username": uname})
    assert c1.status_code == 200 and c1.json()["available"] is True

    reg = client.post("/auth/register", json={"username": uname, "password": "Password123!"})
    assert reg.status_code == 201 and reg.json()["ok"] is True

    c2 = client.get("/auth/check-username", params={"username": uname.upper()})
    assert c2.status_code == 200 and c2.json()["available"] is False and c2.json()["reason"] == "username_taken"

    dup = client.post("/auth/register", json={"username": uname, "password": "Password123!"})
    assert dup.status_code == 409 and dup.json()["detail"] == "username_taken"

    # 4. 清理测试账号
    dm = client.post("/me/delete-account", json={"password": "Password123!"})
    assert dm.status_code == 200 and dm.json()["deleted"] is True


def test_v31_login_short_identifier_returns_string_code():
    client = TestClient(app)
    r = client.post("/auth/login", json={"identifier": "ab", "password": "Password1"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    assert r.json()["detail"] == "invalid_username"

