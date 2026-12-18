# -*- coding: utf-8 -*-
"""回神 Resnap —— 全站常量单一真源。

任何前后端数字都必须从这里取，禁止在别处硬编码。
改这里之后运行 `python -m packages.core.gen_web_constants` 重新生成
`apps/web/src/core/constants.js`。
"""

# ---------------------------------------------------------------- 版本与口径
CALC_VERSION = "1.0.0"
SPEC_VERSIONS = {
    "nback": "1.0.0",
    "flanker": "1.0.0",
    "switch": "1.0.0",
    "scoring": "1.0.0",
}

# ---------------------------------------------------------------- 测量不变式
MDC = 4.4                    # 最小可检测变化（分）
TREND_RUN = 3                # 连续几次同向才算趋势成立
INDEX_MIN, INDEX_MAX = 0, 100
DP_CENTER, DP_SCALE = 52.0, 10.7     # index = 52 + 10.7 * d'
RT_FLOOR_MS, RT_SLOPE = 250.0, 9.0   # 速度维 = 100 - (medianRT - 250) / 9
VALID_DAY_SECONDS = 180      # 当日有效练习时长下限
VALID_DAY_MIN_QUALITY = "C"  # 质量差于 C 不算有效天

# 五维（顺序即界面顺序）
DIMS = [
    ("wm", "工作记忆"),
    ("ac", "注意控制"),
    ("spd", "加工速度"),
    ("flex", "认知灵活性"),
    ("mem", "情景记忆"),
]
DIMS_UNMEASURED = ("flex", "mem")   # 未完成标定，界面显示「未测」

# ---------------------------------------------------------------- 状态词
# 从高到低匹配，取第一个满足者
STATUS_RULES = [
    (76, "透"),
    (66, "偏涩"),
    (56, "发闷"),
    (0, "糊"),
]

# ---------------------------------------------------------------- 试次参数
NBACK = {
    "measure_blocks": 3,
    "train_blocks": 1,
    "trials_per_block": 48,
    "n": 2,
    "target_rate": 0.40,
    "stimulus_ms": 500,
    "isi_ms": 1900,
    "key": "Space",
}

FLANKER = {
    "trials": 24,
    "congruent_ratio": 0.50,
    "stimulus_ms": 420,
    "iti_ms": 420,
    "keys": ["F", "J"],
}

SWITCH = {
    "blocks": 2,
    "trials_per_block": 64,
    "cue_lead_ms": 300,
    "switch_rate": 0.50,
    "isi_ms": 400,
    "block_rest_ms": 10000,
    "keys": ["F", "J"],
}

# 换挡维度是否开分（标定完成前保持关闭 → 界面显示「未测」）
FLEX_SCORING = False

# ---------------------------------------------------------------- 质量分级
QUALITY_RULES = {
    "A": {"max_hidden": 0, "max_gap_ms": 1000, "min_valid_ratio": 0.90},
    "B": {"max_hidden": 0, "max_gap_ms": 2000, "min_valid_ratio": 0.70},
    "C": {},  # 其它一律 C
}
GAP_ABORT_MS = 1000          # 切走页面超过此值 → 当前 block 作废
RESUME_WINDOW_MS = 30000     # 中断后 30 秒内可续跑

# ---------------------------------------------------------------- 计时
FRAME_BUDGET_MS = 16.7       # 60Hz 单帧
FRAME_P95_BUDGET_MS = 4.0
TASK_START_BUDGET_MS = 800

# ---------------------------------------------------------------- 性能门禁
PERF_GATES = {
    "js_gzip_kb": 80,
    "first_screen_kb": 120,
    "route_chunk_kb": 300,
    "lcp_ms": 2500,
    "task_start_ms": 800,
    "frame_p95_ms": 4.0,
}
VISUAL_GATES = {"mae_max": 3.0, "ssim_min": 0.97}
A11Y_GATES = {"contrast_min": 4.5, "touch_min_px": 44}

# ---------------------------------------------------------------- 设计系统
TYPE_SCALE = {"d1": 176, "d2": 96, "h1": 44, "h2": 26, "b": 17, "c": 15}
TYPE_SCALE_MAX_LEVELS = 6
MIN_BODY_PX = 15             # CJK 正文地板
MAX_TRACKING_EM = 0.04

COLORS = {
    "paper_1": "#F6F2E9",
    "paper_2": "#EFE9DC",
    "paper_3": "#E4DDCD",
    "paper_4": "#D6CEBC",
    "ink_1": "#171512",
    "ink_2": "#2E2A24",
    "ink_3": "#4A443B",
    "ink_4": "#6B6357",
    "ink_5": "#8E8474",
    "text_1": "#F6EEE0",
    "text_2": "#C4B9A8",
    "text_3": "#B5A78F",
    "vermilion": "#B0491D",
    "amber": "#FF8F5A",
    "lime": "#B7C46A",
    "teal": "#2E7A6F",
    "moss": "#3F6550",
    "board": "#0E0D0C",
    "shelf": "#1D1A16",
}
RADIUS = [0, 2, 3]
DEPTH_LAYERS = ["photo", "grade", "shaft", "haze", "glass", "type", "grain"]

# 动效
MOTION = {
    "route_ms": 160,
    "route_rise_px": 8,
    "training_ms": 0,          # 训练路由零转场（反成瘾红线）
    "menu_open_ms": 160,
    "menu_close_delay_ms": 1000,
    "menu_offset_px": 8,
    "reveal_rise_px": 12,
    "reveal_ms": 480,
    "reveal_stagger_ms": 40,
    "tilt_axis_deg": 2.4,
    "tilt_compose_deg": 3.2,
    "tilt_perspective_px": 1100,
    "tilt_return_k": 140,
    "tilt_return_c": 21,
    "magnet_radius_px": 64,
    "magnet_max_px": 5,
    "magnet_return_ms": 340,
    "spot_pool_px": 360,
    "spot_core": 0.22,
    "max_active_pointer_objects": 4,
}
CURSOR = {
    "dot_px": 4,
    "dot_opacity": 1.0,
    "ring_px": 26,
    "ring_border_px": 1.25,
    "ring_opacity": 0.52,
    "ring_tau_ms": 85,
    "hot_ring_px": 38,
    "hot_ring_border_px": 1.5,
    "hot_ring_opacity": 0.72,
    "hot_fill": 0.035,
    "press_dot_px": 3,
    "press_ring_px": 34,
    "press_ring_opacity": 0.82,
    "press_down_ms": 80,
    "press_up_ms": 160,
    "fade_in_ms": 120,
    "fade_out_ms": 120,
    "ring_wide_px": 30,       # >=1920
    "ring_mid_px": 24,        # 1024-1439
}
# 一票否决：这些选择器命中的区域零动效
MOTION_VETO_SELECTORS = [
    '[data-mode="training"]',
    "#/assess",
    "#/train",
    "#/train/*",
    "@media print",
    "(hover:none)",
]

# ---------------------------------------------------------------- 反成瘾
TRAINING_MAX_FEEDBACK_EVENTS = 0   # 训练流正反馈事件上限（自动断言用）
FORBIDDEN_WORDS = [
    "关卡", "等级", "经验值", "成就", "解锁", "概率", "保底",
    "连续天数", "打卡", "变聪明", "提升智商",
]
CLAIM_BLOCKED = 0

# ---------------------------------------------------------------- AI
AI_ROLES = ("explainer", "coach", "refuser")
AI_MAX_SENTENCES = 3
AI_FAILURE_RATE_MAX = 0.01
AI_TIMEOUT_MS = 20000

# ---------------------------------------------------------------- 路由
ROUTES = [
    ("/", "落地页"),
    ("/today", "今天"),
    ("/assess", "测量"),
    ("/result/:id", "结算"),
    ("/train", "训练台"),
    ("/train/nback", "工作记忆训练"),
    ("/train/flanker", "注意控制训练"),
    ("/train/switch", "换挡训练"),
    ("/trend", "趋势"),
    ("/evidence", "依据"),
    ("/evidence/:code", "依据详情"),
    ("/ai", "解读"),
    ("/cover", "封面"),
    ("/m", "手机版"),
]
TRAINING_ROUTES = ("/assess", "/train", "/train/nback", "/train/flanker", "/train/switch")
