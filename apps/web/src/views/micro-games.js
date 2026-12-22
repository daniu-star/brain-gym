// 健脑房 v26 —— 3 款工位小游戏（深呼吸 / 认颜色 / 连连看）
// 公平校准：深呼吸取消零交互保底 86 分；Stroop 统一 pointerdown；连连看移除键盘直输逃课并按完成率计分

import { h } from './shell.js';
import { playKeyClick } from '../fx/audio.js';
import { buildDiffPicker } from './focus-tasks.js';
import { runPrepCountdown, createGameHud, flashFeedback, renderGameResult, buildChamberSoundBtn } from './game-engine.js';
import { iconSvg } from './visuals.js';

function chamberShell(title, footRight) {
  const stageEl = h('main', { class: 'rf-stage', id: 'main', tabindex: '-1' });
  const metaEl = h('div', { class: 'rf-meta' }, title);
  const root = h(
    'div',
    { class: 'rf-chamber', 'data-mode': 'training' },
    h(
      'header',
      { class: 'rf-top' },
      h('a', { class: 'rf-back', href: '#/train' }, iconSvg('arrow-left', 15), '回训练场'),
      metaEl,
      buildChamberSoundBtn(),
    ),
    stageEl,
    h('footer', { class: 'rf-foot' }, h('span', {}, '全站统一支持方向键 / 空格与触控点击'), h('span', {}, footRight)),
  );
  return { root, stageEl, metaEl };
}

/** 1. 深呼吸（必须真实按住空格/光圈同步呼吸，零交互不再白送 76–86 高分） */
export function createBreathView() {
  let diff = 'easy';
  const { root, stageEl, metaEl } = chamberShell('深呼吸', '吸气时按住空格或光圈 · 呼气时松开');
  const timers = [];
  let hud = null;
  let stopped = false;
  let offKeys = null;

  const start = () => {
    const rounds = { easy: 3, normal: 6, hard: 10 }[diff];
    const totalSec = rounds * 10;
    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      hud = createGameHud({ totalSec });
      const orb = h('div', { class: 'rf-breath-orb', role: 'button', tabindex: '0', 'aria-label': '吸气时按住，呼气时松开' }, '按住轻吸 · 4s');
      const syncHint = h('p', { class: 'rf-stage-tip' }, '吸气阶段按住空格或按住光圈，呼气阶段松开');
      stageEl.append(hud.el, orb, syncHint);
      hud.start();

      let phase = 'inhale';
      let holding = false;
      let syncTicks = 0;
      let totalTicks = 0;
      let inhaleTicks = 0;
      let inhaleTotal = 0;
      let interacted = false;

      const setHolding = (next) => {
        holding = next;
        if (next) interacted = true;
        orb.classList.toggle('is-holding', holding);
      };

      const onDown = (e) => { if (e.code === 'Space') { e.preventDefault(); setHolding(true); } };
      const onUp = (e) => { if (e.code === 'Space') setHolding(false); };
      const onPtrUp = () => setHolding(false);

      window.addEventListener('keydown', onDown);
      window.addEventListener('keyup', onUp);
      orb.addEventListener('pointerdown', (e) => { e.preventDefault(); setHolding(true); });
      window.addEventListener('pointerup', onPtrUp);

      const sampleTimer = setInterval(() => {
        if (stopped) return;
        totalTicks += 1;
        if (phase === 'inhale') {
          inhaleTotal += 1;
          if (holding && interacted) inhaleTicks += 1;
        }
        const ok = (phase === 'inhale' && holding) || (phase === 'exhale' && !holding);
        if (ok && interacted) syncTicks += 1;
        if (interacted) {
          syncHint.textContent = ok ? '节拍同步中，保持呼吸节奏' : (phase === 'inhale' ? '现在是吸气：请按住空格或光圈' : '现在是呼气：请松开慢慢吐气');
        }
      }, 250);
      offKeys = () => {
        clearInterval(sampleTimer);
        window.removeEventListener('keydown', onDown);
        window.removeEventListener('keyup', onUp);
        window.removeEventListener('pointerup', onPtrUp);
      };

      const runCycle = (r) => {
        if (stopped) return;
        if (r > rounds) {
          hud.stop();
          offKeys?.();
          const syncRate = interacted && totalTicks > 0 ? (syncTicks / totalTicks) : 0;
          const inhaleRate = inhaleTotal > 0 ? (inhaleTicks / inhaleTotal) : 0;
          const validBreath = interacted && inhaleRate >= 0.30;
          const cap = diff === 'hard' ? 98 : (diff === 'normal' ? 91.5 : 82);
          const base = diff === 'hard' ? 10 : (diff === 'normal' ? 5 : 0);
          const sc = validBreath
            ? Math.round(Math.max(38, Math.min(cap, syncRate * 86 + base)))
            : Math.min(52, Math.round(28 + syncRate * 24));
          renderGameResult(stageEl, {
            gameId: 'breath',
            gameName: '深呼吸',
            difficulty: diff,
            score: sc,
            accuracy: Number((interacted ? syncRate : 0).toFixed(2)),
            avgRtMs: null,
            maxCombo: validBreath ? rounds : 0,
            durationSec: totalSec,
            telemetry: { interacted, inhale_rate: Number(inhaleRate.toFixed(3)), sync_rate: Number(syncRate.toFixed(3)), rounds },
            noteText: validBreath ? `呼吸同步率 ${Math.round(syncRate * 100)}%` : (interacted ? `吸气按住不足（${Math.round(inhaleRate * 100)}%），上限 52 分` : '未按住同步（按静息观看记 52 分）'),
            onReplay: () => start(),
          });
          return;
        }
        phase = 'inhale';
        if (interacted) hud.recordHit();
        metaEl.textContent = `深呼吸 · 第 ${r} / ${rounds} 轮`;
        orb.textContent = '按住轻吸 · 4s';
        orb.classList.remove('is-exhale');
        orb.classList.add('is-inhale');
        timers.push(setTimeout(() => {
          if (stopped) return;
          phase = 'exhale';
          orb.textContent = '松开慢呼 · 6s';
          orb.classList.remove('is-inhale');
          orb.classList.add('is-exhale');
          timers.push(setTimeout(() => runCycle(r + 1), 6000));
        }, 4000));
      };
      runCycle(1);
    }, () => stopped, '吸气按住空格或光圈，呼气松开');
    timers.push(stopPrep);
  };

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '迷走神经 · 脑岛'), ' · 自主放松'),
      h('p', { class: 'rf-brain-meaning' }, '放慢呼吸，把紧绷的肩松下来。'),
      h('h1', { class: 'rf-ready__title' }, '跟着光圈，松一口气'),
      h('p', { class: 'rf-ready__desc' }, '光圈扩大时按住空格或光圈用鼻轻吸，缩小时松开慢呼，系统按真实同步率计分。'),
      buildDiffPicker(
        [
          { id: 'easy', label: '简单', sub: '30 秒 · 上限 82' },
          { id: 'normal', label: '普通', sub: '60 秒 · 上限 91' },
          { id: 'hard', label: '困难', sub: '100 秒 · 冲宗师' },
        ],
        diff,
        (next) => { diff = next; },
      ),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); start(); } }, '开始呼吸'),
    ),
  );

  root.__cleanup = () => {
    stopped = true;
    hud?.stop();
    offKeys?.();
    timers.forEach((t) => (typeof t === 'function' ? t() : clearTimeout(t)));
  };
  return root;
}

/** 2. 认颜色（Stroop · 统一 pointerdown + 上报冲突试次明细） */
export function createStroopView() {
  let diff = 'easy';
  const { root, stageEl, metaEl } = chamberShell('认颜色', '1/2/3/4 或方向键选字的颜色');
  const ALL_COLORS = [
    { idx: 0, cap: '1 / ←', name: '红', hex: '#b0381e' },
    { idx: 1, cap: '2 / ↓', name: '蓝', hex: '#1a5a84' },
    { idx: 2, cap: '3 / ↑', name: '绿', hex: '#1b6f56' },
    { idx: 3, cap: '4 / →', name: '橙', hex: '#b55400' },
  ];

  let activeStop = null;
  let stopped = false;

  const start = () => {
    const cfg = {
      easy: { total: 12, count: 2, conflict: 0.65, limitSec: 30 },
      normal: { total: 20, count: 4, conflict: 0.78, limitSec: 40 },
      hard: { total: 30, count: 4, conflict: 0.90, limitSec: 45 },
    }[diff];
    const colors = ALL_COLORS.slice(0, cfg.count);

    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      const hud = createGameHud({ totalSec: cfg.limitSec, onExpire: () => finishRun() });
      const wordEl = h('div', { class: 'rf-stroop-word' }, '');
      const reticle = h('div', { class: 'rf-reticle', style: 'width:254px;height:254px;' }, wordEl);

      let step = 0;
      let expectedIdx = 0;
      let isConflict = false;
      let trialStart = 0;

      const finishRun = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        window.removeEventListener('keydown', onDown);
        const st = hud.getStats(diff);
        renderGameResult(stageEl, {
          gameId: 'stroop',
          gameName: '认颜色',
          difficulty: diff,
          score: st.score,
          accuracy: st.accuracy,
          avgRtMs: st.avgRtMs,
          maxCombo: st.maxCombo,
          durationSec: st.elapsedSec,
          trials: st.trials,
          onReplay: () => start(),
        });
      };

      const nextTrial = () => {
        if (finished || stopped) return;
        if (step >= cfg.total) { finishRun(); return; }
        const textCol = colors[Math.floor(Math.random() * colors.length)];
        let inkCol = colors[Math.floor(Math.random() * colors.length)];
        if (Math.random() < cfg.conflict && inkCol.idx === textCol.idx) {
          inkCol = colors[(colors.indexOf(textCol) + 1) % colors.length];
        }
        isConflict = inkCol.idx !== textCol.idx;
        expectedIdx = inkCol.idx;
        wordEl.textContent = textCol.name;
        wordEl.style.color = inkCol.hex;
        metaEl.textContent = `认颜色 · ${step + 1} / ${cfg.total}`;
        trialStart = performance.now();
        step += 1;
      };

      const pickColor = (colIdx, btnEl) => {
        if (finished) return;
        playKeyClick();
        if (btnEl) { btnEl.classList.add('is-pressed'); setTimeout(() => btnEl.classList.remove('is-pressed'), 100); }
        const ok = colIdx === expectedIdx;
        const rt = performance.now() - trialStart;
        if (ok) hud.recordHit(rt, { conflict: isConflict });
        else hud.recordMiss('选墨色非字义', { conflict: isConflict, rt_ms: Math.round(rt) });
        flashFeedback(reticle, ok);
        nextTrial();
      };

      const btnMap = new Map();
      const keysWrap = h(
        'div',
        { class: 'rf-keys' },
        ...colors.map((c) => {
          const cap = cfg.count === 2 ? (c.idx === 0 ? '1 / ←' : '2 / →') : c.cap;
          const b = h(
            'button',
            { type: 'button', class: 'rf-key', style: 'min-width:118px;' },
            h('span', { class: 'rf-key__cap' }, cap),
            h('span', { style: `color:${c.hex};` }, c.name),
          );
          b.addEventListener('pointerdown', (e) => { e.preventDefault(); pickColor(c.idx, b); });
          btnMap.set(c.idx, b);
          return b;
        }),
      );

      const onDown = (e) => {
        if (e.repeat || finished) return;
        const k = e.key.toLowerCase();
        if (cfg.count === 2) {
          if (k === '1' || k === 'arrowleft' || k === 'a') { e.preventDefault(); pickColor(0, btnMap.get(0)); }
          else if (k === '2' || k === 'arrowright' || k === 'd') { e.preventDefault(); pickColor(1, btnMap.get(1)); }
          return;
        }
        if (k === '1' || k === 'arrowleft') { e.preventDefault(); pickColor(0, btnMap.get(0)); }
        else if (k === '2' || k === 'arrowdown') { e.preventDefault(); pickColor(1, btnMap.get(1)); }
        else if (k === '3' || k === 'arrowup') { e.preventDefault(); pickColor(2, btnMap.get(2)); }
        else if (k === '4' || k === 'arrowright') { e.preventDefault(); pickColor(3, btnMap.get(3)); }
      };

      stageEl.append(hud.el, reticle, keysWrap);
      window.addEventListener('keydown', onDown);
      hud.start();
      nextTrial();

      activeStop = () => { stopped = true; finished = true; hud.stop(); window.removeEventListener('keydown', onDown); };
    }, () => stopped);
    activeStop = () => { stopped = true; stopPrep(); };
  };

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '前额叶 · 扣带回'), ' · 冲动抑制'),
      h('p', { class: 'rf-brain-meaning' }, '打断惯性走神，午后醒一醒脑。'),
      h('h1', { class: 'rf-ready__title' }, '别念字，只看字的颜色'),
      h('p', { class: 'rf-ready__desc' }, '按数字键 1–4、方向键或直接点击对应颜色。'),
      buildDiffPicker(
        [
          { id: 'easy', label: '简单', sub: '红蓝 2 色 · 上限 82' },
          { id: 'normal', label: '普通', sub: '4 色 · 上限 91' },
          { id: 'hard', label: '困难', sub: '强干扰 · 冲宗师' },
        ],
        diff,
        (next) => { diff = next; },
      ),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); start(); } }, '开始一局'),
    ),
  );

  root.__cleanup = () => activeStop?.();
  return root;
}

/** 3. 连连看（Trail-Making · 仅空间点击保障视空间扫描有效，超时按完成率计分） */
export function createTrailView() {
  let diff = 'easy';
  const { root, stageEl, metaEl } = chamberShell('连连看', '按顺序点击画布节点 · 空格高亮提示下一个');
  const COORDS = [
    [12, 22], [32, 16], [54, 20], [76, 18],
    [88, 36], [16, 48], [38, 46], [62, 48],
    [84, 62], [14, 76], [34, 80], [56, 78],
    [76, 82], [24, 34], [68, 34], [46, 64],
  ];
  let activeStop = null;
  let stopped = false;

  const start = () => {
    const seq = {
      easy: ['1', '2', '3', '4', '5', '6', '7', '8'],
      normal: ['1', 'A', '2', 'B', '3', 'C', '4', 'D', '5', 'E', '6', 'F'],
      hard: ['1', 'A', '2', 'B', '3', 'C', '4', 'D', '5', 'E', '6', 'F', '7', 'G', '8', 'H'],
    }[diff];
    const limitSec = { easy: 30, normal: 45, hard: 55 }[diff];

    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      const hud = createGameHud({ totalSec: limitSec, onExpire: () => finishRun() });
      const shuffled = [...COORDS];
      for (let i = shuffled.length - 1; i > 0; i -= 1) {
        const j = Math.floor(Math.random() * (i + 1));
        [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
      }
      let nextIdx = 0;
      let hintsUsed = 0;
      let lastHitAt = performance.now();
      const board = h('div', { class: 'rf-trail-board' });

      const finishRun = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        window.removeEventListener('keydown', onSpaceHint);
        const completionRatio = nextIdx / Math.max(1, seq.length);
        const st = hud.getStats(diff, { completionRatio });
        renderGameResult(stageEl, {
          gameId: 'trail',
          gameName: '连连看',
          difficulty: diff,
          score: st.score,
          accuracy: st.accuracy,
          avgRtMs: st.avgRtMs,
          maxCombo: st.maxCombo,
          durationSec: st.elapsedSec,
          trials: st.trials,
          telemetry: { completed: nextIdx, total: seq.length, completion_ratio: Number(completionRatio.toFixed(3)), hints_used: hintsUsed },
          noteText: nextIdx < seq.length ? `时间到：完成 ${nextIdx}/${seq.length} 个节点` : `全清 ${seq.length} 节点`,
          onReplay: () => start(),
        });
      };

      const nodes = seq.map((label, i) => {
        const [xp, yp] = shuffled[i];
        const btn = h('button', { type: 'button', class: `rf-trail-node${i === 0 ? ' is-next-hint' : ''}`, style: `left:${xp}%;top:${yp}%;` }, label);
        btn.addEventListener('pointerdown', (e) => {
          e.preventDefault();
          if (finished) return;
          if (i !== nextIdx) {
            hud.recordMiss(`请先点 ${seq[nextIdx]}`);
            flashFeedback(board, false);
            return;
          }
          playKeyClick();
          const now = performance.now();
          hud.recordHit(now - lastHitAt);
          lastHitAt = now;
          btn.classList.remove('is-next-hint');
          btn.classList.add('is-done');
          nextIdx += 1;
          metaEl.textContent = `连连看 · ${nextIdx} / ${seq.length}`;
          if (nextIdx >= seq.length) finishRun();
        });
        return btn;
      });

      // 仅保留空格高亮提示下一个，移除键盘直接自动点击逃课
      const onSpaceHint = (e) => {
        if (e.repeat || finished) return;
        if (e.code === 'Space' && nodes[nextIdx]) {
          e.preventDefault();
          hintsUsed += 1;
          nodes[nextIdx].classList.add('is-next-hint');
        }
      };
      window.addEventListener('keydown', onSpaceHint);

      board.append(...nodes);
      stageEl.append(hud.el, board);
      hud.start();
      activeStop = () => { stopped = true; finished = true; hud.stop(); window.removeEventListener('keydown', onSpaceHint); };
    }, () => stopped);
    activeStop = () => { stopped = true; stopPrep(); };
  };

  stageEl.append(
    h(
      'div',
      { class: 'rf-ready' },
      h('div', { class: 'rf-brain-pill' }, h('span', { class: 'rt-brain__dot' }), '对应脑区：', h('strong', {}, '顶叶—视觉皮层'), ' · 视空间扫描'),
      h('p', { class: 'rf-brain-meaning' }, '让眼睛转一圈，散散盯屏的累。'),
      h('h1', { class: 'rf-ready__title' }, '按顺序把画布上的点连起来'),
      h('p', { class: 'rf-ready__desc' }, '简单档纯数字 1→8；普通与困难数字字母交替，按空格可高亮提示下一个位置。'),
      buildDiffPicker(
        [
          { id: 'easy', label: '简单', sub: '1→8 · 上限 82' },
          { id: 'normal', label: '普通', sub: '1-A..6-F · 上限 91' },
          { id: 'hard', label: '困难', sub: '1-A..8-H · 冲宗师' },
        ],
        diff,
        (next) => { diff = next; },
      ),
      h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); start(); } }, '开始一局'),
    ),
  );

  root.__cleanup = () => activeStop?.();
  return root;
}
