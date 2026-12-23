// 健脑房 v37 —— 1v1 实时分屏擂台房间（#/pk/:code）
// 双人同 seed 确定性题目序列 + 服务端 3 秒同步倒计时 + 750ms 轻量轮询互看实时进度与得分

import { api } from '../api.js';
import { playKeyClick } from '../fx/audio.js';
import { h } from './shell.js';

const GAME_META = {
  flanker: {
    name: '看箭头',
    rule: '忽略两侧干扰箭头，只看最中间箭头方向（A/← 左 · D/→ 右）',
  },
  switch: {
    name: '切规则',
    rule: '看顶栏提示：数奇偶（← 奇 / → 偶）或字母（← 元音 / → 辅音）',
  },
  stroop: {
    name: '认颜色',
    rule: '别念字义，按墨水颜色作答（1/← 红 · 2/↓ 蓝 · 3/↑ 绿 · 4/→ 橙）',
  },
};

const AI_TIERS = {
  lianqi: {
    id: 'lianqi',
    realm: '炼气',
    name: '炼气 AI',
    title: '炼气 · 小试灵识',
    desc: '出题节奏舒缓，偶尔分神失误，适合初试手感。',
    minMs: 1150,
    maxMs: 1900,
    acc: 0.72,
  },
  zhuji: {
    id: 'zhuji',
    realm: '筑基',
    name: '筑基 AI',
    title: '筑基 · 凝神对弈',
    desc: '反应沉稳精准，与多数玩家势均力敌，需专注抢速。',
    minMs: 760,
    maxMs: 1250,
    acc: 0.84,
  },
  jindan: {
    id: 'jindan',
    realm: '金丹',
    name: '金丹 AI',
    title: '金丹 · 瞬息悟道',
    desc: '落子如电、几无错漏，须高速连击方能一较高下。',
    minMs: 490,
    maxMs: 820,
    acc: 0.94,
  },
};

const STROOP_COLORS = [
  { idx: 0, name: '红', hex: '#b0381e', key: '1 / ←' },
  { idx: 1, name: '蓝', hex: '#1a5a84', key: '2 / ↓' },
  { idx: 2, name: '绿', hex: '#1b6f56', key: '3 / ↑' },
  { idx: 3, name: '橙', hex: '#b55400', key: '4 / →' },
];

const VOWELS = ['A', 'E', 'I', 'U'];
const CONSONANTS = ['B', 'K', 'M', 'R', 'T'];

function mulberry32(seed) {
  let a = (Number(seed) >>> 0) || 1;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function buildTrials(gameId, seed, total) {
  const rng = mulberry32(seed);
  const pick = (arr) => arr[Math.floor(rng() * arr.length)];
  const list = [];

  if (gameId === 'flanker') {
    for (let i = 0; i < total; i += 1) {
      const center = rng() < 0.5 ? 'left' : 'right';
      const congruent = rng() < 0.42;
      const flank = congruent ? center : (center === 'left' ? 'right' : 'left');
      const arrow = (d) => (d === 'left' ? '←' : '→');
      list.push({
        kind: 'flanker',
        row: `${arrow(flank)} ${arrow(flank)} ${arrow(center)} ${arrow(flank)} ${arrow(flank)}`,
        answer: center,
        congruent,
      });
    }
    return list;
  }

  if (gameId === 'switch') {
    let rule = rng() < 0.5 ? 'parity' : 'letter';
    for (let i = 0; i < total; i += 1) {
      if (i > 0 && rng() < 0.55) rule = rule === 'parity' ? 'letter' : 'parity';
      const num = 1 + Math.floor(rng() * 8);
      const isVowel = rng() < 0.5;
      const letter = isVowel ? pick(VOWELS) : pick(CONSONANTS);
      const answer = rule === 'parity'
        ? (num % 2 === 1 ? 'left' : 'right')
        : (isVowel ? 'left' : 'right');
      list.push({
        kind: 'switch',
        rule,
        token: `${letter}${num}`,
        answer,
      });
    }
    return list;
  }

  // stroop
  for (let i = 0; i < total; i += 1) {
    const wordIdx = Math.floor(rng() * 4);
    let inkIdx = Math.floor(rng() * 4);
    if (rng() < 0.78 && inkIdx === wordIdx) {
      inkIdx = (inkIdx + 1 + Math.floor(rng() * 3)) % 4;
    }
    list.push({
      kind: 'stroop',
      word: STROOP_COLORS[wordIdx].name,
      inkIdx,
      inkHex: STROOP_COLORS[inkIdx].hex,
      answer: inkIdx,
    });
  }
  return list;
}

function calcLiveScore(correct, answered, total, avgRtMs, comboMax) {
  if (answered <= 0) return 0;
  const acc = correct / answered;
  const speedBonus = Math.max(0, Math.min(1, (1600 - avgRtMs) / 1150));
  const comboBonus = Math.min(1, comboMax / Math.max(6, total * 0.7));
  const raw = acc * 68 + speedBonus * 20 + comboBonus * 12;
  return Math.round(Math.max(0, Math.min(99.5, raw)) * 10) / 10;
}

export default function pkRoomView({ params }) {
  const hashQuery = (location.hash.split('?')[1] || '');
  const qs = new URLSearchParams(hashQuery);
  const rawCode = String(params?.code || '').trim().toUpperCase();
  const isAi = rawCode === 'AI' || location.hash.startsWith('#/pk/ai');
  const code = isAi ? 'AI' : rawCode;
  const aiGameId = GAME_META[qs.get('game')] ? qs.get('game') : 'flanker';
  let aiTierId = AI_TIERS[qs.get('tier')] ? qs.get('tier') : 'zhuji';
  const root = h('div', { class: 'pk-shell' });

  let disposed = false;
  let pollTimer = null;
  let countdownTimer = null;
  let aiTimer = null;
  let aiStatusNote = '';
  let aiCorrect = 0;
  let aiComboMax = 0;
  let aiRtSum = 0;
  let room = null;
  let currentSeed = null;
  let trials = [];
  let myRole = null;
  let phase = 'loading'; // loading | error | waiting | countdown | playing | done_wait | finished
  let trialIdx = 0;
  let correctCount = 0;
  let combo = 0;
  let maxCombo = 0;
  let rtSum = 0;
  let trialShownAt = 0;
  let answerLocked = false;
  let lastOppProgress = -1;
  let lastOppScore = -1;
  let oppFlashUntil = 0;
  let errorMsg = '';

  const myPane = h('section', { class: 'pk-pane pk-pane--me', 'aria-label': '我方赛道' });
  const oppPane = h('section', { class: 'pk-pane pk-pane--opp', 'aria-label': '对手实时进展' });
  const headStatus = h('span', { class: 'pk-head__status' }, '连接中…');
  const headGame = h('span', { class: 'pk-head__game' }, '');
  const headCode = h('span', { class: 'pk-head__code' }, code || '—');

  const topbar = h(
    'header',
    { class: 'pk-topbar' },
    h(
      'a',
      { class: 'pk-back', href: '#/train' },
      '← 返回训练场',
    ),
    h(
      'div',
      { class: 'pk-head__mid' },
      headGame,
      h('span', { class: 'pk-head__sep' }, '·'),
      h('span', { class: 'pk-head__label' }, '房间 '),
      headCode,
    ),
    headStatus,
  );

  const arena = h('main', { class: 'pk-arena', id: 'main', tabindex: '-1' }, myPane, oppPane);
  root.append(topbar, arena);

  const getSides = () => {
    if (!room) return { me: null, opp: null };
    if (myRole === 'guest') return { me: room.guest, opp: room.host };
    return { me: room.host, opp: room.guest };
  };

  const resetLocalRun = (seed) => {
    currentSeed = seed;
    trials = buildTrials(room.game_id, seed, room.total_trials);
    trialIdx = 0;
    correctCount = 0;
    combo = 0;
    maxCombo = 0;
    rtSum = 0;
    answerLocked = false;
  };

  const pushProgress = (isDone = false) => {
    if (!room || disposed) return;
    const answered = trialIdx;
    const avgRt = answered > 0 ? rtSum / answered : 900;
    const score = calcLiveScore(correctCount, answered, room.total_trials, avgRt, maxCombo);
    const acc = answered > 0 ? Math.round((correctCount / answered) * 1000) / 1000 : 0;

    if (isAi) {
      room.host.progress = answered;
      room.host.score = score;
      room.host.combo = combo;
      room.host.accuracy = acc;
      room.host.done = isDone || answered >= room.total_trials;
      if (room.host.done && room.guest.done) {
        stopAiTick();
        room.status = 'finished';
        phase = 'finished';
        renderAll();
      } else {
        renderOppPane();
      }
      return;
    }

    api.progressPkRoom(code, {
      progress: answered,
      score,
      combo,
      accuracy: acc,
      done: isDone,
    }).then((next) => {
      if (disposed) return;
      room = next;
      if (room.status === 'finished') {
        phase = 'finished';
        renderAll();
      } else {
        renderOppPane();
      }
    }).catch(() => { /* ignore transient poll hiccup */ });
  };

  const submitAnswer = (choice) => {
    if (phase !== 'playing' || answerLocked || disposed) return;
    const cur = trials[trialIdx];
    if (!cur) return;
    answerLocked = true;
    const rt = Math.max(80, Math.round(performance.now() - trialShownAt));
    const ok = choice === cur.answer;
    rtSum += rt;
    if (ok) {
      correctCount += 1;
      combo += 1;
      if (combo > maxCombo) maxCombo = combo;
    } else {
      combo = 0;
    }
    playKeyClick();
    try { navigator.vibrate?.(ok ? 10 : 25); } catch { /* ignore */ }
    trialIdx += 1;

    // 视觉瞬时回馈
    const stim = myPane.querySelector('.pk-stim-box');
    if (stim) {
      stim.classList.remove('is-hit', 'is-miss');
      stim.classList.add(ok ? 'is-hit' : 'is-miss');
    }

    const finishedNow = trialIdx >= room.total_trials;
    pushProgress(finishedNow);

    setTimeout(() => {
      if (disposed) return;
      if (finishedNow) {
        if (room?.status === 'finished') {
          phase = 'finished';
          renderAll();
        } else {
          phase = 'done_wait';
          renderMyPane();
          renderOppPane();
        }
      } else {
        answerLocked = false;
        renderMyPane();
      }
    }, 110);
  };

  const onKeyDown = (e) => {
    if (phase !== 'playing' || answerLocked || disposed) return;
    const tag = e.target?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    const codeKey = e.code || '';
    const rawKey = e.key || '';

    if (room?.game_id === 'flanker' || room?.game_id === 'switch') {
      if (codeKey === 'ArrowLeft' || codeKey === 'KeyA' || codeKey === 'KeyF' || rawKey === 'ArrowLeft') {
        e.preventDefault();
        submitAnswer('left');
      } else if (codeKey === 'ArrowRight' || codeKey === 'KeyD' || codeKey === 'KeyJ' || rawKey === 'ArrowRight') {
        e.preventDefault();
        submitAnswer('right');
      }
      return;
    }

    if (room?.game_id === 'stroop') {
      const map = {
        Digit1: 0, ArrowLeft: 0, Numpad1: 0,
        Digit2: 1, ArrowDown: 1, Numpad2: 1,
        Digit3: 2, ArrowUp: 2, Numpad3: 2,
        Digit4: 3, ArrowRight: 3, Numpad4: 3,
      };
      if (codeKey in map) {
        e.preventDefault();
        submitAnswer(map[codeKey]);
      }
    }
  };
  document.addEventListener('keydown', onKeyDown);

  const renderHeader = () => {
    if (!room) {
      headStatus.textContent = phase === 'error' ? '无法加入' : '连接中…';
      return;
    }
    const meta = GAME_META[room.game_id] || { name: room.game_name };
    const tier = AI_TIERS[aiTierId] || AI_TIERS.zhuji;
    headGame.textContent = isAi ? `人机 · ${meta.name}` : `1v1 · ${meta.name}`;
    headCode.textContent = isAi ? `${tier.realm}境` : room.code;
    const labels = {
      waiting: isAi ? `${tier.name}已就位` : (room.guest.joined ? '双方已入场' : '等待扫码加入'),
      countdown: '即将同步开赛',
      playing: isAi ? `激战${tier.name}中` : '实时竞速中',
      done_wait: '已冲线 · 等对手',
      finished: '本局已结算',
    };
    headStatus.textContent = labels[phase] || '已连接';
    headStatus.className = `pk-head__status is-${phase}`;
  };

  const renderOppPane = () => {
    if (!room) {
      oppPane.replaceChildren(
        h('div', { class: 'pk-empty' }, '正在同步对手面板…'),
      );
      return;
    }
    const { opp } = getSides();
    const isWaitingGuest = myRole === 'host' && !room.guest.joined;

    if (isWaitingGuest) {
      const shareUrl = `${location.origin}/#/pk/${room.code}`;
      const copyBtn = h(
        'button',
        {
          type: 'button',
          class: 'rs-btn rs-btn--ghost pk-full-btn',
          onClick: async () => {
            playKeyClick();
            try {
              await navigator.clipboard.writeText(shareUrl);
              copyBtn.textContent = '已复制邀请链接 ✓';
              setTimeout(() => { if (!disposed) copyBtn.textContent = '复制邀请链接'; }, 1800);
            } catch {
              copyBtn.textContent = '请长按上方链接复制';
            }
          },
        },
        '复制邀请链接',
      );
      oppPane.replaceChildren(
        h('div', { class: 'pk-pane__head' },
          h('span', { class: 'pk-pane__tag' }, '对手赛道'),
          h('span', { class: 'pk-badge is-wait' }, '扫码即进'),
        ),
        h('div', { class: 'pk-qr-lobby' },
          h('img', {
            class: 'pk-qr-lobby__img',
            src: `/api/pk/rooms/${encodeURIComponent(room.code)}/qr.svg`,
            alt: `1v1 擂台二维码 ${room.code}`,
            width: '210',
            height: '210',
          }),
          h('div', { class: 'pk-room-code-big' }, room.code),
          h('p', { class: 'pk-qr-lobby__tip' }, '让好友扫码，或在训练场输入此房间码。对方加入后此处切换为实时分屏赛况。'),
          h('div', { class: 'pk-url-box' }, shareUrl),
          copyBtn,
          h('div', { class: 'pk-qr-ai-alt' },
            h('span', {}, '暂无人扫码？先跟 AI 过招：'),
            h('a', { href: `#/pk/ai?game=${encodeURIComponent(room.game_id)}&tier=lianqi` }, '炼气'),
            h('a', { href: `#/pk/ai?game=${encodeURIComponent(room.game_id)}&tier=zhuji` }, '筑基'),
            h('a', { href: `#/pk/ai?game=${encodeURIComponent(room.game_id)}&tier=jindan` }, '金丹'),
          ),
        ),
      );
      return;
    }

    const total = room.total_trials || 12;
    const prog = opp?.progress || 0;
    const pct = Math.min(100, Math.round((prog / total) * 100));
    const score = Number(opp?.score || 0).toFixed(1);
    const accPct = Math.round(Number(opp?.accuracy || 0) * 100);
    const flashing = Date.now() < oppFlashUntil;

    let badgeText = '等待准备';
    let badgeCls = 'is-wait';
    if (opp?.done) { badgeText = '已完赛'; badgeCls = 'is-done'; }
    else if (room.status === 'playing' || room.status === 'countdown') { badgeText = '实时竞速'; badgeCls = 'is-live'; }
    else if (opp?.ready) { badgeText = '已准备 ✓'; badgeCls = 'is-ready'; }

    const tier = AI_TIERS[aiTierId] || AI_TIERS.zhuji;
    const realmBadge = isAi
      ? h('span', { class: `pk-realm-badge is-${tier.id}` }, `${tier.realm}`)
      : null;

    oppPane.replaceChildren(
      h('div', { class: 'pk-pane__head' },
        h('span', { class: 'pk-pane__tag pk-pane__tag--row' }, realmBadge, isAi ? tier.name : `对手 · ${opp?.name || '挑战者'}`),
        h('span', { class: `pk-badge ${badgeCls}` }, badgeText),
      ),
      h('div', { class: `pk-opp-live${flashing ? ' is-pulse' : ''}` },
        h('div', { class: 'pk-opp-score-row' },
          h('div', { class: 'pk-opp-score-main' },
            h('span', { class: 'pk-opp-label' }, '实时得分'),
            h('strong', { class: 'pk-opp-num' }, score),
          ),
          h('div', { class: 'pk-opp-mini' },
            h('div', {}, h('span', {}, '连击'), h('strong', {}, `×${opp?.combo || 0}`)),
            h('div', {}, h('span', {}, '正确率'), h('strong', {}, `${accPct}%`)),
          ),
        ),
        h('div', { class: 'pk-prog-wrap' },
          h('div', { class: 'pk-prog-meta' },
            h('span', {}, '答题进度'),
            h('strong', {}, `${prog} / ${total}`),
          ),
          h('div', { class: 'pk-prog-track' },
            h('div', { class: 'pk-prog-fill is-opp', style: `width:${pct}%` }),
          ),
        ),
        h('div', { class: 'pk-opp-foot' },
          isAi
            ? (aiStatusNote || (opp?.done
              ? `${tier.name}已完赛！`
              : (room.status === 'playing'
                ? `${tier.title} · 正在高速推演…`
                : tier.desc)))
            : (opp?.done
              ? '对手已完成全部题目！'
              : (room.status === 'playing'
                ? '同题序列实时同步中（约 0.75s 刷新）'
                : (opp?.ready ? '对手已就绪，等你点准备' : '等待对手点击准备…'))),
        ),
      ),
    );
  };

  const renderMyPane = () => {
    if (phase === 'loading') {
      myPane.replaceChildren(h('div', { class: 'pk-empty' }, '正在进入 1v1 擂台…'));
      return;
    }
    if (phase === 'error') {
      myPane.replaceChildren(
        h('div', { class: 'pk-result-card' },
          h('h2', { class: 'pk-result__title' }, '无法进入房间'),
          h('p', { class: 'pk-result__sub' }, errorMsg || '房间不存在或已满员。'),
          h('a', { class: 'rs-btn rs-btn--primary', href: '#/train' }, '返回训练场'),
        ),
      );
      return;
    }
    if (!room) return;

    const { me, opp } = getSides();
    const meta = GAME_META[room.game_id] || { name: room.game_name, rule: '' };
    const total = room.total_trials || 12;
    const avgRt = trialIdx > 0 ? rtSum / trialIdx : 900;
    const localScore = (phase === 'playing' || phase === 'done_wait')
      ? calcLiveScore(correctCount, trialIdx, total, avgRt, maxCombo)
      : Number(me?.score || 0);
    const pct = Math.min(100, Math.round(((phase === 'finished' ? (me?.progress || total) : trialIdx) / total) * 100));

    const paneHeader = h('div', { class: 'pk-pane__head' },
      h('span', { class: 'pk-pane__tag' }, `我方 · ${me?.name || '我'}`),
      h('span', { class: 'pk-my-stat' }, `${phase === 'finished' ? (me?.progress || total) : trialIdx}/${total} 题 · ${localScore.toFixed(1)} 分`),
    );
    const myProg = h('div', { class: 'pk-prog-track pk-prog-track--me' },
      h('div', { class: 'pk-prog-fill is-me', style: `width:${pct}%` }),
    );

    if (phase === 'waiting') {
      const readyDisabled = Boolean(me?.ready);
      const readyBtn = h(
        'button',
        {
          type: 'button',
          class: `rs-btn ${readyDisabled ? 'rs-btn--ghost' : 'rs-btn--primary'} pk-full-btn`,
          disabled: readyDisabled,
          onClick: async () => {
            playKeyClick();
            if (isAi) {
              startAiCountdown();
              return;
            }
            readyBtn.disabled = true;
            try {
              const next = await api.readyPkRoom(code);
              if (disposed) return;
              room = next;
              syncPhaseFromRoom();
            } catch {
              readyBtn.disabled = false;
            }
          },
        },
        isAi
          ? `立即开战 · 迎战${(AI_TIERS[aiTierId] || AI_TIERS.zhuji).name}`
          : (readyDisabled ? (room.guest.joined ? '已准备，等待对手…' : '已准备，等待扫码加入…') : '我已准备，开始同题 PK'),
      );
      const tierPicker = isAi
        ? h('div', { class: 'pk-tier-switch', role: 'group', 'aria-label': '切换 AI 境界' },
          ...Object.values(AI_TIERS).map((t) => h('button', {
            type: 'button',
            class: `pk-pill is-${t.id}${aiTierId === t.id ? ' is-on' : ''}`,
            'aria-pressed': aiTierId === t.id ? 'true' : 'false',
            onClick: () => {
              playKeyClick();
              switchAiTier(t.id);
            },
          }, t.realm)),
        )
        : null;
      myPane.replaceChildren(
        paneHeader,
        myProg,
        h('div', { class: 'pk-lobby-me' },
          h('div', { class: 'pk-lobby-me__kicker' }, isAi ? `人机修仙擂台 · ${total} 题 · ${meta.name}` : `同题竞速 · ${total} 题 · ${meta.name}`),
          h('h2', { class: 'pk-lobby-me__title' }, meta.name),
          h('p', { class: 'pk-lobby-me__rule' }, meta.rule),
          tierPicker,
          h('div', { class: 'pk-lobby-me__chips' },
            h('span', { class: 'pk-chip' }, `题目种子 #${String(room.seed).slice(-4)}`),
            h('span', { class: 'pk-chip' }, isAi ? (AI_TIERS[aiTierId] || AI_TIERS.zhuji).title : '双方题序 100% 一致'),
          ),
          readyBtn,
        ),
      );
      return;
    }

    if (phase === 'countdown') {
      const secs = Math.max(1, Math.ceil((room.countdown_ms || 1000) / 1000));
      myPane.replaceChildren(
        paneHeader,
        myProg,
        h('div', { class: 'pk-countdown-ov' },
          h('span', { class: 'pk-countdown-ov__sub' }, '双方已就绪，同步倒计时'),
          h('strong', { class: 'pk-countdown-ov__num' }, String(secs)),
          h('span', { class: 'pk-countdown-ov__hint' }, meta.rule),
        ),
      );
      return;
    }

    if (phase === 'done_wait') {
      myPane.replaceChildren(
        paneHeader,
        myProg,
        h('div', { class: 'pk-result-card' },
          h('div', { class: 'pk-result__kicker' }, '你已率先完成！'),
          h('strong', { class: 'pk-result__big' }, localScore.toFixed(1)),
          h('p', { class: 'pk-result__sub' }, `正确率 ${Math.round((correctCount / total) * 100)}% · 最高连击 ×${maxCombo}。正在等对手冲线揭晓胜负…`),
        ),
      );
      return;
    }

    if (phase === 'finished') {
      const myFinal = Number(me?.score || 0);
      const oppFinal = Number(opp?.score || 0);
      const delta = Math.round((myFinal - oppFinal) * 10) / 10;
      const isWin = delta > 0.05;
      const isTie = Math.abs(delta) <= 0.05;
      const tier = AI_TIERS[aiTierId] || AI_TIERS.zhuji;
      const title = isTie
        ? '势均力敌，平分秋色！'
        : (isWin
          ? (isAi ? `斩获胜果！领先${tier.name} ${Math.abs(delta).toFixed(1)} 分` : `你赢了！领先 ${Math.abs(delta).toFixed(1)} 分`)
          : (isAi ? `${tier.name}更胜一筹，差 ${Math.abs(delta).toFixed(1)} 分` : `对手险胜，仅差 ${Math.abs(delta).toFixed(1)} 分`));
      const rematchBtn = h(
        'button',
        {
          type: 'button',
          class: 'rs-btn rs-btn--primary pk-act-btn',
          onClick: async () => {
            playKeyClick();
            if (isAi) {
              initAiRoom(room.game_id, aiTierId, true);
              return;
            }
            rematchBtn.disabled = true;
            try {
              const next = await api.rematchPkRoom(code);
              if (disposed) return;
              room = next;
              resetLocalRun(next.seed);
              syncPhaseFromRoom();
            } catch {
              rematchBtn.disabled = false;
            }
          },
        },
        isAi ? `再战${tier.realm}` : '再来一局',
      );
      const otherTiers = isAi
        ? h('div', { class: 'pk-tier-switch pk-tier-switch--result', role: 'group', 'aria-label': '切换其他 AI 境界' },
          h('span', { class: 'pk-tier-switch__label' }, '换个境界挑战：'),
          ...Object.values(AI_TIERS)
            .filter((t) => t.id !== aiTierId)
            .map((t) => h('button', {
              type: 'button',
              class: `pk-pill is-${t.id}`,
              onClick: () => {
                playKeyClick();
                initAiRoom(room.game_id, t.id, true);
              },
            }, `战${t.name} →`)),
        )
        : null;
      myPane.replaceChildren(
        paneHeader,
        myProg,
        h('div', { class: `pk-result-card${isWin ? ' is-win' : ''}` },
          h('div', { class: 'pk-result__kicker' }, isTie ? '平局' : (isWin ? '本局胜出' : '再战一局')),
          h('h2', { class: 'pk-result__title' }, title),
          h('div', { class: 'pk-cmp__vs' },
            h('div', { class: 'pk-cmp__side' },
              h('span', {}, me?.name || '我'),
              h('strong', {}, myFinal.toFixed(1)),
              h('em', {}, `正确率 ${Math.round(Number(me?.accuracy || 0) * 100)}%`),
            ),
            h('span', { class: 'pk-cmp__sep' }, 'VS'),
            h('div', { class: 'pk-cmp__side' },
              h('span', {}, isAi ? tier.name : (opp?.name || '对手')),
              h('strong', {}, oppFinal.toFixed(1)),
              h('em', {}, `正确率 ${Math.round(Number(opp?.accuracy || 0) * 100)}%`),
            ),
          ),
          otherTiers,
          h('div', { class: 'pk-acts' },
            rematchBtn,
            h('a', { class: 'rs-btn rs-btn--ghost pk-act-btn', href: '#/train' }, '回训练场'),
          ),
        ),
      );
      return;
    }

    // phase === 'playing'
    const cur = trials[trialIdx];
    if (!cur) return;
    trialShownAt = performance.now();

    let stimBody;
    let controls;
    if (cur.kind === 'flanker') {
      stimBody = h('div', { class: 'pk-flanker-row' }, cur.row);
      controls = h('div', { class: 'pk-controls pk-controls--2' },
        h('button', {
          type: 'button',
          class: 'pk-ctrl-btn',
          onPointerdown: (e) => { e.preventDefault(); submitAnswer('left'); },
        }, '← 左', h('span', { class: 'pk-keycap' }, '（A）')),
        h('button', {
          type: 'button',
          class: 'pk-ctrl-btn',
          onPointerdown: (e) => { e.preventDefault(); submitAnswer('right'); },
        }, '右', h('span', { class: 'pk-keycap' }, '（D）'), ' →'),
      );
    } else if (cur.kind === 'switch') {
      const ruleText = cur.rule === 'parity' ? '本轮看数字：奇 ← / 偶 →' : '本轮看字母：元音 ← / 辅音 →';
      stimBody = h('div', { class: 'pk-switch-wrap' },
        h('span', { class: `pk-rule-pill is-${cur.rule}` }, ruleText),
        h('div', { class: 'pk-switch-token' }, cur.token),
      );
      const leftLabel = cur.rule === 'parity' ? '← 奇数' : '← 元音';
      const rightLabel = cur.rule === 'parity' ? '偶数' : '辅音';
      controls = h('div', { class: 'pk-controls pk-controls--2' },
        h('button', {
          type: 'button',
          class: 'pk-ctrl-btn',
          onPointerdown: (e) => { e.preventDefault(); submitAnswer('left'); },
        }, leftLabel, h('span', { class: 'pk-keycap' }, '（A）')),
        h('button', {
          type: 'button',
          class: 'pk-ctrl-btn',
          onPointerdown: (e) => { e.preventDefault(); submitAnswer('right'); },
        }, rightLabel, h('span', { class: 'pk-keycap' }, '（D）'), ' →'),
      );
    } else {
      stimBody = h('div', { class: 'pk-stroop-word', style: `color:${cur.inkHex}` }, cur.word);
      controls = h('div', { class: 'pk-controls pk-controls--4' },
        ...STROOP_COLORS.map((c) => h('button', {
          type: 'button',
          class: 'pk-ctrl-btn pk-ctrl-btn--color',
          style: `--btn-color:${c.hex}`,
          onPointerdown: (e) => { e.preventDefault(); submitAnswer(c.idx); },
        }, h('span', { class: 'pk-dot', style: `background:${c.hex}` }), c.name, h('span', { class: 'pk-keycap' }, `（${c.key}）`))),
      );
    }

    myPane.replaceChildren(
      paneHeader,
      myProg,
      h('div', { class: 'pk-play-meta' },
        h('span', {}, `第 ${trialIdx + 1} / ${total} 题`),
        h('span', { class: combo >= 3 ? 'is-hot' : '' }, `连击 ×${combo}`),
      ),
      h('div', { class: 'pk-stim-box' }, stimBody),
      controls,
    );
  };

  const renderAll = () => {
    renderHeader();
    renderMyPane();
    renderOppPane();
  };

  const stopCountdownTick = () => {
    if (countdownTimer) { clearInterval(countdownTimer); countdownTimer = null; }
  };

  const stopAiTick = () => {
    if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
  };

  const scheduleAiStep = () => {
    stopAiTick();
    if (!isAi || !room || disposed || room.guest.done || room.status === 'finished') return;
    const tier = AI_TIERS[aiTierId] || AI_TIERS.zhuji;
    const span = tier.maxMs - tier.minMs;
    const delay = Math.round(tier.minMs + Math.random() * span);
    aiTimer = setTimeout(() => {
      if (disposed || !room || room.status !== 'playing' || room.guest.done) return;
      const ok = Math.random() < tier.acc;
      aiRtSum += delay;
      room.guest.progress += 1;
      if (ok) {
        aiCorrect += 1;
        room.guest.combo += 1;
        if (room.guest.combo > aiComboMax) aiComboMax = room.guest.combo;
        aiStatusNote = room.guest.combo >= 3
          ? `${tier.name}势如破竹，连击 ×${room.guest.combo}！`
          : `${tier.name}稳稳答对第 ${room.guest.progress} 题`;
      } else {
        room.guest.combo = 0;
        aiStatusNote = `${tier.name}出现破绽，答错 1 题，快超车！`;
      }
      const avgRt = aiRtSum / room.guest.progress;
      room.guest.accuracy = Math.round((aiCorrect / room.guest.progress) * 1000) / 1000;
      room.guest.score = calcLiveScore(aiCorrect, room.guest.progress, room.total_trials, avgRt, aiComboMax);
      room.guest.done = room.guest.progress >= room.total_trials;
      if (room.guest.done) {
        aiStatusNote = `${tier.name}已率先完赛！`;
      }
      oppFlashUntil = Date.now() + 450;

      if (room.guest.done && room.host.done) {
        room.status = 'finished';
        phase = 'finished';
        renderAll();
      } else {
        renderOppPane();
        if (!room.guest.done) scheduleAiStep();
      }
    }, delay);
  };

  const startAiCountdown = () => {
    stopCountdownTick();
    stopAiTick();
    aiCorrect = 0;
    aiComboMax = 0;
    aiRtSum = 0;
    aiStatusNote = '';
    room.status = 'countdown';
    room.countdown_ms = 2400;
    room.host.ready = true;
    room.guest.ready = true;
    phase = 'countdown';
    renderAll();

    let leftMs = 2400;
    countdownTimer = setInterval(() => {
      if (disposed) { stopCountdownTick(); return; }
      leftMs -= 200;
      if (leftMs <= 0) {
        stopCountdownTick();
        room.countdown_ms = 0;
        room.status = 'playing';
        phase = 'playing';
        renderAll();
        scheduleAiStep();
      } else {
        room.countdown_ms = leftMs;
        renderMyPane();
      }
    }, 200);
  };

  const initAiRoom = (gameId, tierId, autoStart = false) => {
    stopCountdownTick();
    stopAiTick();
    aiTierId = AI_TIERS[tierId] ? tierId : 'zhuji';
    const tier = AI_TIERS[aiTierId];
    const seed = Math.floor(10000 + Math.random() * 999980000);
    aiCorrect = 0;
    aiComboMax = 0;
    aiRtSum = 0;
    aiStatusNote = '';
    room = {
      code: 'AI',
      game_id: GAME_META[gameId] ? gameId : 'flanker',
      game_name: (GAME_META[gameId] || GAME_META.flanker).name,
      total_trials: 12,
      seed,
      status: 'waiting',
      countdown_ms: 0,
      my_role: 'host',
      host: { joined: true, name: '我方选手', ready: false, progress: 0, score: 0, combo: 0, accuracy: 0, done: false },
      guest: { joined: true, name: tier.name, ready: true, progress: 0, score: 0, combo: 0, accuracy: 0, done: false },
    };
    myRole = 'host';
    resetLocalRun(seed);
    phase = 'waiting';
    history.replaceState(null, '', `#/pk/ai?game=${encodeURIComponent(room.game_id)}&tier=${aiTierId}`);
    if (autoStart) startAiCountdown();
    else renderAll();
  };

  const switchAiTier = (tierId) => {
    if (!isAi || !room) return;
    aiTierId = AI_TIERS[tierId] ? tierId : 'zhuji';
    room.guest.name = AI_TIERS[aiTierId].name;
    history.replaceState(null, '', `#/pk/ai?game=${encodeURIComponent(room.game_id)}&tier=${aiTierId}`);
    renderAll();
  };

  const syncPhaseFromRoom = () => {
    if (!room || disposed) return;
    if (room.my_role) myRole = room.my_role;
    const { opp } = getSides();
    if (opp && (opp.progress !== lastOppProgress || Number(opp.score) !== lastOppScore)) {
      if (lastOppProgress >= 0) oppFlashUntil = Date.now() + 450;
      lastOppProgress = opp.progress;
      lastOppScore = Number(opp.score);
    }

    if (room.status === 'finished') {
      stopCountdownTick();
      phase = 'finished';
      renderAll();
      return;
    }

    if (currentSeed !== room.seed && (room.status === 'waiting' || room.status === 'countdown' || room.status === 'playing')) {
      resetLocalRun(room.seed);
    }

    if (room.status === 'countdown') {
      if (phase !== 'countdown') {
        phase = 'countdown';
        renderAll();
        stopCountdownTick();
        let leftMs = Number(room.countdown_ms || 3000);
        countdownTimer = setInterval(() => {
          if (disposed) { stopCountdownTick(); return; }
          leftMs -= 200;
          if (leftMs <= 0) {
            stopCountdownTick();
            room.countdown_ms = 0;
            room.status = 'playing';
            phase = 'playing';
            renderAll();
          } else {
            room.countdown_ms = leftMs;
            renderMyPane();
          }
        }, 200);
      }
      return;
    }

    if (room.status === 'playing') {
      stopCountdownTick();
      if (phase !== 'playing' && phase !== 'done_wait') {
        phase = trialIdx >= room.total_trials ? 'done_wait' : 'playing';
        renderAll();
        return;
      }
      renderHeader();
      renderOppPane();
      return;
    }

    stopCountdownTick();
    if (phase !== 'waiting') {
      phase = 'waiting';
      renderAll();
    } else {
      renderHeader();
      renderOppPane();
    }
  };

  const startPolling = () => {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(async () => {
      if (disposed || !code) return;
      try {
        const next = await api.getPkRoom(code);
        if (disposed) return;
        room = next;
        syncPhaseFromRoom();
      } catch { /* ignore transient poll failure */ }
    }, 750);
  };

  // 初始化：AI 模式零延迟开局；真人房间走 join + 轮询
  if (isAi) {
    initAiRoom(aiGameId, aiTierId, false);
  } else if (!code || code.length < 4) {
    phase = 'error';
    errorMsg = '房间码无效，请返回训练场重新创建或输入 6 位房间码。';
    renderAll();
  } else {
    renderAll();
    api.joinPkRoom(code).then((data) => {
      if (disposed) return;
      room = data;
      myRole = data.my_role || 'host';
      resetLocalRun(data.seed);
      syncPhaseFromRoom();
      startPolling();
    }).catch((err) => {
      if (disposed) return;
      phase = 'error';
      if (err?.code === 'room_full' || err?.status === 409) {
        errorMsg = '这个房间已有两位选手正在对决，请返回训练场新建房间。';
      } else {
        errorMsg = '未找到该房间，请确认房间码或二维码是否正确。';
      }
      renderAll();
    });
  }

  root.__cleanup = () => {
    disposed = true;
    stopCountdownTick();
    stopAiTick();
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    document.removeEventListener('keydown', onKeyDown);
  };

  return root;
}
