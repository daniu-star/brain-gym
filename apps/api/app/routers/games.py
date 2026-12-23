# -*- coding: utf-8 -*-
"""统一游戏计分、服务端防刷分验算、难度分层常模、六维脑力档案、三关战报落库与实时榜单（v26）。"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as OrmSession

from .. import services as svc
from ..db import get_db
from ..models import ChallengeRun, GameScore, IdempotencyRecord, User, UserProfile
from ..plan_engine import age_peer_percentile, record_game_for_active_plan

router = APIRouter(tags=["games"])

GAME_CATALOG = {
    "nback": {"name": "记图形", "brain": "背外侧前额叶", "dim": "wm", "mu": 66.0, "sigma": 13.5, "href": "#/train/nback"},
    "flanker": {"name": "看箭头", "brain": "前扣带回 ACC", "dim": "ac", "mu": 70.0, "sigma": 12.5, "href": "#/train/flanker"},
    "switch": {"name": "切规则", "brain": "前额—顶叶网络", "dim": "ac", "mu": 65.0, "sigma": 13.0, "href": "#/train/switch"},
    "breath": {"name": "深呼吸", "brain": "迷走神经 · 脑岛", "dim": "ac", "mu": 71.0, "sigma": 11.5, "href": "#/train/breath"},
    "stroop": {"name": "认颜色", "brain": "前额叶 · 扣带回", "dim": "spd", "mu": 68.0, "sigma": 13.0, "href": "#/train/stroop"},
    "trail": {"name": "连连看", "brain": "顶叶—视觉皮层", "dim": "spd", "mu": 69.0, "sigma": 12.5, "href": "#/train/trail"},
}

COMPOSITE_NORM = {"mu": 69.0, "sigma": 11.5}
MAINLINE_GAMES = ["nback", "flanker", "stroop"]

# 难度分帽：简单档最高 82 分（破壁，无法刷出洞见/宗师）；普通档最高 91.5（洞见）；困难档解锁宗师（>=92）
DIFFICULTY_CAPS = {"easy": 82.0, "normal": 91.5, "hard": 100.0}
DIFF_NORM_SHIFT = {"easy": 4.0, "normal": 0.0, "hard": -4.5}

# 6 阶脑力段位（全线符合亮底 WCAG AA >= 5.0:1）
BRAIN_TIERS = [
    (0, "初醒", "#49626e"),
    (55, "澄明", "#2c5a6c"),
    (65, "锐焦", "#1b6f56"),
    (75, "破壁", "#1a5a84"),
    (84, "洞见", "#13666e"),
    (92, "宗师", "#944b10"),
]


def _resolve_anon_key(query_or_body: str | None, x_anon_key: str | None) -> str:
    k = (x_anon_key or query_or_body or "").strip()
    if len(k) < 8 or len(k) > 64:
        raise HTTPException(status_code=422, detail="anon_key_required")
    return k


def calc_brain_tier(score: float | None) -> dict:
    """按综合或单局分数返回 6 阶脑力段位、距下一段位分差与升级进度百分比。"""
    if score is None:
        return {
            "name": "未定段",
            "color": "#49626e",
            "next_name": "初醒",
            "points_to_next": None,
            "progress_pct": 0,
        }
    sc = float(score)
    idx = 0
    for i, (floor, _, _) in enumerate(BRAIN_TIERS):
        if sc >= floor:
            idx = i
    floor, name, color = BRAIN_TIERS[idx]
    if idx + 1 < len(BRAIN_TIERS):
        next_floor, next_name, _ = BRAIN_TIERS[idx + 1]
        span = max(1, next_floor - floor)
        prog = round(max(0.0, min(100.0, ((sc - floor) / span) * 100.0)))
        pts_left = round(max(0.1, next_floor - sc), 1)
    else:
        next_name = None
        prog = 100
        pts_left = 0.0
    return {
        "name": name,
        "color": color,
        "next_name": next_name,
        "points_to_next": pts_left,
        "progress_pct": prog,
    }


def _calc_streak_days(rows: list[GameScore], tz_name: str = "Asia/Shanghai") -> int:
    if not rows:
        return 0
    days = sorted({svc.local_day(r.created_at, tz_name) for r in rows}, reverse=True)
    if not days:
        return 0
    today_s = svc.local_day(datetime.now(timezone.utc).replace(tzinfo=None), tz_name)
    yest_s = svc.local_day((datetime.now(timezone.utc) - timedelta(days=1)).replace(tzinfo=None), tz_name)
    if days[0] not in (today_s, yest_s):
        return 0
    streak = 1
    cur = datetime.strptime(days[0], "%Y-%m-%d").date()
    for d_str in days[1:]:
        nxt = datetime.strptime(d_str, "%Y-%m-%d").date()
        if (cur - nxt).days == 1:
            streak += 1
            cur = nxt
        else:
            break
    return streak


_SEED_PLAYERS = [
    ("seed-01", "早起冰美式", {"nback": 92, "flanker": 94, "switch": 89, "breath": 90, "stroop": 93, "trail": 91}),
    ("seed-02", "松弛打工人", {"nback": 88, "flanker": 91, "switch": 86, "breath": 88, "stroop": 89, "trail": 87}),
    ("seed-03", "午后不犯困", {"nback": 85, "flanker": 87, "switch": 84, "breath": 86, "stroop": 85, "trail": 88}),
    ("seed-04", "专注两小时", {"nback": 82, "flanker": 85, "switch": 80, "breath": 85, "stroop": 84, "trail": 81}),
    ("seed-05", "键盘侠本人", {"nback": 79, "flanker": 83, "switch": 78, "breath": 80, "stroop": 82, "trail": 79}),
    ("seed-06", "海盐苏打水", {"nback": 76, "flanker": 80, "switch": 75, "breath": 82, "stroop": 78, "trail": 77}),
    ("seed-07", "北纬三十度", {"nback": 73, "flanker": 77, "switch": 74, "breath": 79, "stroop": 75, "trail": 76}),
    ("seed-08", "工位摸鱼王", {"nback": 70, "flanker": 74, "switch": 71, "breath": 76, "stroop": 73, "trail": 72}),
    ("seed-09", "下班吃火锅", {"nback": 67, "flanker": 71, "switch": 68, "breath": 74, "stroop": 70, "trail": 69}),
    ("seed-10", "周三想放假", {"nback": 64, "flanker": 68, "switch": 65, "breath": 72, "stroop": 67, "trail": 66}),
    ("seed-11", "刚开完周会", {"nback": 61, "flanker": 65, "switch": 62, "breath": 70, "stroop": 64, "trail": 63}),
    ("seed-12", "熬夜写方案", {"nback": 57, "flanker": 61, "switch": 58, "breath": 66, "stroop": 60, "trail": 59}),
    ("seed-13", "半糖去冰茶", {"nback": 53, "flanker": 58, "switch": 55, "breath": 64, "stroop": 56, "trail": 55}),
    ("seed-14", "困到眼睛直", {"nback": 48, "flanker": 52, "switch": 50, "breath": 60, "stroop": 51, "trail": 50}),
]


def norm_percentile(game_id: str, score: float, difficulty: str = "normal") -> float:
    """用标准正态分布 CDF 按 (game_id, difficulty) 分层常模计算百分位；总榜使用独立综合常模。"""
    if game_id == "all":
        mu, sigma = COMPOSITE_NORM["mu"], COMPOSITE_NORM["sigma"]
    else:
        meta = GAME_CATALOG.get(game_id) or COMPOSITE_NORM
        mu = float(meta["mu"]) + DIFF_NORM_SHIFT.get(difficulty, 0.0)
        sigma = float(meta["sigma"])
    z = (float(score) - mu) / (sigma * math.sqrt(2.0))
    pct = 0.5 * (1.0 + math.erf(z)) * 100.0
    return round(max(1.0, min(99.9, pct)), 1)


def _ensure_seed_board(db: OrmSession) -> None:
    exists = db.scalar(select(User.id).where(User.anon_key == "seed-01"))
    if exists:
        return
    for anon_key, nick, scores in _SEED_PLAYERS:
        u = db.scalar(select(User).where(User.anon_key == anon_key))
        if u is None:
            u = User(anon_key=anon_key, nickname=nick)
            db.add(u)
            db.flush()
        for gid, sc in scores.items():
            diff = "hard" if sc >= 92 else "normal"
            db.add(GameScore(
                user_id=u.id,
                game_id=gid,
                difficulty=diff,
                score=float(sc),
                accuracy=round(min(0.99, max(0.55, sc / 100.0)), 2),
                avg_rt_ms=round(max(310.0, 880.0 - sc * 4.8), 1),
                max_combo=max(2, int(sc // 8)),
                duration_sec=60,
                percentile=norm_percentile(gid, sc, diff),
                is_pb=True,
            ))
    db.commit()


def _display_name(user: User) -> str:
    if user.nickname and user.nickname.strip():
        return user.nickname.strip()
    suffix = (user.anon_key or "0000")[-4:].upper()
    return f"脑力玩家#{suffix}"


def _recommend_difficulty(rows: list[GameScore], current_diff: str = "easy") -> str:
    """2-up-1-down 自适应难度（DDA）：同难度近两局命中 >=85% 升档，单局 <60% 降档。"""
    order = ["easy", "normal", "hard"]
    idx = order.index(current_diff) if current_diff in order else 0
    same_diff = [r for r in rows if r.difficulty == current_diff]
    if not same_diff:
        return current_diff
    latest = same_diff[0]
    if latest.accuracy < 0.60 and idx > 0:
        return order[idx - 1]
    if len(same_diff) >= 2 and same_diff[0].accuracy >= 0.85 and same_diff[1].accuracy >= 0.85 and idx < 2:
        return order[idx + 1]
    if latest.accuracy >= 0.90 and latest.score >= DIFFICULTY_CAPS.get(current_diff, 82.0) - 3 and idx < 2:
        return order[idx + 1]
    return current_diff


def _verify_and_score(body: "GameScoreIn") -> tuple[float, float, float | None, int, dict]:
    """服务端权威验算与防刷分清洗：
    1. 强制执行难度分帽（easy<=82, normal<=91.5, hard<=100），简单档绝不可能刷出宗师。
    2. 深呼吸未真实交互强制封顶 55 分。
    3. 当客户端上报 trials 试次明细时，服务端过滤 <150ms 抢跑、计算虚报惩罚/冲突代价/切换代价并重算权威分数。
    """
    cap = DIFFICULTY_CAPS.get(body.difficulty, 82.0)
    meta: dict = {}

    if body.game_id == "breath" and isinstance(body.telemetry, dict):
        interacted = bool(body.telemetry.get("interacted", True))
        sync_rate = float(body.telemetry.get("sync_rate", body.accuracy))
        inhale_rate = body.telemetry.get("inhale_rate")
        meta["interacted"] = interacted
        meta["sync_rate"] = round(sync_rate, 3)
        if not interacted:
            return 52.0, 0.0, None, 0, meta
        if isinstance(inhale_rate, (int, float)) and float(inhale_rate) < 0.30:
            meta["inhale_rate"] = round(float(inhale_rate), 3)
            return min(52.0, round(28.0 + sync_rate * 24.0, 1)), round(max(0.0, min(1.0, sync_rate)), 3), None, 0, meta
        base = 10.0 if body.difficulty == "hard" else (5.0 if body.difficulty == "normal" else 0.0)
        sc = round(max(35.0, min(cap, sync_rate * 86.0 + base)), 1)
        return sc, round(max(0.0, min(1.0, sync_rate)), 3), None, body.max_combo, meta

    if body.trials:
        valid_rts: list[float] = []
        anticipation = 0
        hits = 0
        misses = 0
        false_alarms = 0
        correct_rejects = 0
        cur_combo = 0
        max_combo = 0
        conflict_rts: list[float] = []
        congruent_rts: list[float] = []
        switch_rts: list[float] = []
        repeat_rts: list[float] = []

        for tr in body.trials[:120]:
            if not isinstance(tr, dict):
                continue
            rt = tr.get("rt_ms")
            rt_val = float(rt) if isinstance(rt, (int, float)) and rt > 0 else None
            is_hit = bool(tr.get("hit"))
            is_cr = bool(tr.get("correct_reject"))
            is_fa = bool(tr.get("false_alarm"))

            if rt_val is not None and rt_val < 150.0:
                anticipation += 1

            if is_cr:
                correct_rejects += 1
            elif is_hit:
                hits += 1
                cur_combo += 1
                if cur_combo > max_combo:
                    max_combo = cur_combo
                if rt_val is not None and 150.0 <= rt_val <= 10000.0:
                    valid_rts.append(rt_val)
                    if tr.get("conflict") is True:
                        conflict_rts.append(rt_val)
                    elif tr.get("conflict") is False:
                        congruent_rts.append(rt_val)
                    if tr.get("switched") is True:
                        switch_rts.append(rt_val)
                    elif tr.get("switched") is False:
                        repeat_rts.append(rt_val)
            else:
                misses += 1
                if is_fa:
                    false_alarms += 1
                cur_combo = 0

        denom = max(1, hits + misses + correct_rejects)
        acc = (hits + correct_rejects) / denom
        if body.game_id == "trail" and isinstance(body.telemetry, dict):
            comp_ratio = float(body.telemetry.get("completion_ratio", 1.0))
            acc = max(0.0, min(1.0, acc * max(0.0, min(1.0, comp_ratio))))
            meta["completion_ratio"] = round(comp_ratio, 3)

        hints_used = 0
        if body.game_id == "trail" and isinstance(body.telemetry, dict):
            try:
                hints_used = max(0, int(body.telemetry.get("hints_used") or 0))
            except (TypeError, ValueError):
                hints_used = 0
            meta["hints_used"] = hints_used

        avg_rt = round(sum(valid_rts) / len(valid_rts), 1) if valid_rts else None
        diff_bonus = 10.0 if body.difficulty == "hard" else (5.0 if body.difficulty == "normal" else 0.0)
        # 零有效响应（avg_rt 为空）不送免费速度分，堵死 N-back 全程挂机刷分漏洞
        speed_bonus = max(0.0, min(14.0, (1100.0 - avg_rt) / 55.0)) if avg_rt is not None else 0.0
        combo_bonus = min(8.0, max_combo * 0.8)
        fa_penalty = false_alarms * 3.5
        spam_penalty = anticipation * 4.0
        hint_penalty = hints_used * 6.0
        raw_cap = 70.0 if (body.game_id == "trail" and hints_used > 2) else cap
        sc = round(max(18.0, min(raw_cap, acc * 74.0 + speed_bonus + combo_bonus + diff_bonus - fa_penalty - spam_penalty - hint_penalty)), 1)
        if body.game_id == "nback" and hits == 0:
            sc = min(sc, 32.0)
            meta["zero_hits"] = True

        meta.update({
            "verified": True,
            "anticipation_count": anticipation,
            "false_alarms": false_alarms,
        })
        if conflict_rts and congruent_rts:
            meta["conflict_cost_ms"] = round((sum(conflict_rts) / len(conflict_rts)) - (sum(congruent_rts) / len(congruent_rts)), 1)
        if switch_rts and repeat_rts:
            meta["switch_cost_ms"] = round((sum(switch_rts) / len(switch_rts)) - (sum(repeat_rts) / len(repeat_rts)), 1)
        return sc, round(acc, 3), avg_rt, max_combo, meta

    # 兼容无 trials 明细的旧客户端或单元测试：执行难度分帽 + 基本合理性校验 + Trail 提示扣分
    hints_used = 0
    if body.game_id == "trail" and isinstance(body.telemetry, dict):
        try:
            hints_used = max(0, int(body.telemetry.get("hints_used") or 0))
        except (TypeError, ValueError):
            hints_used = 0
        meta["hints_used"] = hints_used
    raw_cap = 70.0 if (body.game_id == "trail" and hints_used > 2) else cap
    sc = round(max(0.0, min(raw_cap, float(body.score) - hints_used * 6.0)), 1)
    if body.avg_rt_ms is not None and body.avg_rt_ms < 150.0:
        sc = min(sc, 60.0)
        meta["anticipation_flagged"] = True
    return sc, round(float(body.accuracy), 3), (round(float(body.avg_rt_ms), 1) if body.avg_rt_ms is not None else None), body.max_combo, meta


def _build_leaderboard_rows(
    db: OrmSession,
    game: str,
    include_seeds: bool = True,
    viewer_user_id: str | None = None,
) -> list[dict]:
    _ensure_seed_board(db)
    # 榜单治理：公共榜单仅展示正式账号（+ 可选常模基线）及当前查看者自己，防止僵尸游客污染公共榜
    vis_conds = [User.account_type == "registered"]
    if include_seeds:
        vis_conds.append(User.anon_key.like("seed-%"))
    if viewer_user_id:
        vis_conds.append(User.id == viewer_user_id)
    vis_filter = or_(*vis_conds)

    if game == "all":
        sub = (
            select(
                GameScore.user_id,
                GameScore.game_id,
                func.max(GameScore.score).label("best_s"),
            )
            .group_by(GameScore.user_id, GameScore.game_id)
            .subquery()
        )
        stmt = (
            select(
                User,
                func.avg(sub.c.best_s).label("avg_score"),
                func.count(sub.c.game_id).label("games_played"),
            )
            .join(sub, sub.c.user_id == User.id)
            .where(vis_filter)
            .group_by(User.id)
            .order_by(func.avg(sub.c.best_s).desc())
        )
        if not include_seeds:
            stmt = stmt.where(~User.anon_key.like("seed-%"))
        rows = db.execute(stmt).all()
        out = []
        for idx, (u, avg_s, gcount) in enumerate(rows, start=1):
            sc = round(float(avg_s), 1)
            out.append({
                "rank": idx,
                "user_id": u.id,
                "nickname": _display_name(u),
                "score": sc,
                "percentile": norm_percentile("all", sc),
                "tier": calc_brain_tier(sc),
                "games_played": int(gcount),
                "is_seed": u.anon_key.startswith("seed-"),
            })
        return out

    if game not in GAME_CATALOG:
        raise HTTPException(status_code=400, detail="unknown_game")

    sub = (
        select(
            GameScore.user_id,
            func.max(GameScore.score).label("best_s"),
            func.max(GameScore.max_combo).label("best_combo"),
        )
        .where(GameScore.game_id == game)
        .group_by(GameScore.user_id)
        .subquery()
    )
    stmt = (
        select(User, sub.c.best_s, sub.c.best_combo)
        .join(sub, sub.c.user_id == User.id)
        .where(vis_filter)
        .order_by(sub.c.best_s.desc())
    )
    if not include_seeds:
        stmt = stmt.where(~User.anon_key.like("seed-%"))
    rows = db.execute(stmt).all()
    out = []
    for idx, (u, best_s, best_combo) in enumerate(rows, start=1):
        sc = round(float(best_s), 1)
        out.append({
            "rank": idx,
            "user_id": u.id,
            "nickname": _display_name(u),
            "score": sc,
            "percentile": norm_percentile(game, sc, "normal"),
            "tier": calc_brain_tier(sc),
            "max_combo": int(best_combo or 0),
            "is_seed": u.anon_key.startswith("seed-"),
        })
    return out


class GameScoreIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    game_id: str = Field(pattern="^(nback|flanker|switch|breath|stroop|trail)$")
    difficulty: str = Field(default="easy", pattern="^(easy|normal|hard)$")
    score: float = Field(ge=0.0, le=100.0)
    accuracy: float = Field(default=1.0, ge=0.0, le=1.0)
    avg_rt_ms: float | None = Field(default=None, ge=0.0, le=30000.0)
    max_combo: int = Field(default=0, ge=0, le=500)
    duration_sec: int = Field(default=60, ge=1, le=3600)
    trials: list[dict] | None = Field(default=None, max_length=150)
    telemetry: dict | None = Field(default=None)


class NicknameIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    nickname: str = Field(min_length=2, max_length=16)


class ChallengeRunIn(BaseModel):
    anon_key: str | None = Field(default=None, min_length=8, max_length=64)
    difficulty: str = Field(default="normal", pattern="^(easy|normal|hard)$")
    avg_score: float = Field(ge=0.0, le=100.0)
    tier_name: str = Field(default="初醒", max_length=16)
    percentile: float = Field(default=50.0, ge=0.0, le=100.0)
    stages: list[dict] = Field(default_factory=list, max_length=6)


@router.post("/games/score")
def submit_game_score(
    body: GameScoreIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """提交游戏成绩：消费 Idempotency-Key、服务端验算与难度分帽、分层常模百分位、实时排名与 DDA 推荐。"""
    if idempotency_key:
        cached = db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.key == idempotency_key[:128],
            IdempotencyRecord.method == "POST",
            IdempotencyRecord.path == "/games/score",
        ))
        if cached is not None:
            return cached.body

    anon = _resolve_anon_key(body.anon_key, x_anon_key)
    _ensure_seed_board(db)
    user = svc.ensure_user(db, anon)
    meta = GAME_CATALOG[body.game_id]

    prev_board = _build_leaderboard_rows(db, body.game_id)
    prev_me = next((r for r in prev_board if r["user_id"] == user.id), None)
    prev_rank = prev_me["rank"] if prev_me else (len(prev_board) + 1)

    prev_best = db.scalar(
        select(func.max(GameScore.score))
        .where(GameScore.user_id == user.id, GameScore.game_id == body.game_id)
    )
    prev_latest = db.scalar(
        select(GameScore.score)
        .where(GameScore.user_id == user.id, GameScore.game_id == body.game_id)
        .order_by(GameScore.created_at.desc())
        .limit(1)
    )

    sc, acc, avg_rt, max_combo, row_meta = _verify_and_score(body)
    pct = norm_percentile(body.game_id, sc, body.difficulty)
    is_pb = prev_best is None or sc > float(prev_best)
    brain_delta = round(sc - float(prev_latest), 1) if prev_latest is not None else None

    row = GameScore(
        user_id=user.id,
        game_id=body.game_id,
        difficulty=body.difficulty,
        score=sc,
        accuracy=acc,
        avg_rt_ms=avg_rt,
        max_combo=max_combo,
        duration_sec=body.duration_sec,
        percentile=pct,
        is_pb=is_pb,
        meta=row_meta or None,
    )
    db.add(row)
    db.commit()

    plan_update = record_game_for_active_plan(db, user, body.game_id, sc)
    prof_row = db.get(UserProfile, user.id)
    age_peer_pct = (
        age_peer_percentile(float(meta["mu"]), float(meta["sigma"]), sc, prof_row.age_group)
        if prof_row is not None else None
    )

    recent_same = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id, GameScore.game_id == body.game_id)
            .order_by(GameScore.created_at.desc())
            .limit(4)
        ).all()
    )
    next_diff = _recommend_difficulty(recent_same, body.difficulty)

    board = _build_leaderboard_rows(db, body.game_id, viewer_user_id=user.id)
    me_row = next((r for r in board if r["user_id"] == user.id), None)
    new_rank = me_row["rank"] if me_row else len(board)
    rank_delta = prev_rank - new_rank

    out = {
        "id": row.id,
        "game_id": body.game_id,
        "game_name": meta["name"],
        "plan_update": plan_update,
        "age_peer_percentile": age_peer_pct,
        "brain_region": meta["brain"],
        "difficulty": body.difficulty,
        "score": sc,
        "percentile": pct,
        "tier": calc_brain_tier(sc),
        "is_pb": is_pb,
        "prev_best": round(float(prev_best), 1) if prev_best is not None else None,
        "brain_delta": brain_delta,
        "rank_pos": new_rank,
        "rank_delta": rank_delta,
        "total_players": len(board),
        "nickname": _display_name(user),
        "next_difficulty": next_diff,
    }
    if idempotency_key:
        try:
            db.add(IdempotencyRecord(
                key=idempotency_key[:128], method="POST", path="/games/score",
                status_code=200, body=out,
            ))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    return out


@router.get("/games/profile")
def get_games_profile(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """获取用户统一六维脑力档案（含历史最高 + 近期均值 + DDA 推荐难度）、主线进度与总榜排名。"""
    anon = _resolve_anon_key(anon_key, x_anon_key)
    _ensure_seed_board(db)
    user = svc.ensure_user(db, anon)

    all_rows = list(
        db.scalars(
            select(GameScore)
            .where(GameScore.user_id == user.id)
            .order_by(GameScore.created_at.desc())
        ).all()
    )

    tz = svc._tz(user.tz)
    today_cut = svc._window_start_utc(tz, 1)
    today_games = {r.game_id for r in all_rows if r.created_at >= today_cut}

    dims = []
    best_scores = []
    for gid, meta in GAME_CATALOG.items():
        g_rows = [r for r in all_rows if r.game_id == gid]
        best_row = max(g_rows, key=lambda r: r.score) if g_rows else None
        best = best_row.score if best_row else None
        best_diff = best_row.difficulty if best_row else "normal"
        latest = g_rows[0].score if g_rows else None
        recent_3 = [r.score for r in g_rows[:3]]
        recent_avg = round(sum(recent_3) / len(recent_3), 1) if recent_3 else None
        cur_diff = g_rows[0].difficulty if g_rows else "easy"
        if best is not None:
            best_scores.append(best)
        dims.append({
            "game_id": gid,
            "name": meta["name"],
            "brain": meta["brain"],
            "href": meta["href"],
            "best": round(best, 1) if best is not None else None,
            "best_difficulty": best_diff if best is not None else None,
            "latest": round(latest, 1) if latest is not None else None,
            "recent_avg": recent_avg,
            "recommended_difficulty": _recommend_difficulty(g_rows, cur_diff),
            "percentile": norm_percentile(gid, best, best_diff) if best is not None else None,
            "plays": len(g_rows),
            "done_today": gid in today_games,
        })

    composite = round(sum(best_scores) / len(best_scores), 1) if best_scores else None
    composite_pct = norm_percentile("all", composite) if composite is not None else None

    mainline = [
        {
            "game_id": gid,
            "name": GAME_CATALOG[gid]["name"],
            "brain": GAME_CATALOG[gid]["brain"],
            "href": GAME_CATALOG[gid]["href"],
            "done": gid in today_games,
        }
        for gid in MAINLINE_GAMES
    ]
    next_task = next((m for m in mainline if not m["done"]), mainline[0])

    board = _build_leaderboard_rows(db, "all", viewer_user_id=user.id)
    me_row = next((r for r in board if r["user_id"] == user.id), None)

    day_buckets: dict[str, list[float]] = {}
    for r in all_rows:
        d_str = svc.local_day(r.created_at, user.tz)
        day_buckets.setdefault(d_str, []).append(float(r.score))
    recent_days = [
        {"date": d, "index": round(sum(vs) / len(vs), 1)}
        for d, vs in sorted(day_buckets.items())[-30:]
    ]

    return {
        "nickname": _display_name(user),
        "composite_score": composite,
        "composite_percentile": composite_pct,
        "tier": calc_brain_tier(composite),
        "streak_days": _calc_streak_days(all_rows, user.tz),
        "rank_pos": me_row["rank"] if me_row else None,
        "total_players": len(board),
        "total_plays": len(all_rows),
        "mainline": mainline,
        "mainline_done": sum(1 for m in mainline if m["done"]),
        "mainline_total": len(mainline),
        "next_task": next_task,
        "dims": dims,
        "recent_days": recent_days,
    }


@router.get("/leaderboard")
def get_leaderboard(
    game: str = Query(default="all"),
    include_seeds: bool = Query(default=True),
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """获取总榜或 6 款单游戏实时榜单，支持过滤常模基线玩家。"""
    anon = _resolve_anon_key(anon_key, x_anon_key)
    user = svc.ensure_user(db, anon)
    is_auth = (user.account_type == "registered")
    rows = _build_leaderboard_rows(db, game, include_seeds=include_seeds, viewer_user_id=user.id)
    me_row = next((r for r in rows if r["user_id"] == user.id), None)
    clean_top = []
    for idx, r in enumerate(rows[:20]):
        item = {k: v for k, v in r.items() if k != "user_id"} | {"is_me": r["user_id"] == user.id}
        if not is_auth and idx >= 3 and not item["is_me"]:
            raw_nick = str(item.get("nickname") or "玩家")
            item["nickname"] = f"{raw_nick[0]}•••"
            item["masked"] = True
        clean_top.append(item)
    me_clean = ({k: v for k, v in me_row.items() if k != "user_id"} | {"is_me": True}) if me_row else None
    return {
        "game": game,
        "game_name": "综合总榜" if game == "all" else GAME_CATALOG[game]["name"],
        "include_seeds": include_seeds,
        "authenticated": is_auth,
        "preview_limit": 3,
        "total_players": len(rows),
        "items": clean_top,
        "me": me_clean,
        "nickname": _display_name(user),
    }


@router.put("/me/nickname")
def put_nickname(
    body: NicknameIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    anon = _resolve_anon_key(body.anon_key, x_anon_key)
    user = svc.ensure_user(db, anon)
    clean = body.nickname.strip()
    if len(clean) < 2:
        raise HTTPException(status_code=422, detail="nickname_too_short")
    user.nickname = clean[:16]
    db.commit()
    return {"ok": True, "nickname": user.nickname}


@router.post("/challenges/run")
def save_challenge_run(
    body: ChallengeRunIn,
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """持久化一次三关连闯综合战报。"""
    anon = _resolve_anon_key(body.anon_key, x_anon_key)
    user = svc.ensure_user(db, anon)
    cap = DIFFICULTY_CAPS.get(body.difficulty, 91.5)
    sc = round(max(0.0, min(cap, float(body.avg_score))), 1)
    tier = calc_brain_tier(sc)
    run = ChallengeRun(
        user_id=user.id,
        difficulty=body.difficulty,
        avg_score=sc,
        tier_name=tier["name"],
        percentile=norm_percentile("all", sc),
        stages_json=body.stages,
    )
    db.add(run)
    db.commit()
    return {
        "id": run.id,
        "avg_score": run.avg_score,
        "tier": tier,
        "percentile": run.percentile,
        "stages": run.stages_json,
        "created_at": run.created_at.isoformat(),
    }


@router.get("/challenges/latest")
def latest_challenge_run(
    anon_key: str | None = Query(default=None, min_length=8),
    x_anon_key: str | None = Header(default=None, alias="X-Anon-Key"),
    db: OrmSession = Depends(get_db),
) -> dict:
    """拉取用户最近一次三关综合战报（刷新不丢失）。"""
    anon = _resolve_anon_key(anon_key, x_anon_key)
    user = db.scalar(select(User).where(User.anon_key == anon))
    if user is None:
        return {"has_run": False, "stages": []}
    run = db.scalar(
        select(ChallengeRun)
        .where(ChallengeRun.user_id == user.id)
        .order_by(ChallengeRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        return {"has_run": False, "stages": []}
    return {
        "has_run": True,
        "id": run.id,
        "difficulty": run.difficulty,
        "avgScore": run.avg_score,
        "tier": calc_brain_tier(run.avg_score),
        "pct": run.percentile,
        "stages": run.stages_json or [],
        "at": run.created_at.isoformat(),
    }
