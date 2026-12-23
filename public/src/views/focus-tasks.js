// 健脑房 v26 —— 统一游戏静室（记图形 / 看箭头 / 切规则）
// 升级：N-Back 信号检测计分（区分为漏按/误按，不按不虚刷连击）+ 试次明细服务端验证 + 暖光统一样式

import { api } from '../api.js';
import { set } from '../store.js';
import { createNbackRun } from '../runtime/nback.js';
import { playKeyClick } from '../fx/audio.js';
import { h } from './shell.js';
import { runPrepCountdown, createGameHud, flashFeedback, renderGameResult, buildChamberSoundBtn } from './game-engine.js';
import { iconSvg } from './visuals.js';

const SHAPE_SVG = {
  circle: '<svg width="112" height="112" viewBox="0 0 116 116"><circle cx="58" cy="58" r="46" fill="currentColor"/><circle cx="58" cy="58" r="30" fill="none" stroke="#fffdf8" stroke-width="2" stroke-opacity="0.35"/></svg>',
  square: '<svg width="112" height="112" viewBox="0 0 116 116"><rect x="16" y="16" width="84" height="84" rx="12" fill="currentColor"/><rect x="30" y="30" width="56" height="56" rx="6" fill="none" stroke="#fffdf8" stroke-width="2" stroke-opacity="0.35"/></svg>',
  triangle: '<svg width="112" height="112" viewBox="0 0 116 116"><polygon points="58,12 106,98 10,98" fill="currentColor"/></svg>',
  diamond: '<svg width="112" height="112" viewBox="0 0 116 116"><polygon points="58,8 108,58 58,108 8,58" fill="currentColor"/><polygon points="58,28 88,58 58,88 28,58" fill="none" stroke="#fffdf8" stroke-width="2" stroke-opacity="0.35"/></svg>',
  cross: '<svg width="112" height="112" viewBox="0 0 116 116"><path d="M44 12H72V44H104V72H72V104H44V72H12V44H44V12Z" fill="currentColor"/></svg>',
};

const SHAPES_LIST = ['circle', 'square', 'triangle', 'diamond', 'cross'];

/** 通用三档难度切换胶囊 */
export function buildDiffPicker(options, initial, onChange) {
  let cur = initial;
  const wrap = h('div', { class: 'rf-diff', role: 'radiogroup', 'aria-label': '难度选择' });
  for (const opt of options) {
    const btn = h(
      'button',
      {
        type: 'button',
        role: 'radio',
        'aria-checked': opt.id === cur ? 'true' : 'false',
        class: `rf-diff__btn${opt.id === cur ? ' is-on' : ''}`,
        'data-fx-label': opt.tip ? opt.label : undefined,
        'data-fx-sub': opt.tip || undefined,
        onClick: () => {
          playKeyClick();
          cur = opt.id;
          wrap.querySelectorAll('.rf-diff__btn').forEach((b) => {
            b.classList.remove('is-on');
            b.setAttribute('aria-checked', 'false');
          });
          btn.classList.add('is-on');
          btn.setAttribute('aria-checked', 'true');
          onChange(opt.id);
        },
      },
      h('strong', {}, opt.label),
      opt.sub ? h('span', {}, opt.sub) : null,
    );
    wrap.append(btn);
  }
  return wrap;
}

function makeChamber({ backHref, backText, title, footRight, showProgress = false }) {
  const progFill = h('div', { class: 'rf-progress-bar__fill' });
  const progBar = showProgress ? h('div', { class: 'rf-progress-bar' }, progFill) : null;
  const metaEl = h('div', { class: 'rf-meta' }, title);
  const stageEl = h('main', { class: 'rf-stage', id: 'main', tabindex: '-1' });

  const root = h(
    'div',
    { class: 'rf-chamber', 'data-mode': 'training' },
    progBar,
    h(
      'header',
      { class: 'rf-top' },
      h('a', { class: 'rf-back', href: backHref }, iconSvg('arrow-left', 15), backText.replace(/^←\s*/, '')),
      metaEl,
      buildChamberSoundBtn(),
    ),
    stageEl,
    h(
      'footer',
      { class: 'rf-foot' },
      h('span', {}, '全站统一支持方向键 / A·D / 空格与点击'),
      h('span', {}, footRight),
    ),
  );
  return { root, stageEl, metaEl, progFill };
}

/** 1. 记图形（N-back · 信号检测准确计分 + 试次明细分发服务端） */
export function createNbackChamberView({ mode = 'assess' } = {}) {
  const isAssess = mode === 'assess';
  let diff = 'easy';
  const { root, stageEl, metaEl, progFill } = makeChamber({
    backHref: isAssess ? '#/' : '#/train',
    backText: isAssess ? '回主页' : '回训练场',
    title: isAssess ? '记图形 · 2-back' : '记图形 · 简单',
    footRight: '空格 / 回车 / 点击作答',
    showProgress: isAssess,
  });

  let activeStop = null;
  let stopped = false;

  const startLocalTrain = () => {
    const cfg = {
      easy: { n: 1, total: 16, stimMs: 800, isiMs: 1850, limitSec: 45, label: '简单 1-back' },
      normal: { n: 2, total: 24, stimMs: 650, isiMs: 1700, limitSec: 60, label: '普通 2-back' },
      hard: { n: 2, total: 36, stimMs: 500, isiMs: 1450, limitSec: 75, label: '困难高速' },
    }[diff];
    metaEl.textContent = `记图形 · ${cfg.label}`;

    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      const hud = createGameHud({ totalSec: cfg.limitSec, onExpire: () => finishRun() });
      const tipEl = h('div', { class: 'rf-stage-tip' }, cfg.n === 1 ? '第 1 题先记住图形' : '前 2 题先记住图形顺序');
      const stimBox = h('div', { class: 'rf-reticle__stim', 'data-on': '0' });
      const reticle = h('div', { class: 'rf-reticle' }, h('div', { class: 'rf-reticle__cross', 'aria-hidden': 'true' }, '+'), stimBox);
      const respBtn = h(
        'button',
        { type: 'button', class: 'rf-key' },
        h('span', { class: 'rf-key__cap' }, 'SPACE'),
        h('span', {}, cfg.n === 1 ? '和上一个一样' : '和两步前一样'),
      );
      stageEl.append(hud.el, tipEl, reticle, h('div', { class: 'rf-keys' }, respBtn));

      const seq = [];
      for (let i = 0; i < cfg.total; i += 1) {
        const canMatch = i >= cfg.n && Math.random() < 0.42;
        if (canMatch) seq.push({ shape: seq[i - cfg.n].shape, isTarget: true });
        else {
          const avoid = i >= cfg.n ? seq[i - cfg.n].shape : null;
          const pool = SHAPES_LIST.filter((s) => s !== avoid);
          seq.push({ shape: pool[Math.floor(Math.random() * pool.length)], isTarget: false });
        }
      }

      let idx = 0;
      let curTarget = false;
      let responded = false;
      let trialStart = 0;
      const timers = [];

      const finishRun = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        timers.forEach(clearTimeout);
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        renderGameResult(stageEl, {
          gameId: 'nback',
          gameName: '记图形',
          difficulty: diff,
          score: st.score,
          accuracy: st.accuracy,
          avgRtMs: st.avgRtMs,
          maxCombo: st.maxCombo,
          durationSec: st.elapsedSec,
          trials: st.trials,
          onReplay: () => startLocalTrain(),
        });
      };

      const trigger = () => {
        if (finished || responded) return;
        if (idx <= cfg.n) {
          hud.showEcho(null, true, '先记住前面图形');
          return;
        }
        responded = true;
        playKeyClick();
        const rt = performance.now() - trialStart;
        if (curTarget) {
          hud.recordHit(rt, { is_target: true });
          flashFeedback(reticle, true);
        } else {
          hud.recordMiss('误按了', { is_target: false, false_alarm: true, rt_ms: Math.round(rt) });
          flashFeedback(reticle, false);
        }
      };

      const onKey = (e) => {
        if ((e.code === 'Space' || e.key === 'Enter') && !e.repeat) {
          e.preventDefault();
          respBtn.classList.add('is-pressed');
          setTimeout(() => respBtn.classList.remove('is-pressed'), 120);
          trigger();
        }
      };
      window.addEventListener('keydown', onKey);
      respBtn.addEventListener('pointerdown', (e) => { e.preventDefault(); trigger(); });

      const nextTrial = () => {
        if (finished || stopped) return;
        if (idx > cfg.n && !responded) {
          if (curTarget) hud.recordMiss('漏按了', { is_target: true });
          else hud.recordCorrectReject({ is_target: false });
        }
        if (idx >= seq.length) { finishRun(); return; }
        const item = seq[idx];
        curTarget = item.isTarget;
        responded = false;
        trialStart = performance.now();
        tipEl.textContent = idx < cfg.n ? `先记住第 ${idx + 1} 个图形` : `第 ${idx + 1} / ${seq.length} 题`;
        stimBox.innerHTML = SHAPE_SVG[item.shape];
        stimBox.dataset.on = '1';
        metaEl.textContent = `记图形 · ${idx + 1} / ${seq.length}`;
        idx += 1;
        timers.push(setTimeout(() => { stimBox.dataset.on = '0'; }, cfg.stimMs));
        timers.push(setTimeout(nextTrial, cfg.isiMs));
      };

      hud.start();
      timers.push(setTimeout(nextTrial, 240));
      activeStop = () => {
        stopped = true;
        finished = true;
        hud.stop();
        timers.forEach(clearTimeout);
        window.removeEventListener('keydown', onKey);
      };
    }, () => stopped);
    activeStop = () => { stopped = true; stopPrep(); };
  };

  const startFormalAssess = async () => {
    stageEl.innerHTML = '';
    const stimBox = h('div', { class: 'rf-reticle__stim', 'data-on': '0' });
    const reticle = h('div', { class: 'rf-reticle' }, h('div', { class: 'rf-reticle__cross', 'aria-hidden': 'true' }, '+'), stimBox);
    const respBtn = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, 'SPACE'), h('span', {}, '和两步前一样'));
    stageEl.append(reticle, h('div', { class: 'rf-keys' }, respBtn));

    const fast = new URLSearchParams(location.search).get('fast') === '1';
    let session;
    try { session = await api.sessions({ mod: 'nback', kind: 'measure', fast }); } catch { metaEl.textContent = '接口没连上，稍后再试'; return; }
    if (stopped || !root.isConnected) return;
    set({ session: { id: session.session_id, mod: 'nback', kind: 'measure' } });
    const totalTrials = session.sequence.reduce((acc, b) => acc + (b.trials?.length || 0), 0) || 48;
    let submitted = 0;

    const run = createNbackRun({
      sequence: session.sequence,
      onStimulus: (s) => {
        if (!s) { stimBox.dataset.on = '0'; return; }
        stimBox.innerHTML = SHAPE_SVG[s.shape] || SHAPE_SVG.diamond;
        stimBox.dataset.on = '1';
      },
      onProgress: ({ block, trial }) => {
        const done = block * (session.sequence[0]?.trials?.length || 48) + trial;
        progFill.style.width = `${Math.min(100, Math.round((done / totalTrials) * 100))}%`;
        metaEl.textContent = `第 ${block + 1} 段 · ${trial} / ${session.sequence[block]?.trials?.length || 48}`;
      },
      onBatch: (rows) => {
        if (stopped) return Promise.resolve();
        submitted += rows.length;
        return api.trials(session.session_id, rows);
      },
      onBlockBreak: ({ completedBlock, totalBlocks, resume }) => {
        if (stopped) return;
        const overlay = h(
          'div',
          { class: 'rf-ready' },
          h('div', { class: 'rf-ready__eyebrow' }, `第 ${completedBlock} / ${totalBlocks} 段完成`),
          h('h2', { class: 'rf-ready__title' }, '眨眨眼，歇两秒'),
          h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); overlay.remove(); reticle.style.display = ''; respBtn.parentElement.style.display = ''; resume(); } }, `继续第 ${completedBlock + 1} 段 →`),
        );
        reticle.style.display = 'none';
        respBtn.parentElement.style.display = 'none';
        stageEl.append(overlay);
      },
      onDone: async () => {
        if (stopped) return;
        stimBox.dataset.on = '0';
        try {
          const res = await api.complete(session.session_id);
          set({ session: null });
          if (res) {
            set({
              result: {
                id: session.session_id, index: res.index ?? null, status: res.status ?? null,
                quality: res.quality ?? null, dp: res.dp ?? null, dims: res.dims ?? null,
                no: res.no ?? null, prevIndex: res.prev_index ?? null, delta: res.delta ?? null,
                prevDate: res.prev_date ?? null, completedAt: res.completed_at ?? null,
              },
            });
          }
          location.hash = `#/result/${session.session_id}`;
        } catch {
          location.hash = '#/';
        }
      },
    });

    respBtn.addEventListener('pointerdown', (e) => { e.preventDefault(); playKeyClick(); run.triggerResponse?.(); });
    run.start();
    activeStop = () => {
      if (stopped) return;
      stopped = true;
      run.stop();
      if (submitted > 0) api.abandon(session.session_id).catch(() => {});
      set({ session: null });
    };
  };

  const wrapSlot = (svgHtml, caption, match = false) => h(
    'div',
    { style: 'display:flex;flex-direction:column;align-items:center;gap:5px;' },
    (() => { const s = h('div', { class: `rf-slot${match ? ' is-match' : ''}` }); s.innerHTML = svgHtml; return s; })(),
    h('span', { style: `font-size:13px;color:${match ? 'var(--accent-teal)' : 'var(--ink-3)'};font-weight:${match ? '600' : '400'};` }, caption),
  );
  const titleEl = h('h1', { class: 'rf-ready__title' }, isAssess ? '和「两步前」一样，就按空格' : '和「上一个」一样，就按空格');
  const descEl = h('p', { class: 'rf-ready__desc' }, '简单档上限 82 分，切到普通 / 困难档可冲「洞见 / 宗师」段位。');
  const slotsBox = h('div', { class: 'rf-sandbox__slots' });
  const sandboxHint = h('div', { style: 'font-size:13px;color:var(--accent-teal);font-weight:600;' }, '先按一下空格试试手感');
  const miniSvg = (key) => SHAPE_SVG[key].replace('width="112" height="112"', 'width="36" height="36"');

  const updateDemo = (isOneBack) => {
    slotsBox.innerHTML = '';
    if (isOneBack) {
      titleEl.textContent = '和「上一个」一样，就按空格';
      slotsBox.append(
        wrapSlot(miniSvg('circle'), '上一步：圆'),
        h('span', { style: 'color:var(--ink-3);' }, '→'),
        wrapSlot(miniSvg('circle'), '此刻：圆（按空格）', true),
      );
    } else {
      titleEl.textContent = '和「两步前」一样，就按空格';
      slotsBox.append(
        wrapSlot(miniSvg('circle'), '两步前：圆'),
        h('span', { style: 'color:var(--ink-3);' }, '→'),
        wrapSlot(miniSvg('triangle'), '上一步：三角'),
        h('span', { style: 'color:var(--ink-3);' }, '→'),
        wrapSlot(miniSvg('circle'), '此刻：圆（按空格）', true),
      );
    }
  };
  updateDemo(!isAssess);

  const diffPicker = isAssess ? null : buildDiffPicker(
    [
      { id: 'easy', label: '简单', sub: '1-back · 上限 82' },
      { id: 'normal', label: '普通', sub: '2-back · 上限 91' },
      { id: 'hard', label: '困难', sub: '高速 · 冲宗师' },
    ],
    diff,
    (next) => { diff = next; updateDemo(next === 'easy'); },
  );

  const onDemoKey = (e) => {
    if (e.code === 'Space' && stageEl.contains(sandboxHint)) {
      e.preventDefault();
      playKeyClick();
      sandboxHint.textContent = '手感对了，点下面按钮开玩';
    }
  };
  window.addEventListener('keydown', onDemoKey);

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '背外侧前额叶'), ' · 工作记忆刷新'),
      h('p', { class: 'rf-brain-meaning' }, '练短时记忆，听会切窗不易忘。'),
      titleEl,
      descEl,
      diffPicker,
      h('div', { class: 'rf-sandbox' }, slotsBox, sandboxHint),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); isAssess ? startFormalAssess() : startLocalTrain(); } }, '开始一局'),
    ),
  );

  root.__cleanup = () => {
    window.removeEventListener('keydown', onDemoKey);
    activeStop?.();
  };
  return root;
}

/** 2. 看箭头（Flanker · 上报冲突试次明细） */
export function createFlankerChamberView() {
  let diff = 'easy';
  const { root, stageEl, metaEl } = makeChamber({
    backHref: '#/train',
    backText: '回训练场',
    title: '看箭头 · 简单',
    footRight: '← / A 朝左 · → / D 朝右',
  });
  let activeStop = null;
  let stopped = false;

  const startTask = () => {
    const cfg = {
      easy: { total: 16, limitSec: 35, label: '简单' },
      normal: { total: 24, limitSec: 40, label: '普通' },
      hard: { total: 32, limitSec: 40, label: '困难' },
    }[diff];
    metaEl.textContent = `看箭头 · ${cfg.label}`;

    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      const hud = createGameHud({ totalSec: cfg.limitSec, onExpire: () => finishRun() });
      const cells = Array.from({ length: 5 }, (_, i) => h('span', { class: `rf-arrow${i === 2 ? ' rf-arrow--center' : ''}` }, ''));
      const row = h('div', { class: 'rf-flanker-row' }, ...cells);
      const btnL = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '← / A'), h('span', {}, '朝左'));
      const btnR = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '→ / D'), h('span', {}, '朝右'));
      stageEl.append(hud.el, row, h('div', { class: 'rf-keys' }, btnL, btnR));

      let step = 0;
      let expected = -1;
      let isConflict = false;
      let trialStart = 0;
      let timer = null;
      let locked = false;

      const finishRun = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        clearTimeout(timer);
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        renderGameResult(stageEl, {
          gameId: 'flanker',
          gameName: '看箭头',
          difficulty: diff,
          score: st.score,
          accuracy: st.accuracy,
          avgRtMs: st.avgRtMs,
          maxCombo: st.maxCombo,
          durationSec: st.elapsedSec,
          trials: st.trials,
          onReplay: () => startTask(),
        });
      };

      const next = () => {
        if (finished || stopped) return;
        if (step >= cfg.total) { finishRun(); return; }
        locked = false;
        metaEl.textContent = `看箭头 · ${step + 1} / ${cfg.total}`;
        expected = Math.random() < 0.5 ? -1 : 1;
        const center = expected === -1 ? '←' : '→';
        isConflict = Math.random() < 0.62;
        const flank = isConflict ? (center === '←' ? '→' : '←') : center;
        cells.forEach((el, k) => { el.textContent = k === 2 ? center : flank; });
        trialStart = performance.now();
        step += 1;
      };

      const answer = (dir) => {
        if (finished || locked) return;
        locked = true;
        playKeyClick();
        const ok = dir === expected;
        const rt = performance.now() - trialStart;
        if (ok) hud.recordHit(rt, { conflict: isConflict });
        else hud.recordMiss('看中间箭头', { conflict: isConflict, rt_ms: Math.round(rt) });
        flashFeedback(row, ok);
        clearTimeout(timer);
        timer = setTimeout(next, 110);
      };

      const onKey = (e) => {
        if (e.repeat) return;
        const tag = (e.target?.tagName || '').toLowerCase();
        if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
        const k = (e.key || '').toLowerCase();
        const c = e.code || '';
        if (c === 'ArrowLeft' || c === 'KeyA' || c === 'KeyF' || k === 'arrowleft' || k === 'a' || k === 'f') {
          e.preventDefault();
          btnL.classList.add('is-pressed');
          setTimeout(() => btnL.classList.remove('is-pressed'), 100);
          answer(-1);
        } else if (c === 'ArrowRight' || c === 'KeyD' || c === 'KeyJ' || k === 'arrowright' || k === 'd' || k === 'j') {
          e.preventDefault();
          btnR.classList.add('is-pressed');
          setTimeout(() => btnR.classList.remove('is-pressed'), 100);
          answer(1);
        }
      };
      window.addEventListener('keydown', onKey);
      btnL.addEventListener('pointerdown', (e) => { e.preventDefault(); answer(-1); });
      btnR.addEventListener('pointerdown', (e) => { e.preventDefault(); answer(1); });

      hud.start();
      next();
      activeStop = () => { stopped = true; finished = true; hud.stop(); clearTimeout(timer); window.removeEventListener('keydown', onKey); };
    }, () => stopped);
    activeStop = () => { stopped = true; stopPrep(); };
  };

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '前扣带回 ACC'), ' · 注意抗干扰'),
      h('p', { class: 'rf-brain-meaning' }, '滤掉四周干扰，把心拉回眼前。'),
      h('h1', { class: 'rf-ready__title' }, '只看最中间那个箭头'),
      h('p', { class: 'rf-ready__desc' }, '朝左按 ← / A，朝右按 → / D（也支持直接点击）。'),
      buildDiffPicker(
        [
          { id: 'easy', label: '简单', sub: '16 题 · 上限 82' },
          { id: 'normal', label: '普通', sub: '24 题 · 上限 91' },
          { id: 'hard', label: '困难', sub: '32 题 · 冲宗师' },
        ],
        diff,
        (next) => { diff = next; },
      ),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); startTask(); } }, '开始一局'),
    ),
  );

  root.__cleanup = () => activeStop?.();
  return root;
}

/** 3. 切规则（Switch · 上报切换代价试次明细） */
export function createSwitchChamberView() {
  let diff = 'easy';
  const { root, stageEl, metaEl } = makeChamber({
    backHref: '#/train',
    backText: '回训练场',
    title: '切规则 · 简单',
    footRight: '← / A 选左 · → / D 选右',
  });
  let activeStop = null;
  let stopped = false;

  const startTask = () => {
    const cfg = {
      easy: { total: 16, switchProb: 0, blockLen: 4, limitSec: 45, label: '简单' },
      normal: { total: 24, switchProb: 0.45, blockLen: 1, limitSec: 50, label: '普通' },
      hard: { total: 32, switchProb: 0.72, blockLen: 1, limitSec: 50, label: '困难' },
    }[diff];
    metaEl.textContent = `切规则 · ${cfg.label}`;

    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      const hud = createGameHud({ totalSec: cfg.limitSec, onExpire: () => finishRun() });
      const cueEl = h('div', { class: 'rf-cue-pill' }, '圆框 · 看颜色');
      const stimBox = h('div', { class: 'rf-reticle__stim', 'data-on': '1' });
      const reticle = h('div', { class: 'rf-reticle is-rule-color' }, stimBox);
      const lblL = h('span', {}, '红');
      const lblR = h('span', {}, '蓝');
      const btnL = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '← / A'), lblL);
      const btnR = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '→ / D'), lblR);
      stageEl.append(hud.el, cueEl, reticle, h('div', { class: 'rf-keys' }, btnL, btnR));

      let step = 0;
      let rule = 'color';
      let switched = false;
      let expected = -1;
      let trialStart = 0;
      let locked = false;

      const finishRun = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        renderGameResult(stageEl, {
          gameId: 'switch',
          gameName: '切规则',
          difficulty: diff,
          score: st.score,
          accuracy: st.accuracy,
          avgRtMs: st.avgRtMs,
          maxCombo: st.maxCombo,
          durationSec: st.elapsedSec,
          trials: st.trials,
          onReplay: () => startTask(),
        });
      };

      const next = () => {
        if (finished || stopped) return;
        if (step >= cfg.total) { finishRun(); return; }
        locked = false;
        const prevRule = rule;
        if (cfg.blockLen > 1) rule = Math.floor(step / cfg.blockLen) % 2 === 0 ? 'color' : 'shape';
        else if (step > 0 && Math.random() < cfg.switchProb) rule = rule === 'color' ? 'shape' : 'color';
        switched = step > 0 && rule !== prevRule;

        const isColor = rule === 'color';
        cueEl.textContent = isColor ? '圆框 · 看颜色' : '方框 · 看形状';
        reticle.classList.toggle('is-rule-color', isColor);
        reticle.classList.toggle('is-rule-shape', !isColor);
        lblL.textContent = isColor ? '红' : '圆形';
        lblR.textContent = isColor ? '蓝' : '方形';

        const color = Math.random() < 0.5 ? 'red' : 'blue';
        const shape = Math.random() < 0.5 ? 'circle' : 'square';
        expected = isColor ? (color === 'red' ? -1 : 1) : (shape === 'circle' ? -1 : 1);
        stimBox.style.color = color === 'red' ? '#b0381e' : '#1a5a84';
        stimBox.innerHTML = shape === 'circle' ? SHAPE_SVG.circle : SHAPE_SVG.square;
        metaEl.textContent = `切规则 · ${step + 1} / ${cfg.total}`;
        trialStart = performance.now();
        step += 1;
      };

      const answer = (dir) => {
        if (finished || locked) return;
        locked = true;
        playKeyClick();
        const ok = dir === expected;
        const rt = performance.now() - trialStart;
        if (ok) hud.recordHit(rt, { switched });
        else hud.recordMiss(switched ? '切规则偏了' : '看清规则框', { switched, rt_ms: Math.round(rt) });
        flashFeedback(reticle, ok);
        next();
      };

      const onKey = (e) => {
        if (e.repeat) return;
        const tag = (e.target?.tagName || '').toLowerCase();
        if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
        const k = (e.key || '').toLowerCase();
        const c = e.code || '';
        if (c === 'ArrowLeft' || c === 'KeyA' || c === 'KeyF' || k === 'arrowleft' || k === 'a' || k === 'f') {
          e.preventDefault();
          btnL.classList.add('is-pressed');
          setTimeout(() => btnL.classList.remove('is-pressed'), 100);
          answer(-1);
        } else if (c === 'ArrowRight' || c === 'KeyD' || c === 'KeyJ' || k === 'arrowright' || k === 'd' || k === 'j') {
          e.preventDefault();
          btnR.classList.add('is-pressed');
          setTimeout(() => btnR.classList.remove('is-pressed'), 100);
          answer(1);
        }
      };
      window.addEventListener('keydown', onKey);
      btnL.addEventListener('pointerdown', (e) => { e.preventDefault(); answer(-1); });
      btnR.addEventListener('pointerdown', (e) => { e.preventDefault(); answer(1); });

      hud.start();
      next();
      activeStop = () => { stopped = true; finished = true; hud.stop(); window.removeEventListener('keydown', onKey); };
    }, () => stopped);
    activeStop = () => { stopped = true; stopPrep(); };
  };

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '前额—顶叶网络'), ' · 规则灵活切换'),
      h('p', { class: 'rf-brain-meaning' }, '清掉上件事的余韵，快点换挡。'),
      h('h1', { class: 'rf-ready__title' }, '圆框看颜色，方框看形状'),
      h('p', { class: 'rf-ready__desc' }, '红/圆形按 ← 或 A，蓝/方形按 → 或 D。'),
      buildDiffPicker(
        [
          { id: 'easy', label: '简单', sub: '16 题 · 上限 82' },
          { id: 'normal', label: '普通', sub: '24 题 · 上限 91' },
          { id: 'hard', label: '困难', sub: '32 题 · 冲宗师' },
        ],
        diff,
        (next) => { diff = next; },
      ),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); startTask(); } }, '开始一局'),
    ),
  );

  root.__cleanup = () => activeStop?.();
  return root;
}
