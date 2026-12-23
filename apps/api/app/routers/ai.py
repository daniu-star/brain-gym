# -*- coding: utf-8 -*-
"""智能体、实用脑力问答、无落盘 BYOK CORS 代理与个性化策略复盘接口（v26）。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import ipaddress
import json
import socket
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..admin_auth import require_admin
from ..db import get_db
from ..models import AiEvent, Covariate, GameScore, StrategySnapshot
from ..services_ai import build_facts, propose, validate
from ..services_profile import build_user_profile
from ..kb_practical import PRACTICAL_KB, match_practical_kb_scored
from ..settings import ROOT

router = APIRouter(tags=["ai"])


def _resolve_key(q_or_b: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or q_or_b or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


class FactsIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    role: str = Field(default="explainer", pattern="^(explainer|coach|refuser)$")


class Sentence(BaseModel):
    text: str = Field(min_length=1, max_length=120)
    eids: list[str] = Field(default_factory=list, max_length=6)

    @field_validator("eids")
    @classmethod
    def _check_eids(cls, v: list[str]) -> list[str]:
        for eid in v:
            if not isinstance(eid, str) or not (1 <= len(eid) <= 32):
                raise ValueError("invalid_eid_length")
        return v


class CheckIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    role: str = Field(default="explainer", pattern="^(explainer|coach|refuser)$")
    sentences: list[Sentence] = Field(default_factory=list, max_length=6)
    model_attempted: bool = True
    byok_present: bool | None = None
    request_sent: bool | None = None
    model_error: str | None = Field(default=None, max_length=16)
    latency_ms: int | None = Field(default=None, ge=0, le=60000)


class ByokProxyIn(BaseModel):
    endpoint: str = Field(min_length=12, max_length=300)
    model: str = Field(min_length=1, max_length=100)
    messages: list[dict] = Field(min_length=1, max_length=20)
    temperature: float = Field(default=0.35, ge=0.0, le=1.5)
    max_tokens: int = Field(default=360, ge=16, le=1024)


def _facts_for(db: OrmSession, anon_key: str, role: str) -> dict:
    user = svc.ensure_user(db, anon_key)
    ctx = svc.latest_day(db, user)
    last = ctx["snap"]
    prev = ctx["prev"]
    week = [s.index for s in svc.recent_points(db, user.id, 7)]
    if last is not None:
        return build_facts(
            index=last.index,
            status=last.status,
            quality=last.quality,
            dims=last.dims,
            prev_index=prev.index if prev else None,
            week=week,
            role=role,
        )
    # 融合 v29 GameScore 主流程：完成三关/任意单练即可点亮事实核验室
    g_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
            .limit(24)
        ).all()
    )
    if g_rows:
        import core.scoring as S  # noqa: PLC0415
        g_map = {"nback": "wm", "flanker": "ac", "switch": "ac", "breath": "ac", "stroop": "spd", "trail": "spd"}
        dim_vals: dict[str, list[float]] = {"wm": [], "ac": [], "spd": []}
        day_buckets: dict[str, list[float]] = {}
        for g in g_rows:
            dcode = g_map.get(g.game_id)
            if dcode:
                dim_vals[dcode].append(float(g.score))
            day_buckets.setdefault(svc.local_day(g.created_at, user.tz), []).append(float(g.score))
        sorted_days = [int(round(sum(vs) / len(vs))) for _, vs in sorted(day_buckets.items())]
        cur_idx = int(round(sum(float(r.score) for r in g_rows[:6]) / min(6, len(g_rows))))
        prev_idx = sorted_days[-2] if len(sorted_days) >= 2 else None
        dims = {
            k: (int(round(sum(v[:3]) / len(v[:3]))) if v else None)
            for k, v in dim_vals.items()
        }
        return build_facts(
            index=cur_idx,
            status=S.status_word(cur_idx),
            quality="A",
            dims=dims,
            prev_index=prev_idx,
            week=sorted_days[-7:],
            role=role,
        )
    return build_facts(
        index=None, status=None, quality=None, dims={}, prev_index=None, week=week, role=role,
    )


@router.post("/me/ai/facts")
def ai_facts(
    body: FactsIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    anon = _resolve_key(body.anon_key, x_anon_key)
    facts = _facts_for(db, anon, body.role)
    return {
        "facts": facts,
        "fallback": propose(body.role, facts),
        "has_history": any(i["eid"] == "F-INDEX" for i in facts["items"]),
    }


@router.post("/me/ai/check")
def ai_check(
    body: CheckIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    anon = _resolve_key(body.anon_key, x_anon_key)
    facts = _facts_for(db, anon, body.role)
    rule_fallback = propose(body.role, facts)
    rule_texts = {s["text"] for s in rule_fallback}
    candidates = [s.model_dump() for s in body.sentences]
    ok, problems = validate(candidates, facts)

    legacy = body.byok_present is None
    if legacy:
        byok = bool(body.model_attempted)
        sent = bool(body.model_attempted)
    else:
        byok = bool(body.byok_present)
        sent = bool(body.request_sent)
    error = (body.model_error or "").strip().lower() or None
    attempted = byok and (sent or error is not None)

    suspect = False
    if not attempted:
        if candidates and not all(c["text"] in rule_texts for c in candidates):
            suspect = True
        source = "rule_suspect" if suspect else ("rule" if legacy else "no_model")
        ok, problems = True, []
    elif error is not None:
        source = "failed"
        ok, problems = False, [f"模型调用失败：{error}"]
    else:
        source = "model" if ok else "blocked"

    user = svc.ensure_user(db, anon)
    db.add(AiEvent(user_id=user.id, role=body.role, source=source, ok=ok,
                   problems=(problems or [])[:6], latency_ms=body.latency_ms))
    db.commit()

    if attempted and ok:
        return {"ok": True, "problems": [], "sentences": candidates, "source": "model"}
    if attempted:
        return {"ok": False, "problems": problems, "sentences": rule_fallback,
                "source": "fallback"}
    return {"ok": True, "problems": [], "sentences": rule_fallback, "source": "rule"}


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """禁止代理跟随 301/302/307/308 重定向，根治 SSRF 重定向绕过。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ARG002
        raise HTTPException(status_code=400, detail="redirect_blocked")


_BYOK_RATE: dict[str, list[float]] = {}
_BYOK_MAX_RESP_BYTES = 256 * 1024


def _validate_public_https_endpoint(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(status_code=400, detail="https_endpoint_required")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
        raise HTTPException(status_code=400, detail="private_host_blocked")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise HTTPException(status_code=400, detail="private_ip_blocked")
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
            if not infos:
                raise HTTPException(status_code=400, detail="host_unresolvable")
            for info in infos[:4]:
                addr = info[4][0]
                ip = ipaddress.ip_address(addr)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    raise HTTPException(status_code=400, detail="private_ip_blocked")
        except HTTPException:
            raise
        except OSError as exc:
            raise HTTPException(status_code=400, detail="host_unresolvable") from exc
    return url.strip()


_REDLINE_REPLACEMENTS = (
    ("提升智商", "改善同类专注手感"),
    ("提高智商", "改善同类专注手感"),
    ("提升IQ", "改善专注手感"),
    ("提升 IQ", "改善专注手感"),
    ("提高IQ", "改善专注手感"),
    ("变聪明", "提升同类任务的专注流畅度"),
    ("治愈抑郁", "辅助日常情绪放松（就医请遵医嘱）"),
    ("治疗抑郁", "辅助日常情绪放松（就医请遵医嘱）"),
    ("治疗多动症", "日常专注力练习（临床诊断请咨询医生）"),
    ("治愈多动症", "日常专注力练习（临床诊断请咨询医生）"),
    ("确诊为", "日常参考（临床诊断请咨询医生）"),
)


def _sanitize_redlines(text: str) -> tuple[str, bool]:
    out = text.strip()
    touched = False
    for bad, rep in _REDLINE_REPLACEMENTS:
        if bad in out:
            out = out.replace(bad, rep)
            touched = True
    return out, touched


@router.post("/me/ai/byok-proxy")
def ai_byok_proxy(
    body: ByokProxyIn,
    x_user_api_key: str | None = Header(default=None, alias="X-User-Api-Key"),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """无落盘、零日志 BYOK CORS 透传代理 + 禁重定向 SSRF 防护 + 256KB 上限 + 红线核验。"""
    api_key = (x_user_api_key or "").strip()
    if len(api_key) < 8:
        raise HTTPException(status_code=401, detail="user_api_key_required")

    # 轻量限流：单 key 每分钟最多 20 次
    now_ts = time.time()
    bucket_key = (x_anon_key or api_key[-8:])[:32]
    hist = [ts for ts in _BYOK_RATE.get(bucket_key, []) if now_ts - ts < 60.0]
    if len(hist) >= 20:
        raise HTTPException(status_code=429, detail="byok_rate_limited")
    hist.append(now_ts)
    _BYOK_RATE[bucket_key] = hist

    target = _validate_public_https_endpoint(body.endpoint)

    # 官方 DeepSeek 已下线 deepseek-chat / deepseek-reasoner，仅针对官方域名兼容映射为 deepseek-flash
    model_name = body.model.strip()
    if (urllib.parse.urlparse(target).hostname or "").lower() == "api.deepseek.com":
        if model_name.lower() in ("deepseek-chat", "deepseek-reasoner"):
            model_name = "deepseek-flash"

    payload = json.dumps({
        "model": model_name,
        "messages": body.messages,
        "temperature": body.temperature,
        "max_tokens": body.max_tokens,
        "stream": False,
    }).encode("utf-8")

    req = urllib.request.Request(
        target,
        data=payload,
        method="POST",
        headers={
            "content-type": "application/json",
            "authorization": f"Bearer {api_key}",
            "user-agent": "BrainGym-BYOK-Proxy/1.1",
        },
    )
    opener = urllib.request.build_opener(_NoRedirectHandler)
    t0 = time.perf_counter()
    try:
        with opener.open(req, timeout=22) as resp:
            raw_bytes = resp.read(_BYOK_MAX_RESP_BYTES + 1)
            if len(raw_bytes) > _BYOK_MAX_RESP_BYTES:
                raise HTTPException(status_code=502, detail="upstream_response_too_large")
            raw = raw_bytes.decode("utf-8", errors="replace")
    except HTTPException:
        raise
    except urllib.error.HTTPError as exc:
        raw_err = exc.read(1024).decode("utf-8", errors="replace")
        err_msg = ""
        try:
            err_json = json.loads(raw_err)
            if isinstance(err_json.get("error"), dict):
                err_msg = str(err_json["error"].get("message") or "").strip()
            elif isinstance(err_json.get("message"), str):
                err_msg = err_json["message"].strip()
        except Exception:  # noqa: BLE001
            err_msg = raw_err[:140].strip()
        clean_err = err_msg[:180] if err_msg else f"HTTP {exc.code}"
        raise HTTPException(
            status_code=exc.code if 400 <= exc.code < 500 else 502,
            detail=f"upstream_http_{exc.code}: {clean_err}",
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"upstream_unreachable: {type(exc).__name__}") from exc

    try:
        data = json.loads(raw)
        content = str(data.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail="upstream_parse_error") from exc
    if not content:
        raise HTTPException(status_code=502, detail="upstream_empty")

    safe_reply, adjusted = _sanitize_redlines(content)
    took_ms = int((time.perf_counter() - t0) * 1000)

    # 记录脱敏元数据供健康监控统计（绝不记录 API Key 或对话正文）
    if x_anon_key and 8 <= len(x_anon_key.strip()) <= 64:
        try:
            u = svc.ensure_user(db, x_anon_key.strip())
            db.add(AiEvent(user_id=u.id, role="explainer", source="model", ok=True,
                           problems=["redline_sanitized"] if adjusted else [], latency_ms=took_ms))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()

    return {
        "reply": safe_reply,
        "model": body.model,
        "checked": True,
        "redline_adjusted": adjusted,
        "took_ms": took_ms,
    }


@router.get("/me/ai/events")
def ai_events(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    limit: int = 20,
    db: OrmSession = Depends(get_db),
) -> dict:
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    rows = db.scalars(
        select(AiEvent).where(AiEvent.user_id == user.id)
        .order_by(AiEvent.created_at.desc()).limit(max(1, min(limit, 100)))
    ).all()
    by_source: dict[str, int] = {}
    for r in rows:
        by_source[r.source] = by_source.get(r.source, 0) + 1
    attempted = by_source.get("model", 0) + by_source.get("blocked", 0) + by_source.get("failed", 0)
    bad = by_source.get("blocked", 0) + by_source.get("failed", 0)
    rate = (bad / attempted) if attempted else 0.0
    return {
        "ok": True,
        "attempted": attempted,
        "blocked": by_source.get("blocked", 0),
        "failed": by_source.get("failed", 0),
        "no_model": by_source.get("no_model", 0),
        "rule_fallback": by_source.get("rule", 0) + by_source.get("no_model", 0),
        "rule_suspect": by_source.get("rule_suspect", 0),
        "failure_rate": round(rate, 4),
        "red_line": 0.01,
        "over_red_line": rate > 0.01 and attempted >= 20,
        "recent": [{"role": r.role, "source": r.source, "problems": r.problems,
                    "latency_ms": r.latency_ms, "at": r.created_at.isoformat()}
                   for r in rows[:10]],
    }


@router.get("/admin/ai/health", dependencies=[Depends(require_admin)])
def ai_health(hours: int = 24, db: OrmSession = Depends(get_db)) -> dict:
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=max(1, min(hours, 24 * 30)))
    rows = db.execute(
        select(AiEvent.source, func.count(AiEvent.id))
        .where(AiEvent.created_at >= since).group_by(AiEvent.source)
    ).all()
    by_source = {src: n for src, n in rows}
    attempted = (by_source.get("model", 0) + by_source.get("blocked", 0)
                 + by_source.get("failed", 0))
    bad = by_source.get("blocked", 0) + by_source.get("failed", 0)
    rate = (bad / attempted) if attempted else 0.0
    return {"hours": hours, "by_source": by_source, "attempted": attempted,
            "blocked": by_source.get("blocked", 0), "failed": by_source.get("failed", 0),
            "no_model": by_source.get("no_model", 0),
            "rule_suspect": by_source.get("rule_suspect", 0),
            "failure_rate": round(rate, 4), "red_line": 0.01,
            "over_red_line": rate > 0.01 and attempted >= 200}


class ChatIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=400)
    role: str = Field(default="explainer", pattern="^(explainer|coach|refuser)$")


_KB_DB = ROOT / "kb" / "db" / "kb_meta.sqlite3"
_MEDICAL_KEYS = ("抑郁症", "焦虑症", "多动症", "adhd", "吃药", "开药", "确诊", "诊断", "治好", "痴呆", "阿尔茨海默")
_TERM_HINTS = {
    "n-back": ("n-back", "nback", "回声", "工作记忆", "两步前", "记不漏"),
    "flanker": ("flanker", "箭头", "干扰", "注意", "定焦", "稳得住"),
    "switch": ("switch", "切换", "换道", "灵活", "转得快"),
    "mdc": ("4.4", "mdc", "波动", "误差", "门槛", "不算变化", "差值"),
    "sleep": ("睡", "熬夜", "咖啡", "疲劳", "困", "午后", "发木", "脑雾"),
    "transfer": ("迁移", "变聪明", "智商", "训练有用", "远迁移"),
}


def _search_kb_claims(query: str, limit: int = 4) -> list[dict]:
    if not _KB_DB.exists():
        return []
    q = query.lower()
    expanded: set[str] = {w for w in q.replace("？", " ").replace("?", " ").split() if len(w) >= 2}
    for key, syns in _TERM_HINTS.items():
        if any(s in q for s in syns):
            expanded.add(key)
            expanded.update(syns)

    con = sqlite3.connect(f"file:{_KB_DB}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT claim_id, statement, forbidden, scope, status, strength "
            "FROM claims WHERE layer = 'public' AND status != 'unsupported' AND statement <> '' ORDER BY claim_id"
        ).fetchall()
        scored: list[tuple[int, dict]] = []
        for r in rows:
            hay = f"{r['claim_id']} {r['statement'] or ''} {r['scope'] or ''}".lower()
            score = 0
            for kw in expanded:
                if kw in hay:
                    score += 3 if len(kw) >= 3 else 1
            for ch in ("4.4", "n-back", "flanker", "睡眠", "咖啡", "迁移", "训练", "工作记忆", "注意"):
                if ch in q and ch in hay:
                    score += 4
            if score > 0:
                srcs = con.execute(
                    "SELECT relation, quote FROM claim_sources WHERE claim_id = ? ORDER BY relation DESC LIMIT 2",
                    (r["claim_id"],),
                ).fetchall()
                scored.append((score, {
                    "id": r["claim_id"],
                    "statement": r["statement"] or "",
                    "status": r["status"],
                    "quote": srcs[0]["quote"] if srcs else "",
                    "relation": srcs[0]["relation"] if srcs else "",
                }))
        scored.sort(key=lambda x: x[0], reverse=True)
        # 宁缺毋滥：0 命中时绝不强塞无关条目（修复 C-DIAGNOSIS 禁词表泄漏）
        return [item for _, item in scored[:limit]]
    finally:
        con.close()


@router.post("/me/ai/chat")
def ai_chat(
    body: ChatIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """实用脑力问答与状态顾问（v26 · 优先高置信主题匹配，不再被“今天”一词误劫持）。"""
    t0 = time.perf_counter()
    anon = _resolve_key(body.anon_key, x_anon_key)
    q = body.message.strip()
    ql = q.lower()

    user = svc.ensure_user(db, anon)
    facts = _facts_for(db, anon, body.role)
    citations = _search_kb_claims(q, limit=3)

    game_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
            .limit(12)
        ).all()
    )
    covs = db.scalars(
        select(Covariate).where(Covariate.user_id == user.id)
        .order_by(Covariate.day.desc()).limit(6)
    ).all()
    cov_summary = []
    seen_codes: set[str] = set()
    code_names = {"sleep": "睡眠", "coffee": "咖啡", "train": "练习", "overtime": "加班"}
    for c in covs:
        if c.code not in seen_codes:
            seen_codes.add(c.code)
            cov_summary.append(f"{code_names.get(c.code, c.code)} {c.value:g}")

    game_names = {"nback": "记图形", "flanker": "看箭头", "switch": "切规则", "breath": "深呼吸", "stroop": "认颜色", "trail": "连连看"}
    prof = build_user_profile(db, user)
    u_prof = prof.get("user_profile") or {}
    active_plan = prof.get("active_plan")
    prof_tag = (
        f"结合你的档案（{u_prof.get('age_label', '')} · {u_prof.get('role_label', '')} · 目标「{u_prof.get('goal_label', '')}」）"
        if u_prof.get("configured") else ""
    )

    actions: list[dict] = []
    source = "kb+profile"
    scored_kb = match_practical_kb_scored(q, limit=2)
    top_kb_score = scored_kb[0][0] if scored_kb else 0
    is_plan_intent = any(k in ql for k in ("方案", "课表", "计划", "今天练", "怎么练", "打卡"))
    is_status_intent = any(k in ql for k in ("今天适合", "适合做什么", "干啥", "我的状态", "怎么安排", "今日建议")) or (
        ("今天" in ql or "状态" in ql) and top_kb_score < 4
    )

    if any(k in ql for k in _MEDICAL_KEYS):
        source = "medical_guide"
        reply = (
            "涉及具体疾病确诊或用药调整，建议直接挂号咨询专业医生或心理门诊，这样最安全准确。"
            "在日常精力管理上，健脑房可以帮你规律睡眠节奏和做 1 分钟深呼吸放松。"
        )
        actions = [{"label": "做 1 分钟深呼吸放松 →", "href": "#/train/breath"}]

    elif is_plan_intent:
        if active_plan:
            games_str = " + ".join(active_plan["today_games"]) if active_plan["today_games"] else "三关复测"
            habit = active_plan.get("today_habit") or {}
            habit_str = f"；站外实操建议做「{habit.get('title')}」（{habit.get('when', '今日抽空')}）" if habit.get("title") else ""
            reply = (
                f"{prof_tag + '，' if prof_tag else ''}你当前正在执行「{active_plan['title']}」第 {active_plan['day_index']}/{active_plan['duration_days']} 天"
                f"（总进度 {active_plan['completion_pct']}%）。今日站内课表为：{games_str}{habit_str}。"
            )
            actions = [
                {"label": "打开今日专属课表 →", "href": "#/plan"},
                {"label": "看策略复盘 →", "href": "#/strategy"},
            ]
        else:
            reply = (
                "你还没有开启长期健脑方案。花 45 秒填写年龄段、性别作息与核心目标，系统就能像 Keep 一样为你排好 14/28/56 天周期课表、现实可实操健脑动作和 4 周预期提升曲线。"
            )
            actions = [
                {"label": "45 秒定制专属方案 →", "href": "#/onboarding"},
                {"label": "直接练每日三关 →", "href": "#/challenge"},
            ]

    elif is_status_intent:
        plan_tail = (
            f" 顺手完成你「{active_plan['title']}」第 {active_plan['day_index']} 天课表（{' + '.join(active_plan['today_games'])}）就能自动核销今日打卡。"
            if active_plan and active_plan.get("today_games") else ""
        )
        if game_rows:
            last = game_rows[0]
            gname = game_names.get(last.game_id, last.game_id)
            sc = round(float(last.score))
            pct = last.percentile
            cov_part = f"（近期记录：{'、'.join(cov_summary)}）" if cov_summary else ""
            prefix = f"{prof_tag}：" if prof_tag else ""
            if sc >= 75:
                reply = (
                    f"{prefix}你刚在「{gname}」拿到 {sc} 分（超过全网 {pct}% 玩家）{cov_part}，状态很在线。"
                    f"现在直接把今天最需要专注的核心事拿出来做 45 分钟，别浪费这个黄金窗口。{plan_tail}"
                )
            elif sc >= 58:
                reply = (
                    f"{prefix}你最近在「{gname}」拿到 {sc} 分（超过全网 {pct}% 玩家）{cov_part}，节奏平稳。"
                    f"适合按计划稳步推进，每 40 分钟歇 2 分钟，再顺手补一局「看箭头」稳住专注。{plan_tail}"
                )
            else:
                reply = (
                    f"{prefix}你刚在「{gname}」拿到 {sc} 分{cov_part}，此刻脑子偏沉。"
                    f"建议先清 30 分钟低耗杂活，喝杯温水并做 1 分钟深呼吸；若在跑长期方案，可一键切换轻量恢复课不断档。"
                )
            actions = [
                {"label": "打开今日课表 →", "href": "#/plan"} if active_plan else {"label": "45 秒定制长期方案 →", "href": "#/onboarding"},
                {"label": "看本次策略复盘 →", "href": "#/strategy"},
            ]
        else:
            reply = (
                f"{prof_tag + '，' if prof_tag else ''}先给你一套立刻能用的安排：上午优先做最需要动脑的核心事，午后 2 点前收住咖啡，盯屏满 50 分钟抬头歇 20 秒。"
                f"{plan_tail or '顺手来一轮两分半三关挑战，打完就能按真实得分给你更精准的安排。'}"
            )
            actions = [
                {"label": "打开今日课表 →", "href": "#/plan"} if active_plan else {"label": "45 秒定制专属方案 →", "href": "#/onboarding"},
                {"label": "开启两分半三关挑战 →", "href": "#/challenge"},
            ]

    elif scored_kb:
        top = scored_kb[0][1]
        reply = top["answer"]
        actions = list(top.get("actions") or [])
        citations = [{"id": top["id"], "statement": top["title"], "status": "supported", "quote": top["answer"], "relation": "实用知识库"}] + [
            c for c in citations if c.get("id") != top["id"]
        ][:2]

    else:
        fallback_item = PRACTICAL_KB[8]
        reply = (
            "给你一个最直接的做法：把眼前最重的一件事拆成 35 分钟专注块，关掉消息弹窗先推完第一步；"
            "如果觉得脑子发木，先花 1 分钟玩一局「看箭头」或「深呼吸」把注意力收回来。"
        )
        actions = [
            {"label": "开启每日三关挑战 →", "href": "#/challenge"},
            {"label": "看我的策略复盘 →", "href": "#/strategy"},
        ]
        citations = [{"id": fallback_item["id"], "statement": fallback_item["title"], "status": "supported", "quote": fallback_item["answer"], "relation": "实用知识库"}]

    took_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "reply": reply,
        "source": source,
        "citations": citations,
        "facts_used": [i["eid"] for i in facts["items"]],
        "covariates": cov_summary,
        "suggested_actions": actions,
        "took_ms": took_ms,
    }


@router.get("/me/strategy")
def me_strategy(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """个性化脑力策略处方笺（v26 · 融合错题/冲突代价诊断 + 每日策略历史落库）。"""
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    ctx = svc.latest_day(db, user)
    snap = ctx["snap"]
    prev = ctx["prev"]
    prof = build_user_profile(db, user)

    cov_map = prof["latest_cov"]
    game_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
            .limit(30)
        ).all()
    )

    game_to_dim = {"nback": "wm", "flanker": "ac", "switch": "ac", "breath": "ac", "stroop": "spd", "trail": "spd"}
    dim_from_games: dict[str, list[float]] = {"wm": [], "ac": [], "spd": []}
    conflict_costs: list[float] = []
    switch_costs: list[float] = []
    false_alarm_total = 0
    for gr in game_rows:
        dcode = game_to_dim.get(gr.game_id)
        if dcode:
            dim_from_games[dcode].append(float(gr.score))
        if isinstance(gr.meta, dict):
            if isinstance(gr.meta.get("conflict_cost_ms"), (int, float)):
                conflict_costs.append(float(gr.meta["conflict_cost_ms"]))
            if isinstance(gr.meta.get("switch_cost_ms"), (int, float)):
                switch_costs.append(float(gr.meta["switch_cost_ms"]))
            false_alarm_total += int(gr.meta.get("false_alarms") or 0)

    snap_dims = dict((snap.dims if snap and isinstance(snap.dims, dict) else {}) or {})
    for dcode, vals in dim_from_games.items():
        if vals and not isinstance(snap_dims.get(dcode), (int, float)):
            snap_dims[dcode] = round(sum(vals[:3]) / len(vals[:3]), 1)

    has_score = snap is not None or len(game_rows) > 0
    if snap is not None:
        idx = round(float(snap.index), 1)
    elif game_rows:
        recent_scores = [float(r.score) for r in game_rows[:6]]
        idx = round(sum(recent_scores) / len(recent_scores), 1)
    else:
        idx = None
    delta = round(float(snap.index) - float(prev.index), 1) if (snap and prev) else None
    scored_dims = [(k, float(snap_dims[k])) for k in ("wm", "ac", "spd") if isinstance(snap_dims.get(k), (int, float))]
    weak_code = min(scored_dims, key=lambda x: x[1])[0] if scored_dims else prof["weak_code"]

    dim_labels = {"wm": "工作记忆", "ac": "注意控制", "spd": "反应速度"}
    low_sleep = "sleep" in cov_map and cov_map["sleep"] < 6.5
    had_coffee = "coffee" in cov_map and cov_map["coffee"] > 0
    overtime = "overtime" in cov_map and cov_map["overtime"] > 0

    if not has_score:
        headline = "今天还没测，先按这份轻清单开个好头"
        diagnosis = "完成两分半三关挑战，这里会按你的三项成绩自动点亮脑区图谱与对症建议。"
    elif idx >= 75:
        headline = f"今日综合 {int(round(idx))} 分，正好攻克最难的核心任务"
        diagnosis = f"整体状态在线，顺手照顾一下{dim_labels[weak_code]}就能更稳。"
    elif idx >= 58:
        headline = f"今日综合 {int(round(idx))} 分，节奏平稳，照常推进"
        diagnosis = f"{dim_labels[weak_code]}略软，把任务拆成半小时专注块会顺手很多。"
    else:
        headline = f"今日综合 {int(round(idx))} 分，脑子偏沉，先清零碎活"
        diagnosis = f"{dim_labels[weak_code]}偏低，别硬扛复杂决策，先喝水缓一口气。"

    # 融合局内错题诊断（冲突代价 / 切换代价 / 虚报率）
    if conflict_costs and (sum(conflict_costs[:3]) / len(conflict_costs[:3])) > 90:
        avg_cc = round(sum(conflict_costs[:3]) / len(conflict_costs[:3]))
        diagnosis = f"{diagnosis} 干扰冲突下反应放慢约 {avg_cc}ms，建议关掉消息弹窗再开工。"
    elif switch_costs and (sum(switch_costs[:3]) / len(switch_costs[:3])) > 110:
        avg_sc = round(sum(switch_costs[:3]) / len(switch_costs[:3]))
        diagnosis = f"{diagnosis} 规则切换耗时多出约 {avg_sc}ms，尽量减少多任务来回切窗。"
    elif false_alarm_total >= 4:
        diagnosis = f"{diagnosis} 近期冲动误按偏多，做关键决策前刻意停半秒再点。"
    elif prof["profile_note"]:
        diagnosis = f"{diagnosis} {prof['profile_note']}"
    elif low_sleep:
        diagnosis = f"{diagnosis} 昨晚睡得少，午后闭眼眯一刻钟就好。"
    elif overtime:
        diagnosis = f"{diagnosis} 散会或加完班，换活前先留一分钟缓冲。"

    dim_meta = [
        ("wm", "记不漏", "工作记忆", "多任务切窗时，临时信息容易刚看就忘", "短时记忆在线，串联多条信息比较顺手"),
        ("ac", "稳得住", "注意控制", "环境杂音或消息弹窗很容易把思路打断", "抗干扰挺稳，能守住眼前的事不跑偏"),
        ("spd", "转得快", "反应速度", "下午或久坐后反应偏慢，看字容易发直", "反应轻快，处理常规信息很顺畅"),
    ]
    dim_review = []
    for code, short_name, full_name, low_hint, ok_hint in dim_meta:
        raw_v = snap_dims.get(code)
        val = round(float(raw_v)) if isinstance(raw_v, (int, float)) else None
        is_weak = has_score and code == weak_code
        tag = "待测" if val is None else ("本次偏弱" if is_weak else ("在线" if val >= 72 else "平稳"))
        note = "完成三关或对应小游戏后显示真实状态" if val is None else (low_hint if (is_weak or val < 62) else ok_hint)
        dim_review.append({
            "code": code,
            "name": short_name,
            "full": full_name,
            "value": val,
            "tag": tag,
            "is_weak": is_weak,
            "note": note,
        })

    case_bank = {
        "wm": [
            {
                "label": "对症 · 工作记忆",
                "title": "把同时在脑子里转的事，压到三件以内",
                "scenario": "常见场景：连开两场会后，脑子里塞着四五件事，刚打开文档就忘了第一条。",
                "action": "做法：把临时要点拆成不超过三行写在手边，做完划掉一条，不再靠脑子反复默念。",
                "href": "#/train/nback",
                "cta": "练 2 分钟记图形",
            },
            {
                "label": "衔接 · 切任务缓冲",
                "title": "每次切窗口前，先留十秒写下下一步",
                "scenario": "常见场景：写一半方案去查资料，顺手看了两条消息，切回来完全忘了刚才写到哪。",
                "action": "做法：离开当前文档前先敲半句“回来接着写 XX”，能省掉大半重新进入状态的耗电。",
                "href": "#/train/switch",
                "cta": "练 1 分钟切规则",
            },
        ],
        "ac": [
            {
                "label": "对症 · 注意控制",
                "title": "把大块活切成三十五分钟一段，段内关弹窗",
                "scenario": "常见场景：写方案时右下角消息一直弹，随手回一句再切回来，思路断了五分钟。",
                "action": "做法：开工前把群聊静音半小时，只在每段结束集中回一次消息，大脑明显不累。",
                "href": "#/train/flanker",
                "cta": "练 1 分钟看箭头",
            },
            {
                "label": "衔接 · 桌面减噪",
                "title": "只留当前要用的两个标签页，其余先收起",
                "scenario": "常见场景：浏览器开着二十个标签页，眼神扫一眼就被别的事带跑。",
                "action": "做法：新开一个干净窗口只放手头任务，减少视线里的“待办提醒”。",
                "href": "#/train/breath",
                "cta": "做 1 分钟深呼吸",
            },
        ],
        "spd": [
            {
                "label": "对症 · 反应速度",
                "title": "反应发沉时别硬盯，把机械杂活挪到这个时段",
                "scenario": "常见场景：午后盯着表格发直，同一行数字看三遍才反应过来，越硬撑越慢。",
                "action": "做法：先站起来接杯水、闭眼歇五分钟，再拿这个时段清报销和归档，难活留给清醒段。",
                "href": "#/train/stroop",
                "cta": "玩 45 秒认颜色",
            },
            {
                "label": "衔接 · 视觉减压",
                "title": "盯屏久了让眼球换换焦距，别靠续咖啡硬顶",
                "scenario": "常见场景：连盯两小时屏幕后脑子像蒙了一层雾，喝完咖啡只剩心慌却还是慢。",
                "action": "做法：抬头看窗外远处二十秒，顺手活动肩颈，比临时灌一杯美式回血更快。",
                "href": "#/train/trail",
                "cta": "玩 45 秒连连看",
            },
        ],
    }
    cases = list(case_bank[weak_code])
    u_prof = prof.get("user_profile") or {}
    role_scene = u_prof.get("role_scene", "office") if u_prof.get("configured") else "office"
    age_group = u_prof.get("age_group", "26_35") if u_prof.get("configured") else "26_35"

    # 按年龄段与生活角色精准定制可实操场景，告别千人一面“职场白领模板”
    if role_scene == "student":
        cases[0] = {
            "label": "备考定制 · 记忆与专注",
            "title": "学完一章先合书 3 分钟，主动回忆比狂划重点有效一倍",
            "scenario": "常见场景：刷题看网课两小时觉得全懂了，一到合上书做题却大脑空白。",
            "action": "做法：每学完 30 分钟合上资料，用自己的话默写出 3 个核心要点与 1 个易错点，再练 2 分钟「记图形」。",
            "href": "#/train/nback",
            "cta": "练 2 分钟记图形",
        }
    elif role_scene == "senior" or age_group == "60p":
        cases[0] = {
            "label": "乐龄保活 · 舒缓健脑",
            "title": "每天晚饭后复述 3 条见闻，加 5 分钟新鲜路线散步",
            "scenario": "常见场景：生活节奏固定久了，看过的名字和刚放的东西偶尔想不起来。",
            "action": "做法：不看手机向家人或自己完整复述 3 条今天看到的新闻要点，平时试着用非惯用手端杯梳头，温和激活大脑。",
            "href": "#/train/trail",
            "cta": "轻松玩一局连连看",
        }
        cases[1] = {
            "label": "乐龄舒缓 · 稳态呼吸",
            "title": "下午微困时先做 1 分钟深呼吸，不急不躁保持清醒",
            "scenario": "常见场景：午后眼皮发沉、看字容易累，硬撑看手机反而越看越糊涂。",
            "action": "做法：起身倒杯温水远眺窗外，跟着「深呼吸」慢吸 4 秒、慢呼 6 秒，精神立刻清亮很多。",
            "href": "#/train/breath",
            "cta": "做 1 分钟深呼吸",
        }
    elif role_scene == "creative":
        cases[0] = {
            "label": "创作心流 · 灵感护航",
            "title": "把灵感随手卸载到单页草稿，留出 40 分钟无通知深创作",
            "scenario": "常见场景：刚进入写作或设计心流，切出去查个参考就被信息流带跑半小时。",
            "action": "做法：先用「看箭头」收束注意力 1 分钟，再开飞行/免打扰模式专心输出 40 分钟。",
            "href": "#/train/flanker",
            "cta": "练 1 分钟看箭头",
        }

    if low_sleep:
        cases[1] = {
            "label": "结合记录 · 睡眠偏少",
            "title": "昨晚睡得少，今天别把高难活排在午后",
            "scenario": "常见场景：熬夜后硬撑着下午攻克难题，改来改去反而返工。",
            "action": "做法：把最吃脑子的事挪到上午，午后闭眼眯一刻钟，若在跑长期方案可一键切恢复课不断档。",
            "href": "#/train/breath",
            "cta": "做 1 分钟深呼吸",
        }
    elif overtime and role_scene != "senior":
        cases[1] = {
            "label": "结合记录 · 刚散会/加班",
            "title": "散会后别立刻切重任务，先清掉上件事的余韵",
            "scenario": "常见场景：刚开完一小时评审会，脑子里还在回放刚才的争论，新任务怎么都起不了头。",
            "action": "做法：先花一分钟写下结论合上本子，玩一局「切规则」再切入下一项任务。",
            "href": "#/train/switch",
            "cta": "练 1 分钟切规则",
        }

    eat_more = [
        {"name": "核桃 / 三文鱼", "when": "午后一小把", "benefit": "补充 Omega-3 脂肪酸，稳住下午专注续航。"},
        {"name": "蓝莓 / 草莓", "when": "下午加餐", "benefit": "用浆果花青素换掉高糖甜饮，减少血糖骤降。"},
        {"name": "鸡蛋与青菜", "when": "早午配齐", "benefit": "补充胆碱与叶酸，上午大脑不容易发空。"},
        {
            "name": "午后温水与轻散步" if (role_scene == "senior" or age_group == "60p") else ("两点后停咖啡" if had_coffee else "手边留杯温水"),
            "when": "随时抿一口",
            "benefit": "保持轻度活动与充足水分，头脑清爽更稳健。" if (role_scene == "senior" or age_group == "60p") else ("两点后停咖啡，保住今晚深度睡眠。" if had_coffee else "轻度缺水就会拖慢反应速度，每小时喝两口水。"),
        },
    ]

    avoid = (
        [
            "久坐超过 1 小时起身走动 5 分钟",
            "午饭七分饱，午后眯 15 分钟不过长",
            "睡前 30 分钟放下手机少刷短视频",
        ]
        if (role_scene == "senior" or age_group == "60p")
        else [
            "两点后别续咖啡，影响深睡",
            "午饭七分饱，下午不发困",
            "切任务前歇 1 分钟，写下断点再换活",
        ]
    )

    kb_query = f"{dim_labels[weak_code]} {'睡眠' if low_sleep else ''} {'咖啡' if had_coffee else ''} 波动 4.4"
    kb_refs = _search_kb_claims(kb_query, limit=3)

    result = {
        "tier": {
            "mode": "member_limited_free",
            "badge": "限免开放",
            "note": "当前全功能限时免费使用。",
        },
        "has_score": has_score,
        "spotlight_game": prof["spotlight_game"],
        "user_profile": u_prof,
        "active_plan": prof.get("active_plan"),
        "profile": {
            "days_count": prof["days_count"],
            "baseline": prof["baseline"],
            "note": prof["profile_note"],
        },
        "summary": {
            "index": idx,
            "status": snap.status if snap else ("在线" if has_score else "待测"),
            "delta": delta,
            "weak_code": weak_code,
            "weak_label": dim_labels[weak_code],
            "headline": headline,
            "diagnosis": diagnosis,
        },
        "dim_review": dim_review,
        "cases": cases,
        "do_more": cases,
        "eat_more": eat_more,
        "avoid": avoid,
        "kb_refs": kb_refs,
    }

    if has_score:
        day_str = svc.local_day(datetime.now(timezone.utc).replace(tzinfo=None), user.tz)
        existing = db.scalar(
            select(StrategySnapshot).where(StrategySnapshot.user_id == user.id, StrategySnapshot.day == day_str)
        )
        if existing is None:
            db.add(StrategySnapshot(
                user_id=user.id,
                day=day_str,
                index=idx,
                weak_code=weak_code,
                headline=headline,
                payload_json={"summary": result["summary"], "weak_code": weak_code},
            ))
        else:
            existing.index = idx
            existing.weak_code = weak_code
            existing.headline = headline
            existing.payload_json = {"summary": result["summary"], "weak_code": weak_code}
        db.commit()

    return result


@router.get("/me/strategy/history")
def strategy_history(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    limit: int = 14,
    db: OrmSession = Depends(get_db),
) -> dict:
    """回溯历史策略快照。"""
    user = svc.ensure_user(db, _resolve_key(anon_key, x_anon_key))
    rows = db.scalars(
        select(StrategySnapshot)
        .where(StrategySnapshot.user_id == user.id)
        .order_by(StrategySnapshot.day.desc())
        .limit(max(1, min(limit, 60)))
    ).all()
    return {
        "items": [
            {
                "day": r.day,
                "index": r.index,
                "weak_code": r.weak_code,
                "headline": r.headline,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
