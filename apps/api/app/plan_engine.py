# -*- coding: utf-8 -*-
"""Keep 式个人特征画像与长期健脑方案引擎（v39）。

科学边界与设计原则：
1. 年龄：仅用于同龄段参考常模、默认起步难度与适老节奏建议，不贬低反应时。
2. 性别：全维度计分 100% 公平无偏见，仅用于作息恢复与生理节律柔和关怀。
3. 预期提升区间：基于基线天花板效应、周频次与 MDC (±4.4 分) 给出诚实参考区间，明示非医疗承诺。
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from . import services as svc
from .models import GameScore, PlanDayLog, TrainingPlan, User, UserProfile, utcnow

AGE_GROUPS = {
    "u18": {"label": "18 岁以下", "short": "<18岁", "default_diff": "easy", "mu_shift": -1.5, "rt_ref_ms": 520, "tempo": "轻快起步"},
    "18_25": {"label": "18–25 岁", "short": "18-25岁", "default_diff": "normal", "mu_shift": 1.5, "rt_ref_ms": 470, "tempo": "进阶冲刺"},
    "26_35": {"label": "26–35 岁", "short": "26-35岁", "default_diff": "normal", "mu_shift": 0.5, "rt_ref_ms": 500, "tempo": "高效稳进"},
    "36_45": {"label": "36–45 岁", "short": "36-45岁", "default_diff": "normal", "mu_shift": -1.0, "rt_ref_ms": 545, "tempo": "稳态续航"},
    "46_59": {"label": "46–59 岁", "short": "46-59岁", "default_diff": "easy", "mu_shift": -3.5, "rt_ref_ms": 605, "tempo": "保鲜精进"},
    "60p": {"label": "60 岁以上", "short": "60+岁", "default_diff": "easy", "mu_shift": -7.5, "rt_ref_ms": 690, "tempo": "舒缓保活"},
}

GENDERS = {
    "male": "男",
    "female": "女",
    "prefer_not": "不便透露",
}

ROLE_SCENES = {
    "student": {"label": "在校备考 / 学习", "short": "备考学习", "focus_hint": "背诵巩固、考场抗干扰与审题速度"},
    "office": {"label": "脑力职场 / 研发运营", "short": "脑力职场", "focus_hint": "多任务切窗防忘、午后去脑雾与深工作续航"},
    "manager": {"label": "管理决策 / 高频会议", "short": "管理决策", "focus_hint": "散会清余韵、多线程记忆与高压冷静抑制"},
    "creative": {"label": "自由创作 / 灵活作息", "short": "自由创作", "focus_hint": "自主进入心流、减少刷屏分心与灵感保持"},
    "senior": {"label": "银发保活 / 优雅乐龄", "short": "银发保活", "focus_hint": "舒缓节奏保活记忆、视空间敏锐度与每日好心情"},
}

GOALS = {
    "focus": {
        "label": "专注抗干扰",
        "plan_name": "深度专注抗干扰方案",
        "primary_games": ["flanker", "switch", "stroop"],
        "support_games": ["breath", "nback", "trail"],
        "tagline": "守住注意力带宽，减少弹窗分心与切窗卡顿",
        "feel_outcomes": [
            "连续处理核心任务 35–45 分钟不易被消息打断",
            "干扰场景下反应更稳，冲突耗时明显收窄",
            "形成开工前 1 分钟静心入戏的条件反射",
        ],
    },
    "memory": {
        "label": "记忆刷新力",
        "plan_name": "工作记忆刷新强化方案",
        "primary_games": ["nback", "switch", "trail"],
        "support_games": ["flanker", "breath", "stroop"],
        "tagline": "稳住短时信息暂存，听会看书切窗不再刚看就忘",
        "feel_outcomes": [
            "切文档、回消息后更快接回刚才的思路断点",
            "同时记住 3–4 条待办要点不易遗漏",
            "学会把脑内杂念卸载到外部轻清单，减轻记忆耗电",
        ],
    },
    "speed": {
        "label": "反应提神醒脑",
        "plan_name": "敏捷提神与冲动抑制方案",
        "primary_games": ["stroop", "trail", "flanker"],
        "support_games": ["switch", "nback", "breath"],
        "tagline": "驱散午后发沉与视觉疲劳，提速同时管住冲动误按",
        "feel_outcomes": [
            "午后犯困期用 2 分钟快练替代无止境刷手机或续咖啡",
            "看表读字扫视速度更轻快，减少冲动点错",
            "建立昼夜节律意识，把最难的活排在黄金窗口",
        ],
    },
    "calm": {
        "label": "抗压与精力续航",
        "plan_name": "高压减噪与精力稳态方案",
        "primary_games": ["breath", "switch", "trail"],
        "support_games": ["flanker", "stroop", "nback"],
        "tagline": "迷走神经降噪配合轻量切档，稳住高压期清晰度",
        "feel_outcomes": [
            "高压开会或加班后 1 分钟快速降噪，不再带情绪进下一场",
            "睡前思绪收敛更快，次日晨起脑力基线更稳",
            "情绪波动期保持稳定输出，告别大起大落",
        ],
    },
    "vitality": {
        "label": "长期脑力保鲜",
        "plan_name": "全维认知保鲜与乐龄活力方案",
        "primary_games": ["nback", "trail", "breath"],
        "support_games": ["stroop", "flanker", "switch"],
        "tagline": "舒缓有节奏地均衡激活六大脑区，细水长流保持敏锐",
        "feel_outcomes": [
            "每天 3–6 分钟轻松不累，养成规律健脑生活节律",
            "视觉搜寻、词语辨色与短时记物均衡保活",
            "配合日常微动作与散步习惯，头脑清爽、精神更足",
        ],
    },
}

PAIN_POINTS = {
    "afternoon_fog": "午后犯困发沉",
    "context_switch": "频繁切窗忘事",
    "screen_fatigue": "盯屏久了眼脑发直",
    "sleep_racing": "睡前脑子停不下来",
    "exam_recall": "背诵记忆容易混",
}

GAME_BRIEF = {
    "nback": {"name": "记图形", "brain": "工作记忆 · 前额叶", "minutes": 2, "href": "#/train/nback"},
    "flanker": {"name": "看箭头", "brain": "注意抗干扰 · ACC", "minutes": 1, "href": "#/train/flanker"},
    "switch": {"name": "切规则", "brain": "任务切换 · 前额顶叶", "minutes": 1, "href": "#/train/switch"},
    "breath": {"name": "深呼吸", "brain": "自主降噪 · 迷走神经", "minutes": 1, "href": "#/train/breath"},
    "stroop": {"name": "认颜色", "brain": "冲动抑制 · 提神唤醒", "minutes": 1, "href": "#/train/stroop"},
    "trail": {"name": "连连看", "brain": "视空间扫描 · 顶叶", "minutes": 1, "href": "#/train/trail"},
}

# 现实可实操健脑微习惯库（站外真正可执行的日常动作）
PRACTICAL_HABITS = [
    {
        "id": "h_pomodoro_single",
        "goals": ["focus", "speed"],
        "roles": ["office", "manager", "student", "creative"],
        "pains": ["context_switch"],
        "title": "35 分钟单窗专注块",
        "when": "上午黄金窗口",
        "minutes": 35,
        "action": "只保留 1 个核心任务窗口，把群聊静音并把手机屏幕朝下放远一臂，结束后再集中回复消息。",
    },
    {
        "id": "h_three_line_offload",
        "goals": ["memory", "focus"],
        "roles": ["office", "manager", "student", "creative"],
        "pains": ["context_switch"],
        "title": "三行外部工作记忆卸载",
        "when": "开工或散会后",
        "minutes": 2,
        "action": "在纸片或便签上只写下接下来最重要的 3 件事，划掉一件再补一件，别靠大脑硬扛 5 件以上待办。",
    },
    {
        "id": "h_switch_anchor",
        "goals": ["memory", "focus", "calm"],
        "roles": ["office", "manager", "creative"],
        "pains": ["context_switch"],
        "title": "切窗 10 秒断点锚记",
        "when": "被打断离开文档前",
        "minutes": 1,
        "action": "临时去查资料或开会前，先在文档末尾敲半句「回来接着写 XX」，回来 3 秒就能无缝续写。",
    },
    {
        "id": "h_walk_10m",
        "goals": ["speed", "vitality", "calm", "focus"],
        "roles": ["office", "manager", "student", "creative", "senior"],
        "pains": ["afternoon_fog"],
        "title": "午后 10 分钟轻快走唤醒",
        "when": "14:00–15:30 犯困期",
        "minutes": 10,
        "action": "起身快走 10 分钟或上下 3 层楼梯（微热不出大汗），提升脑部血流与警觉度，比第二杯咖啡更持久。",
    },
    {
        "id": "h_eye_202020",
        "goals": ["speed", "calm", "focus"],
        "roles": ["office", "student", "creative", "manager"],
        "pains": ["screen_fatigue"],
        "title": "20-20-20 视神经减压",
        "when": "每盯屏 40 分钟",
        "minutes": 1,
        "action": "抬头望向 6 米外窗景 20 秒并缓慢眨眼 10 次，顺带沉肩 3 次，松解顶叶与视皮层紧绷感。",
    },
    {
        "id": "h_caffeine_cutoff",
        "goals": ["calm", "memory", "focus"],
        "roles": ["office", "manager", "student", "creative"],
        "pains": ["sleep_racing", "afternoon_fog"],
        "title": "14:00 咖啡因截止线",
        "when": "下午两点后",
        "minutes": 1,
        "action": "下午两点后用温水、淡花茶或气泡水替代浓茶与咖啡，保住今晚深度睡眠与次日记忆巩固。",
    },
    {
        "id": "h_active_recall",
        "goals": ["memory", "focus"],
        "roles": ["student", "creative", "office"],
        "pains": ["exam_recall"],
        "title": "合书 3 分钟主动回忆法",
        "when": "学完一章或读完长文",
        "minutes": 3,
        "action": "合上书本或文档，用自己的话默念或默写出 3 个核心观点与 1 个反例，比反复划重点效率高一倍。",
    },
    {
        "id": "h_evening_unload",
        "goals": ["calm", "memory", "vitality"],
        "roles": ["office", "manager", "student", "creative", "senior"],
        "pains": ["sleep_racing"],
        "title": "睡前 4-6 呼吸 + 思绪合闸",
        "when": "睡前 30 分钟",
        "minutes": 3,
        "action": "把明天担心的事写进便签合上，远离刷屏，做 6 轮「吸 4 秒、呼 6 秒」腹式呼吸让交感神经降速。",
    },
    {
        "id": "h_non_dominant",
        "goals": ["vitality", "memory", "speed"],
        "roles": ["senior", "creative", "office"],
        "pains": [],
        "title": "非惯用手微挑战",
        "when": "早晚洗漱或端杯时",
        "minutes": 2,
        "action": "尝试用非惯用手刷牙、梳头或换一条新路线散步 5 分钟，给运动皮层与感觉皮层制造温和新鲜刺激。",
    },
    {
        "id": "h_news_retell",
        "goals": ["vitality", "memory"],
        "roles": ["senior", "manager", "student"],
        "pains": ["exam_recall"],
        "title": "每日复述 3 条见闻",
        "when": "晚饭后聊天或自述",
        "minutes": 3,
        "action": "不看手机，向家人或自己口头完整复述今天读到的 3 条新闻/见闻的时间、人物与要点，温和锻炼情景记忆。",
    },
    {
        "id": "h_hydrate_omega",
        "goals": ["speed", "vitality", "focus", "calm"],
        "roles": ["office", "manager", "student", "creative", "senior"],
        "pains": ["afternoon_fog"],
        "title": "补水 + 坚果轻补给",
        "when": "上午 10:30 或下午 15:30",
        "minutes": 2,
        "action": "先喝 200ml 温水缓解轻度脱水造成的反应变慢，再配一小把原味核桃或蓝莓替代高糖零食。",
    },
    {
        "id": "h_meeting_buffer",
        "goals": ["calm", "focus"],
        "roles": ["manager", "office"],
        "pains": ["context_switch"],
        "title": "散会 60 秒清余韵仪式",
        "when": "每次长会议结束",
        "minutes": 1,
        "action": "合上电脑起身接水，用 30 秒写下本次会议唯一要自己落地的下一步，再切换进深度工作。",
    },
]


def catalog_meta() -> dict:
    return {
        "age_groups": [{"id": k, **v} for k, v in AGE_GROUPS.items()],
        "genders": [{"id": k, "label": v} for k, v in GENDERS.items()],
        "role_scenes": [{"id": k, **v} for k, v in ROLE_SCENES.items()],
        "goals": [{"id": k, "label": v["label"], "tagline": v["tagline"]} for k, v in GOALS.items()],
        "pain_points": [{"id": k, "label": v} for k, v in PAIN_POINTS.items()],
        "durations": [
            {"days": 14, "label": "14 天轻体验", "sub": "快速建立手感与基线"},
            {"days": 28, "label": "28 天标准方案", "sub": "Keep 经典 4 周进阶（推荐）"},
            {"days": 56, "label": "56 天深度巩固", "sub": "长期脑力稳态养成"},
        ],
    }


def serialize_profile(row: UserProfile | None) -> dict:
    if row is None:
        return {
            "configured": False,
            "age_group": "26_35",
            "birth_year": None,
            "gender": "prefer_not",
            "role_scene": "office",
            "primary_goal": "focus",
            "daily_minutes": 6,
            "weekly_days": 5,
            "pain_points": [],
            "elder_ui": False,
            "cycle_care": False,
        }
    return {
        "configured": True,
        "age_group": row.age_group,
        "age_label": AGE_GROUPS.get(row.age_group, AGE_GROUPS["26_35"])["label"],
        "birth_year": row.birth_year,
        "gender": row.gender,
        "gender_label": GENDERS.get(row.gender, "不便透露"),
        "role_scene": row.role_scene,
        "role_label": ROLE_SCENES.get(row.role_scene, ROLE_SCENES["office"])["label"],
        "primary_goal": row.primary_goal,
        "goal_label": GOALS.get(row.primary_goal, GOALS["focus"])["label"],
        "daily_minutes": int(row.daily_minutes or 6),
        "weekly_days": int(row.weekly_days or 5),
        "pain_points": list(row.pain_points_json or []),
        "elder_ui": bool(row.elder_ui),
        "cycle_care": bool(row.cycle_care),
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def age_peer_percentile(base_mu: float, base_sigma: float, score: float, age_group: str = "26_35") -> float:
    """按年龄段参考偏移计算同龄段参考百分位（严守公平原则，不受性别影响）。"""
    shift = AGE_GROUPS.get(age_group, AGE_GROUPS["26_35"])["mu_shift"]
    mu = float(base_mu) + float(shift)
    z = (float(score) - mu) / (max(1.0, float(base_sigma)) * math.sqrt(2.0))
    pct = 0.5 * (1.0 + math.erf(z)) * 100.0
    return round(max(1.0, min(99.9, pct)), 1)


def _rank_habits(profile: dict) -> list[dict]:
    goal = profile.get("primary_goal", "focus")
    role = profile.get("role_scene", "office")
    pains = set(profile.get("pain_points") or [])
    scored = []
    for h in PRACTICAL_HABITS:
        pts = 0
        if goal in h["goals"]:
            pts += 3
        if role in h["roles"]:
            pts += 2
        if pains.intersection(h["pains"]):
            pts += 3
        scored.append((pts, h))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [h for _, h in scored]


def _pick_rest_days(weekly_days: int) -> set[int]:
    """每周 1..7 中指定哪几天作为主动恢复日（Keep 式不强迫每日高强度）。"""
    if weekly_days >= 7:
        return set()
    if weekly_days >= 5:
        return {4, 7}  # 周四、周日轻量恢复/只做微习惯或复测
    return {2, 4, 6, 7}  # 每周 3 练：周一、三、五主训


def compute_projection(
    profile: dict,
    baseline_score: float | None,
    duration_days: int = 28,
    weekly_days: int = 5,
) -> dict:
    """计算诚实、可验证的阶段预期提升区间（严守非医疗红线，纳入 MDC ±4.4 分）。"""
    age = profile.get("age_group", "26_35")
    goal_id = profile.get("primary_goal", "focus")
    goal_meta = GOALS.get(goal_id, GOALS["focus"])
    age_meta = AGE_GROUPS.get(age, AGE_GROUPS["26_35"])

    # 未测基线时按同龄参考中值估算起点，标明待首测校准
    base = float(baseline_score) if baseline_score is not None else round(66.0 + age_meta["mu_shift"], 1)
    freq_factor = 1.12 if weekly_days >= 6 else (1.0 if weekly_days >= 5 else 0.82)
    dur_factor = 0.65 if duration_days <= 14 else (1.0 if duration_days <= 28 else 1.28)
    headroom = max(0.45, min(1.25, (94.0 - base) / 28.0))

    total_gain_low = round(max(4.5, 5.2 * freq_factor * dur_factor * headroom), 1)
    total_gain_high = round(max(total_gain_low + 3.2, 9.8 * freq_factor * dur_factor * headroom), 1)
    rt_drop_low = int(round(30 * freq_factor * dur_factor))
    rt_drop_high = int(round(75 * freq_factor * dur_factor))
    acc_gain_low = int(round(4 * dur_factor))
    acc_gain_high = int(round(9 * dur_factor))

    weeks = max(2, duration_days // 7)
    curve = [
        {
            "week": 0,
            "label": "起点基线",
            "expected_low": round(base, 1),
            "expected_mid": round(base, 1),
            "expected_high": round(min(98.0, base), 1),
        }
    ]
    for w in range(1, weeks + 1):
        # 渐进 S 曲线：前两周手感建立快，后两周稳态巩固
        frac = math.pow(w / weeks, 0.82)
        lo = round(min(96.0, base + total_gain_low * frac), 1)
        hi = round(min(99.0, base + total_gain_high * frac), 1)
        curve.append({
            "week": w,
            "label": f"第 {w} 周",
            "expected_low": lo,
            "expected_mid": round((lo + hi) / 2.0, 1),
            "expected_high": hi,
        })

    milestones = [
        {
            "day": min(7, duration_days),
            "title": "第 1 阶段 · 建立稳定基线",
            "target": "完成 3 次以上打卡并跑通炼气 AI 试炼，摸清黄金认知窗口",
        },
        {
            "day": max(10, duration_days // 2),
            "title": "中期验收 · 突破波动门槛",
            "target": f"综合分较起点稳步抬升 ≥ 4.4 分（MDC 实证线），主攻维度正确率趋稳",
        },
        {
            "day": duration_days,
            "title": "期终复测 · 达成目标区间",
            "target": f"预计综合分达 {curve[-1]['expected_low']:.0f}–{curve[-1]['expected_high']:.0f} 分，反应时收窄约 {rt_drop_low}–{rt_drop_high}ms",
        },
    ]

    return {
        "baseline_estimated": baseline_score is None,
        "baseline_score": round(base, 1),
        "target_low": curve[-1]["expected_low"],
        "target_high": curve[-1]["expected_high"],
        "score_gain_range": f"+{total_gain_low:.0f} ~ +{total_gain_high:.0f} 分",
        "rt_improve_range": f"-{rt_drop_low} ~ -{rt_drop_high} ms",
        "acc_improve_range": f"+{acc_gain_low}% ~ +{acc_gain_high}%",
        "curve": curve,
        "milestones": milestones,
        "feel_outcomes": list(goal_meta["feel_outcomes"]),
        "honesty_note": "预期区间依据个人起点、同龄参考常模、每周频次与 MDC(±4.4分) 估算，仅作规律训练进度参照，不构成医疗诊断或疗效承诺。",
    }


def generate_plan_payload(
    profile: dict,
    duration_days: int = 28,
    baseline_score: float | None = None,
    baseline_dims: dict | None = None,
    start_date_iso: str | None = None,
) -> dict:
    """按 Keep 4 阶段周期化逻辑生成完整 14/28/56 天可实操健脑方案。"""
    dur = duration_days if duration_days in (14, 28, 56) else 28
    age = profile.get("age_group", "26_35")
    role = profile.get("role_scene", "office")
    goal_id = profile.get("primary_goal", "focus")
    daily_min = int(profile.get("daily_minutes") or 6)
    weekly_days = int(profile.get("weekly_days") or 5)
    gender = profile.get("gender", "prefer_not")
    cycle_care = bool(profile.get("cycle_care", False))

    age_meta = AGE_GROUPS.get(age, AGE_GROUPS["26_35"])
    role_meta = ROLE_SCENES.get(role, ROLE_SCENES["office"])
    goal_meta = GOALS.get(goal_id, GOALS["focus"])

    base_diff = age_meta["default_diff"]
    step_up_diff = "normal" if base_diff == "easy" else "hard"
    games_per_day = 1 if daily_min <= 3 else (2 if daily_min <= 7 else 3)

    # 结合已测短板把最弱游戏排入优先序列
    prim = list(goal_meta["primary_games"])
    supp = list(goal_meta["support_games"])
    if baseline_dims:
        valid_dims = [(gid, float(sc)) for gid, sc in baseline_dims.items() if gid in GAME_BRIEF and sc is not None]
        valid_dims.sort(key=lambda x: x[1])
        for gid, _ in valid_dims[:2]:
            if gid in prim:
                prim.remove(gid)
            prim.insert(0, gid)

    habits_ranked = _rank_habits(profile)
    rest_days_in_week = _pick_rest_days(weekly_days)
    start_dt = date.fromisoformat(start_date_iso) if start_date_iso else date.today()

    phases = [
        {"index": 1, "name": "第 1 阶段 · 适应与基线", "desc": f"以{age_meta['tempo']}建立每日 3 分钟惯性，摸清六维强弱。"},
        {"index": 2, "name": "第 2 阶段 · 短板靶向强化", "desc": f"聚焦「{goal_meta['label']}」主攻脑区，叠加现实可实操微习惯。"},
        {"index": 3, "name": "第 3 阶段 · 升档抗干扰", "desc": "适度提升难度档位，结合 AI 修仙擂台检验高压稳态。"},
        {"index": 4, "name": "第 4 阶段 · 稳态巩固复测", "desc": "平衡六维保鲜，期终三关复测验收阶段进步。"},
    ]

    schedule = []
    for d in range(1, dur + 1):
        plan_date = (start_dt + timedelta(days=d - 1)).isoformat()
        week_no = (d - 1) // 7 + 1
        dow = (d - 1) % 7 + 1  # 1..7
        phase_idx = min(4, int(math.ceil((d / dur) * 4)))
        phase_info = phases[phase_idx - 1]
        is_final_day = d == dur
        is_mid_day = d == dur // 2
        is_rest = (dow in rest_days_in_week) and not is_final_day and not is_mid_day

        # 决定当日推荐难度（渐进超负荷）
        cur_diff = base_diff if phase_idx <= 2 else step_up_diff
        if age == "60p":
            cur_diff = "easy" if phase_idx <= 3 else "normal"

        # 决定当日站内训练包
        day_games = []
        milestone = None
        if is_final_day:
            day_games = [{"game_id": "challenge", "name": "三关期终复测", "brain": "全维综合验收", "difficulty": cur_diff, "minutes": 3, "href": "#/challenge"}]
            milestone = {"kind": "final_test", "label": "期终三关复测验收", "href": "#/challenge"}
        elif is_mid_day:
            day_games = [{"game_id": "challenge", "name": "三关中期验收", "brain": "检验 MDC ±4.4 进步", "difficulty": cur_diff, "minutes": 3, "href": "#/challenge"}]
            milestone = {"kind": "mid_test", "label": "中期三关验收", "href": "#/challenge"}
        elif is_rest:
            day_games = [{
                "game_id": "breath",
                "name": GAME_BRIEF["breath"]["name"],
                "brain": "主动恢复 · 迷走神经",
                "difficulty": "easy",
                "minutes": 1,
                "href": "#/train/breath",
            }]
        else:
            pool = prim if phase_idx in (2, 3) else (prim + supp)
            chosen: list[str] = []
            for k in range(games_per_day):
                gid = pool[(d + k * 2) % len(pool)]
                if gid not in chosen:
                    chosen.append(gid)
            for gid in chosen:
                gb = GAME_BRIEF[gid]
                day_games.append({
                    "game_id": gid,
                    "name": gb["name"],
                    "brain": gb["brain"],
                    "difficulty": cur_diff,
                    "minutes": gb["minutes"],
                    "href": gb["href"],
                })
            # 周期关键日穿插 AI 修仙试炼官，提升趣味与 PK 检验感
            if d == 7:
                milestone = {"kind": "ai_pk", "label": "阶段试炼 · 挑战炼气 AI", "href": f"#/pk/ai?game={prim[0]}&tier=lianqi"}
            elif d == min(dur - 2, 21) and dur >= 28:
                milestone = {"kind": "ai_pk", "label": "进阶试炼 · 挑战筑基 AI", "href": f"#/pk/ai?game={prim[0]}&tier=zhuji"}
            elif d == dur - 3 and dur >= 28:
                milestone = {"kind": "ai_pk", "label": "巅峰试炼 · 挑战金丹 AI", "href": f"#/pk/ai?game={prim[0]}&tier=jindan"}

        habit = habits_ranked[(d - 1) % len(habits_ranked)]
        focus_label = "期终验收" if is_final_day else ("中期验收" if is_mid_day else ("主动恢复日" if is_rest else phase_info["name"].split("·")[-1].strip()))

        schedule.append({
            "day_index": d,
            "plan_date": plan_date,
            "week": week_no,
            "phase_index": phase_idx,
            "phase_name": phase_info["name"],
            "focus_label": focus_label,
            "is_rest_day": is_rest,
            "est_minutes": sum(g["minutes"] for g in day_games),
            "games": day_games,
            "habit": {
                "id": habit["id"],
                "title": habit["title"],
                "when": habit["when"],
                "minutes": habit["minutes"],
                "action": habit["action"],
            },
            "milestone": milestone,
        })

    projection = compute_projection(profile, baseline_score, dur, weekly_days)
    care_note = ""
    if gender == "female" and cycle_care:
        care_note = "已开启生理节律柔和关怀：疲惫期可在今日课表一键切为「深呼吸恢复课」不断卡。"
    elif age == "60p":
        care_note = "已按乐龄舒缓节奏定制：默认温和起步、避免高频高压竞速，可随时开启大字模式。"

    title = f"{dur} 天{goal_meta['plan_name']} · {role_meta['short']}"
    return {
        "title": title,
        "goal": goal_id,
        "goal_label": goal_meta["label"],
        "tagline": goal_meta["tagline"],
        "role_hint": role_meta["focus_hint"],
        "care_note": care_note,
        "duration_days": dur,
        "weekly_days": weekly_days,
        "daily_minutes": daily_min,
        "start_date": start_dt.isoformat(),
        "baseline_score": projection["baseline_score"],
        "phases": phases,
        "projection": projection,
        "schedule": schedule,
    }


def record_game_for_active_plan(db: OrmSession, user: User, game_id: str, score: float) -> dict | None:
    """完赛自动核销今日长期方案进度，返回轻量通知给结算反馈。"""
    plan = db.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.status == "active")
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    if plan is None:
        return None
    today_iso = svc.local_day(utcnow(), user.tz or "Asia/Shanghai")
    try:
        delta_days = (date.fromisoformat(today_iso) - date.fromisoformat(plan.start_date)).days + 1
    except ValueError:
        delta_days = 1
    day_idx = max(1, min(int(plan.duration_days), delta_days))
    schedule = list(plan.schedule_json or [])
    day_item = next((x for x in schedule if int(x.get("day_index", 0)) == day_idx), None)
    if day_item is None:
        return None

    log = db.scalar(
        select(PlanDayLog).where(PlanDayLog.plan_id == plan.id, PlanDayLog.day_index == day_idx)
    )
    if log is None:
        log = PlanDayLog(
            plan_id=plan.id,
            user_id=user.id,
            day_index=day_idx,
            plan_date=today_iso,
            status="pending",
            completed_games_json=[],
        )
        db.add(log)

    done_games = list(log.completed_games_json or [])
    if game_id not in done_games:
        done_games.append(game_id)
    log.completed_games_json = done_games
    log.day_score = round(float(score), 1) if log.day_score is None else round((float(log.day_score) + float(score)) / 2.0, 1)

    req_ids = [g["game_id"] for g in (day_item.get("games") or []) if g.get("game_id") != "challenge"]
    all_games_done = (len(req_ids) > 0 and all(gid in done_games for gid in req_ids)) or (len(req_ids) == 0 and len(done_games) >= 1)
    if all_games_done and log.status != "done":
        log.status = "done"
        log.completed_at = utcnow()
    log.updated_at = utcnow()
    db.commit()
    return {
        "plan_id": plan.id,
        "day_index": day_idx,
        "duration_days": plan.duration_days,
        "day_completed": log.status == "done",
        "completed_games": done_games,
    }
