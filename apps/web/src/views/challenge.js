// 健脑房 v26 —— 「每日三关连闯」真一体化流水线（#/challenge · 收编 #/assess）
// 升级：退出二次轻确认 + 暂停/继续 + 新手 2 题热身 + 过场手动跳过/停留 + 漏按/误按显式区分 + 统一 pointerdown + 战报持久化

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { h } from './shell.js';
import { buildDiffPicker } from './focus-tasks.js';
import { runPrepCountdown, createGameHud, flashFeedback, buildChamberSoundBtn } from './game-engine.js';
import { iconSvg, tierBadgeSvg } from './visuals.js';
import { openPkQrModal, buildPkBanner, buildPkCompareCard } from './pk-ui.js?v=36';
import { stopEffects } from '../fx/index.js';

const SHAPES = ['circle', 'square', 'triangle', 'diamond', 'cross'];
const SHAPE_SVG = {
  circle: '<svg width="112" height="112" viewBox="0 0 116 116"><circle cx="58" cy="58" r="46" fill="currentColor"/><circle cx="58" cy="58" r="30" fill="none" stroke="#fffdf8" stroke-width="2" stroke-opacity="0.35"/></svg>',
  square: '<svg width="112" height="112" viewBox="0 0 116 116"><rect x="16" y="16" width="84" height="84" rx="12" fill="currentColor"/><rect x="30" y="30" width="56" height="56" rx="6" fill="none" stroke="#fffdf8" stroke-width="2" stroke-opacity="0.35"/></svg>',
  triangle: '<svg width="112" height="112" viewBox="0 0 116 116"><polygon points="58,12 106,98 10,98" fill="currentColor"/></svg>',
  diamond: '<svg width="112" height="112" viewBox="0 0 116 116"><polygon points="58,8 108,58 58,108 8,58" fill="currentColor"/></svg>',
  cross: '<svg width="112" height="112" viewBox="0 0 116 116"><path d="M44 12H72V44H104V72H72V104H44V72H12V44H44V12Z" fill="currentColor"/></svg>',
};
const COLORS = [
  { idx: 0, cap2: '1 / ←', cap4: '1 / ←', name: '红', hex: '#b0381e' },
  { idx: 1, cap2: '2 / →', cap4: '2 / ↓', name: '蓝', hex: '#1a5a84' },
  { idx: 2, cap2: '', cap4: '3 / ↑', name: '绿', hex: '#1b6f56' },
  { idx: 3, cap2: '', cap4: '4 / →', name: '橙', hex: '#b55400' },
];
const WAR_CACHE_KEY = 'resnap.last_war_report';
const SEEN_KEY = 'resnap.chal.seen';

function loadCachedWar() {
  try {
    const raw = sessionStorage.getItem(WAR_CACHE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}
function saveCachedWar(obj) {
  try { sessionStorage.setItem(WAR_CACHE_KEY, JSON.stringify(obj)); } catch { /* ignore */ }
}

export default function challengeView() {
  let diff = 'normal';
  let activePk = null;
  let pkCompare = null;
  const hashQuery = (location.hash.split('?')[1] || '');
  const pkSlug = new URLSearchParams(hashQuery).get('pk') || '';
  let withWarmup = false;
  try { withWarmup = localStorage.getItem(SEEN_KEY) !== '1'; } catch { /* ignore */ }

  let stopped = false;
  let inActiveRun = false;
  let paused = false;
  let onPauseToggle = null;
  let activeCleanup = null;
  const stageResults = [];

  const stepEls = [
    h('span', { class: 'rf-chal-step' }, '1 记图形'),
    h('span', { class: 'rf-chal-step' }, '2 看箭头'),
    h('span', { class: 'rf-chal-step' }, '3 认颜色'),
  ];
  const stepsBar = h('div', { class: 'rf-chal-steps' }, stepEls[0], '→', stepEls[1], '→', stepEls[2]);
  const stageEl = h('main', { class: 'rf-stage', id: 'main', tabindex: '-1' });

  const confirmBar = h('div', { class: 'rf-confirm-bar', style: 'display:none;' });
  const pauseBtn = h(
    'button',
    {
      type: 'button',
      class: 'rf-sound-mini',
      style: 'display:none;',
      onClick: () => {
        playKeyClick();
        onPauseToggle?.();
      },
    },
    iconSvg('pause', 14),
    '暂停',
  );

  const showExitConfirm = () => {
    if (!inActiveRun) { location.hash = '#/'; return; }
    if (!paused) onPauseToggle?.(true);
    confirmBar.style.display = 'flex';
    confirmBar.replaceChildren(
      h('span', {}, '当前正在挑战中，现在退出会丢失本轮三关进度。'),
      h(
        'div',
        { class: 'rf-confirm-bar__acts' },
        h('button', {
          type: 'button',
          class: 'rf-sound-mini is-on',
          onClick: () => {
            playKeyClick();
            confirmBar.style.display = 'none';
            onPauseToggle?.(false);
          },
        }, '继续挑战'),
        h('a', {
          class: 'rf-sound-mini',
          href: '#/',
          onClick: () => { inActiveRun = false; },
        }, '确认退出'),
      ),
    );
  };

  const backBtn = h(
    'a',
    {
      class: 'rf-back',
      href: '#/',
      onClick: (e) => {
        if (inActiveRun) {
          e.preventDefault();
          showExitConfirm();
        }
      },
    },
    iconSvg('arrow-left', 15),
    '回主页',
  );

  const footEl = h(
    'footer',
    { class: 'rf-foot', style: 'display:none;' },
    h('span', {}, '空格 · ←/→（A/D）· 1–4 · P 暂停'),
  );

  const root = h(
    'div',
    { class: 'rf-chamber' },
    h(
      'header',
      { class: 'rf-top' },
      backBtn,
      stepsBar,
      h('div', { class: 'rf-top__right' }, pauseBtn, buildChamberSoundBtn()),
    ),
    confirmBar,
    stageEl,
    footEl,
  );

  const setActiveStep = (idx) => {
    stepEls.forEach((el, i) => {
      el.classList.toggle('is-cur', i === idx);
      el.classList.toggle('is-done', i < idx);
      const base = ['1 记图形', '2 看箭头', '3 认颜色'][i];
      el.replaceChildren(i < idx ? iconSvg('check', 13) : '', i < idx ? ` ${base.slice(2)}` : base);
    });
  };

  // 可跳过、可停留的过场卡片
  const showIntermission = async (stageIdx, payload, nextFn, nextTitle) => {
    pauseBtn.style.display = 'none';
    onPauseToggle = null;
    let apiRes = null;
    try {
      apiRes = await api.submitGameScore({
        game_id: payload.gameId,
        difficulty: diff,
        score: payload.score,
        accuracy: payload.accuracy,
        avg_rt_ms: payload.avgRtMs,
        max_combo: payload.maxCombo,
        duration_sec: payload.durationSec,
        trials: payload.trials,
      });
    } catch { /* ignore */ }
    const finalScore = typeof apiRes?.score === 'number' ? apiRes.score : payload.score;
    stageResults.push({ ...payload, score: finalScore, apiRes });
    if (stopped) return;

    if (!nextFn) {
      inActiveRun = false;
      renderWarReport(stageResults);
      return;
    }

    const pctTxt = apiRes ? `超过全网 ${apiRes.percentile}% 玩家` : '本地暂存 · 同步失败';
    let hold = false;
    let leftMs = 3000;
    const barFill = h('div', { class: 'rf-hud__bar-fill', style: 'width:100%;' });
    const goNow = () => {
      clearInterval(iv);
      if (!stopped) nextFn();
    };
    const holdBtn = h(
      'button',
      {
        type: 'button',
        class: 'rf-sound-mini',
        onClick: () => {
          playKeyClick();
          hold = !hold;
          holdBtn.textContent = hold ? '已停留（点继续）' : '停留查看';
        },
      },
      '停留查看',
    );

    stageEl.innerHTML = '';
    stageEl.append(
      h(
        'div',
        { class: 'rf-flash' },
        h('div', { class: 'rf-prep__eyebrow' }, `第 ${stageIdx + 1} / 3 关完成 · ${payload.gameName}`),
        h('div', { class: 'rf-flash__score' }, String(Math.round(finalScore))),
        h('div', { class: 'rf-flash__pct' }, `${pctTxt}${apiRes?.is_pb ? ' · 新纪录 PB' : ''}`),
        h('div', { class: 'rf-hud__bar', style: 'max-width:260px;margin:4px 0;' }, barFill),
        h(
          'div',
          { class: 'rf-flash__acts' },
          h('button', { type: 'button', class: 'rf-ready__btn', style: 'min-width:160px;min-height:44px;', onClick: () => { playKeyClick(); goNow(); } }, `进入 ${nextTitle} →`),
          holdBtn,
        ),
      ),
    );

    const iv = setInterval(() => {
      if (stopped) { clearInterval(iv); return; }
      if (hold) return;
      leftMs -= 100;
      barFill.style.width = `${Math.max(0, (leftMs / 3000) * 100).toFixed(0)}%`;
      if (leftMs <= 0) goNow();
    }, 100);
    activeCleanup = () => clearInterval(iv);
  };

  // 快速 2 题新手热身示范（不计分，随时可跳过）
  const runWarmup = (onDone) => {
    stageEl.innerHTML = '';
    let step = 0;
    const status = h('div', { class: 'rf-stage-tip' }, '热身 1/2：连续看到两个一样的圆形，按空格或点下方按钮');
    const visual = h('div', { class: 'rf-reticle', style: 'width:210px;height:210px;' });
    const stim = h('div', { class: 'rf-reticle__stim', 'data-on': '1' });
    stim.innerHTML = SHAPE_SVG.circle;
    visual.append(stim);
    const actBtn = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, 'SPACE'), h('span', {}, '一样！按一下试试'));
    const skipBtn = h('button', { type: 'button', class: 'rf-res__link', onClick: () => { cleanup(); onDone(); } }, '跳过热身，直接开战 →');

    const advance = () => {
      playKeyClick();
      step += 1;
      if (step === 1) {
        flashFeedback(visual, true);
        status.textContent = '热身 2/2：看到中间箭头朝右「← ← → ← ←」，按 → 或 D';
        stim.innerHTML = '<span style="font-family:var(--mono);font-size:28px;letter-spacing:0.12em;">← ← <strong style="color:var(--accent-teal);">→</strong> ← ←</span>';
        actBtn.replaceChildren(h('span', { class: 'rf-key__cap' }, '→ / D'), h('span', {}, '中间朝右'));
      } else {
        flashFeedback(visual, true);
        cleanup();
        onDone();
      }
    };

    const onKey = (e) => {
      if (e.repeat) return;
      if (step === 0 && (e.code === 'Space' || e.key === 'Enter')) { e.preventDefault(); advance(); }
      else if (step === 1 && (e.key === 'ArrowRight' || e.key.toLowerCase() === 'd')) { e.preventDefault(); advance(); }
    };
    const cleanup = () => window.removeEventListener('keydown', onKey);
    window.addEventListener('keydown', onKey);
    actBtn.addEventListener('pointerdown', (e) => { e.preventDefault(); advance(); });

    stageEl.append(
      h('div', { class: 'rf-prep__eyebrow' }, '快速上手热身（不计分）'),
      status,
      visual,
      h('div', { class: 'rf-keys' }, actBtn),
      skipBtn,
    );
    activeCleanup = cleanup;
  };

  // 第 1 关：记图形（10 题 · 28s，显式区分首题记忆、漏按与误按）
  const runStage1 = () => {
    setActiveStep(0);
    inActiveRun = true;
    const nBack = diff === 'easy' ? 1 : 2;
    const total = 10;
    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      paused = false;
      const hud = createGameHud({ totalSec: 28, onExpire: () => done() });
      const tipEl = h('div', { class: 'rf-stage-tip' }, nBack === 1 ? '第 1 题先记住这个图形（无需按键）' : '前 2 题先记住图形顺序（无需按键）');
      const stimBox = h('div', { class: 'rf-reticle__stim', 'data-on': '0' });
      const reticle = h('div', { class: 'rf-reticle' }, h('div', { class: 'rf-reticle__cross' }, '+'), stimBox);
      const btn = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, 'SPACE'), h('span', {}, nBack === 1 ? '和上一个一样' : '和两步前一样'));
      const pauseMask = h('div', { class: 'rf-ready', style: 'display:none;' },
        h('h2', { class: 'rf-ready__title' }, '已暂停'),
        h('p', { class: 'rf-ready__desc' }, '歇一口气，准备好继续当前关卡。'),
        h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => setPaused(false) }, '继续挑战'),
      );
      stageEl.append(hud.el, tipEl, reticle, h('div', { class: 'rf-keys' }, btn), pauseMask);

      const seq = [];
      for (let i = 0; i < total; i += 1) {
        const match = i >= nBack && Math.random() < 0.45;
        if (match) seq.push({ shape: seq[i - nBack].shape, isTarget: true });
        else {
          const avoid = i >= nBack ? seq[i - nBack].shape : null;
          const pool = SHAPES.filter((s) => s !== avoid);
          seq.push({ shape: pool[Math.floor(Math.random() * pool.length)], isTarget: false });
        }
      }

      let idx = 0;
      let curTarget = false;
      let responded = false;
      let t0 = 0;
      const timers = [];

      const setPaused = (force) => {
        const next = typeof force === 'boolean' ? force : !paused;
        paused = next;
        if (paused) {
          hud.pause();
          timers.forEach(clearTimeout);
          timers.length = 0;
          pauseMask.style.display = 'flex';
          reticle.style.display = 'none';
          btn.parentElement.style.display = 'none';
          pauseBtn.replaceChildren(iconSvg('play', 14), '继续');
        } else {
          pauseMask.style.display = 'none';
          reticle.style.display = 'grid';
          btn.parentElement.style.display = 'flex';
          pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
          hud.resume();
          timers.push(setTimeout(step, 500));
        }
      };
      pauseBtn.style.display = 'inline-flex';
      pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
      onPauseToggle = setPaused;

      const done = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        timers.forEach(clearTimeout);
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        showIntermission(0, { gameId: 'nback', gameName: '记图形', ...st, durationSec: st.elapsedSec }, runStage2, '第 2 关 看箭头');
      };

      const act = () => {
        if (finished || paused || responded || idx <= nBack) {
          if (idx <= nBack && !paused && !finished) {
            hud.showEcho(null, true, '前几题先记住图形');
          }
          return;
        }
        responded = true;
        playKeyClick();
        if (curTarget) {
          hud.recordHit(performance.now() - t0, { is_target: true });
          flashFeedback(reticle, true);
        } else {
          hud.recordMiss('误按了', { is_target: false, false_alarm: true });
          flashFeedback(reticle, false);
        }
      };
      const onKey = (e) => {
        if (e.repeat) return;
        if (e.key.toLowerCase() === 'p' || e.key === 'Escape') { e.preventDefault(); setPaused(); return; }
        if ((e.code === 'Space' || e.key === 'Enter') && !paused) { e.preventDefault(); act(); }
      };
      window.addEventListener('keydown', onKey);
      btn.addEventListener('pointerdown', (e) => { e.preventDefault(); act(); });

      const step = () => {
        if (finished || stopped || paused) return;
        if (idx > nBack && !responded) {
          if (curTarget) hud.recordMiss('漏按了', { is_target: true });
          else hud.recordCorrectReject({ is_target: false });
        }
        if (idx >= seq.length) { done(); return; }
        curTarget = seq[idx].isTarget;
        responded = false;
        t0 = performance.now();
        tipEl.textContent = idx < nBack ? `先记住第 ${idx + 1} 个图形` : `第 ${idx + 1} / ${seq.length} 题 · 一样就按空格`;
        stimBox.innerHTML = SHAPE_SVG[seq[idx].shape];
        stimBox.dataset.on = '1';
        idx += 1;
        timers.push(setTimeout(() => { stimBox.dataset.on = '0'; }, 780));
        timers.push(setTimeout(step, 1680));
      };
      hud.start();
      timers.push(setTimeout(step, 200));
      activeCleanup = () => { finished = true; hud.stop(); timers.forEach(clearTimeout); window.removeEventListener('keydown', onKey); };
    }, () => stopped, nBack === 1 ? '第 1 关 · 和上一个一样按空格' : '第 1 关 · 和两步前一样按空格');
    activeCleanup = stopPrep;
  };

  // 第 2 关：看箭头（14 题 · 25s）
  const runStage2 = () => {
    setActiveStep(1);
    const total = 14;
    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      paused = false;
      const hud = createGameHud({ totalSec: 25, onExpire: () => done() });
      const cells = Array.from({ length: 5 }, (_, i) => h('span', { class: `rf-arrow${i === 2 ? ' rf-arrow--center' : ''}` }, ''));
      const row = h('div', { class: 'rf-flanker-row' }, ...cells);
      const btnL = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '← / A'), h('span', {}, '朝左'));
      const btnR = h('button', { type: 'button', class: 'rf-key' }, h('span', { class: 'rf-key__cap' }, '→ / D'), h('span', {}, '朝右'));
      const pauseMask = h('div', { class: 'rf-ready', style: 'display:none;' },
        h('h2', { class: 'rf-ready__title' }, '已暂停'),
        h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => setPaused(false) }, '继续挑战'),
      );
      stageEl.append(hud.el, row, h('div', { class: 'rf-keys' }, btnL, btnR), pauseMask);

      let step = 0;
      let expected = -1;
      let isConflict = false;
      let t0 = 0;
      let timer = null;
      let locked = false;

      const setPaused = (force) => {
        const nextPaused = typeof force === 'boolean' ? force : !paused;
        paused = nextPaused;
        if (paused) {
          hud.pause();
          clearTimeout(timer);
          pauseMask.style.display = 'flex';
          row.style.display = 'none';
          btnL.parentElement.style.display = 'none';
          pauseBtn.replaceChildren(iconSvg('play', 14), '继续');
        } else {
          pauseMask.style.display = 'none';
          row.style.display = 'flex';
          btnL.parentElement.style.display = 'flex';
          pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
          hud.resume();
          // 恢复时换新题，杜绝暂停看题思考漏洞
          step = Math.max(0, step - 1);
          next();
        }
      };
      pauseBtn.style.display = 'inline-flex';
      pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
      onPauseToggle = setPaused;

      const done = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        clearTimeout(timer);
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        showIntermission(1, { gameId: 'flanker', gameName: '看箭头', ...st, durationSec: st.elapsedSec }, runStage3, '第 3 关 认颜色');
      };

      const next = () => {
        if (finished || stopped || paused) return;
        if (step >= total) { done(); return; }
        locked = false;
        expected = Math.random() < 0.5 ? -1 : 1;
        const c = expected === -1 ? '←' : '→';
        isConflict = Math.random() < 0.62;
        const f = isConflict ? (c === '←' ? '→' : '←') : c;
        cells.forEach((el, k) => { el.textContent = k === 2 ? c : f; });
        t0 = performance.now();
        step += 1;
      };

      const ans = (d) => {
        if (finished || paused || locked) return;
        locked = true;
        playKeyClick();
        const ok = d === expected;
        const rt = performance.now() - t0;
        if (ok) hud.recordHit(rt, { conflict: isConflict });
        else hud.recordMiss('看中间箭头', { conflict: isConflict, rt_ms: Math.round(rt) });
        flashFeedback(row, ok);
        clearTimeout(timer);
        timer = setTimeout(next, 100);
      };

      const onKey = (e) => {
        if (e.repeat || finished) return;
        const tag = (e.target?.tagName || '').toLowerCase();
        if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
        const k = (e.key || '').toLowerCase();
        const c = e.code || '';
        if (c === 'KeyP' || c === 'Escape' || k === 'p' || e.key === 'Escape') { e.preventDefault(); setPaused(); return; }
        if (paused) return;
        if (c === 'ArrowLeft' || c === 'KeyA' || c === 'KeyF' || k === 'arrowleft' || k === 'a' || k === 'f') { e.preventDefault(); ans(-1); }
        else if (c === 'ArrowRight' || c === 'KeyD' || c === 'KeyJ' || k === 'arrowright' || k === 'd' || k === 'j') { e.preventDefault(); ans(1); }
      };
      window.addEventListener('keydown', onKey);
      btnL.addEventListener('pointerdown', (e) => { e.preventDefault(); ans(-1); });
      btnR.addEventListener('pointerdown', (e) => { e.preventDefault(); ans(1); });

      hud.start();
      next();
      activeCleanup = () => { finished = true; hud.stop(); clearTimeout(timer); window.removeEventListener('keydown', onKey); };
    }, () => stopped, '第 2 关 · 只看中间箭头，按 ← / →');
    activeCleanup = stopPrep;
  };

  // 第 3 关：认颜色（12 题 · 25s · 统一 pointerdown）
  const runStage3 = () => {
    setActiveStep(2);
    const total = 12;
    const count = diff === 'easy' ? 2 : 4;
    const palette = COLORS.slice(0, count);
    const stopPrep = runPrepCountdown(stageEl, () => {
      if (stopped) return;
      stageEl.innerHTML = '';
      let finished = false;
      paused = false;
      const hud = createGameHud({ totalSec: 25, onExpire: () => done() });
      const wordEl = h('div', { class: 'rf-stroop-word' }, '');
      const reticle = h('div', { class: 'rf-reticle', style: 'width:246px;height:246px;' }, wordEl);
      const pauseMask = h('div', { class: 'rf-ready', style: 'display:none;' },
        h('h2', { class: 'rf-ready__title' }, '已暂停'),
        h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => setPaused(false) }, '继续挑战'),
      );

      let step = 0;
      let expected = 0;
      let isConflict = false;
      let t0 = 0;

      const setPaused = (force) => {
        const nextPaused = typeof force === 'boolean' ? force : !paused;
        paused = nextPaused;
        if (paused) {
          hud.pause();
          pauseMask.style.display = 'flex';
          reticle.style.display = 'none';
          keysWrap.style.display = 'none';
          pauseBtn.replaceChildren(iconSvg('play', 14), '继续');
        } else {
          pauseMask.style.display = 'none';
          reticle.style.display = 'grid';
          keysWrap.style.display = 'flex';
          pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
          hud.resume();
          // 恢复时换新题，杜绝暂停偷看思考漏洞
          step = Math.max(0, step - 1);
          next();
        }
      };
      pauseBtn.style.display = 'inline-flex';
      pauseBtn.replaceChildren(iconSvg('pause', 14), '暂停');
      onPauseToggle = setPaused;

      const done = () => {
        if (finished || stopped) return;
        finished = true;
        hud.stop();
        window.removeEventListener('keydown', onKey);
        const st = hud.getStats(diff);
        showIntermission(2, { gameId: 'stroop', gameName: '认颜色', ...st, durationSec: st.elapsedSec }, null, '');
      };

      const next = () => {
        if (finished || stopped || paused) return;
        if (step >= total) { done(); return; }
        const tc = palette[Math.floor(Math.random() * palette.length)];
        let ic = palette[Math.floor(Math.random() * palette.length)];
        if (Math.random() < 0.74 && ic.idx === tc.idx) ic = palette[(palette.indexOf(tc) + 1) % palette.length];
        isConflict = ic.idx !== tc.idx;
        expected = ic.idx;
        wordEl.textContent = tc.name;
        wordEl.style.color = ic.hex;
        t0 = performance.now();
        step += 1;
      };

      const pick = (ci) => {
        if (finished || paused) return;
        playKeyClick();
        const ok = ci === expected;
        const rt = performance.now() - t0;
        if (ok) hud.recordHit(rt, { conflict: isConflict });
        else hud.recordMiss('选墨色非字义', { conflict: isConflict, rt_ms: Math.round(rt) });
        flashFeedback(reticle, ok);
        next();
      };

      const keysWrap = h(
        'div',
        { class: 'rf-keys' },
        ...palette.map((c) => {
          const btn = h(
            'button',
            { type: 'button', class: 'rf-key', style: 'min-width:116px;' },
            h('span', { class: 'rf-key__cap' }, count === 2 ? c.cap2 : c.cap4),
            h('span', { style: `color:${c.hex};` }, c.name),
          );
          btn.addEventListener('pointerdown', (e) => { e.preventDefault(); pick(c.idx); });
          return btn;
        }),
      );

      const onKey = (e) => {
        if (e.repeat || finished) return;
        const k = e.key.toLowerCase();
        if (k === 'p' || e.key === 'Escape') { e.preventDefault(); setPaused(); return; }
        if (paused) return;
        if (count === 2) {
          if (k === '1' || k === 'arrowleft' || k === 'a') { e.preventDefault(); pick(0); }
          else if (k === '2' || k === 'arrowright' || k === 'd') { e.preventDefault(); pick(1); }
          return;
        }
        if (k === '1' || k === 'arrowleft') { e.preventDefault(); pick(0); }
        else if (k === '2' || k === 'arrowdown') { e.preventDefault(); pick(1); }
        else if (k === '3' || k === 'arrowup') { e.preventDefault(); pick(2); }
        else if (k === '4' || k === 'arrowright') { e.preventDefault(); pick(3); }
      };

      stageEl.append(hud.el, reticle, keysWrap, pauseMask);
      window.addEventListener('keydown', onKey);
      hud.start();
      next();
      activeCleanup = () => { finished = true; hud.stop(); window.removeEventListener('keydown', onKey); };
    }, () => stopped, '最终关 · 别念字，选字的颜色');
    activeCleanup = stopPrep;
  };

  // 今日综合战报（持久化入库 + 每行可点击直达短板单练）
  const renderWarReport = async (results, { fromCache = false } = {}) => {
    setActiveStep(3);
    pauseBtn.style.display = 'none';
    confirmBar.style.display = 'none';
    const avgScore = Math.round(results.reduce((a, b) => a + b.score, 0) / Math.max(1, results.length));
    let prof = null;
    try { prof = await api.gamesProfile(); } catch { /* ignore */ }

    const tier = prof?.tier || { name: '锐焦', color: '#13666e', next_name: '破壁', points_to_next: 5, progress_pct: 60 };
    const pct = prof?.composite_percentile ?? 72;
    const rankStr = prof?.rank_pos ? `全站排名 #${prof.rank_pos} / ${prof.total_players}` : '已入全站榜单';
    const streakStr = prof?.streak_days ? `连续活跃第 ${prof.streak_days} 天` : '今日首次打卡';
    const nextText = tier.next_name ? `距「${tier.next_name}」还差 ${tier.points_to_next} 分` : '已达最高段位「宗师」';

    if (!fromCache) {
      const stagesPayload = results.map((r) => ({
        game_id: r.gameId,
        game_name: r.gameName,
        score: Math.round(r.score),
        accuracy: r.accuracy,
        max_combo: r.maxCombo,
        percentile: r.apiRes?.percentile ?? null,
        is_pb: Boolean(r.apiRes?.is_pb),
      }));
      saveCachedWar({ avgScore, tier, pct, stages: stagesPayload, difficulty: diff, at: new Date().toISOString() });
      api.saveChallengeRun({
        difficulty: diff,
        avg_score: avgScore,
        tier_name: tier.name,
        percentile: pct,
        stages: stagesPayload,
      }).catch(() => {});

      if (activePk?.slug) {
        try {
          pkCompare = await api.acceptPkChallenge(activePk.slug, {
            avg_score: avgScore,
            stages: stagesPayload.map((s) => ({
              game_id: s.game_id,
              game_name: s.game_name,
              score: s.score,
              accuracy: s.accuracy || 0,
              max_combo: s.max_combo || 0,
            })),
          });
        } catch { /* ignore */ }
      }
    }

    const qrBtn = h('button', {
      type: 'button',
      class: 'rf-ready__btn',
      onClick: () => {
        playKeyClick();
        openPkQrModal({
          difficulty: diff,
          avgScore,
          tierName: tier.name,
          stages: results,
        });
      },
    }, '生成擂台二维码');

    stageEl.innerHTML = '';
    stageEl.append(
      h(
        'div',
        { class: 'rf-res' },
        pkCompare ? buildPkCompareCard(pkCompare) : null,
        h(
          'div',
          {},
          h('div', { class: 'rf-res__kicker' }, `今日三关连闯战报 · ${streakStr}`),
          h(
            'div',
            { class: 'rf-res__score-row' },
            h('strong', { class: 'rf-res__num' }, String(avgScore)),
            h('span', { class: 'rf-res__unit' }, '/ 100'),
            h('span', { class: 'rf-res__tier' }, tierBadgeSvg(tier.name, 16), `${tier.name}段位`),
          ),
          h('div', { class: 'rf-res__pct' }, `超过全网 ${pct}% 的玩家 · ${rankStr}`),
          h(
            'div',
            { class: 'rf-tier-bar' },
            h('div', { class: 'rf-tier-bar__meta' }, h('span', {}, `当前段位：${tier.name}`), h('span', {}, nextText)),
            h('div', { class: 'rf-tier-bar__track' }, h('div', { class: 'rf-tier-bar__fill', style: `width:${tier.progress_pct}%;background:${tier.color};` })),
          ),
        ),
        h(
          'div',
          { class: 'rf-war-list' },
          ...results.map((r) => {
            const gid = r.gameId || r.game_id;
            const gname = r.gameName || r.game_name;
            const acc = r.accuracy ?? 0;
            const combo = r.maxCombo ?? r.max_combo ?? 0;
            const rPct = r.apiRes?.percentile ?? r.percentile;
            const isPb = r.apiRes?.is_pb ?? r.is_pb;
            return h(
              'a',
              {
                class: 'rf-war-row',
                href: `#/train/${gid}`,
                'data-fx-label': `${gname} · 点击单练`,
                'data-fx-sub': `命中 ${Math.round(acc * 100)}% · 连击 ×${combo}${isPb ? ' · 新纪录' : ''}`,
              },
              h('span', { style: 'font-weight:600;' }, gname),
              h('span', { class: 'rf-war-row__meta' }, `命中 ${Math.round(acc * 100)}% · 连击 ×${combo}${isPb ? ' · 新纪录' : ''}`),
              h('strong', {}, `${Math.round(r.score)}`),
              h('span', { class: 'rf-war-row__pct' }, rPct != null ? `${rPct}%` : '已记'),
            );
          }),
        ),
        h(
          'div',
          { class: 'rf-res__acts' },
          qrBtn,
          h('a', { class: 'rf-res__link', href: '#/strategy' }, '策略复盘 →'),
          h('a', { class: 'rf-res__link', href: '#/rank' }, '排行榜 →'),
        ),
      ),
    );
  };

  // 开场准备门（极简零废话：三档单行 + 悬停规则 + 单一主按钮）
  const warmupCheck = h('input', { type: 'checkbox', checked: withWarmup ? 'checked' : undefined });
  warmupCheck.checked = withWarmup;
  warmupCheck.addEventListener('change', () => { withWarmup = warmupCheck.checked; });

  const lastWarBtn = h('button', {
    type: 'button',
    class: 'rf-res__link',
    style: 'display:none;',
    onClick: () => {
      playKeyClick();
      const cached = loadCachedWar();
      if (cached?.stages?.length) renderWarReport(cached.stages, { fromCache: true });
    },
  }, '上次战报 →');

  const cached = loadCachedWar();
  if (cached?.stages?.length) {
    lastWarBtn.style.display = 'inline-flex';
  } else {
    api.latestChallengeRun().then((run) => {
      if (run?.stages?.length) {
        saveCachedWar(run);
        lastWarBtn.style.display = 'inline-flex';
      }
    }).catch(() => {});
  }

  const startPipeline = () => {
    playKeyClick();
    try { localStorage.setItem(SEEN_KEY, '1'); } catch { /* ignore */ }
    stageResults.length = 0;
    root.dataset.mode = 'training';
    stopEffects();
    footEl.style.display = 'flex';
    if (withWarmup) runWarmup(() => runStage1());
    else runStage1();
  };

  const readyCard = h(
    'div',
    { class: 'rf-ready' },
    h('h1', { class: 'rf-ready__title' }, '连闯三关，测出今日段位'),
    buildDiffPicker(
      [
        { id: 'easy', label: '简单', sub: '1-back · 上限 82' },
        { id: 'normal', label: '普通', sub: '2-back · 上限 91' },
        { id: 'hard', label: '困难', sub: '高速 · 冲宗师' },
      ],
      diff,
      (next) => { diff = next; },
    ),
    h('label', { class: 'rf-warmup-toggle' }, warmupCheck, h('span', {}, '先热身 2 题')),
    h('button', { type: 'button', class: 'rf-ready__btn', onClick: startPipeline }, '开始今日三关挑战'),
    lastWarBtn,
  );
  stageEl.append(readyCard);

  if (pkSlug) {
    api.getPkChallenge(pkSlug).then((pk) => {
      if (stopped || !pk?.slug) return;
      activePk = pk;
      diff = pk.difficulty || 'normal';
      const banner = buildPkBanner(pk);
      const startBtnEl = readyCard.querySelector('.rf-ready__btn');
      const diffEl = readyCard.querySelector('.rf-diff');
      if (diffEl) diffEl.style.display = 'none';
      if (startBtnEl) startBtnEl.textContent = '接受挑战，开始三关 →';
      readyCard.prepend(banner);
    }).catch(() => {});
  }

  root.__cleanup = () => {
    stopped = true;
    inActiveRun = false;
    activeCleanup?.();
  };
  return root;
}
