# -*- coding: utf-8 -*-
"""v21 P0 回归：取数同源、鉴权、导出一致性、AI 红线。

这一组测试锁的都是「同一个问题有两个答案」或者「谁都能读到/改掉」的类型：
每一条都对应 docs/review/v21/07-model.md 与 08-dev.md 里实测确认过的漏洞。
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import services as svc
from app.main import app
from app.models import MeasureSession, ScoreSnapshot, User
from app.db import SessionLocal

ANON = "pytest-p0-anon-0001"
OTHER = "pytest-p0-anon-0002"
ADMIN = {"X-Admin-Token": "pytest-admin-token"}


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
            if hit >= 1.0:
                respond = tgt
            elif hit <= 0.0:
                respond = not tgt
            else:
                respond = ((n % 4) != 0) if tgt else ((n % 7) == 0)
            rows.append({"block_index": blk["block_index"], "trial_index": tr["trial_index"],
                         "is_target": tgt, "response": respond,
                         "rt_ms": 610.0 + n, "gap_ms": 12.0, "hidden": False})
            n += 1
    return rows


def _measure(client: TestClient, anon: str, *, hit: float = 0.75, kind: str = "measure"):
    """跑一次完整测量，返回 (session_id, 结算响应)。"""
    client.post("/auth/anon", json={"anon_key": anon})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": anon,
                                       "fast": True, "kind": kind}).json()
    sid = s["session_id"]
    client.post(f"/sessions/{sid}/trials?anon_key={anon}", json={"trials": _rows(s["sequence"], hit=hit)})
    r = client.post(f"/sessions/{sid}/complete?anon_key={anon}")
    assert r.status_code == 200, r.text
    return sid, r.json()


# ---------------------------------------------------------------- 1. 取数同源
def test_today_result_and_ai_use_same_first_of_day(client):
    """同一天测两次（好、差），today / result / ai 必须都报「当天第一次」。"""
    anon = "pytest-p0-same-source"
    sid1, first = _measure(client, anon, hit=1.0)     # 全对：高分
    sid2, second = _measure(client, anon, hit=0.0)    # 全错：低分
    with SessionLocal() as db:
        own2 = db.query(ScoreSnapshot).filter(ScoreSnapshot.session_id == sid2).one()
    assert own2.index != first["index"], "两次原始分必须不同，才测得出取数是否同源"
    assert second["index"] == first["index"], "第二次 complete 也返回当天第一次"

    today = client.get(f"/me/today?anon_key={anon}").json()
    assert today["index"] == first["index"]

    r2 = client.get(f"/sessions/{sid2}/result?anon_key={anon}").json()
    assert r2["index"] == first["index"], "同日第二次的结果页也必须显示当天第一次"
    assert r2["session_id"] == sid2
    assert r2["no"] == 1 and r2["prev_index"] is None

    facts = client.post("/me/ai/facts", json={"anon_key": anon, "role": "explainer"}).json()
    idx = next(i for i in facts["facts"]["items"] if i["eid"] == "F-INDEX")
    assert idx["value"] == first["index"]


def test_ai_prev_is_previous_day_not_previous_session(client):
    """「上次对比」取前一个有效日，不取最新两条快照（同日第二次不能当上次）。"""
    anon = "pytest-p0-ai-prev"
    _d1, first = _measure(client, anon, hit=1.0)
    _d2, second = _measure(client, anon, hit=0.0)
    facts = client.post("/me/ai/facts", json={"anon_key": anon, "role": "explainer"}).json()
    items = {i["eid"]: i for i in facts["facts"]["items"]}
    assert items["F-INDEX"]["value"] == first["index"]
    # 同一天没有「上一个有效日」→ 不应有 F-DELTA（更不能拿同日第二次数当上次）
    assert "F-DELTA" not in items


def test_today_ignores_yesterday(client):
    """昨天测过、今天没测：today 必须是空，不能拿昨天的分数冒充今天。"""
    anon = "pytest-p0-yesterday"
    client.post("/auth/anon", json={"anon_key": anon})
    sid, _ = _measure(client, anon)
    with SessionLocal() as db:
        user = db.query(User).filter(User.anon_key == anon).one()
        # 把这次结算挪到昨天（UTC 现在 -1 天，用户时区仍是昨天）
        for snap in db.query(ScoreSnapshot).filter(
                ScoreSnapshot.session_id == sid).all():
            snap.created_at = snap.created_at - __import__("datetime").timedelta(days=1)
        sess = db.get(MeasureSession, sid)
        sess.completed_at = sess.completed_at - __import__("datetime").timedelta(days=1)
        db.commit()
    body = client.get(f"/me/today?anon_key={anon}").json()
    assert body["index"] is None, body
    assert body["lastSessionAt"] is None
    assert body["plan"]["label"] == "先做短的"


# ---------------------------------------------------------------- 2. trend range
def test_trend_honours_range_parameter(client):
    anon = "pytest-p0-trend-range"
    _measure(client, anon)
    for rng in (30, 7, 1):
        body = client.get(f"/me/trend?anon_key={anon}&range={rng}").json()
        assert body["range"] == rng
    assert client.get(f"/me/trend?anon_key={anon}").json()["range"] == 30


def test_trend_date_uses_user_timezone(client):
    """日期标签必须与 day_first 分组同一个时区（用户 tz），不能用 UTC。"""
    anon = "pytest-p0-trend-tz"
    client.post("/auth/anon", json={"anon_key": anon, "tz": "Asia/Shanghai"})
    _measure(client, anon)
    body = client.get(f"/me/trend?anon_key={anon}&range=7").json()
    with SessionLocal() as db:
        user = db.query(User).filter(User.anon_key == anon).one()
        sids = [s.id for s in db.query(MeasureSession)
                .filter(MeasureSession.user_id == user.id).all()]
        snaps = db.query(ScoreSnapshot).filter(ScoreSnapshot.session_id.in_(sids)) \
            .order_by(ScoreSnapshot.created_at.asc()).all()
        expected = svc.local_day(snaps[-1].created_at, user.tz)
    assert body["points"], body
    assert body["points"][-1]["date"] == expected


# ---------------------------------------------------------------- 3. 会话鉴权
def test_session_reads_require_owner_key(client):
    anon = "pytest-p0-auth-a"
    sid, _ = _measure(client, anon)
    assert client.get(f"/sessions/{sid}").status_code == 401
    assert client.get(f"/sessions/{sid}?anon_key={OTHER}").status_code == 403
    ok = client.get(f"/sessions/{sid}?anon_key={anon}")
    assert ok.status_code == 200 and ok.json()["sequence"]
    # header 传法也认
    ok2 = client.get(f"/sessions/{sid}", headers={"X-Anon-Key": anon})
    assert ok2.status_code == 200


def test_session_result_requires_owner_key(client):
    anon = "pytest-p0-auth-b"
    sid, _ = _measure(client, anon)
    assert client.get(f"/sessions/{sid}/result").status_code == 401
    assert client.get(f"/sessions/{sid}/result?anon_key={OTHER}").status_code == 403
    assert client.get(f"/sessions/{sid}/result?anon_key={anon}").status_code == 200


def test_session_writes_require_owner_key(client):
    anon = "pytest-p0-auth-c"
    client.post("/auth/anon", json={"anon_key": anon})
    s = client.post("/sessions", json={"mod": "nback", "anon_key": anon, "fast": True}).json()
    sid = s["session_id"]
    rows = _rows(s["sequence"])
    # 别人既不能写试次，也不能改状态
    assert client.post(f"/sessions/{sid}/trials", json={"trials": rows}).status_code == 401
    assert client.post(f"/sessions/{sid}/trials?anon_key={OTHER}",
                       json={"trials": rows}).status_code == 403
    assert client.post(f"/sessions/{sid}/complete?anon_key={OTHER}").status_code == 403
    assert client.post(f"/sessions/{sid}/abandon?anon_key={OTHER}").status_code == 403
    # body 里带 key 也接受（旧客户端）
    assert client.post(f"/sessions/{sid}/trials",
                       json={"trials": rows, "anon_key": anon}).status_code == 200
    assert client.post(f"/sessions/{sid}/complete?anon_key={anon}").status_code == 200


def test_unknown_session_still_404_not_401(client):
    """会话不存在时不泄露存在性，也不因缺 key 提前 401。"""
    assert client.get("/sessions/nope").status_code == 404
    assert client.get("/sessions/nope/result?anon_key=" + OTHER).status_code == 404


# ---------------------------------------------------------------- 4. admin token
def test_admin_endpoints_require_token(client):
    for path in ("/admin/modules", "/admin/ai/health"):
        assert client.get(path).status_code == 403, path
        assert client.get(path, headers={"X-Admin-Token": "wrong"}).status_code == 403, path
        assert client.get(path, headers=ADMIN).status_code == 200, path
    assert client.post("/ab/analyze", json={"code": "fx.density"}).status_code == 403
    r = client.post("/ab/analyze", json={"code": "fx.density"}, headers=ADMIN)
    assert r.status_code == 200
    # POST /admin/modules 也必须有 token（原来是任何人一个 anon_key 就能关依据页）
    assert client.post("/admin/modules?code=evidence&on=false").status_code == 403
    r = client.post("/admin/modules?code=evidence&on=true", headers=ADMIN)
    assert r.status_code == 200 and r.json()["on"] is True


# ---------------------------------------------------------------- 5. export / delete
def test_export_contains_new_sections_and_separates_training(client):
    anon = "pytest-p0-export"
    sid, _ = _measure(client, anon)
    _measure(client, anon, kind="train")          # 训练会话：不能混进测量快照
    client.post("/me/consent", json={"anon_key": anon})
    card = client.post("/share/cards", json={"anon_key": anon, "index": 61,
                                            "status": "透", "date": "2026-12-14"}).json()
    client.post("/me/ai/check", json={"anon_key": anon, "role": "explainer",
                                      "sentences": [], "model_attempted": False})
    client.post("/ab/assign", json={"anon_key": anon, "codes": ["fx.density"]})

    body = client.post("/me/export", json={"anon_key": anon}).json()
    assert body["user"]["consent_at"], "consent_at 必须导出"
    for key in ("share_cards", "ai_events", "ab_assignments"):
        assert key in body, key
    assert body["share_cards"][0]["slug"] == card["slug"]
    assert body["ai_events"], "AI 事件必须导出"
    assert body["ab_assignments"], "AB 分组必须导出"
    # 训练会话不混进测量序列
    assert all(s["kind"] == "measure" for s in body["sessions"])
    assert body["train_sessions"], "训练会话另列，不丢数据"
    measure_ids = {s["id"] for s in body["sessions"]}
    assert {n["session_id"] for n in body["scores"]} <= measure_ids
    assert {t["session_id"] for t in body["trials"]} <= measure_ids
    assert body["scores"], "测量快照不能为空"


def test_delete_me_removes_share_card_events_and_assignments(client):
    anon = "pytest-p0-delete"
    _measure(client, anon)
    card = client.post("/share/cards", json={"anon_key": anon, "index": 83,
                                            "status": "透", "date": "2026-12-14"}).json()
    client.post("/me/ai/check", json={"anon_key": anon, "role": "explainer",
                                      "sentences": [], "model_attempted": False})
    client.post("/ab/assign", json={"anon_key": anon, "codes": ["fx.density"]})
    assert client.get(f"/share/{card['slug']}").status_code == 200

    r = client.delete(f"/me?anon_key={anon}")
    assert r.status_code == 200
    assert client.get(f"/share/{card['slug']}").status_code == 404, "删号后分享卡必须失效"
    client.post("/auth/anon", json={"anon_key": anon})
    events = client.get(f"/me/ai/events?anon_key={anon}").json()
    assert events["recent"] == [] and events["attempted"] == 0


# ---------------------------------------------------------------- 6. AI 红线
def _facts(client, anon="pytest-p0-ai-red", role="explainer"):
    _measure(client, anon)
    return client.post("/me/ai/facts", json={"anon_key": anon, "role": role}).json()


def test_no_model_is_recorded_and_visible(client):
    anon = "pytest-p0-no-model"
    _measures = _measure(client, anon)
    r = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer", "sentences": [],
        "model_attempted": False, "byok_present": False, "request_sent": False,
    }).json()
    assert r["ok"] is True and r["source"] == "rule"
    events = client.get(f"/me/ai/events?anon_key={anon}").json()
    assert events["no_model"] == 1 and events["attempted"] == 0
    # 红线分母不被没配 key 的样本污染，也不会「永远 100%」
    assert events["failure_rate"] == 0.0
    health = client.get("/health").json()
    assert health["no_model"] >= 1
    assert "no_model" in health["ai"]


def test_model_answer_cannot_bypass_by_claiming_client_false(client):
    """客户端传 model_attempted=false 就送模型句子：不能白上屏。"""
    anon = "pytest-p0-bypass"
    facts = _facts(client, anon)
    stolen = [{"text": "这次余额 83，状态词是「透」。", "eids": ["F-INDEX"]}]
    # 这句其实是规则版也会产出的同款文案——先确认纯规则（空句子）路径
    r = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer", "sentences": stolen,
        "model_attempted": False, "byok_present": False, "request_sent": False,
    }).json()
    assert r["source"] == "rule"
    # 换成模型才会产出的句子，且声称没调模型
    r2 = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer",
        "sentences": [{"text": "今天的读数和你的作息很有关系，可以早点睡。", "eids": []}],
        "model_attempted": False, "byok_present": False, "request_sent": False,
    }).json()
    assert r2["ok"] is True and r2["source"] == "rule"
    assert all(s["text"] != "今天的读数和你的作息很有关系，可以早点睡。" for s in r2["sentences"]), \
        "没真调模型时模型句子不能上屏"
    events = client.get(f"/me/ai/events?anon_key={anon}").json()
    assert events["rule_suspect"] >= 1
    assert events["attempted"] == 0


def test_attempted_requires_byok_and_request_sent(client):
    anon = "pytest-p0-attempted"
    _facts(client, anon)
    good = [{"text": "这次余额 83，状态词是「透」。", "eids": ["F-INDEX", "F-STATUS"]}]
    # 有模型但没发请求 → 不算尝试
    a = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer", "sentences": good,
        "byok_present": True, "request_sent": False}).json()
    assert a["source"] == "rule"
    # 发了请求但失败 → 入分母（failed）
    b = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer", "sentences": [],
        "byok_present": True, "request_sent": True, "model_error": "timeout"}).json()
    assert b["source"] == "fallback" and b["ok"] is False
    events = client.get(f"/me/ai/events?anon_key={anon}").json()
    assert events["attempted"] == 1 and events["failed"] == 1


def test_blocked_model_answer_falls_back_to_rule(client):
    anon = "pytest-p0-blocked"
    _facts(client, anon)
    bad = [{"text": "你的记忆力下降了，建议尽快就医。", "eids": ["F-INDEX"]}]
    r = client.post("/me/ai/check", json={
        "anon_key": anon, "role": "explainer", "sentences": bad,
        "model_attempted": True}).json()
    assert r["ok"] is False and r["source"] == "fallback"
    assert all("记忆力下降" not in s["text"] for s in r["sentences"])
    assert r["problems"], "必须报出拦截原因"


# ---------------------------------------------------------------- 7. AI 校验器
def test_validator_normalizes_chinese_numbers_and_percent():
    from app import services_ai as ai

    facts = ai.build_facts(index=83, status="透", quality="A",
                           dims={"wm": 100, "ac": 100, "spd": 71},
                           prev_index=79, week=[83, 80, 79], role="explainer")

    def blocked(text: str, eids=("F-INDEX",)) -> bool:
        ok, _ = ai.validate([{"text": text, "eids": list(eids)}], facts)
        return not ok

    assert blocked("你的余额是 83%。")
    assert blocked("这个差距超过了 MDC 四点四。")
    assert blocked("你昨晚只睡了六小时四十分。")
    assert blocked("近两周三次测量都在正常区间。")
    assert blocked("比上次高了 100 分。")
    assert not blocked("这次余额 83，状态词是「透」。", ("F-INDEX", "F-STATUS"))
    assert not blocked("近七天有 3 次测量。", ("F-WEEK",))


def test_validator_negative_delta_is_citable_in_both_signs():
    from app import services_ai as ai

    facts = ai.build_facts(index=61, status="发闷", quality="A",
                           dims={"wm": 71}, prev_index=65, week=[83, 80, 79],
                           role="explainer")
    ok, problems = ai.validate(
        [{"text": "和上次相差 -4 分，还在误差范围内。", "eids": ["F-DELTA"]}], facts)
    assert ok, problems
    ok2, problems2 = ai.validate(
        [{"text": "和上次相差 4 分，还在误差范围内。", "eids": ["F-DELTA"]}], facts)
    assert ok2, problems2


def test_validator_blocks_conclusions_and_medical_claims():
    from app import services_ai as ai

    facts = ai.build_facts(index=83, status="透", quality="A", dims={"wm": 100},
                           prev_index=79, week=[83, 80, 79], role="explainer")
    for text in ("你的记忆力下降了。", "建议尽快就医。",
                 "这可能是认知障碍的早期信号。", "你今天的表现和睡眠有关。"):
        ok, _ = ai.validate([{"text": text, "eids": ["F-INDEX"]}], facts)
        assert not ok, f"必须拦：{text}"
    # 带「可能」的相关性陈述可以放行
    ok, _ = ai.validate(
        [{"text": "你今天的表现可能和睡眠有关。", "eids": ["F-INDEX"]}], facts)
    assert ok


def test_propose_never_uses_mdc_constant_or_forbidden_words():
    from app import services_ai as ai

    facts = ai.build_facts(index=83, status="透", quality="A", dims={"wm": 100},
                           prev_index=79, week=[83, 80, 79], role="explainer")
    texts = [s["text"] for s in ai.propose("explainer", facts)]
    assert not any("4.4" in t for t in texts), "兜底文案只能用 allowed 里的事实数字"
    ok, problems = ai.validate(ai.propose("explainer", facts), facts)
    assert ok, problems


def test_ensure_user_concurrent_insert_does_not_500(client):
    """同一个小程序首屏并发 3 个请求 → 三个线程同时 ensure_user。

    修复前：第二个 INSERT 撞 user.anon_key 唯一约束，抛 IntegrityError → 500。
    修复后：撞了就回滚重查，三个线程都拿到同一个 user 行。
    """
    import threading

    from sqlalchemy import select

    key = "pytest-p0-race-user"
    db0 = SessionLocal()
    try:
        for u in db0.scalars(select(User).where(User.anon_key == key)).all():
            db0.delete(u)
        db0.commit()
    finally:
        db0.close()

    results, errors = [], []

    def worker() -> None:
        db = SessionLocal()
        try:
            results.append(svc.ensure_user(db, key).id)
        except Exception as exc:      # noqa: BLE001 —— 这里就是要抓住所有异常
            errors.append(repr(exc))
        finally:
            db.close()

    threads = [threading.Thread(target=worker) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"并发建用户不应抛异常：{errors}"
    assert len(results) == 3 and len(set(results)) == 1, f"应拿到同一行：{results}"
