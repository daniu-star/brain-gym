// 回神 Resnap —— 判分（与 packages/core/scoring.py 逐位一致）
// 由 packages/core/tests/test_parity.py 用 fixtures 交叉校验。

import * as C from './constants.js';

export const clamp = (v, lo = C.INDEX_MIN, hi = C.INDEX_MAX) => Math.max(lo, Math.min(hi, v));

/** 标准正态分位函数（Acklam 近似）。 */
export function normPpf(p) {
  if (p <= 0) return -8;
  if (p >= 1) return 8;
  const a = [-3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2,
    1.38357751867269e2, -3.066479806614716e1, 2.506628277459239];
  const b = [-5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2,
    6.680131188771172e1, -1.328068155288572e1];
  const c = [-7.784894002430293e-3, -3.223964580411365e-1, -2.400758277161838,
    -2.549732539343734, 4.374664141464968, 2.938163982698783];
  const d = [7.784695709041462e-3, 3.224671290700398e-1, 2.445134137142996,
    3.754408661907416];
  const plow = 0.02425;
  const phigh = 1 - plow;
  if (p < plow) {
    const q = Math.sqrt(-2 * Math.log(p));
    return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
      ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
  }
  if (p > phigh) {
    const q = Math.sqrt(-2 * Math.log(1 - p));
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
      ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
  }
  const q = p - 0.5;
  const r = q * q;
  return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q /
    (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
}

export function dPrime(hits, targets, falseAlarms, nonTargets) {
  const h = (hits + 0.5) / (targets + 1);
  const fa = (falseAlarms + 0.5) / (nonTargets + 1);
  return normPpf(h) - normPpf(fa);
}

export const indexFromDp = (dp) => Math.round(clamp(C.DP_CENTER + C.DP_SCALE * dp));

export const speedDim = (medRt) => Math.round(clamp(100 - (medRt - C.RT_FLOOR_MS) / C.RT_SLOPE));

export function flexDim(switchCost) {
  if (!C.FLEX_SCORING || switchCost == null) return null;
  return Math.round(clamp(100 - Math.max(0, switchCost) / 10 * 4));
}

export function median(xs) {
  if (!xs.length) return 0;
  const s = [...xs].sort((x, y) => x - y);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/** trials: [{isTarget, response:boolean|null, rtMs:number|null}] */
export function blockStats(trials) {
  const st = { hits: 0, misses: 0, falseAlarms: 0, correctRejections: 0, rts: [] };
  for (const t of trials) {
    if (t.isTarget) {
      if (t.response) {
        st.hits += 1;
        if (t.rtMs != null) st.rts.push(t.rtMs);
      } else st.misses += 1;
    } else if (t.response) st.falseAlarms += 1;
    else st.correctRejections += 1;
  }
  const targets = st.hits + st.misses;
  const nonTargets = st.falseAlarms + st.correctRejections;
  const total = targets + nonTargets;
  return {
    ...st, targets, nonTargets,
    acc: total ? (st.hits + st.correctRejections) / total : 0,
    faRate: nonTargets ? st.falseAlarms / nonTargets : 0,
    medRt: median(st.rts),
  };
}

export function quality(st, validRatio, { hidden = 0, maxGapMs = 0, aborted = false } = {}) {
  if (aborted || hidden > 0) return 'C';
  if (maxGapMs > C.QUALITY_RULES.B.max_gap_ms) return 'C';
  if (validRatio < C.QUALITY_RULES.B.min_valid_ratio) return 'C';
  if (maxGapMs > C.QUALITY_RULES.A.max_gap_ms || validRatio < C.QUALITY_RULES.A.min_valid_ratio) return 'B';
  return 'A';
}

export const isValidDay = (seconds, q) => seconds >= C.VALID_DAY_SECONDS && q !== C.VALID_DAY_MIN_QUALITY;

export function statusWord(index) {
  for (const [lo, word] of C.STATUS_RULES) if (index >= lo) return word;
  return C.STATUS_RULES[C.STATUS_RULES.length - 1][1];
}

export function dimWord(score) {
  if (score == null) return '未测';
  if (score >= 76) return '好';
  if (score >= 66) return '中';
  return '偏弱';
}

export function settle(st, { validRatio = 1, aborted = false, switchCostMs = null, hidden = 0, maxGapMs = 0 } = {}) {
  const dp = dPrime(st.hits, st.targets, st.falseAlarms, st.nonTargets);
  const index = indexFromDp(dp);
  const dims = {
    wm: Math.round(clamp(st.acc * 100)),
    ac: Math.round(clamp(100 - st.faRate * 100)),
    spd: st.rts.length ? speedDim(st.medRt) : null,
    flex: flexDim(switchCostMs),
    mem: null,
  };
  return {
    index, dp: Math.round(dp * 1e4) / 1e4, status: statusWord(index),
    dims, quality: quality(st, validRatio, { hidden, maxGapMs, aborted }),
    calcVer: C.CALC_VERSION,
  };
}

export function trendState(prev, cur) {
  if (!prev.length) return { delta: null, verdict: 'first', run: 0 };
  const delta = cur - prev[prev.length - 1];
  if (Math.abs(delta) <= C.MDC) return { delta, verdict: 'flat', run: 0 };
  const dir = Math.sign(delta);
  let run = 1;
  for (let i = prev.length - 1; i > 0; i -= 1) {
    if ((prev[i] - prev[i - 1]) * dir > C.MDC) run += 1;
    else break;
  }
  return { delta, verdict: dir > 0 ? 'up' : 'down', run, confirmed: run >= C.TREND_RUN };
}
