// 回神 Resnap —— n-back 测量运行时
// 规格（packages/core/constants.py 的 NBACK）：3 段 × 48 试次，N=2，靶率 .40，
// 刺激 500ms，ISI 1900ms，Space 作答。训练/测量屏**零动效**：只有刺激出现与消失。
//
// 三条硬约束：
// 1. RT 用 `performance.now()` 与 rAF 回调时间戳，不用 Date.now()（会有 ±16.7ms 抖动）。
// 2. 一次作答只记一次：keydown 后立刻置 responded，直到下一试次才复位。
// 3. 试次以 8 条为一批提交；页面隐藏（hidden）与长间隔（>1000ms）都要上报，质量分级靠它。

export const NBACK_SPEC = Object.freeze({
  stimulusMs: 500,
  isiMs: 1900,
  targetRate: 0.4,
  n: 2,
  key: 'Space',
});

const now = () => (globalThis.performance?.now?.() ?? Date.now());

/**
 * @param {object} deps
 * @param {Array}  deps.sequence  服务端下发的 [{block_index, trials:[…]}]
 * @param {(s:object)=>void} deps.onStimulus  渲染刺激（传 null 表示清屏）
 * @param {(p:object)=>void} deps.onProgress  {block, trial, total, targets}
 * @param {(rows:Array)=>Promise<void>} deps.onBatch 每 8 条提交一次
 * @param {()=>void} deps.onDone
 */
export function createNbackRun({ sequence, onStimulus, onProgress, onBatch, onDone, onError, onBlockBreak }) {
  const blocks = sequence.map((b) => ({ blockIndex: b.block_index, trials: b.trials }));
  const total = blocks.reduce((n, b) => n + b.trials.length, 0);

  let bi = 0;
  let ti = -1;
  let currentTrial = null;
  let started = 0;
  let responded = false;
  let rtThisTrial = null;
  let buffer = [];
  let timer = null;
  let rafId = null;
  let done = false;
  let hiddenCount = 0;
  let lastTick = 0;
  let maxGap = 0;
  const rows = [];
  const inFlight = new Set();

  const triggerResponse = () => {
    if (done || responded || !currentTrial) return;
    responded = true;
    rtThisTrial = now() - started;
  };

  const onKey = (e) => {
    if (e.code !== 'Space' && e.key !== ' ') return;
    e.preventDefault();
    triggerResponse();
  };

  const onVisibility = () => {
    if (document.hidden) hiddenCount += 1;
  };

  function flush() {
    if (!buffer.length) return Promise.resolve();
    const batch = buffer;
    buffer = [];
    const p = Promise.resolve()
      .then(() => onBatch(batch))
      .catch((err) => { onError?.(err); })
      .finally(() => { inFlight.delete(p); });
    inFlight.add(p);
    return p;
  }

  function commitCurrent() {
    if (!currentTrial) return;
    const tr = currentTrial;
    const blkIdx = blocks[bi]?.blockIndex ?? bi;
    const gap = lastTick ? Math.max(0, now() - lastTick - NBACK_SPEC.isiMs) : 0;
    lastTick = now();
    maxGap = Math.max(maxGap, gap);
    const row = {
      block_index: blkIdx,
      trial_index: tr.trial_index,
      is_target: Boolean(tr.is_target),
      response: Boolean(responded),
      rt_ms: rtThisTrial === null ? null : Math.round(rtThisTrial * 10) / 10,
      gap_ms: Math.round(gap * 10) / 10,
      hidden: hiddenCount > 0 || document.hidden,
    };
    hiddenCount = 0;
    rows.push(row);
    buffer.push(row);
    currentTrial = null;
    if (buffer.length >= 8) flush();
  }

  function next() {
    if (done) return;
    commitCurrent();
    ti += 1;
    const prevBi = bi;
    while (bi < blocks.length && ti >= blocks[bi].trials.length) {
      ti = 0;
      bi += 1;
    }
    if (bi >= blocks.length) {
      finish();
      return;
    }
    if (bi > prevBi && typeof onBlockBreak === 'function') {
      flush();
      lastTick = 0;
      onStimulus(null);
      let resumed = false;
      onBlockBreak({
        completedBlock: prevBi + 1,
        totalBlocks: blocks.length,
        resume: () => {
          if (resumed || done) return;
          resumed = true;
          ti -= 1;
          next();
        },
      });
      return;
    }
    const tr = blocks[bi].trials[ti];
    currentTrial = tr;
    responded = false;
    rtThisTrial = null;
    onProgress({
      block: blocks[bi].blockIndex,
      trial: tr.trial_index,
      total,
      blockTrials: blocks[bi].trials.length,
    });
    const present = (ts) => {
      if (done) return;
      started = typeof ts === 'number' ? ts : now();
      onStimulus({ shape: tr.stim, block: blocks[bi].blockIndex });
      timer = setTimeout(() => {
        if (done) return;
        onStimulus(null);
        timer = setTimeout(next, Math.max(0, NBACK_SPEC.isiMs - NBACK_SPEC.stimulusMs));
      }, NBACK_SPEC.stimulusMs);
    };
    if (typeof requestAnimationFrame === 'function') {
      rafId = requestAnimationFrame(present);
    } else {
      present(now());
    }
  }

  async function finish() {
    done = true;
    clearTimeout(timer);
    if (rafId != null && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(rafId);
    onStimulus(null);
    window.removeEventListener('keydown', onKey);
    document.removeEventListener('visibilitychange', onVisibility);
    flush();
    await Promise.all([...inFlight]);
    onDone({ rows, total, maxGap });
  }

  return {
    start() {
      window.addEventListener('keydown', onKey);
      document.addEventListener('visibilitychange', onVisibility);
      next();
    },
    triggerResponse,
    stop() {
      done = true;
      clearTimeout(timer);
      if (rafId != null && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(rafId);
      onStimulus(null);
      window.removeEventListener('keydown', onKey);
      document.removeEventListener('visibilitychange', onVisibility);
      return rows;
    },
    get rows() { return rows; },
    get pending() { return []; },
  };
}