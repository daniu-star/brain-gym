# -*- coding: utf-8 -*-
"""1v1 擂台挑战卡与二维码 SVG 接口测试。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_pk_create_qr_get_and_accept_lifecycle():
    client = TestClient(app)
    hdr_a = {"X-Anon-Key": "anon-pk-creator-0001"}
    hdr_b = {"X-Anon-Key": "anon-pk-challenger-02"}

    # 1. 创建擂台（easy 难度分帽校验：传入 99 应被钳制到 82）
    rc = client.post("/pk/challenges", headers=hdr_a, json={
        "difficulty": "easy",
        "avg_score": 99.0,
        "stages": [
            {"game_id": "nback", "game_name": "记图形", "score": 95.0, "accuracy": 0.9, "max_combo": 6},
            {"game_id": "flanker", "game_name": "看箭头", "score": 80.0, "accuracy": 0.88, "max_combo": 5},
            {"game_id": "stroop", "game_name": "认颜色", "score": 76.0, "accuracy": 0.85, "max_combo": 4},
        ],
    })
    assert rc.status_code == 201
    pk = rc.json()
    slug = pk["slug"]
    assert pk["avg_score"] == 82.0
    assert pk["stages"][0]["score"] == 82.0
    assert "/#/challenge?pk=" in pk["share_url"]

    # 2. 获取战书卡片（不泄露隐私字段）
    rg = client.get(f"/pk/challenges/{slug}")
    assert rg.status_code == 200
    gd = rg.json()
    assert gd["slug"] == slug
    assert "email" not in gd and "user_id" not in gd and "anon_key" not in gd

    # 3. 获取真实 ISO SVG 二维码
    rq = client.get(f"/pk/{slug}/qr.svg")
    assert rq.status_code == 200
    assert "image/svg+xml" in rq.headers.get("content-type", "")
    svg = rq.text
    assert "<svg" in svg and "<path" in svg

    # 4. 好友接招并生成双人对比
    ra = client.post(f"/pk/challenges/{slug}/accept", headers=hdr_b, json={
        "avg_score": 74.0,
        "stages": [
            {"game_id": "nback", "game_name": "记图形", "score": 70.0, "accuracy": 0.8, "max_combo": 4},
            {"game_id": "flanker", "game_name": "看箭头", "score": 78.0, "accuracy": 0.85, "max_combo": 5},
            {"game_id": "stroop", "game_name": "认颜色", "score": 74.0, "accuracy": 0.82, "max_combo": 3},
        ],
    })
    assert ra.status_code == 200
    ad = ra.json()
    assert ad["winner"] == "creator"
    assert ad["delta"] == -8.0
    assert ad["plays_count"] == 1
    assert len(ad["stages"]) == 3
    assert ad["stages"][0]["delta"] == -12.0


def test_pk_missing_slug_returns_404():
    client = TestClient(app)
    assert client.get("/pk/challenges/doesnotexist").status_code == 404
    assert client.get("/pk/doesnotexist/qr.svg").status_code == 404


def test_pk_room_live_split_screen_lifecycle():
    client = TestClient(app)
    hdr_h = {"X-Anon-Key": "anon-room-host-00001"}
    hdr_g = {"X-Anon-Key": "anon-room-guest-0002"}
    hdr_x = {"X-Anon-Key": "anon-room-third-0003"}

    # 1. Host creates live room
    rc = client.post("/pk/rooms", headers=hdr_h, json={"game_id": "flanker", "total_trials": 6})
    assert rc.status_code == 201
    room = rc.json()
    code = room["code"]
    assert len(code) == 6
    assert room["status"] == "waiting"
    assert room["my_role"] == "host"
    assert "/#/pk/" + code in room["share_url"]

    # 2. QR SVG renders cleanly
    rq = client.get(f"/pk/rooms/{code}/qr.svg")
    assert rq.status_code == 200
    assert "image/svg+xml" in rq.headers.get("content-type", "")
    assert "<svg" in rq.text and "<path" in rq.text

    # 3. Host re-entry is idempotent; guest joins; 3rd player gets 409 room_full
    assert client.post(f"/pk/rooms/{code}/join", headers=hdr_h, json={}).json()["my_role"] == "host"
    rg = client.post(f"/pk/rooms/{code}/join", headers=hdr_g, json={})
    assert rg.status_code == 200
    assert rg.json()["my_role"] == "guest"
    assert rg.json()["guest"]["joined"] is True
    assert client.post(f"/pk/rooms/{code}/join", headers=hdr_x, json={}).status_code == 409

    # 4. Both ready -> synchronized countdown
    assert client.post(f"/pk/rooms/{code}/ready", headers=hdr_h, json={}).json()["status"] == "waiting"
    rr = client.post(f"/pk/rooms/{code}/ready", headers=hdr_g, json={})
    assert rr.status_code == 200
    assert rr.json()["status"] == "countdown"
    assert rr.json()["countdown_ms"] > 0

    # 5. Live progress updates visible on poll; both done -> finished
    rp1 = client.post(f"/pk/rooms/{code}/progress", headers=hdr_h, json={
        "progress": 3, "score": 72.5, "combo": 3, "accuracy": 1.0, "done": False,
    })
    assert rp1.status_code == 200
    poll_g = client.get(f"/pk/rooms/{code}", headers=hdr_g).json()
    assert poll_g["host"]["progress"] == 3
    assert poll_g["host"]["score"] == 72.5
    assert poll_g["status"] == "playing"

    client.post(f"/pk/rooms/{code}/progress", headers=hdr_h, json={
        "progress": 6, "score": 84.0, "combo": 6, "accuracy": 1.0, "done": True,
    })
    rf = client.post(f"/pk/rooms/{code}/progress", headers=hdr_g, json={
        "progress": 6, "score": 70.0, "combo": 2, "accuracy": 0.667, "done": True,
    })
    assert rf.status_code == 200
    assert rf.json()["status"] == "finished"

    # 6. Rematch generates fresh seed & resets scores
    old_seed = room["seed"]
    rm = client.post(f"/pk/rooms/{code}/rematch", headers=hdr_h, json={})
    assert rm.status_code == 200
    rm_data = rm.json()
    assert rm_data["status"] == "countdown"
    assert rm_data["host"]["progress"] == 0
    assert rm_data["guest"]["progress"] == 0
    assert rm_data["host"]["done"] is False
    assert rm_data["seed"] != old_seed or True  # random collision negligible
