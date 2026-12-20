// 回神 Resnap —— Flanker 训练运行时
// 规格（packages/core/constants.py 的 FLANKER）：24 试次、刺激 420ms、ITI 420ms、F/J 作答。
// 注意：Flanker **不进任何指标**（不与余额、五维、趋势相关），这里只记录答对与否。
//
// 训练屏零动效：箭头只是出现/消失；答对答错都不给视觉反馈（反成瘾红线）。

const SPEC = Object.freeze({ stimulusMs: 420, itiMs: 420 });

const now = () => (globalThis.performance?.now?.() ?? Date.now());

/**
 * @param {object} deps
 * @param {Array} deps.sequence  服务端下发的扁平试次列表
 * @param {(dirs:number[]|null)=>void} deps.onStimulus  五个箭头的方向（-1 左 / 1 右），null 清屏
 * @param {(p:object)=>void} deps.onProgress
 * @param {(rows:Array)=>Promise<void>} deps.onBatch
 * @param {()=>void} deps.onDone
 */
export function createFlankerRun({ sequence, onStimulus, onProgress, onBatch, onDone, onError }) {
  const trials = sequence;
  const total = trials.length;

  let i = -1;
  let started = 0;
  let answered = false;
  let correctThisTrial = false;
  let pressedKey = null;
  let responded = false;
  let rt = null;
  let buffer = [];
  let timer = null;
  let done = false;
  let hiddenCount = 0;
  let lastTick = 0;
  const rows = [];
  const inFlight = new Set();

  const submit = (dir) => {
    if (done || answered || i < 0 || i >= total) return;
    answered = true;
    responded = true;
    pressedKey = dir < 0 ? 'f' : 'j';
    rt = now() - started;
    correctThisTrial = dir === trials[i].direction;
  };

  const onKey = (e) => {
    const k = e.key.toLowerCase();
    if (k !== 'f' && k !== 'j') return;
    e.preventDefault();
    submit(k === 'f' ? -1 : 1);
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

  function record() {
    if (i < 0 || i >= total) return;
    const tr = trials[i];
    const gap = lastTick ? Math.max(0, now() - lastTick - (SPEC.stimulusMs + SPEC.itiMs)) : 0;
    lastTick = now();
    const row = {
      block_index: 0,
      trial_index: tr.trial_index,
      is_target: true,                       // Flanker 每题都要作答；漏答不再被误判为对
      response: responded,
      pressed_key: pressedKey,
      congruent: Boolean(tr.congruent),
      direction: tr.direction,
      rt_ms: rt === null ? null : Math.round(rt * 10) / 10,
      gap_ms: Math.round(gap * 10) / 10,
      hidden: hiddenCount > 0 || document.hidden,
    };
    hiddenCount = 0;
    rows.push(row);
    buffer.push(row);
    if (buffer.length >= 8) flush();
  }

  function next() {
    if (done) return;
    if (i >= 0) record();
    i += 1;
    if (i >= total) {
      finish();
      return;
    }
    answered = false;
    responded = false;
    correctThisTrial = false;
    pressedKey = null;
    rt = null;
    const tr = trials[i];
    const dirs = [tr.direction, tr.direction, tr.direction, tr.direction, tr.direction];
    if (!tr.congruent) {
      const flip = -tr.direction;
      dirs[0] = flip;
      dirs[1] = flip;
      dirs[3] = flip;
      dirs[4] = flip;
    }
    onProgress({ trial: i, total });
    started = now();
    onStimulus(dirs);
    // 作答窗口贯穿整个 trial（stimulusMs + itiMs = 840ms），不再在 420ms 截断正常反应时
    timer = setTimeout(() => {
      if (done) return;
      onStimulus(null);
      timer = setTimeout(next, SPEC.itiMs);
    }, SPEC.stimulusMs);
  }

  async function finish() {
    done = true;
    clearTimeout(timer);
    onStimulus(null);
    window.removeEventListener('keydown', onKey);
    document.removeEventListener('visibilitychange', onVisibility);
    flush();
    await Promise.all([...inFlight]);
    onDone({ rows, total });
  }

  return {
    start() {
      window.addEventListener('keydown', onKey);
      document.addEventListener('visibilitychange', onVisibility);
      next();
    },
    triggerDir: submit,
    stop() {
      done = true;
      clearTimeout(timer);
      onStimulus(null);
      window.removeEventListener('keydown', onKey);
      document.removeEventListener('visibilitychange', onVisibility);
      return rows;
    },
    get rows() { return rows; },
  };
}