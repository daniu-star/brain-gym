// 回神 Resnap —— 换挡任务（switch）训练运行时
// 规格（packages/core/constants.py 的 SWITCH）：2 段 × 64 试次、cue 提前 300ms、换规则率 0.50、ISI 400ms。
// 约束：训练屏零动效、零正反馈；答对答错都不变色不出分。
//
// 规则：颜色段 = 红按 F、蓝按 J；形状段 = 圆形按 F、方形按 J。
// 两条 cue 文案（「按颜色」「按形状」）都取自设计稿已有文字，运行时只在两者间切换，不新造字。

const SPEC = Object.freeze({ cueLeadMs: 300, isiMs: 400, stimulusMs: 1600 });

const now = () => (globalThis.performance?.now?.() ?? Date.now());

// 服务端下发的只含 rule（不变量），刺激本身由 (block, trial) 确定性派生 —— 同一份序列永远得到同一组刺激。
function stimFor(blockIndex, trialIndex) {
  let x = (blockIndex * 1000003 + trialIndex * 8191 + 0x9e3779b9) >>> 0;
  x ^= x << 13; x >>>= 0;
  x ^= x >>> 17;
  x ^= x << 5; x >>>= 0;
  return { color: x & 1 ? 'red' : 'blue', shape: x & 2 ? 'circle' : 'square' };
}

/**
 * @param {object} deps
 * @param {Array} deps.blocks   [{block_index, trials:[…]}]
 * @param {(s:object|null)=>void} deps.onStimulus   {shape:'circle'|'square', color:'red'|'blue'} 或 null
 * @param {(rule:string)=>void} deps.onCue          当前规则，'color' | 'shape'
 * @param {(p:object)=>void} deps.onProgress
 * @param {(rows:Array)=>Promise<void>} deps.onBatch
 * @param {()=>void} deps.onDone
 */
export function createSwitchRun({
  blocks, onStimulus, onCue, onProgress, onBatch, onDone, onError, blockRestMs = 2000,
}) {
  const flat = [];
  for (const b of blocks) {
    for (const t of b.trials) flat.push({ ...t, block_index: b.block_index });
  }
  const total = flat.length;

  let i = -1;
  let started = 0;
  let accepting = false;
  let answered = false;
  let pressedKey = null;
  let responded = false;
  let rt = null;
  let timer = null;
  let lastTick = 0;
  let hiddenCount = 0;
  let done = false;
  let buffer = [];
  const rows = [];
  const inFlight = new Set();

  const stimOf = (t) => (
    t.color && t.shape ? { color: t.color, shape: t.shape } : stimFor(t.block_index, t.trial_index)
  );

  const submit = (dir) => {
    // 刺激尚未出现（cueLeadMs 期间）严禁抢答，避免算出脏 RT 并锁死真作答
    if (done || !accepting || answered || i < 0 || i >= total) return;
    answered = true;
    responded = true;
    pressedKey = dir < 0 ? 'f' : 'j';
    rt = now() - started;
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
    const t = flat[i];
    const fullTrialMs = SPEC.cueLeadMs + SPEC.stimulusMs + SPEC.isiMs;
    const gap = lastTick ? Math.max(0, now() - lastTick - fullTrialMs) : 0;
    lastTick = now();
    const row = {
      block_index: t.block_index,
      trial_index: t.trial_index,
      is_target: true,
      response: responded,
      pressed_key: pressedKey,
      rule: t.rule,
      switched: Boolean(t.switched),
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
    const prevBlock = i >= 0 ? flat[i].block_index : null;
    i += 1;
    if (i >= total) {
      finish();
      return;
    }
    const t = flat[i];
    if (prevBlock !== null && t.block_index !== prevBlock && blockRestMs > 0) {
      onStimulus(null);
      lastTick = 0;
      timer = setTimeout(() => { runTrial(t); }, blockRestMs);
      return;
    }
    runTrial(t);
  }

  function runTrial(t) {
    if (done) return;
    accepting = false;
    answered = false;
    responded = false;
    pressedKey = null;
    rt = null;
    onProgress({ trial: i, total, block: t.block_index });
    onCue(t.rule === 'color' ? 'color' : 'shape');

    // cue 先亮 cueLeadMs，再出刺激并开启作答窗口
    timer = setTimeout(() => {
      if (done) return;
      started = now();
      accepting = true;
      onStimulus(stimOf(t));
      timer = setTimeout(() => {
        if (done) return;
        accepting = false;
        onStimulus(null);
        record();
        timer = setTimeout(next, SPEC.isiMs);
      }, SPEC.stimulusMs);
    }, SPEC.cueLeadMs);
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