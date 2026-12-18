// 回神 Resnap —— 训练台（11-train）按钮接线 + Flanker 训练装配
// 约束：
// - 训练会话 kind='train'，**不进分数、不进趋势**（服务端按 kind 过滤）。
// - 训练屏零动效、零正反馈：答对答错都不变色、不出分、不计数、不倒计时。
// - 不新增任何文案：箭头用设计稿里已有的 5 个箭头节点（66:252–256）当刺激。

import { api } from '../api.js';
import { set } from '../store.js';
import { createFlankerRun } from '../runtime/flanker.js';
import { createSwitchRun } from '../runtime/switch.js';

const ARROWS = ['66:252', '66:253', '66:254', '66:255', '66:256'];
const GLYPH = { '-1': '←', 1: '→' };

/** 11-train 的三张卡：点一下就去对应训练屏。 */
export function wireTrainCards(stage) {
  stage.addEventListener('click', (e) => {
    const hit = e.target.closest('[data-go]');
    if (hit) location.hash = hit.dataset.go;
  });
}

/**
 * 训练跑完回训练台，并把刚点的那张卡放到焦点上。
 * 不新增任何一个字：完成提示就靠「回到训练台 + 那张卡重新可聚焦」这个行为。
 * 路由重建是异步的，所以有界重试直到那张卡真的拿到焦点。
 */
export function backToTrain(nodeId) {
  location.hash = '#/train';
  let tries = 0;
  const focusCard = () => {
    const el = document.querySelector(`[data-node="${nodeId}"]`);
    if (el) {
      el.focus?.();
      if (document.activeElement === el) return;
    }
    if (tries++ < 24) requestAnimationFrame(focusCard);
  };
  requestAnimationFrame(focusCard);
}

/** 12-flanker：把设计稿的五个箭头当刺激，跑一次 24 试次的训练。 */
export async function runFlankerTraining(stage, opts = {}) {
  const screen = stage.querySelector('.screen') ?? stage;
  const nodes = new Map();
  for (const id of ARROWS) {
    const el = screen.querySelector(`[data-node="${id}"]`);
    if (el) nodes.set(id, el);
  }

  let session;
  try {
    session = await api.sessions({ mod: 'flanker', kind: 'train', fast: false });
  } catch (err) {
    opts.onError?.(err);
    return null;
  }

  set({ session: { id: session.session_id, mod: 'flanker', kind: 'train' } });

  const showArrows = (dirs) => {
    ARROWS.forEach((id, k) => {
      const el = nodes.get(id);
      if (!el) return;
      el.textContent = dirs ? GLYPH[String(dirs[k])] : '';
      el.style.visibility = dirs ? 'visible' : 'hidden';
    });
  };

  let stopped = false;
  return new Promise((resolve) => {
    const run = createFlankerRun({
      sequence: session.sequence,
      onStimulus: showArrows,
      onProgress: () => {},                       // 训练屏不显示进度（反成瘾）
      onBatch: (rows) => (stopped ? Promise.resolve() : api.trials(session.session_id, rows)),
      onError: (err) => {
        if (!stopped) opts.onError?.(err);
      },
      onDone: async () => {
        if (stopped) { resolve(null); return; }
        showArrows(null);
        try {
          await api.complete(session.session_id); // 训练也结算，但不写进分数
        } catch { /* 结算失败不影响用户 */ }
        if (stopped) { resolve(null); return; }
        set({ session: null });
        opts.onFinish?.();
        resolve(true);
      },
    });
    const pad = document.createElement('div');
    pad.className = 'touch-pad';
    const btnL = document.createElement('button');
    btnL.type = 'button';
    btnL.className = 'touch-btn';
    btnL.textContent = '向左（F）';
    btnL.addEventListener('pointerdown', (e) => { e.preventDefault(); run.triggerDir?.(-1); });
    const btnR = document.createElement('button');
    btnR.type = 'button';
    btnR.className = 'touch-btn';
    btnR.textContent = '向右（J）';
    btnR.addEventListener('pointerdown', (e) => { e.preventDefault(); run.triggerDir?.(1); });
    pad.append(btnL, btnR);
    screen.appendChild(pad);
    run.start();
    stage.__flankerRun = run;
    stage.__stopTraining = () => {
      if (stopped) return;
      stopped = true;
      run.stop();
      api.abandon(session.session_id).catch(() => {});
      set({ session: null });
      resolve(null);
    };
  });
}
const CUE_NODE = '66:182';
const CUE_TEXT = { color: '按颜色', shape: '按形状' };

const STIM_CSS = `
.sw-stim{position:absolute;left:50%;top:46%;width:132px;height:132px;margin:-66px 0 0 -66px;
  border-radius:50%;opacity:0;pointer-events:none;z-index:6}
.sw-stim[data-on="1"]{opacity:1}
.sw-stim[data-shape="square"]{border-radius:var(--r1,2px)}
.sw-stim[data-color="red"]{background:#D9603A}
.sw-stim[data-color="blue"]{background:#4C7A93}
`;

/** 08-switch：把设计稿的「按颜色」标题当规则 cue，纸面中央跑一次换挡训练。 */
export async function runSwitchTraining(stage, opts = {}) {
  const screen = stage.querySelector('.screen') ?? stage;
  const cueEl = screen.querySelector(`[data-node="${CUE_NODE}"]`);
  if (!cueEl) return null;

  if (!document.getElementById('sw-stim-css')) {
    const style = document.createElement('style');
    style.id = 'sw-stim-css';
    style.textContent = STIM_CSS;
    document.head.append(style);
  }

  const stim = document.createElement('div');
  stim.className = 'sw-stim';
  screen.append(stim);

  let session;
  try {
    session = await api.sessions({ mod: 'switch', kind: 'train', fast: false });
  } catch (err) {
    opts.onError?.(err);
    stim.remove();
    return null;
  }

  set({ session: { id: session.session_id, mod: 'switch', kind: 'train' } });

  const showStim = (s) => {
    if (!s) { stim.dataset.on = '0'; return; }
    stim.dataset.shape = s.shape;
    stim.dataset.color = s.color;
    stim.dataset.on = '1';
  };

  const keyLeft = screen.querySelector('[data-node="66:189"]');
  const keyRight = screen.querySelector('[data-node="66:191"]');
  let stopped = false;
  return new Promise((resolve) => {
    const run = createSwitchRun({
      blocks: session.sequence,
      onStimulus: showStim,
      onCue: (rule) => {
        cueEl.textContent = CUE_TEXT[rule];
        if (keyLeft) keyLeft.textContent = rule === 'color' ? '红' : '圆形';
        if (keyRight) keyRight.textContent = rule === 'color' ? '蓝' : '方形';
      },
      onProgress: () => {},
      onBatch: (rows) => (stopped ? Promise.resolve() : api.trials(session.session_id, rows)),
      onError: (err) => {
        if (!stopped) opts.onError?.(err);
      },
      onDone: async () => {
        if (stopped) { resolve(null); return; }
        showStim(null);
        try { await api.complete(session.session_id); } catch { /* 结算失败不影响用户 */ }
        if (stopped) { resolve(null); return; }
        set({ session: null });
        opts.onFinish?.();
        resolve(true);
      },
    });
    const pad = document.createElement('div');
    pad.className = 'touch-pad';
    const btnL = document.createElement('button');
    btnL.type = 'button';
    btnL.className = 'touch-btn';
    btnL.textContent = '左键（F）';
    btnL.addEventListener('pointerdown', (e) => { e.preventDefault(); run.triggerDir?.(-1); });
    const btnR = document.createElement('button');
    btnR.type = 'button';
    btnR.className = 'touch-btn';
    btnR.textContent = '右键（J）';
    btnR.addEventListener('pointerdown', (e) => { e.preventDefault(); run.triggerDir?.(1); });
    pad.append(btnL, btnR);
    screen.appendChild(pad);
    run.start();
    stage.__switchRun = run;
    stage.__stopTraining = () => {
      if (stopped) return;
      stopped = true;
      run.stop();
      api.abandon(session.session_id).catch(() => {});
      set({ session: null });
      resolve(null);
    };
  });
}
