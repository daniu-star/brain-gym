# -*- coding: utf-8 -*-
"""L1 金标准：判分公式必须逐位对得上，任何改动都要在这里先改期望值。

跑法：python -m pytest tests -q   （在 D:\健脑 下）
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages"))

import core.constants as C          # noqa: E402
import core.prng as P               # noqa: E402
import core.scoring as S            # noqa: E402


# --------------------------------------------------------------------- 基础数学
def test_norm_ppf_matches_known_quantiles() -> None:
    for p, z in ((0.975, 1.959964), (0.95, 1.644854), (0.10, -1.281552),
                 (0.025, -1.959964), (0.5, 0.0)):
        assert S._norm_ppf(p) == pytest.approx(z, abs=2e-4), p


def test_d_prime_matches_manual_formula() -> None:
    # 12 靶中 9 中、36 非靶中 5 误报 → log-linear 校正后 d'
    hits, tgt, fa, non = 9, 12, 5, 36
    h = (hits + 0.5) / (tgt + 1)
    f = (fa + 0.5) / (non + 1)
    expect = S._norm_ppf(h) - S._norm_ppf(f)
    assert S.d_prime(hits, tgt, fa, non) == pytest.approx(expect, abs=1e-9)


def test_d_prime_is_finite_on_extremes() -> None:
    # 全对 / 全错都不能炸成 inf（log-linear 校正的意义）
    for args in ((48, 48, 0, 96), (0, 48, 96, 96), (0, 0, 0, 0)):
        v = S.d_prime(*args)
        assert math.isfinite(v), args


def test_index_rounds_and_clamps() -> None:
    assert S.index_from_dp(0.0) == 52
    assert S.index_from_dp(1.71) == 70          # 52 + 10.7*1.71 = 70.3
    assert S.index_from_dp(10.0) == 100         # 上钳
    assert S.index_from_dp(-10.0) == 0          # 下钳
    for v in (-3, -1, 0, 1, 3):
        assert 0 <= S.index_from_dp(v) <= 100


def test_speed_dim_floor_and_slope() -> None:
    assert S.speed_dim(250) == 100
    assert S.speed_dim(100) == 100              # 低于地板按地板算
    assert S.speed_dim(700) == 50               # 100 - (700-250)/9 = 50
    assert S.speed_dim(5000) == 0               # 下钳


# --------------------------------------------------------------------- 状态词
@pytest.mark.parametrize("index,word", [(100, "透"), (76, "透"), (75, "偏涩"),
                                        (66, "偏涩"), (65, "发闷"), (56, "发闷"),
                                        (55, "糊"), (0, "糊")])
def test_status_word_boundaries(index: int, word: str) -> None:
    assert S.status_word(index) == word


def test_status_words_are_the_four_only() -> None:
    assert {w for _, w in C.STATUS_RULES} == {"透", "偏涩", "发闷", "糊"}


# --------------------------------------------------------------------- 质量分级
def _st(**kw):
    base = dict(hits=12, misses=0, false_alarms=0, correct_rejections=36)
    base.update(kw)
    trials = ([S.Trial(i, True, True, 600.0, True) for i in range(base["hits"])]
              + [S.Trial(100 + i, True, False, None, False) for i in range(base["misses"])]
              + [S.Trial(200 + i, False, True, 600.0, False) for i in range(base["false_alarms"])]
              + [S.Trial(300 + i, False, False, None, True)
                 for i in range(base["correct_rejections"])])
    return S.block_stats(trials)


def test_quality_clean_is_A() -> None:
    assert S.quality(_st(), 1.0, aborted=False) == "A"


def test_quality_hidden_is_C() -> None:
    st = _st()
    st.hidden = 1
    assert S.quality(st, 1.0) == "C"


def test_quality_long_gap_is_C_and_short_gap_is_B() -> None:
    st = _st()
    st.max_gap_ms = 2500.0                      # > B 上限 2000 → C
    assert S.quality(st, 1.0) == "C"
    st.max_gap_ms = 1500.0                      # > A 上限 1000 → B
    assert S.quality(st, 1.0) == "B"


def test_quality_low_valid_ratio_is_C() -> None:
    assert S.quality(_st(), 0.5) == "C"


def test_aborted_is_always_C() -> None:
    assert S.quality(_st(), 1.0, aborted=True) == "C"


def test_block_stats_counts() -> None:
    st = _st(hits=10, misses=2, false_alarms=3, correct_rejections=33)
    assert (st.hits, st.misses, st.false_alarms, st.correct_rejections) == (10, 2, 3, 33)
    assert st.targets == 12 and st.non_targets == 36
    assert st.acc == pytest.approx(43 / 48)
    assert st.fa_rate == pytest.approx(3 / 36)


# --------------------------------------------------------------------- 结算
def test_settle_shape_and_dims() -> None:
    out = S.settle(_st())
    assert 0 <= out.index <= 100
    assert isinstance(out.dp, float)
    assert out.status == S.status_word(out.index)
    assert out.quality == "A"
    assert set(out.dims) == {"wm", "ac", "spd", "flex", "mem"}
    assert 0 <= out.dims["wm"] <= 100 and 0 <= out.dims["ac"] <= 100


def test_settle_flex_stays_none_until_switching_has_norms() -> None:
    # 换挡代价已经能量出来，但常模没定，所以维度必须是「未测」而不是凑一个数
    out = S.settle(_st(), switch_cost_ms=180.0)
    assert out.dims["flex"] is None
    assert S.dim_word("flex", out.dims["flex"]) == "未测"


def test_settle_mem_is_unmeasured() -> None:
    assert S.settle(_st()).dims["mem"] is None


# --------------------------------------------------------------------- 趋势
def test_trend_first_point() -> None:
    got = S.trend_state([], 60)
    assert got["delta"] is None and got["verdict"] == "first"


def test_trend_within_mdc_is_flat() -> None:
    got = S.trend_state([60, 62], 64)           # 差 2 < MDC 4.4
    assert got["verdict"] == "flat" and got["run"] == 0


def test_trend_confirms_after_three_same_direction() -> None:
    prev = [40, 46, 52]                          # 46-40=6>MDC, 52-46=6>MDC
    got = S.trend_state(prev, 58)                # 58-52=6>MDC → 连续 3 次
    assert got["verdict"] == "up"
    assert got["run"] == 3 and got["confirmed"] is True


def test_trend_not_confirmed_on_two() -> None:
    got = S.trend_state([40, 46], 52)
    assert got["run"] == 2 and got.get("confirmed") is not True


def test_valid_day_rule() -> None:
    assert S.is_valid_day(200, "A") is True
    assert S.is_valid_day(100, "A") is False     # 不足 3 分钟
    assert S.is_valid_day(200, "C") is False     # 质量 C 不算有效天


# --------------------------------------------------------------------- 序列
def test_sequence_is_deterministic_for_same_seed() -> None:
    a, ha = P.build_sequence("nback", 123456789, blocks=3, trials_per_block=48)
    b, hb = P.build_sequence("nback", 123456789, blocks=3, trials_per_block=48)
    assert a == b and ha == hb


def test_sequence_differs_across_seeds() -> None:
    _, h1 = P.build_sequence("nback", 1, blocks=1, trials_per_block=12)
    _, h2 = P.build_sequence("nback", 2, blocks=1, trials_per_block=12)
    assert h1 != h2


def test_nback_target_rate_is_near_design_value() -> None:
    seq, _ = P.build_sequence("nback", 42, blocks=1, trials_per_block=480)
    trials = [t for blk in seq for t in blk["trials"]]
    rate = sum(1 for t in trials if t["is_target"]) / len(trials)
    assert 0.30 <= rate <= 0.50, rate


def test_nback_has_no_target_before_history_is_available() -> None:
    seq, _ = P.build_sequence("nback", 7, blocks=1, trials_per_block=12)
    first = seq[0]["trials"][0]
    assert first["is_target"] is False


def test_switch_has_both_rules() -> None:
    seq, _ = P.build_sequence("switch", 99, blocks=1, trials_per_block=64)
    rules = {t["rule"] for blk in seq for t in blk["trials"]}
    assert rules == {"color", "shape"}


def test_seed_is_63_bit_for_sqlite() -> None:
    # 回归：无符号 64 位 seed 在 SQLite 里会 OverflowError
    seed = P.derive_seed("s", "u", "sess", "nback")
    assert 0 <= (seed & 0x7FFF_FFFF_FFFF_FFFF) < 2 ** 63