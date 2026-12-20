// 回神 Resnap —— 测量屏（13-nback）运行时装配
// 目标：跑完一次 n-back 就拿到一个会结算的会话，一行文案都不新写。
//
// 屏幕本身是设计稿（layout.js 的 13-nback），这里只做三件事：
// 1. 在屏幕中央插一个刺激层（几何图形，不是文字，所以不违反「不加字」）
// 2. 把试次按 8 条一批提交到 /sessions/{id}/trials
// 3. 跑完后 complete，把结算结果放进 store，跳到 /result/:id

import { api, isDemo } from '../api.js';
import { set } from '../store.js';
import { createNbackRun } from '../runtime/nback.js';

const SHAPES = {
  // 5 种高区分度几何图形，与 packages/core/prng.py NBACK.stimuli 一一对应
  circle: 'circle(46% at 50% 50%)',
  square: 'inset(10% 10% 10% 10% round 4px)',
  triangle: 'polygon(50% 4%, 96% 92%, 4% 92%)',
  diamond: 'polygon(50% 2%, 98% 50%, 50% 98%, 2% 50%)',
  cross: 'polygon(36% 6%, 64% 6%, 64% 36%, 94% 36%, 94% 64%, 64% 64%, 64% 94%, 36% 94%, 36% 64%, 6% 64%, 6% 36%, 36% 36%)',
};

function makeStimulus() {
  const el = document.createElement('div');
  el.className = 'stim';
  el.setAttribute('aria-hidden', 'true');
  el.style.cssText = [
    'position:absolute',
    'left:50%',
    'top:50%',
    'width:132px',
    'height:132px',
    'margin:-66px 0 0 -66px',
    'background:var(--glow-hi)',
    'clip-path:' + SHAPES.diamond,
    'opacity:0',
    'z-index:6',
  ].join(';');
  return el;
}

/**
 * @param {HTMLElement} stage
 * @param {{fast?:boolean, onFinish?:(id:string)=>void, onError?:(e:Error)=>void}} opts
 */
export async function runAssess(stage, opts = {}) {
  // 一屏只跑一次：视图被重挂时不能悄悄再开一局（否则同一次点击会生成两个会话）。
  if (stage.dataset.assessStarted === '1') return null;
  stage.dataset.assessStarted = '1';
  const fast = opts.fast === true || new URLSearchParams(location.search).get('fast') === '1';
  const screen = stage.querySelector('.screen') ?? stage;
  // 隐藏设计稿里的静态占位字母 K（66:245），避免与几何图形重叠闪烁
  const staticLetter = screen.querySelector('[data-node="66:245"]');
  if (staticLetter) staticLetter.style.visibility = 'hidden';
  const stim = makeStimulus();
  screen.appendChild(stim);

  /* ---------- 中途 reload 的续跑记录 ----------
   * 每跑一题把「第 1 段已经跑完几题」+ 服务端下发的完整 sequence 写进 sessionStorage。
   * 页面卸载（pagehide / beforeunload）保留记录；路由切走（hashchange）作废记录。
   * 这样 reload 不再从 2/48 静默退回 1/48：能从断点接着跑就接着跑，
   * 接不上（已经跑过第 1 段、记录过期、模式不符）就把进度归零重开，绝不静默丢弃。 */
  const PENDING_KEY = 'resnap.assess.pending';
  const PENDING_TTL_MS = 30 * 60 * 1000;
  const readPending = () => {
    try { return JSON.parse(sessionStorage.getItem(PENDING_KEY) || 'null'); } catch { return null; }
  };
  const clearPending = () => {
    try { sessionStorage.removeItem(PENDING_KEY); } catch { /* 无所谓 */ }
  };
  const savePending = (payload) => {
    try { sessionStorage.setItem(PENDING_KEY, JSON.stringify(payload)); } catch { /* 无所谓 */ }
  };

  const pending = readPending();
  const firstBlockTrials = (pending?.sequence?.[0]?.trials?.length) || 0;
  const resumable = !!pending
    && typeof pending.id === 'string' && pending.id
    && pending.fast === fast
    && Array.isArray(pending.sequence) && pending.sequence.length > 0
    && pending.block === 0
    && Number.isInteger(pending.count) && pending.count > 0 && pending.count <= firstBlockTrials
    && Date.now() - (pending.ts || 0) < PENDING_TTL_MS;

  let stopped = false;
  let session;
  let fullSeq;
  let resumeOffset = 0;
  if (resumable) {
    // 只续第 1 段的断点：沿用原会话，把已提交过的试次从 sequence 里切掉。
    // （runtime 拿数组下标当 block_index，所以只能切当前段尾巴；整段删会让
    //   block_index 错位、服务端按 (block_index, trial_index) 去重就对不上。）
    fullSeq = pending.sequence;
    const seq = fullSeq.map((b, i) => (
      i === 0 ? { ...b, trials: b.trials.slice(pending.count) } : b
    ));
    session = { session_id: pending.id, mod: 'nback', fast, sequence: seq };
    resumeOffset = pending.count;
  } else {
    clearPending();
    try {
      session = await api.sessions({ mod: 'nback', fast });
    } catch (err) {
      opts.onError?.(err);
      return null;
    }
    fullSeq = session.sequence;
  }

  // await 期间用户可能已经切走/关页：这时不能再起跑，更不能再发任何 POST。
  if (stopped) {
    clearPending();
    return null;
  }
  // 续跑路径没有 await，可能在视图还没挂进 document 时就走到了这里：
  // 等一帧再判连接，别把刚起跑的一局当成「已离开」丢掉（那正好是 2/48 退回的现象）。
  if (!stim.isConnected) {
    await new Promise((r) => {
      if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => r());
      else setTimeout(r, 0);
    });
  }
  if (!stim.isConnected) {
    return null;
  }

  const progress = screen.querySelector('[data-node="66:244"]');   // 「第 1 段 · 12 / 48 · 暂不出分」
  const label = document.createElement('div');
  label.className = 'assess__hint';
  label.setAttribute('aria-live', 'polite');
  screen.appendChild(label);

  set({ session: { id: session.session_id, mod: session.mod ?? 'nback', fast } });

  const flip = (shape) => {
    if (!shape) {
      stim.style.opacity = '0';
      return;
    }
    stim.style.clipPath = SHAPES[shape] ?? SHAPES.diamond;
    stim.style.opacity = '1';
  };

  const totalPerBlock = (fullSeq?.[0]?.trials?.length) || (fast ? 12 : 48);
  const writeProgress = (doneCount) => {
    if (progress) progress.textContent = `第 1 段 · ${doneCount} / ${totalPerBlock} · 暂不出分`;
  };
  writeProgress(resumeOffset);

  const updateProgress = ({ block, trial, blockTrials }) => {
    if (stopped) return;
    const seg = block + 1;
    const denom = blockTrials || totalPerBlock;
    const done = trial + 1;
    if (progress) progress.textContent = `第 ${seg} 段 · ${done} / ${denom} · 暂不出分`;
    label.textContent = `第 ${seg} 段，第 ${done} 题`;
  };

  /* ---------- 停止：离开测量页后一帧都不许再跑、一个 POST 都不许再发 ---------- */
  let run = null;
  let resolveRun = null;
  const listeners = [];
  const legacyStop = () => stop();
  const detach = () => {
    for (const [t, k, f, o] of listeners) t.removeEventListener(k, f, o);
    listeners.length = 0;
    if (globalThis.__assessStop === legacyStop) globalThis.__assessStop = null;
  };
  const stop = ({ discardRecord = true } = {}) => {
    if (stopped) return;
    stopped = true;
    try { run?.stop(); } catch { /* 停不动也不能卡住路由 */ }
    run = null;
    flip(null);
    label.textContent = '';            // 不留上一局的 ARIA 播报
    detach();
    if (discardRecord) clearPending();
    // 让 runAssess 的 Promise 有个着落，不给调用方留悬挂
    resolveRun?.(null);
    resolveRun = null;
  };

  stage.__assessStop = stop;
  // 旧名字保留：任何地方调 __assessStop() 都能停；停之后不会再发 trials/complete。
  globalThis.__assessStop = legacyStop;

  // 路由切走（hashchange）＝用户主动离开：停，并作废续跑记录。
  // 页面卸载（pagehide / beforeunload）＝可能还会回来：停，但保留续跑记录。
  const onHash = () => stop({ discardRecord: true });
  const onHide = () => stop({ discardRecord: false });
  window.addEventListener('hashchange', onHash);
  window.addEventListener('pagehide', onHide);
  window.addEventListener('beforeunload', onHide);
  listeners.push(
    [window, 'hashchange', onHash],
    [window, 'pagehide', onHide],
    [window, 'beforeunload', onHide],
  );

  const persist = (block, count) => {
    if (stopped || !session.session_id) return;
    savePending({ id: session.session_id, fast, block, count, sequence: fullSeq, ts: Date.now() });
  };
  persist(0, resumeOffset);

  const finish = async () => {
    flip(null);
    if (stopped) { resolveRun?.(null); resolveRun = null; return; }
    try {
      const result = await api.complete(session.session_id);
      // stop 之后即使 complete 已经在路上，也不再落状态、不再跳结算页
      if (stopped) { resolveRun?.(null); resolveRun = null; return; }
      clearPending();
      set({
        session: null,
        result: {
          id: session.session_id,
          index: result.index,
          status: result.status,
          quality: result.quality,
          dp: result.dp,
          dims: result.dims,
          no: result.no ?? null,
          prevIndex: result.prev_index ?? null,
          delta: result.delta ?? null,
          prevDate: result.prev_date ?? null,
          completedAt: result.completed_at ?? null,
        },
      });
      opts.onFinish?.(session.session_id, result);
      resolveRun?.(result);
      resolveRun = null;
    } catch (err) {
      if (!stopped) opts.onError?.(err);
      resolveRun?.(null);
      resolveRun = null;
    }
  };

  return new Promise((resolve) => {
    resolveRun = resolve;
    run = createNbackRun({
      sequence: session.sequence,
      onStimulus: (s) => {
        if (stopped) return;
        flip(s && s.shape);
      },
      onProgress: (p) => {
        if (stopped) return;
        updateProgress(p);
        // 记断点：第 1 段记「已跑完几题」，之后的段只记「第 1 段已经跑完」
        persist(p.block, p.block === 0 ? p.trial + 1 + resumeOffset : 48);
      },
      onBatch: async (rows) => {
        // stop 之后一律不发；失败也不留未处理的拒绝（页面可用性由全局兜底保证）
        if (stopped) return;
        try {
          await api.trials(session.session_id, rows);
        } catch (err) {
          stop();
          opts.onError?.(err);
        }
      },
      onDone: () => { finish(); },
    });
    if (stopped) { resolveRun = null; return; }
    // 触屏作答按钮（>=52px，零视觉反馈，和空格键走同一条 triggerResponse 链路）
    const pad = document.createElement('div');
    pad.className = 'touch-pad';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'touch-btn';
    btn.textContent = '一样（空格）';
    btn.addEventListener('pointerdown', (e) => { e.preventDefault(); run?.triggerResponse?.(); });
    pad.appendChild(btn);
    screen.appendChild(pad);
    run.start();
  });
}

export default runAssess;
