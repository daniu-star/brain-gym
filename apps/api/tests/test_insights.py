# -*- coding: utf-8 -*-
"""深度洞察 API 回归测试：昼夜节律窗口、N-of-1 个人生活对照、六维叠加雷达与 7 天补短板处方。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models import Covariate, GameScore, User
from app import services as svc


def test_insights_empty_user_returns_honest_defaults():
    client = TestClient(app)
    hdr = {"X-Anon-Key": "anon-insights-empty-01"}
    r = client.get("/me/insights", headers=hdr)
    assert r.status_code == 200
    d = r.json()
    assert d["summary"]["total_games"] == 0
    assert d["circadian"]["has_enough"] is False
    assert d["circadian"]["best_window"] is None
    assert len(d["radar"]) == 6
    assert all(item["current"] is None and item["norm_mu"] > 0 for item in d["radar"])
    assert len(d["n_of_1"]) == 4
    assert all(item["unlocked"] is False for item in d["n_of_1"])
    assert len(d["rx_7d"]) == 7


def test_insights_circadian_nof1_radar_and_rx_plan():
    client = TestClient(app)
    anon = "anon-insights-rich-01"
    hdr = {"X-Anon-Key": anon}

    today_iso = svc.local_day(svc.utcnow(), "Asia/Shanghai")
    # 构造两天数据：今天睡够 8h（上午 10:00 UTC+8 = 02:00 UTC）高分 88 / 380ms；昨天睡少 5h（下午 15:00 UTC+8 = 07:00 UTC）低分 68 / 540ms
    with SessionLocal() as db:
        u = svc.ensure_user(db, anon, "Asia/Shanghai")
        today_dt = datetime.fromisoformat(today_iso)
        yest_iso = (today_dt.date() - timedelta(days=1)).isoformat()

        t_morning_utc = datetime(today_dt.year, today_dt.month, today_dt.day, 2, 0, 0)
        yest_d = today_dt.date() - timedelta(days=1)
        t_noon_utc = datetime(yest_d.year, yest_d.month, yest_d.day, 7, 0, 0)

        db.add(GameScore(
            user_id=u.id, game_id="flanker", difficulty="normal",
            score=88.0, accuracy=0.95, avg_rt_ms=380.0, max_combo=12,
            duration_sec=30, percentile=90.0, is_pb=True, created_at=t_morning_utc,
        ))
        db.add(GameScore(
            user_id=u.id, game_id="nback", difficulty="normal",
            score=68.0, accuracy=0.75, avg_rt_ms=540.0, max_combo=4,
            duration_sec=35, percentile=55.0, is_pb=True, created_at=t_noon_utc,
        ))
        db.add(Covariate(user_id=u.id, day=today_iso, code="sleep", value=8.0))
        db.add(Covariate(user_id=u.id, day=yest_iso, code="sleep", value=5.0))
        db.add(Covariate(user_id=u.id, day=today_iso, code="train", value=1.0))
        db.commit()

    r = client.get("/me/insights", headers=hdr)
    assert r.status_code == 200
    d = r.json()

    # 1. 昼夜节律：上午晨光 88 分优于午后 68 分
    assert d["circadian"]["has_enough"] is True
    assert d["circadian"]["best_window"] == "morning"
    assert d["circadian"]["weak_window"] == "noon"

    # 2. N-of-1 睡眠对照已解锁且算出 +20.0 分、-160ms
    sleep_item = next(x for x in d["n_of_1"] if x["code"] == "sleep")
    assert sleep_item["unlocked"] is True
    assert sleep_item["high_avg"] == 88.0
    assert sleep_item["low_avg"] == 68.0
    assert sleep_item["delta_score"] == 20.0
    assert sleep_item["delta_rt_ms"] == -160.0

    # 3. 雷达与今日协变量同步
    assert d["summary"]["today_covariates"]["sleep"] == 8.0
    assert d["summary"]["today_covariates"]["train"] == 1.0
    nback_r = next(x for x in d["radar"] if x["game_id"] == "nback")
    assert nback_r["current"] == 68.0
    assert nback_r["avg_7d"] == 68.0

    # 4. 短板处方锁定分数最低的 nback 作为第 1 天重点
    assert d["weakest_game"]["game_id"] == "nback"
    assert d["rx_7d"][0]["game_id"] == "nback"
    assert "短板加固" in d["rx_7d"][0]["title"]
    assert d["rx_7d"][-1]["game_id"] == "challenge"
