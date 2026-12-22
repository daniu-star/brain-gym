// 健脑房 v26 —— 统一游戏引擎（3-2-1 准备 + 可暂停 HUD + 试次明细分发 + 服务端权威计分与段位徽章结算）

import { api } from '../api.js';
import { playKeyClick, playCountdownTick, playHitPop, isSoundOn, toggleSound } from '../fx/audio.js';
import { h } from './shell.js';
import { iconSvg, tierBadgeSvg } from './visuals.js';

/** 静室右上角极简音效开关（SVG 图标） */
export function buildChamberSoundBtn() {
  const renderContent = (on) => [iconSvg(on ? 'sound-on' : 'sound-off', 15), on ? '音效开' : '静音'];
  const btn = h(
    'button',
    {
      type: 'button',
      class: `rf-sound-mini${isSoundOn() ? ' is-on' : ''}`,
      'aria-pressed': isSoundOn() ? 'true' : 'false',
      onClick: () => {
        const on = toggleSound();
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.replaceChildren(...renderContent(on));
      },
    },
    ...renderContent(isSoundOn()),
  );
  return btn;
}

/** 3-2-1 居中开局准备倒计时 */
export function runPrepCountdown(stageEl, onDone, isStopped = () => false, subtitle = '放轻松，跟着节奏来') {
  let n = 3;
  const numEl = h('div', { class: 'rf-prep__num' }, '3');
  const wrap = h(
    'div',
    { class: 'rf-prep' },
    h('div', { class: 'rf-prep__eyebrow' }, '准备开始'),
    numEl,
    h('div', { class: 'rf-prep__hint' }, subtitle),
  );
  stageEl.innerHTML = '';
  stageEl.append(wrap);
  playCountdownTick(false);

  const timers = [];
  const tick = () => {
    if (isStopped()) return;
    n -= 1;
    if (n <= 0) {
      playCountdownTick(true);
      onDone();
      return;
    }
    numEl.textContent = String(n);
    numEl.classList.remove('is-pop');
    void numEl.offsetWidth;
    numEl.classList.add('is-pop');
    playCountdownTick(false);
    timers.push(setTimeout(tick, 560));
  };
  timers.push(setTimeout(tick, 560));
  return () => timers.forEach(clearTimeout);
}

/** 局内统一 HUD：支持 pause/resume、试次明细分发、漏按/误按显式反馈 */
export function createGameHud({ totalSec = 60, onExpire = null } = {}) {
  let remainMs = totalSec * 1000;
  let lastUrgentSec = 6;
  let timer = null;
  let lastTickAt = 0;
  let elapsedAccumMs = 0;
  let paused = false;

  let hits = 0;
  let misses = 0;
  let falseAlarms = 0;
  let correctRejects = 0;
  let combo = 0;
  let maxCombo = 0;
  const rts = [];
  const trials = [];

  const timeEl = h('span', { class: 'rf-hud__time' }, fmtSec(totalSec));
  const echoEl = h('span', { class: 'rf-hud__echo' }, '');
  const comboEl = h('span', { class: 'rf-hud__combo' }, '');
  const hitEl = h('span', { class: 'rf-hud__hits' }, '命中 0');
  const barFill = h('div', { class: 'rf-hud__bar-fill', style: 'width:100%;' });
  const wrap = h(
    'div',
    { class: 'rf-hud' },
    h(
      'div',
      { class: 'rf-hud__top' },
      h('div', { class: 'rf-hud__left' }, timeEl, hitEl),
      echoEl,
      comboEl,
    ),
    h('div', { class: 'rf-hud__bar' }, barFill),
  );

  let echoTimer = null;
  const showEcho = (rtMs, ok, customLabel = null) => {
    clearTimeout(echoTimer);
    if (!ok) {
      echoEl.textContent = customLabel || '偏了一点';
      echoEl.className = 'rf-hud__echo is-miss is-show';
    } else if (customLabel) {
      echoEl.textContent = customLabel;
      echoEl.className = 'rf-hud__echo is-hit is-show';
    } else if (typeof rtMs === 'number' && rtMs > 80 && rtMs < 9000) {
      const ms = Math.round(rtMs);
      const tag = ms <= 420 ? '极快' : (ms <= 680 ? '流畅' : '稳健');
      echoEl.textContent = `${ms}ms · ${tag}`;
      echoEl.className = 'rf-hud__echo is-hit is-show';
    } else {
      echoEl.textContent = '命中';
      echoEl.className = 'rf-hud__echo is-hit is-show';
    }
    echoTimer = setTimeout(() => echoEl.classList.remove('is-show'), 480);
  };

  function fmtSec(sec) {
    const s = Math.max(0, Math.ceil(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  const syncCombo = () => {
    hitEl.textContent = `命中 ${hits}`;
    if (combo >= 2) {
      comboEl.textContent = `Combo ×${combo}`;
      comboEl.classList.add('is-on');
      comboEl.classList.remove('is-pop');
      void comboEl.offsetWidth;
      comboEl.classList.add('is-pop');
    } else {
      comboEl.textContent = '';
      comboEl.classList.remove('is-on');
    }
  };

  const start = () => {
    paused = false;
    lastTickAt = performance.now();
    if (timer) clearInterval(timer);
    timer = setInterval(() => {
      if (paused) return;
      const now = performance.now();
      const dt = Math.min(400, Math.max(0, now - lastTickAt));
      lastTickAt = now;
      elapsedAccumMs += dt;
      remainMs = Math.max(0, totalSec * 1000 - elapsedAccumMs);
      const secLeft = remainMs / 1000;
      const ceilSec = Math.ceil(secLeft);
      timeEl.textContent = fmtSec(secLeft);
      barFill.style.width = `${Math.max(0, (remainMs / (totalSec * 1000)) * 100).toFixed(1)}%`;
      const urgent = secLeft <= 5 && secLeft > 0;
      timeEl.classList.toggle('is-urgent', urgent);
      barFill.classList.toggle('is-urgent', urgent);
      if (urgent && ceilSec < lastUrgentSec) {
        lastUrgentSec = ceilSec;
        playCountdownTick(true);
      }
      if (remainMs <= 0) {
        stop();
        onExpire?.();
      }
    }, 100);
  };

  const pause = () => { paused = true; };
  const resume = () => {
    if (!paused) return;
    paused = false;
    lastTickAt = performance.now();
  };

  const stop = () => {
    clearTimeout(echoTimer);
    if (timer) { clearInterval(timer); timer = null; }
  };

  return {
    el: wrap,
    start,
    pause,
    resume,
    stop,
    showEcho,
    recordHit(rtMs = null, meta = {}) {
      hits += 1;
      combo += 1;
      if (combo > maxCombo) maxCombo = combo;
      const cleanRt = typeof rtMs === 'number' && rtMs > 40 && rtMs < 10000 ? Math.round(rtMs) : null;
      if (cleanRt !== null && cleanRt >= 150) rts.push(cleanRt);
      trials.push({ hit: true, rt_ms: cleanRt, ...meta });
      playHitPop(combo);
      showEcho(cleanRt, true);
      syncCombo();
    },
    recordCorrectReject(meta = {}) {
      correctRejects += 1;
      trials.push({ hit: true, correct_reject: true, rt_ms: null, ...meta });
    },
    recordMiss(label = '偏了一点', meta = {}) {
      misses += 1;
      if (meta.false_alarm) falseAlarms += 1;
      combo = 0;
      trials.push({ hit: false, rt_ms: meta.rt_ms ?? null, ...meta });
      showEcho(null, false, label);
      syncCombo();
    },
    getStats(difficulty = 'easy', { completionRatio = null } = {}) {
      const activeTotal = hits + misses;
      const denom = Math.max(1, activeTotal + correctRejects);
      let accuracy = (hits + correctRejects) / denom;
      if (typeof completionRatio === 'number') {
        accuracy = Math.max(0, Math.min(1, accuracy * completionRatio));
      }
      const avgRtMs = rts.length ? Math.round(rts.reduce((a, b) => a + b, 0) / rts.length) : null;
      const elapsedSec = Math.max(1, Math.round(elapsedAccumMs / 1000));
      const diffCap = difficulty === 'hard' ? 99 : (difficulty === 'normal' ? 91.5 : 82);
      const diffBonus = difficulty === 'hard' ? 10 : (difficulty === 'normal' ? 5 : 0);
      const speedBonus = avgRtMs ? Math.max(0, Math.min(14, (1100 - avgRtMs) / 55)) : 0;
      const comboBonus = Math.min(8, maxCombo * 0.8);
      const faPenalty = falseAlarms * 3.5;
      const rawScore = accuracy * 74 + speedBonus + comboBonus + diffBonus - faPenalty;
      const score = Math.round(Math.max(18, Math.min(diffCap, rawScore)));
      return {
        hits,
        misses,
        falseAlarms,
        correctRejects,
        accuracy: Number(accuracy.toFixed(3)),
        avgRtMs,
        maxCombo,
        elapsedSec,
        score,
        trials: trials.slice(0, 120),
      };
    },
  };
}

/** 命中青绿微光 / 失误轻震反馈 */
export function flashFeedback(el, ok) {
  if (!el) return;
  const cls = ok ? 'is-hit' : 'is-miss';
  el.classList.remove('is-hit', 'is-miss');
  void el.offsetWidth;
  el.classList.add(cls);
  setTimeout(() => el.classList.remove(cls), 220);
}

const DIFF_ZH = { easy: '简单', normal: '普通', hard: '困难' };

/** 统一高光结算页：提交 trials 由服务端权威验算、分层常模百分位、6 阶棱镜徽章与 DDA 难度建议 */
export async function renderGameResult(stageEl, {
  gameId,
  gameName,
  difficulty = 'easy',
  score,
  accuracy = 1,
  avgRtMs = null,
  maxCombo = 0,
  durationSec = 60,
  trials = null,
  telemetry = null,
  noteText = '',
  onReplay = null,
}) {
  const scoreNumEl = h('strong', { class: 'rf-res__num' }, String(Math.round(score)));
  const pctEl = h('div', { class: 'rf-res__pct' }, '正在换算全网排名与段位…');
  const pbEl = h('span', { class: 'rf-res__pb', style: 'display:none;' }, iconSvg('spark', 14), '新纪录 PB');
  const tierEl = h('span', { class: 'rf-res__tier', style: 'display:none;' }, '');
  const rankEl = h('strong', {}, '—');
  const brainEl = h('div', { class: 'rf-res__brain' }, noteText || '');
  const tierTrack = h('div', { class: 'rf-tier-bar', style: 'display:none;' });
  const ddaHintEl = h('div', { class: 'rf-res__brain', style: 'color:var(--accent-amber);font-weight:600;' }, '');

  const diffZh = DIFF_ZH[difficulty] || '简单';

  const card = h(
    'div',
    { class: 'rf-res' },
    h(
      'div',
      { class: 'rf-res__top' },
      h(
        'div',
        {},
        h('div', { class: 'rf-res__kicker' }, `${gameName} · ${diffZh}档完成`),
        h(
          'div',
          { class: 'rf-res__score-row' },
          scoreNumEl,
          h('span', { class: 'rf-res__unit' }, '/ 100'),
          tierEl,
          pbEl,
        ),
        pctEl,
        brainEl,
        ddaHintEl,
        tierTrack,
      ),
    ),
    h(
      'div',
      { class: 'rf-res__metrics' },
      h('div', { class: 'rf-res__m' }, h('span', {}, '有效命中'), h('strong', {}, `${Math.round(accuracy * 100)}%`)),
      h('div', { class: 'rf-res__m' }, h('span', {}, '平均反应'), h('strong', {}, avgRtMs ? `${Math.round(avgRtMs)} ms` : '节律同步')),
      h('div', { class: 'rf-res__m' }, h('span', {}, '最高连击'), h('strong', {}, `×${maxCombo}`)),
      h('div', { class: 'rf-res__m' }, h('span', {}, '单榜排名'), rankEl),
    ),
    h(
      'div',
      { class: 'rf-res__acts' },
      onReplay
        ? h('button', { type: 'button', class: 'rf-ready__btn', onClick: () => { playKeyClick(); onReplay(); } }, '再刷一局')
        : null,
      h('a', { class: 'rf-res__link', href: '#/rank' }, '看全站榜单 →'),
      h('a', { class: 'rf-res__link', href: '#/strategy' }, '看本次策略复盘 →'),
      h('a', { class: 'rf-res__link', href: '#/' }, '回健脑房主页 →'),
    ),
  );

  stageEl.innerHTML = '';
  stageEl.append(card);

  try {
    const res = await api.submitGameScore({
      game_id: gameId,
      difficulty,
      score,
      accuracy,
      avg_rt_ms: avgRtMs,
      max_combo: maxCombo,
      duration_sec: durationSec,
      ...(trials ? { trials } : {}),
      ...(telemetry ? { telemetry } : {}),
    });
    if (typeof res.score === 'number') {
      scoreNumEl.textContent = String(Math.round(res.score));
    }
    const liftStr = res.rank_delta > 0 ? ` · 排名 ↑ 上升 ${res.rank_delta} 位` : '';
    pctEl.textContent = `超过全网 ${res.percentile}% 的玩家${liftStr}`;
    if (res.is_pb) pbEl.style.display = 'inline-flex';
    if (res.tier?.name) {
      tierEl.replaceChildren(tierBadgeSvg(res.tier.name, 16), `${res.tier.name}段位`);
      tierEl.style.display = 'inline-flex';
      tierTrack.style.display = 'flex';
      const nextText = res.tier.next_name
        ? `距「${res.tier.next_name}」段位还差 ${res.tier.points_to_next} 分`
        : '已达最高段位「宗师」';
      tierTrack.replaceChildren(
        h('div', { class: 'rf-tier-bar__meta' }, h('span', {}, `当前段位：${res.tier.name}`), h('span', {}, nextText)),
        h('div', { class: 'rf-tier-bar__track' }, h('div', { class: 'rf-tier-bar__fill', style: `width:${res.tier.progress_pct}%;background:${res.tier.color};` })),
      );
    }
    rankEl.textContent = `#${res.rank_pos} / ${res.total_players}`;
    const deltaStr = res.brain_delta != null
      ? (res.brain_delta >= 0 ? `较上次 +${res.brain_delta}` : `较上次 ${res.brain_delta}`)
      : '首次点亮该脑区记录';
    brainEl.textContent = noteText ? `${res.brain_region} · ${deltaStr} · ${noteText}` : `${res.brain_region} · ${deltaStr}`;
    if (res.next_difficulty && res.next_difficulty !== difficulty) {
      ddaHintEl.textContent = `自适应建议：下一局可尝试「${DIFF_ZH[res.next_difficulty] || res.next_difficulty}」档${res.next_difficulty === 'hard' ? '（解锁宗师上限）' : ''}`;
    } else if (difficulty === 'easy' && res.score >= 80) {
      ddaHintEl.textContent = '简单档已接近上限（82 分），切到「普通 / 困难」档可冲更高段位。';
    }
  } catch {
    pctEl.textContent = '本局成绩已记下（离线模式暂未同步榜单）';
  }
}
