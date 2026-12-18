# -*- coding: utf-8 -*-
"""S0 止血回归测试：覆盖 PG16 seed 类型、周报 500、分享卡 XSS/伪造、防作弊、训练隔离、AI 绕过、PY/JS 对拍。"""
from __future__ import annotations

import json
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger

import core.prng as P
import core.scoring as S
from app import services_ai as ai
from app.db import SessionLocal
from app.main import app
from app.models import MeasureSession, ScoreSnapshot

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _nback_rows_from_public(seq, *, hit: float = 1.0) -> list[dict]:
    rows = []
    for blk in seq:
        stims = [t["stim"] for t in blk["trials"]]
        for idx, tr in enumerate(blk["trials"]):
            assert "is_target" not in tr, "公开序列绝不能泄露 is_target 答案"
            tgt = idx >= 2 and stims[idx] == stims[idx - 2]
            resp = tgt if hit >= 1.0 else (not tgt)
            rows.append({
                "block_index": blk["block_index"],
                "trial_index": tr["trial_index"],
                "is_target": False,  # 故意传错，验证服务端按 seed 复算
                "response": resp,
                "rt_ms": 540.0,
                "gap_ms": 10.0,
                "hidden": False,
            })
    return rows


def test_seed_column_is_biginteger():
    col = MeasureSession.__table__.columns["seed"]
    assert isinstance(col.type, BigInteger)


def test_report_two_valid_days_returns_200(client):
    anon = "pytest-s0-report-2days"
    client.post("/auth/anon", json={"anon_key": anon})
    s1 = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    client.post(f"/sessions/{s1['session_id']}/trials?anon_key={anon}",
                json={"trials": _nback_rows_from_public(s1["sequence"], hit=1.0)})
    client.post(f"/sessions/{s1['session_id']}/complete?anon_key={anon}")
    # 把第一天挪到昨天
    with SessionLocal() as db:
        snap = db.query(ScoreSnapshot).filter(ScoreSnapshot.session_id == s1["session_id"]).one()
        snap.created_at = snap.created_at - timedelta(days=1)
        sess = db.get(MeasureSession, s1["session_id"])
        sess.completed_at = sess.completed_at - timedelta(days=1)
        db.commit()
    s2 = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    client.post(f"/sessions/{s2['session_id']}/trials?anon_key={anon}",
                json={"trials": _nback_rows_from_public(s2["sequence"], hit=0.0)})
    client.post(f"/sessions/{s2['session_id']}/complete?anon_key={anon}")

    r = client.get(f"/me/reports/week?anon_key={anon}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["valid_days"] == 2
    assert body["notable"] and body["notable"][0]["kind"] == "trend"


def test_train_does_not_write_score_snapshot(client):
    anon = "pytest-s0-train-no-snap"
    client.post("/auth/anon", json={"anon_key": anon})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True, "kind": "train"}).json()
    client.post(f"/sessions/{s['session_id']}/trials?anon_key={anon}",
                json={"trials": _nback_rows_from_public(s["sequence"], hit=1.0)})
    r = client.post(f"/sessions/{s['session_id']}/complete?anon_key={anon}")
    assert r.status_code == 200
    assert r.json()["quality"] == "A"
    with SessionLocal() as db:
        cnt = db.query(ScoreSnapshot).filter(ScoreSnapshot.session_id == s["session_id"]).count()
    assert cnt == 0, "训练绝不能写入 score_snapshot"


def test_trials_reject_out_of_bounds_and_after_complete(client):
    anon = "pytest-s0-anticheat"
    client.post("/auth/anon", json={"anon_key": anon})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    sid = s["session_id"]
    bad = [{"block_index": 2, "trial_index": 50, "is_target": True, "response": True,
            "rt_ms": 500.0, "gap_ms": 10.0, "hidden": False}]
    assert client.post(f"/sessions/{sid}/trials?anon_key={anon}", json={"trials": bad}).status_code == 409

    client.post(f"/sessions/{sid}/trials?anon_key={anon}",
                json={"trials": _nback_rows_from_public(s["sequence"], hit=1.0)})
    assert client.post(f"/sessions/{sid}/complete?anon_key={anon}").status_code == 200
    # 已结算会话再写试次必须被拒
    again = client.post(f"/sessions/{sid}/trials?anon_key={anon}",
                        json={"trials": _nback_rows_from_public(s["sequence"], hit=1.0)})
    assert again.status_code == 409


def test_share_card_ignores_client_forgery_and_escapes_xss(client):
    anon = "pytest-s0-share-xss"
    client.post("/auth/anon", json={"anon_key": anon})
    # 无有效测量不能建卡
    no_m = client.post("/share/cards", json={"anon_key": anon, "index": 99, "status": "<svg>", "date": "2026-12-15"})
    assert no_m.status_code == 409

    s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    client.post(f"/sessions/{s['session_id']}/trials?anon_key={anon}",
                json={"trials": _nback_rows_from_public(s["sequence"], hit=1.0)})
    settled = client.post(f"/sessions/{s['session_id']}/complete?anon_key={anon}").json()

    # 故意传伪造值 + XSS 载荷，服务端必须忽略并使用真实快照
    card = client.post("/share/cards", json={
        "anon_key": anon, "index": 12, "status": '"><svg/onload=1>', "date": "1999-01-01"
    }).json()
    view = client.get(f"/share/{card['slug']}").json()
    assert view["index"] == settled["index"]
    assert view["status"] == settled["status"]

    html_res = client.get(f"/s/{card['slug']}")
    assert html_res.status_code == 200
    assert "<svg/onload=1>" not in html_res.text
    assert 'property="og:image" content="http' in html_res.text

    og_res = client.get(f"/og/share/{card['slug']}")
    assert og_res.status_code == 200
    assert og_res.headers["content-type"] in ("image/png", "image/svg+xml")


def test_ai_validator_blocks_empty_and_claim_bypass_and_allows_prescription():
    facts = ai.build_facts(index=83, status="透", quality="A",
                           dims={"wm": 100}, prev_index=79, week=[83, 80, 79], role="explainer")
    ok_empty, probs_empty = ai.validate([], facts)
    assert not ok_empty and probs_empty

    # 挂 claim ID 不能再豁免诊断/归因句式
    claim_eids = [i["eid"] for i in facts["items"] if i.get("kind") == "claim"]
    if claim_eids:
        ok_bypass, _ = ai.validate(
            [{"text": "你今天的表现和睡眠有关。", "eids": [claim_eids[0]]}], facts)
        assert not ok_bypass

    # 单独「处方」不再误杀，而「处方药」仍拦截
    ok_rx, probs_rx = ai.validate(
        [{"text": "按今天的处方完成本次练习。", "eids": ["F-INDEX"]}], facts)
    assert ok_rx, probs_rx
    ok_drug, _ = ai.validate(
        [{"text": "不要乱吃处方药。", "eids": ["F-INDEX"]}], facts)
    assert not ok_drug


def test_build_switch_has_deterministic_color_and_shape():
    a = P.build_switch(12345, blocks=1, trials_per_block=8)
    b = P.build_switch(12345, blocks=1, trials_per_block=8)
    assert a == b
    for tr in a[0]["trials"]:
        assert tr["color"] in ("red", "blue")
        assert tr["shape"] in ("circle", "square")


def test_python_node_trend_state_parity():
    cases = [
        ([40, 50, 60], 70),
        ([70, 60, 50], 40),
        ([50, 51, 52], 53),
        ([50, 60, 55], 65),
        ([], 57),
        ([60], 65),
        ([60], 55),
    ]
    js_path = (ROOT / "apps" / "web" / "src" / "core" / "scoring.js").as_uri()
    script = (
        f"import {{ trendState }} from {json.dumps(js_path)};\n"
        f"const cases = {json.dumps(cases)};\n"
        "console.log(JSON.stringify(cases.map(([p, c]) => trendState(p, c))));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, check=True)
    js_out = json.loads(res.stdout)
    for (prev, cur), j in zip(cases, js_out):
        py = S.trend_state(prev, cur)
        assert py == j, f"PY/JS drift on {(prev, cur)}: py={py} vs js={j}"
