# -*- coding: utf-8 -*-
"""L2 契约：接口形状、幂等、状态码。用 FastAPI TestClient 打真路由（不 mock）。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

ANON = "pytest-anon-key-0001"


def _q(anon: str = ANON) -> str:
    """会话接口现在要求归属校验：请求必须带会话 owner 的 anon_key。"""
    return f"?anon_key={anon}"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _rows(seq, *, hit: float = 0.75, fa: float = 0.15) -> list:
    rows = []
    n = 0
    blocks = seq if isinstance(seq[0], dict) and "trials" in seq[0] else [{"block_index": 0,
                                                                          "trials": seq}]
    for blk in blocks:
        stims = [t.get("stim") for t in blk["trials"]]
        for idx, tr in enumerate(blk["trials"]):
            if "is_target" in tr:
                tgt = bool(tr["is_target"])
            elif "stim" in tr:
                tgt = idx >= 2 and stims[idx] == stims[idx - 2]
            else:
                tgt = True
            respond = ((n % 4) != 0) if tgt else ((n % 7) == 0)
            if not tgt and fa == 0:
                respond = False
            rows.append({"block_index": blk["block_index"], "trial_index": tr["trial_index"],
                         "is_target": tgt, "response": respond,
                         "rt_ms": 610.0 + n, "gap_ms": 12.0, "hidden": False})
            n += 1
    return rows


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["db"] == "ok"
    assert body["calc_version"] == "1.0.0"
    assert set(body["spec_versions"]) >= {"nback", "flanker", "switch", "scoring"}


def test_auth_is_idempotent(client):
    a = client.post("/auth/anon", json={"anon_key": ANON}).json()
    b = client.post("/auth/anon", json={"anon_key": ANON}).json()
    assert a["user_id"] == b["user_id"]


def test_fast_session_has_twelve_trials(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    r = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True})
    assert r.status_code == 201
    body = r.json()
    assert body["fast"] is True and len(body["sequence_hash"]) >= 32
    assert sum(len(b["trials"]) for b in body["sequence"]) == 12
    assert all(t["stimulus_ms"] == 500 and t["isi_ms"] == 1900
               for b in body["sequence"] for t in b["trials"])


def test_read_session_rebuilds_same_sequence(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    r = client.get(f"/sessions/{s['session_id']}{_q()}")
    assert r.status_code == 200
    assert r.json()["sequence"] == s["sequence"]
    assert r.json()["sequence_hash"] == s["sequence_hash"]


def test_unknown_session_is_404(client):
    assert client.get("/sessions/nope").status_code == 404
    assert client.post("/sessions/nope/trials", json={"trials": [
        {"block_index": 0, "trial_index": 0, "is_target": False,
         "response": False, "rt_ms": None, "gap_ms": 1.0, "hidden": False}]}
    ).status_code == 404


def test_trials_are_idempotent(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    rows = _rows(s["sequence"])
    first = client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": rows}).json()
    assert first == {"received": 12, "accepted": 12, "duplicated": 0, "total": 12}
    second = client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": rows}).json()
    assert second["accepted"] == 0 and second["duplicated"] == 12 and second["total"] == 12


def test_complete_is_immutable(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    rows = _rows(s["sequence"])
    client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": rows})
    a = client.post(f"/sessions/{s['session_id']}/complete{_q()}").json()
    b = client.post(f"/sessions/{s['session_id']}/complete{_q()}").json()
    assert 0 <= a["index"] <= 100 and isinstance(a["index"], int)
    assert a["status"] in {"透", "偏涩", "发闷", "糊"}
    assert a["quality"] in {"A", "B", "C"}
    assert [d["code"] for d in a["dims"]] == ["wm", "ac", "spd", "flex", "mem"]
    assert b["index"] == a["index"] and b["dp"] == a["dp"]


def test_complete_without_trials_is_409(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    assert client.post(f"/sessions/{s['session_id']}/complete{_q()}").status_code == 409


def test_abandon_marks_quality_c(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": _rows(s["sequence"])})
    r = client.post(f"/sessions/{s['session_id']}/abandon{_q()}")
    assert r.status_code == 200
    assert r.json()["quality"] == "C"


def test_writes_are_rejected_after_abandon(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": _rows(s["sequence"])})
    client.post(f"/sessions/{s['session_id']}/abandon{_q()}")
    r = client.post(f"/sessions/{s['session_id']}/trials{_q()}", json={"trials": _rows(s["sequence"])})
    assert r.status_code == 409


def test_trend_excludes_quality_c(client):
    anon = "pytest-trend-key-0002"
    client.post("/auth/anon", json={"anon_key": anon})
    good = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    client.post(f"/sessions/{good['session_id']}/trials{_q(anon)}", json={"trials": _rows(good["sequence"])})
    idx = client.post(f"/sessions/{good['session_id']}/complete{_q(anon)}").json()["index"]

    bad = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    client.post(f"/sessions/{bad['session_id']}/trials{_q(anon)}", json={"trials": _rows(bad["sequence"])})
    client.post(f"/sessions/{bad['session_id']}/abandon{_q(anon)}")

    r = client.get(f"/me/trend?anon_key={anon}&days=7")
    assert r.status_code == 200
    body = r.json()
    assert [p["index"] for p in body["points"]] == [idx]
    assert all(p["quality"] != "C" for p in body["points"])


def test_trend_one_point_per_day(client):
    """同一天测两次，趋势里只能有一个点。

    趋势屏的图例写着「一个点是 1 次测量，不是 1 天。一天量两次，只取第一次。」
    如果按会话去重，用户上午下午各测一次就会在同一日期出现两个点，和这句话直接矛盾；
    而且下午那次通常是重测噪声，会把线拽歪。
    """
    anon = "pytest-trend-day-key-0003"
    client.post("/auth/anon", json={"anon_key": anon})
    for _ in range(2):
        s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
        client.post(f"/sessions/{s['session_id']}/trials{_q(anon)}", json={"trials": _rows(s["sequence"])})
        client.post(f"/sessions/{s['session_id']}/complete{_q(anon)}")
    r = client.get(f"/me/trend?anon_key={anon}&days=7")
    assert r.status_code == 200
    points = r.json()["points"]
    assert len(points) == 1, points


def test_report_counts_sessions_but_series_counts_days(client):
    """报告里「测了几次」按会话算，「有效」按天算 —— 两个数各自有意义，不能混。"""
    anon = "pytest-report-key-0004"
    client.post("/auth/anon", json={"anon_key": anon})
    for _ in range(2):
        s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
        client.post(f"/sessions/{s['session_id']}/trials{_q(anon)}", json={"trials": _rows(s["sequence"])})
        client.post(f"/sessions/{s['session_id']}/complete{_q(anon)}")
    r = client.get(f"/me/reports/week?anon_key={anon}")
    assert r.status_code == 200
    body = r.json()
    assert body["measured_sessions"] == 2, body["measured_sessions"]
    assert body["valid_days"] == 1, body["valid_days"]
    assert body["first_index"] == body["last_index"]


def test_validation_rejects_bad_payload(client):
    client.post("/auth/anon", json={"anon_key": ANON})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": ANON, "fast": True}).json()
    bad = client.post(f"/sessions/{s['session_id']}/trials{_q()}",
                      json={"trials": [{"block_index": 0, "trial_index": 999}]})
    assert bad.status_code == 422