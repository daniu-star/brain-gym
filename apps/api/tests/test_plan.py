# -*- coding: utf-8 -*-
"""v39 个人特征画像、Keep 式长期健脑方案引擎与完赛自动核销测试。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_profile_and_long_term_plan_lifecycle():
    client = TestClient(app)
    hdr = {"X-Anon-Key": "anon-v39-plan-user-0001"}

    # 1. 未配置时返回默认画像与目录元数据
    r0 = client.get("/me/profile", headers=hdr)
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["profile"]["configured"] is False
    assert len(d0["catalog"]["age_groups"]) == 6
    assert [x["days"] for x in d0["catalog"]["durations"]] == [14, 28, 56]

    # 2. 保存年龄/性别/角色/目标画像
    rp = client.put("/me/profile", headers=hdr, json={
        "age_group": "26_35",
        "gender": "female",
        "role_scene": "office",
        "primary_goal": "focus",
        "daily_minutes": 6,
        "weekly_days": 5,
        "pain_points": ["afternoon_fog", "context_switch"],
        "elder_ui": False,
        "cycle_care": True,
    })
    assert rp.status_code == 200
    assert rp.json()["profile"]["configured"] is True
    assert rp.json()["profile"]["cycle_care"] is True

    # 3. 预览 28 天方案（不落库，返回 4 周预期区间与首日课表）
    rpv = client.post("/me/plan/preview", headers=hdr, json={"duration_days": 28})
    assert rpv.status_code == 200
    pv = rpv.json()["preview"]
    assert pv["duration_days"] == 28
    assert len(pv["schedule"]) == 28
    assert len(pv["projection"]["curve"]) == 5  # week 0..4
    assert pv["projection"]["target_high"] > pv["projection"]["baseline_score"]
    assert "不构成医疗" in pv["projection"]["honesty_note"]
    assert pv["care_note"] != ""

    # 4. 正式创建并激活 28 天方案
    rc = client.post("/me/plan", headers=hdr, json={"duration_days": 28})
    assert rc.status_code == 201
    cur = rc.json()
    assert cur["has_plan"] is True
    assert cur["today_index"] == 1
    assert cur["stats"]["completed_days"] == 0
    first_game = cur["today_session"]["games"][0]["game_id"]

    # 5. 完成今日课表中的全部游戏 -> POST /games/score 自动核销今日进度并附带同龄参考分位
    for g in cur["today_session"]["games"]:
        gid = g["game_id"]
        if gid == "challenge":
            gid = "flanker"
        rs = client.post("/games/score", headers=hdr, json={
            "game_id": gid,
            "difficulty": "normal",
            "score": 78.5,
            "accuracy": 0.9,
            "avg_rt_ms": 510.0,
            "max_combo": 6,
            "duration_sec": 45,
        })
        assert rs.status_code == 200
        sd = rs.json()
        assert sd["age_peer_percentile"] is not None
        assert sd["plan_update"] is not None
        assert first_game in sd["plan_update"]["completed_games"]

    # 6. 验证今日课表已被自动核销，且可手动打卡现实健脑微习惯
    rc2 = client.get("/me/plan/current", headers=hdr).json()
    assert rc2["stats"]["completed_days"] == 1
    assert rc2["today_session"]["status"] == "done"

    rchk = client.post("/me/plan/days/1/check", headers=hdr, json={"offline_habit_done": True})
    assert rchk.status_code == 200
    assert rchk.json()["stats"]["habits_done"] == 1

    # 7. 第 2 天模拟「今天太累」一键切换轻量恢复课
    radapt = client.post("/me/plan/days/2/check", headers=hdr, json={"adapt_recovery": True})
    assert radapt.status_code == 200
    d2 = next(d for d in radapt.json()["days"] if d["day_index"] == 2)
    assert d2["status"] == "adapted_recovery"
    assert d2["adapt_reason"]

    # 8. 导出包含 profile & training_plans；删除账号级联清理干净
    rexp = client.post("/me/export", headers=hdr, json={})
    assert rexp.status_code == 200
    ex = rexp.json()
    assert ex["profile"]["age_group"] == "26_35"
    assert len(ex["training_plans"]) == 1

    rdel = client.delete("/me", headers=hdr)
    assert rdel.status_code == 200
    assert client.get("/me/plan/current", headers=hdr).json()["has_plan"] is False


def test_senior_and_student_plans_differ_and_gender_score_fairness():
    client = TestClient(app)
    hdr_s = {"X-Anon-Key": "anon-v39-senior-user-01"}
    hdr_m = {"X-Anon-Key": "anon-v39-male-fair-0001"}
    hdr_f = {"X-Anon-Key": "anon-v39-female-fair-01"}

    # 60+ 银发用户默认温和起步（前 3 阶段 easy）且支持 14 天轻体验
    rs = client.post("/me/plan/preview", headers=hdr_s, json={
        "duration_days": 14,
        "profile": {
            "age_group": "60p",
            "gender": "prefer_not",
            "role_scene": "senior",
            "primary_goal": "vitality",
            "daily_minutes": 3,
            "weekly_days": 3,
            "elder_ui": True,
        },
    })
    assert rs.status_code == 200
    ps = rs.json()["preview"]
    assert ps["duration_days"] == 14
    assert ps["schedule"][0]["games"][0]["difficulty"] == "easy"
    assert "乐龄" in ps["care_note"]

    # 性别严守零歧视：同年龄同成绩，男/女同龄百分位与分数完全一致
    for h, g in ((hdr_m, "male"), (hdr_f, "female")):
        client.put("/me/profile", headers=h, json={"age_group": "26_35", "gender": g})
    sm = client.post("/games/score", headers=hdr_m, json={"game_id": "flanker", "difficulty": "normal", "score": 76.0, "accuracy": 0.9}).json()
    sf = client.post("/games/score", headers=hdr_f, json={"game_id": "flanker", "difficulty": "normal", "score": 76.0, "accuracy": 0.9}).json()
    assert sm["score"] == sf["score"]
    assert sm["percentile"] == sf["percentile"]
    assert sm["age_peer_percentile"] == sf["age_peer_percentile"]


def test_v40_smart_adapt_shift_missed_and_ai_strategy_awareness():
    from datetime import date, timedelta
    from app.db import SessionLocal
    from app.models import TrainingPlan, User

    client = TestClient(app)
    hdr = {"X-Anon-Key": "anon-v40-smart-user-001"}

    # 1. 创建学生备考画像 + 28 天方案
    rc = client.post("/me/plan", headers=hdr, json={
        "duration_days": 28,
        "profile": {
            "age_group": "18_25",
            "gender": "male",
            "role_scene": "student",
            "primary_goal": "memory",
            "daily_minutes": 6,
            "weekly_days": 5,
        },
    })
    assert rc.status_code == 201
    today_iso = rc.json()["today_date"]

    # 2. 记录今日低睡眠 (5.0h) -> /me/plan/current 自动触发 smart_adapt 推荐
    client.post("/me/covariates", headers=hdr, json={"day": today_iso, "code": "sleep", "value": 5.0})
    cur = client.get("/me/plan/current", headers=hdr).json()
    assert cur["smart_adapt"]["recommended"] is True
    assert cur["smart_adapt"]["trigger"] == "low_sleep"

    # 3. 一键应用智能恢复课 -> 替换为深呼吸 + 认颜色(easy)
    rad = client.post("/me/plan/adapt", headers=hdr, json={"action": "recovery", "reason": cur["smart_adapt"]["reason"]})
    assert rad.status_code == 200
    ad = rad.json()
    assert ad["today_session"]["status"] == "adapted_recovery"
    assert [g["game_id"] for g in ad["today_session"]["games"]] == ["breath", "stroop"]

    # 4. 模拟方案起始日提前 3 天（产生缺课），调用 shift_missed 一键顺延
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.anon_key == hdr["X-Anon-Key"]).first()
        tp = db.query(TrainingPlan).filter(TrainingPlan.user_id == u.id, TrainingPlan.status == "active").first()
        tp.start_date = (date.fromisoformat(today_iso) - timedelta(days=3)).isoformat()
        db.commit()
    finally:
        db.close()

    cur_m = client.get("/me/plan/current", headers=hdr).json()
    assert cur_m["missed_days_count"] >= 2
    rsh = client.post("/me/plan/adapt", headers=hdr, json={"action": "shift_missed"})
    assert rsh.status_code == 200
    assert rsh.json()["missed_days_count"] == 0

    # 5. /me/strategy 与 /me/ai/chat 全量感知备考画像与激活方案
    st = client.get("/me/strategy", headers=hdr).json()
    assert st["user_profile"]["role_scene"] == "student"
    assert st["active_plan"] is not None
    assert "备考" in st["cases"][0]["label"]

    chat = client.post("/me/ai/chat", headers=hdr, json={"message": "我的健脑方案今天练什么？"}).json()
    assert "工作记忆" in chat["reply"]
    assert any(a["href"] == "#/plan" for a in chat["suggested_actions"])


def test_miniprogram_bearer_auth_isolation():
    client = TestClient(app)
    mp_hdr = {"X-Anon-Key": "anon-mp-auth-test-0001", "X-Client-Platform": "miniprogram"}
    web_hdr = {"X-Anon-Key": "anon-web-auth-test-001"}

    # 小程序注册返回 access_token，可脱离 Cookie 仅凭 Bearer 访问 /auth/me
    r_mp = client.post("/auth/register", headers=mp_hdr, json={
        "username": "mpbearer01",
        "password": "Password123!",
    })
    assert r_mp.status_code == 201
    tok = r_mp.json().get("access_token")
    assert tok and len(tok) >= 20

    # 用全新无 Cookie 的客户端携带 Authorization: Bearer 验证身份
    fresh = TestClient(app)
    r_me = fresh.get("/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r_me.status_code == 200
    assert r_me.json()["authenticated"] is True
    assert r_me.json()["username"] == "mpbearer01"

    # Web 浏览器注册绝不向 JS 暴露 access_token（保持 HttpOnly Cookie 隔离）
    r_web = fresh.post("/auth/register", headers=web_hdr, json={
        "username": "webcookie01",
        "password": "Password123!",
    })
    assert r_web.status_code == 201
    assert "access_token" not in r_web.json()


