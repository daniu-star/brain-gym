# -*- coding: utf-8 -*-
"""智能体与 A/B 的金标准测试。

这里测的不是「模型聪不聪明」，而是「模型的错话有没有可能上屏」。
所以每条用例都对着一个具体的漏网方式。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from apps.api.app import services_ai as ai  # noqa: E402
import core.abtest as abtest  # via apps/api sys.path  # noqa: E402


@pytest.fixture()
def facts():
    return ai.build_facts(index=83, status="透", quality="A",
                          dims={"wm": 100, "ac": 100, "spd": 71},
                          prev_index=79, week=[83, 80, 79], role="explainer")


def test_facts_carry_no_model_text(facts):
    """事实包只能装「算好的数」，不能夹带任何自然语言结论。"""
    for item in facts["items"]:
        assert "value" in item or item["kind"] == "claim"
        assert not item["text"].endswith("。") or item["kind"] in ("claim", "status", "quality", "delta")


def test_allowed_numbers_only_from_facts(facts):
    # 负 delta 也能引用：白名单存绝对值规范串（-4 与 +4 都写 "4"）
    for n in facts["allowed_numbers"]:
        assert n in {ai._fmt_num(abs(i["value"])) for i in facts["items"]
                     if isinstance(i.get("value"), (int, float))}


def test_validate_accepts_faithful_sentences(facts):
    ok, problems = ai.validate(
        [{"text": "这次余额 83，状态词是「透」。", "eids": ["F-INDEX", "F-STATUS"]}],
        facts)
    assert ok, problems


def test_validate_rejects_invented_number(facts):
    ok, problems = ai.validate(
        [{"text": "这次余额 83，比上次高了 12 分。", "eids": ["F-INDEX"]}], facts)
    assert not ok
    assert any("未授权的数字 12" in p for p in problems)


def test_validate_rejects_forbidden_word(facts):
    ok, problems = ai.validate(
        [{"text": "继续练就能变聪明。", "eids": []}], facts)
    assert not ok
    assert any("禁用词" in p for p in problems)


def test_validate_rejects_unknown_eid(facts):
    ok, problems = ai.validate(
        [{"text": "这次余额 83。", "eids": ["F-HALLUCINATED"]}], facts)
    assert not ok
    assert any("不存在的事实" in p for p in problems)


def test_validate_rejects_too_many_sentences(facts):
    sentences = [{"text": "这次余额 83。", "eids": ["F-INDEX"]}] * 4
    ok, problems = ai.validate(sentences, facts)
    assert not ok
    assert any("句子数" in p for p in problems)


def test_propose_never_mentions_forbidden_words(facts):
    for role in ("explainer", "coach", "refuser"):
        got = ai.propose(role, facts)
        assert 1 <= len(got) <= facts["max_sentences"]
        joined = "".join(s["text"] for s in got)
        for word in facts["forbidden"]:
            assert word not in joined


def test_propose_falls_back_when_no_history():
    """没测过的人也要有话说 —— 而且这句话必须自己就能过校验。

    为什么这条是硬要求：前端先用规则文案上屏、再等模型。如果兜底返回空，
    屏上留下的就是设计稿里那段示例解读（「你今天的余额是 57…」），
    等于拿示例数据冒充用户数据。
    """
    empty = ai.build_facts(index=None, status=None, quality=None, dims={},
                           prev_index=None, week=[], role="explainer")
    for role in ("explainer", "coach"):
        got = ai.propose(role, empty)
        assert got, f"{role} 的兜底不能为空"
        ok, problems = ai.validate(got, empty)
        assert ok, problems
        # 没数据时不能凭空报一个分数
        joined = "".join(s["text"] for s in got)
        assert "余额" not in joined or "—" in joined


def test_delta_uses_mdc_language(facts):
    got = ai.propose("explainer", facts)
    joined = "".join(s["text"] for s in got)
    assert "4.4" not in joined  # 事实包里没有这个数字，就不许出现在句子里


# ------------------------------------------------------------------ A/B


def test_ab_bucket_is_stable():
    a = abtest.assign("user-abc", "copy.cta")
    for _ in range(5):
        assert abtest.assign("user-abc", "copy.cta")["arm"] == a["arm"]


def test_ab_arms_are_balanced():
    counts = {"control": 0, "short": 0}
    for i in range(2000):
        counts[abtest.assign(f"u-{i}", "copy.cta")["arm"]] += 1
    for arm, n in counts.items():
        assert 900 < n < 1100, (arm, n)


def test_ab_paused_sends_everyone_to_control():
    for i in range(50):
        assert abtest.assign(f"u-{i}", "copy.cta", gray_pct=0)["arm"] == "control"


def test_ab_gray_keeps_control_intact():
    """灰度 5% 时，没进灰度的人必须是 control，不能消失。"""
    arms = [abtest.assign(f"u-{i}", "copy.cta", gray_pct=5)["arm"] for i in range(400)]
    assert arms.count("short") < 60
    assert arms.count("control") > 340


def test_ab_analyze_needs_sample():
    out = abtest.analyze("copy.cta", [{"arm": "control", "converted": True}] * 3)
    assert out["enough_sample"] is False
    assert "样本不足" in out["verdict"]


def test_ab_analyze_flags_guardrail():
    rows = ([{"arm": "control", "converted": i % 2 == 0, "invalid": False}
             for i in range(300)] +
            [{"arm": "short", "converted": i % 2 == 0, "invalid": i % 4 == 0}
             for i in range(300)])
    out = abtest.analyze("copy.cta", rows)
    assert out["guardrail_flags"], out
    assert "护栏报警" in out["verdict"]