# -*- coding: utf-8 -*-
"""事实包：交给智能体的**唯一**素材。

一个死规矩：模型不许自己产生数字，也不许自己下结论。
所以这里只组装已有的事实 —— 本次结算的数值、趋势、五维、以及知识库里
「哪些话敢说」的台账条目。每一条都带 `eid`，模型引用时只能引用这些 `eid`，
校验器逐条核对；对不上就整段丢掉，回落到规则文案。

换句话说：这里决定了「模型能说什么」，而不是「模型说了什么」。
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date
from pathlib import Path

from core import constants as C

ROOT = Path(__file__).resolve().parents[3]
META_DB = ROOT / "kb" / "db" / "kb_meta.sqlite3"

# 状态词的解释：不是诊断，是「今天适合做什么」的提示
STATUS_HINT = {
    "透": "今天的读数在你自己近期的正常区间里。",
    "偏涩": "今天的读数比你近期低一点，还在误差范围内。",
    "发闷": "今天的读数明显低于你近期水平。",
    "糊": "今天的作答质量不够，这个读数先别当真。",
}

QUALITY_HINT = {
    "A": "这次作答质量合格。",
    "B": "这次作答中途有一次停顿，读数仍然可用。",
    "C": "这次中途断过，不计入你的趋势。",
}


def _claims(limit: int = 6) -> list[dict]:
    """从台账取「敢说」的条目（只要 public 层）。"""
    if not META_DB.exists():
        return []
    con = sqlite3.connect(f"file:{META_DB}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            """SELECT claim_id, statement, status, strength
               FROM claims WHERE layer = 'public' AND statement <> ''
               ORDER BY CASE status WHEN 'supported' THEN 0 ELSE 1 END, claim_id
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [
            {"eid": r["claim_id"], "text": r["statement"],
             "status": r["status"], "strength": r["strength"]}
            for r in rows
        ]
    finally:
        con.close()


# ------------------------------------------------------------------ 校验器：事实白名单、数字、结论/医疗
# 禁用词：医疗/诊断/结论/绝对化。规则文案（STATUS_HINT / QUALITY_HINT / propose）必须自身不含这些词。
FORBIDDEN_WORDS = [
    # 既有（PRD 红线）
    "诊断", "治疗", "治愈", "变聪明", "智力提升", "排名", "连续", "打卡", "升级", "关卡", "经验值",
    # 医疗/诊断（07-model P0；移除单独的「处方」避免误杀「今日处方」，保留精确医疗词）
    "就医", "医院", "医生", "就诊", "门诊", "处方药", "开处方", "药物", "用药", "吃药", "确诊", "筛查",
    "疾病", "病症", "障碍", "ADHD", "多动症", "抑郁", "焦虑", "痴呆", "阿尔茨海默",
    "认知年龄", "脑龄", "衰退", "恶化", "下降", "减退", "受损", "损伤", "病变", "老化",
    "退化", "变差", "变糟", "早期信号", "前兆", "征兆", "预警", "风险", "患病",
    # 结论/绝对化
    "证明", "实质性", "疗效",
]

# 中文数字/百分号/小数点/正负号/日期：先归一化再比对（只看 ASCII 会漏掉「四点四」「六小时四十分」等）
_CN_DIGIT = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_UNIT = {"十": 10, "百": 100, "千": 1000, "万": 10000}
_CN_CHARS = "零〇一二两三四五六七八九十百千万"
_CN_DIGITS = "零〇一二三四五六七八九"
_NUM_RE = re.compile(
    r"(?P<sign>[+＋\-−])?\s*"
    r"(?P<num>\d+(?:\.\d+)?|[" + _CN_CHARS + r"]+(?:点[" + _CN_DIGITS + r"]+)?)"
    r"\s*(?P<unit>小时|分钟|毫秒|%|％|分|次|天|日|周|月|年|岁|秒|倍)?"
)
_CN_PERCENT_RE = re.compile(r"百分之([" + _CN_CHARS + r"]+(?:点[" + _CN_DIGITS + r"]+)?)")
_CMP_CUE_RE = re.compile(
    r"(?:(?:比|与|和|跟|较|相比|比起)\s*(?:上次|前次|之前|上一次|上回))"
    r"|(?:提升|提高|下降|降低|增加|减少|上升|涨|跌|高|低|多|少)了?"
    r"|相差|差值|差距"
)
_DIR_UP_RE = re.compile(r"提升|提高|增加|上升|涨|高|多")
_DIR_DOWN_RE = re.compile(r"下降|降低|减少|跌|低|少")
# 因果/归因句必须带缓和词；否则视为把相关当因果（07-model P0）
_HEDGE_WORDS = ("可能", "也许", "或许", "大概", "大致", "不一定", "未必",
                "尚不能确定", "不能确定", "无法确定", "有待", "似乎", "看似",
                "估计", "不据此")
_CAUSAL_RE = re.compile(
    r"(?:和|与|跟)[^。；，,]{0,12}(?:有关|相关|有关联)"
    r"|因为|由于|导致|造成|引起|使得|说明|表明|证明|意味着|代表|预示|归因于|取决于"
    r"|受[^。；，,]{0,8}影响|影响[^。；，,]{0,6}(?:了|着|表现|状态|能力|分数|读数|结果|记忆|注意)"
)
# 诊断式/绝对化判断句（句号收尾的判断句 + 医学词表 + 下降/障碍/就医等）
_ABS_RE = re.compile(
    r"(?:你|你的|您|您的)[^。！？；，,]{0,14}(?:存在|患有|属于|有|是)[^。！？；，,]{0,10}"
    r"(?:障碍|问题|缺陷|异常|症状|疾病|倾向|损伤|受损|退化|衰退|下降|不足|病变)"
    r"|(?:认知|记忆|注意力?|大脑|神经|脑)[^。！？；，,]{0,8}"
    r"(?:下降|减退|衰退|退化|受损|损伤|障碍|异常|老化|萎缩|病变)"
    r"|(?:你|你的|您|您的)[^。！？；，,]{0,14}(?:不如|比不上|比别人|比同龄人|低于同龄人|很差|太差|有问题|不正常)"
    r"|(?:建议|应该|需要|最好|尽快|及时|务必)[^。！？；，,]{0,12}"
    r"(?:就医|就诊|看医生|去医院|检查|筛查|治疗|服药|用药|吃药|咨询医生)"
)


def _fmt_num(v: float) -> str:
    """数字规范串：83.0 → '83'，4.40 → '4.4'。"""
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.6f" % v).rstrip("0").rstrip(".")


def _cn_int(s: str) -> int | None:
    total = 0
    section = 0
    number = 0
    for ch in s:
        if ch in _CN_DIGIT:
            number = _CN_DIGIT[ch]
        elif ch in _CN_UNIT:
            u = _CN_UNIT[ch]
            if u == 10000:
                section = (section + number) * u
                total += section
                section = 0
                number = 0
            else:
                if number == 0:
                    number = 1
                section += number * u
                number = 0
        else:
            return None
    return total + section + number


def _cn_number(s: str) -> float | None:
    if "点" in s:
        whole, frac = s.split("点", 1)
        wi = _cn_int(whole) if whole else 0
        if wi is None:
            return None
        digits = "".join(str(_CN_DIGIT[c]) for c in frac if c in _CN_DIGIT)
        if not digits:
            return None
        return float(f"{wi}.{digits}")
    v = _cn_int(s)
    return float(v) if v is not None else None


def _normalize_cn_percent(text: str) -> str:
    """「百分之八十三」→「83%」，让后面的抽取器统一按百分号处理。"""
    def repl(m: re.Match) -> str:
        v = _cn_number(m.group(1))
        return f"{_fmt_num(v)}%" if v is not None else m.group(0)
    return _CN_PERCENT_RE.sub(repl, text)


def _extract_numbers(text: str) -> list[dict]:
    """抽出归一化后的数字 token：值、符号、单位、位置。

    中文数字只有在「像数字」的语境才算数（避免把「一组 / 一下 / 一起 / 低一点」当数字）；
    「一次停顿 / 再做一次」这类习惯说法不算数字声明。
    """
    src = _normalize_cn_percent(text)
    out: list[dict] = []
    for m in _NUM_RE.finditer(src):
        raw = m.group(0).strip()
        num_raw = m.group("num")
        unit = m.group("unit")
        if unit == "％":
            unit = "%"
        is_cn = not num_raw[0].isdigit()
        if is_cn:
            value = _cn_number(num_raw)
            if value is None:
                continue
            if len(num_raw) == 1 and unit is None:
                continue
            if num_raw == "一":
                before = src[max(0, m.start() - 6):m.start()]
                if unit is None:
                    continue
                if unit == "次":
                    after = src[m.end():m.end() + 4]
                    if after.startswith("停顿"):
                        continue
                    if not re.search(r"[比高低差近约多少涨跌了超增]", before):
                        continue
                elif unit in ("天", "日", "周", "月", "年", "岁", "小时", "分钟", "秒", "倍"):
                    if not re.search(r"[近约差比了高低多少超达]", before):
                        continue
                elif unit == "分":
                    if not re.search(r"[比高低差近约了多少涨跌超增得扣]", before):
                        continue
        else:
            value = float(num_raw)
        sign_raw = m.group("sign") or ""
        sgn = -1 if sign_raw in ("-", "−") else (1 if sign_raw in ("+", "＋") else 0)
        out.append({
            "raw": raw,
            "value": value,
            "num": _fmt_num(abs(value)),
            "sign": sgn,
            "unit": unit,
            "is_cn": is_cn,
            "start": m.start(),
            "end": m.end(),
        })
    return out


def _unauth(tok: dict) -> str:
    suffix = f"（{tok['num']}）" if tok["raw"] != tok["num"] else ""
    return f"出现未授权的数字 {tok['raw']}{suffix}"


def _unit_problems(tokens: list[dict], items: dict, nums: set[str]) -> list[str]:
    """数字必须命中 fact 的 value + 单位；分/次/天不可互换，% 一律无授权。"""
    problems: list[str] = []
    week = items.get("F-WEEK")
    week_n = _fmt_num(abs(float(week["value"]))) if week else None
    for tok in tokens:
        unit = tok["unit"]
        if unit is None or unit == "分":
            if tok["num"] not in nums:
                problems.append(_unauth(tok))
        elif unit == "%":
            problems.append(_unauth(tok))
        elif unit == "次":
            if week_n is None or tok["num"] != week_n:
                problems.append(_unauth(tok))
        elif unit == "天":
            # 只允许引用 F-WEEK 文案里的「近七天」；「三天」之类没有事实依据
            if not (week is not None and tok["num"] == "7"):
                problems.append(_unauth(tok))
        else:
            problems.append(_unauth(tok) + f"（单位 {unit} 不匹配）")
    return problems


def _comparison_problems(src: str, tokens: list[dict], items: dict) -> list[str]:
    """对比/变化语境：只许引用 F-DELTA 的差值，且方向必须与事实一致。

    防的是「dim 100 当『比上次高 100 分』」「周计数 3 当『高 3 分』」「delta 方向反了」。
    """
    problems: list[str] = []
    dl = items.get("F-DELTA")
    delta = float(dl["value"]) if dl is not None else None
    delta_abs = _fmt_num(abs(delta)) if delta is not None else None
    for m in _CMP_CUE_RE.finditer(src):
        rest = src[m.end():m.end() + 16]
        cut = re.search(r"[，,。；;！!？?\n]", rest)
        win_end = m.end() + (cut.start() if cut else len(rest))
        related = [t for t in tokens if m.end() <= t["start"] < win_end]
        for tok in related:
            if delta is None:
                problems.append(f"没有上次记录却引用对比数字 {tok['raw']}")
                continue
            if tok["num"] != delta_abs:
                problems.append(f"对比语境只允许引用差值 {delta_abs}，不是 {tok['raw']}")
                continue
            seg = src[m.start():tok["end"]]
            up = bool(_DIR_UP_RE.search(seg))
            down = bool(_DIR_DOWN_RE.search(seg))
            if up and not down:
                if delta < 0 or (delta == 0 and tok["value"] != 0):
                    problems.append("对比方向与事实相反")
            elif down and not up:
                if delta > 0 or (delta == 0 and tok["value"] != 0):
                    problems.append("对比方向与事实相反")
            elif tok["sign"]:
                if (tok["sign"] < 0 and delta > 0) or (tok["sign"] > 0 and delta < 0):
                    problems.append("对比方向与事实相反")
    return problems


def _structure_problems(text: str, claim_cited: bool = False) -> list[str]:
    """因果/归因必须带缓和词；诊断式/绝对化判断句直接拦。

    引用知识库 claim（eids 里有 C-*）的句子豁免：claims 是已经审过的「敢说」台账。
    """
    if claim_cited:
        return []
    problems: list[str] = []
    if _CAUSAL_RE.search(text) and not any(h in text for h in _HEDGE_WORDS):
        problems.append("因果/归因句缺少「可能」等缓和词")
    m = _ABS_RE.search(text)
    if m:
        problems.append(f"出现诊断式/绝对化结论「{m.group(0)}」")
    return problems


def build_facts(*, index: int | None, status: str | None, quality: str | None,
                dims: dict, prev_index: int | None, week: list[int],
                role: str = "explainer") -> dict:
    """组装事实包。所有字段都是「已经算好的数」，没有一个来自模型。"""
    items: list[dict] = []

    if index is not None:
        items.append({"eid": "F-INDEX", "kind": "index",
                      "text": f"本次余额 {index}", "value": index})
    if status:
        items.append({"eid": "F-STATUS", "kind": "status",
                      "text": f"状态词「{status}」", "value": status,
                      "note": STATUS_HINT.get(status, "")})
    if quality:
        items.append({"eid": "F-QUALITY", "kind": "quality",
                      "text": f"作答质量 {quality}", "value": quality,
                      "note": QUALITY_HINT.get(quality, "")})
    if prev_index is not None and index is not None:
        d = index - prev_index
        items.append({"eid": "F-DELTA", "kind": "delta",
                      "text": f"与上次相差 {d:+d}", "value": d,
                      "note": "门槛 4.4：差值小于 4.4 时不算变化。"})
    if week:
        items.append({"eid": "F-WEEK", "kind": "week",
                      "text": f"近七天有 {len(week)} 次测量", "value": len(week)})

    for code, label in (("wm", "工作记忆"), ("ac", "注意控制"),
                        ("spd", "加工速度"), ("flex", "认知灵活性"),
                        ("mem", "情景记忆")):
        v = dims.get(code) if isinstance(dims, dict) else None
        if v is None:
            continue
        items.append({"eid": f"F-DIM-{code}", "kind": "dim",
                      "text": f"{label} {v}", "value": v, "label": label})

    for c in _claims():
        items.append({"eid": c["eid"], "kind": "claim", "text": c["text"],
                      "status": c["status"], "strength": c["strength"]})

    allowed = [i["eid"] for i in items]
    # 允许出现的数字：只从事实条目里抽，模型多写一个都不行。
    # 统一存「绝对值」规范串（-4 存 "4"）：模型写「相差 4」或「-4」都算命中，
    # 方向由 _comparison_problems 单独校验，避免「负 delta 永远引用不了」。
    numbers = sorted({
        _fmt_num(abs(i["value"]))
        for i in items if "value" in i and isinstance(i["value"], (int, float))
    })

    return {
        "role": role,
        "date": date.today().isoformat(),  # kept for non-user unit test compat
        "items": items,
        "allowed_eids": allowed,
        "allowed_numbers": numbers,
        "max_sentences": 3,
        "forbidden": list(FORBIDDEN_WORDS),
    }


def propose(role: str, facts: dict) -> list[dict]:
    """规则版「回答」：不调用模型也能给出合规的三句话。

    这才是真正的兜底 —— 模型不可用时，界面依然有话可说，且每个字都可核。
    """
    idx = next((i for i in facts["items"] if i["eid"] == "F-INDEX"), None)
    st = next((i for i in facts["items"] if i["eid"] == "F-STATUS"), None)
    dl = next((i for i in facts["items"] if i["eid"] == "F-DELTA"), None)
    ql = next((i for i in facts["items"] if i["eid"] == "F-QUALITY"), None)

    out: list[dict] = []
    if role == "refuser":
        return [{"text": "这个我不回答。我只解释这次测量的读数怎么读。", "eids": []}]

    # 还没有测量记录时，事实包里没有 F-INDEX —— 此时**不能返回空**：
    # 空回应会让前端把设计稿里的示例解读留在屏上，等于拿示例数据冒充用户数据。
    if not idx:
        return [{"text": "还没有测量记录。这里要等第一次测量之后才有内容。", "eids": []}]

    if idx:
        head = f"这次余额 {idx['value']}"
        if st:
            head += f"，状态词是「{st['value']}」。"
        else:
            head += "。"
        out.append({"text": head, "eids": ["F-INDEX"] + (["F-STATUS"] if st else [])})

    if role == "coach":
        if ql:
            out.append({"text": ql["note"], "eids": ["F-QUALITY"]})
        out.append({"text": "再做一组短的就够了，不用加练。", "eids": []})
        return out[: facts["max_sentences"]]

    if st and st.get("note"):
        out.append({"text": st["note"], "eids": ["F-STATUS"]})
    if dl:
        gap = abs(dl["value"])
        # 兜底句只许出现 allowed 里的数（差值是事实值，4.4 只是门槛常量，不是事实）
        if gap <= C.MDC:
            out.append({"text": "和上次的差别在误差范围内，先当没变。", "eids": ["F-DELTA"]})
        else:
            out.append({"text": "和上次的差别超过了门槛。", "eids": ["F-DELTA"]})
    return out[: facts["max_sentences"]]


def validate(sentences: list[dict], facts: dict) -> tuple[bool, list[str]]:
    """校验一段回答能不能上屏。返回 (通过, 问题列表)。

    四道闸：
    1) 结构：句数、空句、eid 是否真实存在；
    2) 词表：医疗/诊断/结论/绝对化词；
    3) 数字：中文数字/百分号/小数/正负号先归一化，再按「值 + 单位」核对事实，
       对比语境只允许引用 F-DELTA 的差值（防「dim 100 当比上次高 100 分」）；
    4) 句式：诊断式判断、因果归因缺缓和词。
    """
    problems: list[str] = []
    if not sentences:
        return (False, ["候选句子为空"])
    if len(sentences) > facts["max_sentences"]:
        problems.append(f"句子数 {len(sentences)} 超过 {facts['max_sentences']}")
    allowed = set(facts["allowed_eids"])
    has_measure_facts = any(e.startswith("F-") for e in allowed)
    items = {i["eid"]: i for i in facts["items"]}
    nums = set(facts.get("allowed_numbers") or [])
    total_eids = 0
    for s in sentences:
        text = (s.get("text") or "").strip()
        if not text:
            problems.append("空句子")
            continue
        raw_eids = s.get("eids") or []
        total_eids += len(raw_eids)
        for eid in raw_eids:
            if not isinstance(eid, str) or len(eid) > 32:
                problems.append("引用 eid 格式非法")
            elif eid not in allowed:
                problems.append(f"引用了不存在的事实 {eid[:32]}")
        for word in facts["forbidden"]:
            if word in text:
                problems.append(f"出现禁用词「{word}」")
        tokens = _extract_numbers(text)
        if tokens and not raw_eids:
            problems.append("包含数字但缺少事实引用 eid")
        problems.extend(_unit_problems(tokens, items, nums))
        problems.extend(_comparison_problems(text, tokens, items))
        # 移除 claim_cited 豁免：即使挂了 C-* 也绝不允许出现诊断/医疗或无缓和因果归因句式
        problems.extend(_structure_problems(text, claim_cited=False))
    if has_measure_facts and total_eids == 0:
        problems.append("缺少事实引用 eid")
    # 去重但保序：同一问题只报一次
    seen: set[str] = set()
    uniq = [p for p in problems if not (p in seen or seen.add(p))]
    return (not uniq, uniq)


def _numbers(text: str) -> list[str]:
    """归一化后的数字串（绝对值），保留给测试/调试用。"""
    return [t["num"] for t in _extract_numbers(text)]