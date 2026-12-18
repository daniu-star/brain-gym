# -*- coding: utf-8 -*-
"""v24 统一游戏计分、常模百分位、六维档案、混排榜单与策略联动测试。"""
from __future__ import annotations


from fastapi.testclient import TestClient

from app.main import app


def test_game_score_profile_leaderboard_and_strategy_loop():
    client = TestClient(app)
    anon = "anon-v24-loop-user-01"

    # 1. 提交一局看箭头成绩（88 分）
    r1 = client.post("/games/score", json={
        "anon_key": anon,
        "game_id": "flanker",
        "difficulty": "normal",
        "score": 88.0,
        "accuracy": 0.94,
        "avg_rt_ms": 420.0,
        "max_combo": 11,
        "duration_sec": 32,
    })
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["score"] == 88.0
    assert 85.0 <= d1["percentile"] <= 99.9
    assert d1["is_pb"] is True
    assert d1["rank_pos"] >= 1
    assert d1["total_players"] >= 15
    assert d1["brain_region"] == "前扣带回 ACC"

    # 2. 改匿名昵称
    rn = client.put("/me/nickname", json={"anon_key": anon, "nickname": "闪电醒脑王"})
    assert rn.status_code == 200
    assert rn.json()["nickname"] == "闪电醒脑王"

    # 3. 查六维档案：主线完成 1/3，总分与排名均已点亮
    rp = client.get("/games/profile", params={"anon_key": anon})
    assert rp.status_code == 200
    dp = rp.json()
    assert dp["nickname"] == "闪电醒脑王"
    assert dp["composite_score"] == 88.0
    assert dp["mainline_done"] == 1
    assert len(dp["dims"]) == 6

    # 4. 查单游戏榜单：能看到自己高亮上榜
    rl = client.get("/leaderboard", params={"game": "flanker", "anon_key": anon})
    assert rl.status_code == 200
    dl = rl.json()
    assert dl["me"] is not None
    assert dl["me"]["nickname"] == "闪电醒脑王"
    assert any(item["is_me"] for item in dl["items"])

    # 5. 策略页自动联动刚玩的游戏成绩
    rs = client.get("/me/strategy", params={"anon_key": anon})
    assert rs.status_code == 200
    ds = rs.json()
    assert ds["has_score"] is True
    assert ds["summary"]["index"] == 88.0
    assert len(ds["cases"]) == 2


def test_chat_is_direct_and_never_overly_defensive():
    client = TestClient(app)
    anon = "anon-v25-chat-direct-01"
    defensive_phrases = ("不知道", "不据此", "无法判断", "不会凭空", "没有充分证据", "不作为承诺")
    questions = [
        "今天适合做什么？",
        "没睡好喝咖啡有用吗？",
        "这些小游戏真有用吗？",
        "下午两点很困怎么办？",
        "老是转头就忘怎么练？",
        "中午吃什么护脑？",
        "波动 4.4 以内算正常吗？",
    ]
    for q in questions:
        r = client.post("/me/ai/chat", json={"anon_key": anon, "message": q, "role": "coach"})
        assert r.status_code == 200
        reply = r.json()["reply"]
        assert len(reply) >= 24, f"reply too short for {q}: {reply}"
        for bad in defensive_phrases:
            assert bad not in reply, f"defensive phrase {bad!r} leaked for {q}: {reply}"


def test_v25_tier_streak_rank_delta_and_trend_fusion():
    client = TestClient(app)
    anon = "anon-v25-tier-trend-01"

    r1 = client.post("/games/score", json={
        "anon_key": anon,
        "game_id": "nback",
        "difficulty": "normal",
        "score": 86.0,
        "accuracy": 0.92,
        "avg_rt_ms": 480.0,
        "max_combo": 9,
        "duration_sec": 30,
    })
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["tier"]["name"] == "洞见"
    assert d1["tier"]["next_name"] == "宗师"
    assert d1["rank_delta"] >= 1

    # /games/profile returns tier, streak_days >= 1, and recent_days
    rp = client.get("/games/profile", params={"anon_key": anon})
    assert rp.status_code == 200
    dp = rp.json()
    assert dp["tier"]["name"] == "洞见"
    assert dp["streak_days"] >= 1
    assert len(dp["recent_days"]) >= 1

    # /me/trend automatically lights up from GameScore (no legacy /assess needed!)
    rt = client.get("/me/trend", params={"range": 30, "anon_key": anon})
    assert rt.status_code == 200
    dt = rt.json()
    assert len(dt["points"]) >= 1
    assert dt["points"][-1]["index"] == 86.0


def test_v26_difficulty_cap_anticheat_idempotency_and_breath_fairness():
    client = TestClient(app)
    anon = "anon-v26-fairness-01"
    hdr = {"X-Anon-Key": anon}

    # 1. Easy mode cannot reach 宗师 (>=92); capped at 82.0
    r_easy = client.post("/games/score", headers=hdr, json={
        "game_id": "flanker",
        "difficulty": "easy",
        "score": 99.0,
        "accuracy": 1.0,
        "avg_rt_ms": 300.0,
        "max_combo": 16,
        "duration_sec": 25,
    })
    assert r_easy.status_code == 200
    de = r_easy.json()
    assert de["score"] <= 82.0
    assert de["tier"]["name"] != "宗师"

    # 2. Server-side trial verification rejects client-tampered score + penalizes <150ms spam
    spam_trials = [{"hit": True, "rt_ms": 60} for _ in range(10)]
    r_spam = client.post("/games/score", headers=hdr, json={
        "game_id": "stroop",
        "difficulty": "hard",
        "score": 99.0,
        "accuracy": 1.0,
        "avg_rt_ms": 60.0,
        "max_combo": 10,
        "duration_sec": 15,
        "trials": spam_trials,
    })
    assert r_spam.status_code == 200
    assert r_spam.json()["score"] < 65.0

    # 3. Breath with zero interaction is capped at 52 (never 76-86 handout)
    r_br = client.post("/games/score", headers=hdr, json={
        "game_id": "breath",
        "difficulty": "hard",
        "score": 90.0,
        "accuracy": 0.0,
        "duration_sec": 60,
        "telemetry": {"interacted": False, "sync_rate": 0.0},
    })
    assert r_br.status_code == 200
    assert r_br.json()["score"] == 52.0

    # 4. Idempotency-Key deduplication on POST /games/score
    idem_hdr = {"X-Anon-Key": anon, "Idempotency-Key": "v26-idem-test-001"}
    p1 = client.post("/games/score", headers=idem_hdr, json={
        "game_id": "trail",
        "difficulty": "normal",
        "score": 81.0,
        "accuracy": 0.95,
        "avg_rt_ms": 500.0,
        "max_combo": 8,
        "duration_sec": 30,
    })
    p2 = client.post("/games/score", headers=idem_hdr, json={
        "game_id": "trail",
        "difficulty": "normal",
        "score": 81.0,
        "accuracy": 0.95,
        "avg_rt_ms": 500.0,
        "max_combo": 8,
        "duration_sec": 30,
    })
    assert p1.status_code == 200 and p2.status_code == 200
    assert p1.json()["id"] == p2.json()["id"]


def test_v26_challenge_persistence_strategy_history_export_delete_and_byok_ssrf():
    client = TestClient(app)
    anon = "anon-v26-lifecycle-01"
    hdr = {"X-Anon-Key": anon}

    # Score via Header auth (no anon_key in URL or body)
    rs = client.post("/games/score", headers=hdr, json={
        "game_id": "nback",
        "difficulty": "hard",
        "score": 94.0,
        "accuracy": 0.96,
        "avg_rt_ms": 380.0,
        "max_combo": 12,
        "duration_sec": 40,
    })
    assert rs.status_code == 200
    assert rs.json()["tier"]["name"] == "宗师"

    # Persist 3-stage challenge war report & read back
    rc = client.post("/challenges/run", headers=hdr, json={
        "difficulty": "hard",
        "avg_score": 94.0,
        "tier_name": "宗师",
        "percentile": 95.0,
        "stages": [{"game_id": "nback", "game_name": "记图形", "score": 94}],
    })
    assert rc.status_code == 200
    rl = client.get("/challenges/latest", headers=hdr)
    assert rl.status_code == 200 and rl.json()["has_run"] is True

    # Strategy persists StrategySnapshot & /me/today fuses GameScore
    st = client.get("/me/strategy", headers=hdr)
    assert st.status_code == 200 and st.json()["has_score"] is True
    sh = client.get("/me/strategy/history", headers=hdr)
    assert sh.status_code == 200 and len(sh.json()["items"]) >= 1
    td = client.get("/me/today", headers=hdr)
    assert td.status_code == 200 and td.json()["index"] is not None

    # Chat topic intent ("今天喝咖啡会影响睡觉吗？") hits caffeine KB instead of generic status
    ch = client.post("/me/ai/chat", headers=hdr, json={"message": "今天喝咖啡会影响睡觉吗？", "role": "coach"})
    assert ch.status_code == 200
    assert "咖啡" in ch.json()["reply"] and "14:00" in ch.json()["reply"]

    # BYOK proxy blocks private/non-https endpoints (SSRF guard)
    bp = client.post(
        "/me/ai/byok-proxy",
        headers={"X-User-Api-Key": "sk-test-1234567890"},
        json={"endpoint": "http://127.0.0.1:8000/health", "model": "test", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert bp.status_code == 400

    # Export includes game_scores, challenge_runs, strategy_snapshots
    ex = client.post("/me/export", headers=hdr, json={})
    assert ex.status_code == 200
    exd = ex.json()
    assert len(exd["game_scores"]) >= 1
    assert len(exd["challenge_runs"]) >= 1
    assert len(exd["strategy_snapshots"]) >= 1

    # /me/trend handles fractional GameScore daily averages cleanly (no Pydantic 500)
    client.post("/games/score", json={"game_id": "flanker", "difficulty": "normal", "score": 88.0, "accuracy": 0.94, "avg_rt_ms": 400.0}, headers=hdr)
    client.post("/games/score", json={"game_id": "stroop", "difficulty": "hard", "score": 93.0, "accuracy": 0.95, "avg_rt_ms": 410.0}, headers=hdr)
    tr = client.get("/me/trend", params={"range": 30}, headers=hdr)
    assert tr.status_code == 200
    assert len(tr.json()["points"]) >= 1
    assert isinstance(tr.json()["points"][-1]["index"], int)

    # DELETE /me removes user from leaderboard completely (no ghost record!)
    dm = client.delete("/me", headers=hdr)
    assert dm.status_code == 200 and dm.json()["deleted_game_scores"] >= 1
    lb = client.get("/leaderboard", params={"game": "all", "include_seeds": "false"}, headers=hdr)
    assert lb.status_code == 200
    assert lb.json()["me"] is None
