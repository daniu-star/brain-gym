# -*- coding: utf-8 -*-
"""业务逻辑：建会话（序列在服务端生成）、收试次（幂等）、结算（不可变快照）、趋势。

原则：
- **序列只由服务端生成**：端上只渲染，不生成。`sequence_hash` 用来在端上复算校验。
- **试次只增不改**：同一 (session, block, trial) 重复提交按幂等忽略，不覆盖。
- **结算不可变**：一次会话一条快照；改算法只能新增 `calc_ver`，不能回改历史。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

import core.constants as C
import core.prng as P
import core.scoring as S

from .models import MeasureSession, ScoreSnapshot, TrialRecord, User, utcnow
from .settings import SERVER_SECRET, SESSION_TTL_MINUTES

# 冒烟闭环（?fast=1）：每段 12 试次、只跑 1 段，够走通判分链路又不占时间
FAST = {"blocks": 1, "trials_per_block": 12}


def ensure_user(db: OrmSession, anon_key: str, tz: str = "Asia/Shanghai") -> User:
    """取或建用户。**并发安全**：同一个小程序同时发 3 个请求（today/trend/covariates）
    会同时走到这里，第二个 INSERT 撞 `user.anon_key` 唯一约束会直接 500。
    撞了就回滚重查——先到的那个已经建好了，直接用它。
    """
    user = db.scalar(select(User).where(User.anon_key == anon_key))
    if user is not None:
        return user
    user = User(anon_key=anon_key, tz=tz)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        user = db.scalar(select(User).where(User.anon_key == anon_key))
        if user is None:      # 极罕见：撞约束但查不到，抛回去让人看见
            raise
    return user


def build_params(mod: str, fast: bool, kind: str = "measure") -> dict:
    """序列参数。**训练与测量的段数必须分开**：测的题不能拿来练，练的题不能拿来测。

    测量：3 段 × 48 试次（固定 N=2，靶率 0.40，够算 d'）。
    训练：1 段 × 48 试次（同样的 N，不产生分数、不进趋势）。
    """
    if mod == "nback":
        blocks = C.NBACK["train_blocks"] if kind == "train" else C.NBACK["measure_blocks"]
        p = {"blocks": blocks, "trials_per_block": C.NBACK["trials_per_block"]}
        return {**p, **FAST} if fast else p
    if mod == "flanker":
        p = {"trials": C.FLANKER["trials"]}
        return {"trials": FAST["trials_per_block"]} if fast else p
    p = {"blocks": C.SWITCH["blocks"], "trials_per_block": C.SWITCH["trials_per_block"]}
    return {**p, **FAST} if fast else p


def create_session(db: OrmSession, user: User, mod: str, fast: bool,
                   kind: str = "measure") -> tuple[MeasureSession, list]:
    """建会话并把序列一起返回——端上拿到就能跑，不需要第二轮请求。"""
    sess = MeasureSession(
        user_id=user.id, mod=mod, kind=kind, seed=0, sequence_hash="", fast=fast,
        spec_versions=dict(C.SPEC_VERSIONS),
        expires_at=utcnow() + timedelta(minutes=SESSION_TTL_MINUTES),
    )
    db.add(sess)
    db.flush()  # 拿到 session.id，seed 要混入它

    # 只保留 63 位：SQLite 的 INTEGER 是有符号 64 位，derived seed 是无符号 64 位会溢出。
    # 掩码后仍是 63 bit 熵，且服务端每次都用同一掩码，复算 hash 一致。
    sess.seed = P.derive_seed(SERVER_SECRET, user.id, sess.id, mod) & 0x7FFF_FFFF_FFFF_FFFF
    seq, h = P.build_sequence(mod, sess.seed, **build_params(mod, fast, kind))
    sess.sequence_hash = h
    db.commit()
    return sess, P.public_sequence(mod, seq)


def _truth_map(sess: MeasureSession) -> dict[tuple[int, int], dict]:
    """用服务端 seed 复算每题真值，防止客户端伪造 is_target 或越界提交。"""
    seq, _ = P.build_sequence(sess.mod, sess.seed, **build_params(sess.mod, sess.fast, sess.kind))
    out: dict[tuple[int, int], dict] = {}
    if sess.mod == "flanker":
        for tr in seq:
            out[(0, int(tr["trial_index"]))] = tr
    else:
        for blk in seq:
            b = int(blk["block_index"])
            for tr in blk["trials"]:
                out[(b, int(tr["trial_index"]))] = tr
    return out


def ingest_trials(db: OrmSession, sess: MeasureSession, rows: list) -> tuple[int, int, int]:
    """返回 (accepted, duplicated, total)。重复提交不报错，按幂等忽略。

    服务端防作弊校验：
    1. 拒绝已中止、已结算或已过期会话写入；
    2. 按 seed 复算合法 (block, trial) 边界与真值，拒绝越界与伪造答案；
    3. Flanker/Switch 漏答（response=False）一律判错，不再出现「不按即满分」。
    """
    if sess.aborted:
        raise ValueError("session_aborted")
    if sess.completed_at is not None:
        raise ValueError("session_completed")
    if sess.expires_at is not None:
        exp = sess.expires_at.replace(tzinfo=None) if sess.expires_at.tzinfo else sess.expires_at
        if utcnow() > exp:
            raise ValueError("session_expired")

    truth = _truth_map(sess)
    existing = db.execute(
        select(TrialRecord.block_index, TrialRecord.trial_index)
        .where(TrialRecord.session_id == sess.id)
    ).all()
    seen = {(int(b), int(t)) for b, t in existing}
    accepted = dup = 0
    for r in rows:
        key = (int(r.block_index), int(r.trial_index))
        if key not in truth:
            raise ValueError("trial_out_of_bounds")
        if key in seen:
            dup += 1
            continue
        seen.add(key)
        tr = truth[key]
        if sess.mod == "nback":
            truth_target = bool(tr["is_target"])
            resp = bool(r.response)
            correct = (truth_target == resp)
        elif sess.mod == "flanker":
            truth_target = True
            resp = bool(r.response)
            expected_key = "f" if int(tr["direction"]) < 0 else "j"
            if r.pressed_key:
                correct = (r.pressed_key.strip().lower() == expected_key)
            else:
                # 兼容旧客户端：response=False 表示漏答，必须判错；有按键且 is_target=True 才算对
                correct = bool(resp and r.is_target)
        else:  # switch
            truth_target = True
            resp = bool(r.response)
            if tr.get("rule") == "color":
                expected_key = "f" if tr.get("color") == "red" else "j"
            else:
                expected_key = "f" if tr.get("shape") == "circle" else "j"
            if r.pressed_key:
                correct = (r.pressed_key.strip().lower() == expected_key)
            else:
                correct = bool(resp and r.is_target)
        db.add(TrialRecord(
            session_id=sess.id, block_index=key[0], trial_index=key[1],
            is_target=truth_target, response=resp,
            rt_ms=None if r.rt_ms is None else round(float(r.rt_ms), 1),
            correct=correct,
            gap_ms=None if r.gap_ms is None else round(float(r.gap_ms), 1),
            hidden=bool(r.hidden),
        ))
        accepted += 1
    try:
        db.commit()
    except IntegrityError:  # 并发下唯一约束兜底：整批回退，由客户端重试
        db.rollback()
        raise ValueError("concurrent_write_retry") from None
    total = len(seen)
    return accepted, dup, total


def _block_stats(rows: list[TrialRecord]) -> S.BlockStats:
    trials = [S.Trial(trial_index=t.trial_index, is_target=t.is_target,
                      response=t.response, rt_ms=t.rt_ms, correct=t.correct) for t in rows]
    hidden = sum(1 for t in rows if t.hidden)
    gaps = [t.gap_ms for t in rows if t.gap_ms is not None]
    return S.block_stats(trials, hidden=hidden, max_gap_ms=max(gaps) if gaps else 0.0)


def settle_session(db: OrmSession, sess: MeasureSession, aborted: bool = False) -> ScoreSnapshot:
    if sess.kind == "measure" and sess.score is not None:
        return sess.score  # 已结算：幂等返回，不改历史
    rows = list(db.scalars(select(TrialRecord).where(
        TrialRecord.session_id == sess.id).order_by(TrialRecord.id)).all())
    if not rows:
        raise ValueError("no_trials")

    st = _block_stats(rows)
    expected = _expected_trials(sess)
    valid_ratio = min(1.0, len(rows) / expected) if expected else 1.0
    out = S.settle(st, valid_ratio=valid_ratio, aborted=aborted)

    snap = ScoreSnapshot(
        session_id=sess.id, index=out.index, dp=out.dp, status=out.status,
        quality=out.quality, dims=out.dims, calc_ver=out.calc_ver,
        created_at=utcnow(),
    )
    # 产品红线：训练不进分数表，仅标记会话完成，返回内存计算结果供前端展示
    if sess.kind == "measure":
        db.add(snap)
    if sess.completed_at is None:
        sess.completed_at = utcnow()
        sess.aborted = aborted
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(ScoreSnapshot).where(
            ScoreSnapshot.session_id == sess.id,
            ScoreSnapshot.calc_ver == out.calc_ver,
        ))
        if existing is not None:
            return existing
        raise
    return snap


def _expected_trials(sess: MeasureSession) -> int:
    if sess.mod == "nback":
        blocks = C.NBACK["train_blocks"] if sess.kind == "train" else C.NBACK["measure_blocks"]
        p = {"blocks": blocks,
             "trials_per_block": C.NBACK["trials_per_block"]}
        if sess.fast:
            p = {**p, **FAST}
        return p["blocks"] * p["trials_per_block"]
    if sess.mod == "flanker":
        return FAST["trials_per_block"] if sess.fast else C.FLANKER["trials"]
    p = C.SWITCH if not sess.fast else {**C.SWITCH, **FAST}
    return p["blocks"] * p["trials_per_block"]


def _tz(name: str | None):
    """用户时区；拿不到 tzdata 就退回固定 +8（我们只有中文区用户）。"""
    try:
        from zoneinfo import ZoneInfo  # noqa: PLC0415
        return ZoneInfo(name or "Asia/Shanghai")
    except Exception:  # tzdata 缺失 / 名字非法
        from datetime import timedelta, timezone  # noqa: PLC0415
        return timezone(timedelta(hours=8))


def _local_day(dt, tz) -> str:
    """把库里存的 naive UTC 换成用户当地的自然日（YYYY-MM-DD）。"""
    from datetime import timezone  # noqa: PLC0415
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).strftime("%Y-%m-%d")


def day_first(snaps, tz) -> list[ScoreSnapshot]:
    """把「升序快照列表」压成「每天第一张」。趋势/主页/报告共用这一条口径。"""
    seen: dict[str, ScoreSnapshot] = {}
    for r in snaps:
        day = _local_day(r.created_at, tz)
        if day in seen:
            continue
        seen[day] = r
    return list(seen.values())


def local_day(dt, tz_name: str | None) -> str:
    """对外暴露的自然日换算（趋势的日期标签也必须走用户时区，不能用 UTC）。"""
    return _local_day(dt, _tz(tz_name))


def _window_start_utc(tz, days: int) -> datetime:
    """最近 days 个自然日（含今天）的起点：用户当地日零点换成 naive UTC。"""
    today = date.fromisoformat(_local_day(utcnow(), tz))
    start = today - timedelta(days=max(1, days) - 1)
    return datetime.combine(start, time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)


def _valid_snaps(db: OrmSession, user_id: str, since: datetime | None = None) -> list[ScoreSnapshot]:
    """该用户全部「有效测量」快照（升序）：kind=measure、已结算、质量非 C。"""
    stmt = (
        select(ScoreSnapshot)
        .join(MeasureSession, MeasureSession.id == ScoreSnapshot.session_id)
        .where(MeasureSession.user_id == user_id,
               MeasureSession.kind == "measure",
               MeasureSession.completed_at.is_not(None),
               ScoreSnapshot.quality != "C")
        .order_by(ScoreSnapshot.created_at.asc(), ScoreSnapshot.id.asc())
    )
    if since is not None:
        stmt = stmt.where(ScoreSnapshot.created_at >= since)
    return list(db.scalars(stmt).all())


def day_series(db: OrmSession, user_id: str, since: datetime | None = None) -> list[tuple[str, ScoreSnapshot]]:
    """「一天一个点」的完整序列（升序）：每天取第一次有效测量。

    这是 /me/today、/result/{id}、/ai、/me/trend 共用的唯一取数口径。
    """
    user = db.get(User, user_id)
    tz = _tz(user.tz if user else None)
    out: list[tuple[str, ScoreSnapshot]] = []
    seen: set[str] = set()
    for snap in _valid_snaps(db, user_id, since):
        day = _local_day(snap.created_at, tz)
        if day in seen:
            continue
        seen.add(day)
        out.append((day, snap))
    return out


def recent_points(db: OrmSession, user_id: str, days: int) -> list[ScoreSnapshot]:
    """最近 days 个自然日的点：**一天一次**，C 级不进（升序）。

    为什么必须按天去重：趋势屏的图例写着「一个点是 1 次测量，不是 1 天。一天量两次，
    只取第一次。」如果用户上午测完下午又测一次，库里就是两条快照、同一个日期两个点，
    和屏上那句话直接矛盾（而且第二个读数通常是重测噪声，会把线拽歪）。
    """
    user = db.get(User, user_id)
    tz = _tz(user.tz if user else None)
    return [snap for _, snap in day_series(db, user_id, since=_window_start_utc(tz, days))]


def today_point(db: OrmSession, user: User) -> ScoreSnapshot | None:
    """「今天」的第一次有效测量；今天没测过就返回 None（不能拿昨天的冒充）。"""
    tz = _tz(user.tz)
    series = day_series(db, user.id)
    if not series:
        return None
    day, snap = series[-1]
    return snap if day == _local_day(utcnow(), tz) else None


def day_context(db: OrmSession, user: User, when) -> dict:
    """某个时刻所在自然日的展示口径（/result 与 complete 用）。

    返回 snap（该日第一次有效快照；该日只有 C 时 None）、day、no（该日序号，1 起）、
    prev（该日之前最近的有效 day-first 快照）、prev_day。
    """
    tz = _tz(user.tz)
    day = _local_day(when, tz)
    series = day_series(db, user.id)
    snap = None
    prev = None
    no = None
    for i, (d, s) in enumerate(series):
        if d < day:
            prev = s
        elif d == day and snap is None:
            snap = s
            no = i + 1
    return {
        "snap": snap,
        "day": day,
        "no": no,
        "prev": prev,
        "prev_day": _local_day(prev.created_at, tz) if prev is not None else None,
    }


def latest_day(db: OrmSession, user: User) -> dict:
    """最近一个有效日的 day-first 点（/ai 用）：last 为最新一天第一次，prev 为再前一天第一次。"""
    tz = _tz(user.tz)
    series = day_series(db, user.id)
    if not series:
        return {"snap": None, "day": None, "no": None, "prev": None, "prev_day": None}
    day, snap = series[-1]
    prev = series[-2][1] if len(series) > 1 else None
    return {
        "snap": snap,
        "day": day,
        "no": len(series),
        "prev": prev,
        "prev_day": _local_day(prev.created_at, tz) if prev is not None else None,
    }
