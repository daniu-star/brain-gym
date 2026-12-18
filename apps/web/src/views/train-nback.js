// 回神 Resnap —— n-back 训练屏（13-nback 的第二用途）
//
// 同一个屏，两种活：
//   /assess       测量：3 段 × 48，算 d′，写分数、进趋势
//   /train/nback  训练：1 段 × 48，**不产生分数、不进趋势**（服务端按 kind='train' 过滤）
//
// 约束：
// - 训练屏零动效、零正反馈：答对答错都不变色、不出分、不计数、不倒计时。
// - 不新增任何文案：进度写回设计稿已有的那行字（66:244），跑完直接回训练台，不进结算页。

import { api } from '../api.js';
import { set } from '../store.js';
import { createNbackRun } from '../runtime/nback.js';

const SHAPES = {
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
 * @param {{onFinish?:()=>void, onError?:(e:Error)=>void}} opts
 */
export async function runNbackTraining(stage, opts = {}) {
  // 一屏只开一局（视图被重挂时不能悄悄再来一遍）
  if (stage.dataset.nbackTrainStarted === '1') return null;
  stage.dataset.nbackTrainStarted = '1';

  const screen = stage.querySelector('.screen') ?? stage;
  const staticLetter = screen.querySelector('[data-node="66:245"]');
  if (staticLetter) staticLetter.style.visibility = 'hidden';
  const stim = makeStimulus();
  screen.appendChild(stim);

  let session;
  try {
    session = await api.sessions({ mod: 'nback', kind: 'train', fast: false });
  } catch (err) {
    opts.onError?.(err);
    return null;
  }

  set({ session: { id: session.session_id, mod: 'nback', kind: 'train' } });

  const progress = screen.querySelector('[data-node="66:244"]');
  const label = document.createElement('div');
  label.className = 'assess__hint';
  label.setAttribute('aria-live', 'polite');
  screen.appendChild(label);

  const flip = (shape) => {
    if (!shape) {
      stim.style.opacity = '0';
      return;
    }
    stim.style.clipPath = SHAPES[shape] ?? SHAPES.diamond;
    stim.style.opacity = '1';
  };

  const updateProgress = ({ block, trial }) => {
    if (progress) progress.textContent = `第 ${block + 1} 段 · ${trial} / 48 · 暂不出分`;
    label.textContent = `第 ${block + 1} 段，第 ${trial + 1} 题`;
  };

  return new Promise((resolve) => {
    const run = createNbackRun({
      sequence: session.sequence,
      onStimulus: (s) => flip(s && s.shape),
      onProgress: updateProgress,
      onBatch: (rows) => api.trials(session.session_id, rows),
      onDone: async () => {
        flip(null);
        try {
          await api.complete(session.session_id);   // 训练也落库，但服务端按 kind 排除在分数外
          set({ session: null });                   // 刻意不写 result：训练不给结算页
          opts.onFinish?.();
          resolve(true);
        } catch (err) {
          opts.onError?.(err);
          resolve(null);
        }
      },
    });
    const pad = document.createElement('div');
    pad.className = 'touch-pad';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'touch-btn';
    btn.textContent = '一样（空格）';
    btn.addEventListener('pointerdown', (e) => { e.preventDefault(); run.triggerResponse?.(); });
    pad.appendChild(btn);
    screen.appendChild(pad);
    run.start();
    stage.__nbackTrainStop = () => run.stop();
  });
}

export default runNbackTraining;
