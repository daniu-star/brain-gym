// 健脑房 · 微信小游戏终端版（纯 Canvas 2D，零依赖，对齐暖纸湖青设计系统）
// 功能：
//   - 三大核心快练（看箭头 / 切规则 / 认颜色）+ 触觉震动反馈
//   - AI 修仙三境实时分屏对抗（炼气 / 筑基 / 金丹）
//   - 好友 1v1 实时分屏联机（直连后端 /api/pk/rooms + 微信转发直邀）
//   - 年龄段与目标轻设定（同龄参考 + 个性化每日推荐）

const API_BASE = 'https://brain-gym-nine.vercel.app/api';

const PALETTE = {
  bg: '#f6efe2',
  card: '#fffdf8',
  soft: '#dff0ef',
  amberSoft: '#fae9d2',
  mintSoft: '#edf5ef',
  ink1: '#132830',
  ink2: '#2c4752',
  ink3: '#49626e',
  teal: '#13666e',
  tealDeep: '#0f4e56',
  amber: '#944b10',
  amberGlow: '#c97324',
  mint: '#1b6f56',
  danger: '#b0381e',
  line: 'rgba(19, 40, 48, 0.14)',
  subtle: '#ede6d8',
};

const GAMES = [
  { id: 'flanker', name: '看箭头', sub: '前扣带回 · 抗干扰', rule: '忽略两侧干扰，只点最中间箭头方向' },
  { id: 'switch', name: '切规则', sub: '前额顶叶 · 任务切换', rule: '看顶栏：数字奇左偶右，字母元左辅右' },
  { id: 'stroop', name: '认颜色', sub: '前额叶 · 冲动抑制', rule: '别念字义，按墨水颜色作答' },
];

const AI_TIERS = {
  lianqi: { id: 'lianqi', realm: '炼气', name: '炼气 AI', color: PALETTE.mint, bg: PALETTE.mintSoft, minMs: 1150, maxMs: 1900, acc: 0.72, desc: '热身·约55分' },
  zhuji: { id: 'zhuji', realm: '筑基', name: '筑基 AI', color: PALETTE.teal, bg: PALETTE.soft, minMs: 760, maxMs: 1250, acc: 0.84, desc: '均衡·约75分' },
  jindan: { id: 'jindan', realm: '金丹', name: '金丹 AI', color: PALETTE.amber, bg: PALETTE.amberSoft, minMs: 490, maxMs: 820, acc: 0.94, desc: '极速·约92分' },
};

const STROOP_COLORS = [
  { idx: 0, name: '红', hex: '#b0381e' },
  { idx: 1, name: '蓝', hex: '#1a5a84' },
  { idx: 2, name: '绿', hex: '#1b6f56' },
  { idx: 3, name: '橙', hex: '#b55400' },
];

const AGES = ['<18岁', '18–25岁', '26–35岁', '36–45岁', '46–59岁', '60+岁'];
const VOWELS = ['A', 'E', 'I', 'U'];
const CONSONANTS = ['B', 'K', 'M', 'R', 'T'];

// ---- 工具 ----
function getAnonKey() {
  let k = '';
  try { k = String(wx.getStorageSync('resnap.anon') || ''); } catch (_) {}
  if (k.length < 8) {
    k = `anon-mg-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    try { wx.setStorageSync('resnap.anon', k); } catch (_) {}
  }
  return k;
}

function getAgeIdx() {
  try {
    const v = Number(wx.getStorageSync('resnap.mg.age'));
    if (Number.isFinite(v) && v >= 0 && v < AGES.length) return v;
  } catch (_) {}
  return 2;
}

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

function buildTrials(gameId, seed, total = 12) {
  const rng = mulberry32(seed);
  const pick = (arr) => arr[Math.floor(rng() * arr.length)];
  const list = [];
  if (gameId === 'flanker') {
    for (let i = 0; i < total; i += 1) {
      const center = rng() < 0.5 ? 'left' : 'right';
      const cong = rng() < 0.42;
      const flank = cong ? center : (center === 'left' ? 'right' : 'left');
      const a = (d) => (d === 'left' ? '←' : '→');
      list.push({ kind: 'flanker', row: `${a(flank)} ${a(flank)} ${a(center)} ${a(flank)} ${a(flank)}`, answer: center });
    }
    return list;
  }
  if (gameId === 'switch') {
    let rule = rng() < 0.5 ? 'parity' : 'letter';
    for (let i = 0; i < total; i += 1) {
      if (i > 0 && rng() < 0.55) rule = rule === 'parity' ? 'letter' : 'parity';
      const num = 1 + Math.floor(rng() * 8);
      const isV = rng() < 0.5;
      const letter = isV ? pick(VOWELS) : pick(CONSONANTS);
      const answer = rule === 'parity' ? (num % 2 === 1 ? 'left' : 'right') : (isV ? 'left' : 'right');
      list.push({
        kind: 'switch',
        rule,
        ruleText: rule === 'parity' ? '数字：奇 ← / 偶 →' : '字母：元音 ← / 辅音 →',
        leftLabel: rule === 'parity' ? '← 奇数' : '← 元音',
        rightLabel: rule === 'parity' ? '偶数 →' : '辅音 →',
        token: `${letter}${num}`,
        answer,
      });
    }
    return list;
  }
  for (let i = 0; i < total; i += 1) {
    const wIdx = Math.floor(rng() * 4);
    let iIdx = Math.floor(rng() * 4);
    if (rng() < 0.78 && iIdx === wIdx) iIdx = (iIdx + 1 + Math.floor(rng() * 3)) % 4;
    list.push({ kind: 'stroop', word: STROOP_COLORS[wIdx].name, inkHex: STROOP_COLORS[iIdx].hex, answer: iIdx });
  }
  return list;
}

function calcScore(correct, answered, total, avgRtMs, comboMax) {
  if (answered <= 0) return 0;
  const acc = correct / answered;
  const speed = Math.max(0, Math.min(1, (1600 - avgRtMs) / 1150));
  const combo = Math.min(1, comboMax / Math.max(6, total * 0.7));
  return Math.round(Math.max(0, Math.min(99.5, acc * 68 + speed * 20 + combo * 12)) * 10) / 10;
}

function apiCall(method, path, body) {
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${API_BASE}${path}`,
      method,
      data: body,
      header: {
        'content-type': 'application/json',
        'x-anon-key': getAnonKey(),
        'x-client-platform': 'minigame',
      },
      timeout: 8000,
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(res.data);
        else reject(new Error(`http_${res.statusCode}`));
      },
      fail(err) { reject(err); },
    });
  });
}

// ---- Canvas 初始化 ----
const canvas = wx.createCanvas();
const ctx = canvas.getContext('2d');
const sys = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
const W = sys.windowWidth || 375;
const H = sys.windowHeight || 812;
const DPR = sys.pixelRatio || 2;
const SAFE_TOP = (sys.safeArea && sys.safeArea.top) ? sys.safeArea.top : 24;
canvas.width = Math.round(W * DPR);
canvas.height = Math.round(H * DPR);
ctx.scale(DPR, DPR);

// ---- 全局状态 ----
const state = {
  screen: 'home', // home | countdown | playing | done_wait | finished
  gameId: 'flanker',
  ageIdx: getAgeIdx(),
  mode: 'ai', // ai | room
  tierId: 'zhuji',
  roomCode: '',
  isHost: true,
  total: 12,
  seed: 42,
  trials: [],
  idx: 0,
  correct: 0,
  combo: 0,
  maxCombo: 0,
  rtSum: 0,
  shownAt: 0,
  locked: false,
  flash: '', // hit | miss
  myScore: 0,
  myDone: false,
  oppName: '筑基 AI',
  oppProgress: 0,
  oppScore: 0,
  oppCombo: 0,
  oppAcc: 0,
  oppDone: false,
  oppNote: '',
  oppFlash: false,
  cdSec: 3,
  toast: '',
  bestScore: Number(wx.getStorageSync('resnap.mg.best') || 0),
  streakDays: Number(wx.getStorageSync('resnap.mg.streak') || 1),
  aiCorrect: 0,
  aiComboMax: 0,
  aiRtSum: 0,
};

let hitboxes = [];
let cdTimer = null;
let aiTimer = null;
let pollTimer = null;
let toastTimer = null;

function stopTimers() {
  if (cdTimer) { clearInterval(cdTimer); cdTimer = null; }
  if (aiTimer) { clearTimeout(aiTimer); aiTimer = null; }
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
}

function showToast(msg) {
  state.toast = msg;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { state.toast = ''; render(); }, 1800);
  render();
}

function roundRect(x, y, w, h, r, fill, stroke, lw = 1) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}

function addBtn(x, y, w, h, fn) {
  hitboxes.push({ x, y, w, h, fn });
}

function vibrate(type = 'light') {
  try { wx.vibrateShort({ type }); } catch (_) {}
}

// ---- 启动与对抗逻辑 ----
function startAiMatch(tierId) {
  stopTimers();
  state.mode = 'ai';
  state.tierId = tierId || state.tierId;
  const tier = AI_TIERS[state.tierId];
  state.seed = Math.floor(10000 + Math.random() * 999980000);
  state.trials = buildTrials(state.gameId, state.seed, state.total);
  state.idx = 0; state.correct = 0; state.combo = 0; state.maxCombo = 0; state.rtSum = 0;
  state.myScore = 0; state.myDone = false; state.locked = false; state.flash = '';
  state.aiCorrect = 0; state.aiComboMax = 0; state.aiRtSum = 0;
  state.oppName = tier.name; state.oppProgress = 0; state.oppScore = 0;
  state.oppCombo = 0; state.oppAcc = 0; state.oppDone = false; state.oppNote = tier.desc;
  beginCountdown();
}

function beginCountdown() {
  if (cdTimer) clearInterval(cdTimer);
  state.screen = 'countdown';
  let left = 2400;
  state.cdSec = 3;
  render();
  cdTimer = setInterval(() => {
    left -= 200;
    if (left <= 0) {
      clearInterval(cdTimer); cdTimer = null;
      state.screen = 'playing';
      state.shownAt = Date.now();
      render();
      if (state.mode === 'ai') scheduleAiStep();
    } else {
      state.cdSec = Math.max(1, Math.ceil(left / 1000));
      render();
    }
  }, 200);
}

function scheduleAiStep() {
  if (aiTimer) clearTimeout(aiTimer);
  if (state.screen !== 'playing' && state.screen !== 'done_wait') return;
  if (state.oppDone) return;
  const tier = AI_TIERS[state.tierId];
  const delay = Math.round(tier.minMs + Math.random() * (tier.maxMs - tier.minMs));
  aiTimer = setTimeout(() => {
    if ((state.screen !== 'playing' && state.screen !== 'done_wait') || state.oppDone) return;
    const ok = Math.random() < tier.acc;
    state.aiRtSum += delay;
    state.oppProgress += 1;
    if (ok) {
      state.aiCorrect += 1;
      state.oppCombo += 1;
      if (state.oppCombo > state.aiComboMax) state.aiComboMax = state.oppCombo;
      state.oppNote = state.oppCombo >= 3 ? `${tier.name}连击 ×${state.oppCombo}` : `${tier.name}稳稳答对`;
    } else {
      state.oppCombo = 0;
      state.oppNote = `${tier.name}答错 1 题，快超车！`;
    }
    state.oppAcc = Math.round((state.aiCorrect / state.oppProgress) * 100);
    state.oppScore = calcScore(state.aiCorrect, state.oppProgress, state.total, state.aiRtSum / state.oppProgress, state.aiComboMax);
    state.oppDone = state.oppProgress >= state.total;
    if (state.oppDone) state.oppNote = `${tier.name}已完赛！`;
    state.oppFlash = true;
    setTimeout(() => { state.oppFlash = false; render(); }, 350);

    if (state.oppDone && state.myDone) {
      finishMatch();
    } else {
      render();
      if (!state.oppDone) scheduleAiStep();
    }
  }, delay);
}

function submitAnswer(choice) {
  if (state.screen !== 'playing' || state.locked) return;
  const cur = state.trials[state.idx];
  if (!cur) return;
  state.locked = true;
  const rt = Math.max(90, Date.now() - state.shownAt);
  const ok = choice === cur.answer;
  state.rtSum += rt;
  if (ok) {
    state.correct += 1;
    state.combo += 1;
    if (state.combo > state.maxCombo) state.maxCombo = state.combo;
  } else {
    state.combo = 0;
  }
  state.flash = ok ? 'hit' : 'miss';
  vibrate(ok ? 'light' : 'medium');
  state.idx += 1;
  state.myScore = calcScore(state.correct, state.idx, state.total, state.rtSum / state.idx, state.maxCombo);
  state.myDone = state.idx >= state.total;
  render();

  if (state.mode === 'room' && state.roomCode) {
    apiCall('POST', `/pk/rooms/${state.roomCode}/progress`, {
      anon_key: getAnonKey(),
      progress: state.idx,
      score: state.myScore,
      combo: state.combo,
      accuracy: Math.round((state.correct / state.idx) * 1000) / 1000,
      done: state.myDone,
    }).catch(() => {});
  }

  setTimeout(() => {
    state.flash = '';
    if (state.myDone) {
      if (state.oppDone || state.mode === 'ai' && state.oppDone) {
        finishMatch();
      } else {
        state.screen = 'done_wait';
        render();
      }
    } else {
      state.locked = false;
      state.shownAt = Date.now();
      render();
    }
  }, 105);
}

function finishMatch() {
  stopTimers();
  state.screen = 'finished';
  if (state.myScore > state.bestScore) {
    state.bestScore = state.myScore;
    try { wx.setStorageSync('resnap.mg.best', String(state.myScore)); } catch (_) {}
  }
  // 静默上报成绩至云端（失败也不影响体验）
  apiCall('POST', '/games/score', {
    anon_key: getAnonKey(),
    game_id: state.gameId,
    difficulty: 'normal',
    score: state.myScore,
    accuracy: Math.round((state.correct / Math.max(1, state.total)) * 1000) / 1000,
    avg_rt_ms: Math.round(state.rtSum / Math.max(1, state.total)),
    max_combo: state.maxCombo,
    duration_sec: Math.max(8, Math.round(state.rtSum / 1000)),
  }).catch(() => {});
  render();
}

function createOnlineRoom() {
  showToast('正在创建联机房间…');
  apiCall('POST', '/pk/rooms', { anon_key: getAnonKey(), game_id: state.gameId, total_trials: 12 })
    .then((res) => {
      state.roomCode = res.code;
      wx.showModal({
        title: `房间已创建：${res.code}`,
        content: '把 6 位房间码发给好友（或点右上角转发），对方打开即可同题分屏 PK！',
        confirmText: '复制码',
        cancelText: '返回',
        success(m) {
          if (m.confirm) wx.setClipboardData({ data: res.code });
        },
      });
    })
    .catch(() => showToast('联网创建失败，请先试 AI 对战'));
}

// ---- 视图渲染 ----
function renderHome() {
  const pad = 20;
  const cw = W - pad * 2;
  let y = SAFE_TOP + 18;

  // 顶部标题与年龄胶囊
  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.teal;
  ctx.font = '600 12px sans-serif';
  ctx.fillText('健脑房 · 微信小游戏终端', pad, y);
  roundRect(W - pad - 88, y - 16, 88, 26, 13, PALETTE.soft, PALETTE.teal, 1);
  ctx.fillStyle = PALETTE.tealDeep;
  ctx.font = '600 12px sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(AGES[state.ageIdx], W - pad - 44, y + 1);
  addBtn(W - pad - 88, y - 16, 88, 26, () => {
    state.ageIdx = (state.ageIdx + 1) % AGES.length;
    try { wx.setStorageSync('resnap.mg.age', String(state.ageIdx)); } catch (_) {}
    vibrate('light');
    showToast(`已切换年龄参考：${AGES[state.ageIdx]}`);
  });

  y += 32;
  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.ink1;
  ctx.font = '700 28px sans-serif';
  ctx.fillText('每天两分半，保持专注', pad, y);
  y += 22;
  ctx.fillStyle = PALETTE.ink3;
  ctx.font = '400 13px sans-serif';
  ctx.fillText(`最高纪录 ${state.bestScore ? state.bestScore.toFixed(1) + ' 分' : '待定段'} · 点击上方可切换年龄段`, pad, y);

  // 1. 玩法选择卡
  y += 24;
  ctx.fillStyle = PALETTE.ink2;
  ctx.font = '600 13px sans-serif';
  ctx.fillText('第一步：选择训练玩法', pad, y);
  y += 12;
  const gw = (cw - 16) / 3;
  GAMES.forEach((g, i) => {
    const x = pad + i * (gw + 8);
    const active = state.gameId === g.id;
    roundRect(x, y, gw, 76, 16, active ? PALETTE.soft : PALETTE.card, active ? PALETTE.teal : PALETTE.line, active ? 2 : 1);
    ctx.textAlign = 'center';
    ctx.fillStyle = active ? PALETTE.tealDeep : PALETTE.ink1;
    ctx.font = '700 17px sans-serif';
    ctx.fillText(g.name, x + gw / 2, y + 34);
    ctx.fillStyle = PALETTE.ink3;
    ctx.font = '400 11px sans-serif';
    ctx.fillText(g.sub.split('·')[1].trim(), x + gw / 2, y + 56);
    addBtn(x, y, gw, 76, () => {
      state.gameId = g.id;
      vibrate('light');
      render();
    });
  });

  // 2. AI 修仙三境实时分屏擂台
  y += 102;
  const curGame = GAMES.find((g) => g.id === state.gameId) || GAMES[0];
  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.ink2;
  ctx.font = '600 13px sans-serif';
  ctx.fillText(`第二步：迎战 AI 修仙三境（${curGame.name} · 12 题）`, pad, y);
  y += 12;

  ['lianqi', 'zhuji', 'jindan'].forEach((tid) => {
    const t = AI_TIERS[tid];
    roundRect(pad, y, cw, 68, 18, t.bg, t.color, 1.5);
    ctx.textAlign = 'left';
    ctx.fillStyle = t.color;
    ctx.font = '700 19px sans-serif';
    ctx.fillText(`${t.name}`, pad + 18, y + 30);
    ctx.fillStyle = PALETTE.ink2;
    ctx.font = '400 12px sans-serif';
    ctx.fillText(t.desc, pad + 18, y + 51);
    roundRect(W - pad - 92, y + 17, 76, 34, 17, t.color);
    ctx.textAlign = 'center';
    ctx.fillStyle = '#fdfaf3';
    ctx.font = '600 14px sans-serif';
    ctx.fillText('开战 →', W - pad - 54, y + 39);
    addBtn(pad, y, cw, 68, () => { vibrate('light'); startAiMatch(tid); });
    y += 80;
  });

  // 3. 规则与现实微习惯卡
  y += 8;
  roundRect(pad, y, cw, 92, 18, PALETTE.card, PALETTE.line, 1);
  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.amber;
  ctx.font = '600 12px sans-serif';
  ctx.fillText('今日实操微习惯 · Keep 式认知保鲜', pad + 16, y + 26);
  ctx.fillStyle = PALETTE.ink1;
  ctx.font = '600 15px sans-serif';
  const habit = state.ageIdx >= 5 ? '晚饭后复述 3 条见闻 + 轻散步 10 分钟' : (state.ageIdx <= 1 ? '学完一章合书 3 分钟主动回忆' : '35 分钟单窗专注块 · 关掉消息弹窗');
  ctx.fillText(habit, pad + 16, y + 52);
  ctx.fillStyle = PALETTE.ink3;
  ctx.font = '400 12px sans-serif';
  ctx.fillText(`规则：${curGame.rule}`, pad + 16, y + 74);

  // 4. 底部好友联机按钮
  const by = Math.max(y + 112, H - 76);
  roundRect(pad, by, cw, 48, 24, PALETTE.card, PALETTE.teal, 1.5);
  ctx.textAlign = 'center';
  ctx.fillStyle = PALETTE.teal;
  ctx.font = '600 15px sans-serif';
  ctx.fillText('创建 1v1 好友联机对战房（需联网）', W / 2, by + 30);
  addBtn(pad, by, cw, 48, createOnlineRoom);
}

function renderOppBar(y) {
  const pad = 16;
  const cw = W - pad * 2;
  const tier = AI_TIERS[state.tierId] || AI_TIERS.zhuji;
  roundRect(pad, y, cw, 118, 20, PALETTE.soft, state.oppFlash ? PALETTE.amberGlow : PALETTE.teal, state.oppFlash ? 3 : 1.5);

  ctx.textAlign = 'left';
  roundRect(pad + 14, y + 14, 48, 22, 11, tier.color);
  ctx.textAlign = 'center';
  ctx.fillStyle = '#fdfaf3';
  ctx.font = '700 12px sans-serif';
  ctx.fillText(tier.realm, pad + 38, y + 29);

  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.ink1;
  ctx.font = '700 16px sans-serif';
  ctx.fillText(state.oppName, pad + 70, y + 31);

  ctx.textAlign = 'right';
  ctx.fillStyle = PALETTE.tealDeep;
  ctx.font = '700 32px sans-serif';
  ctx.fillText(state.oppScore.toFixed(1), W - pad - 16, y + 48);

  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.ink2;
  ctx.font = '400 12px sans-serif';
  ctx.fillText(`连击 ×${state.oppCombo} · 正确率 ${state.oppAcc}% · ${state.oppNote}`, pad + 14, y + 66);

  // 进度条
  ctx.fillStyle = PALETTE.subtle;
  roundRect(pad + 14, y + 82, cw - 78, 12, 6, PALETTE.subtle);
  const pct = Math.min(1, state.oppProgress / state.total);
  if (pct > 0) roundRect(pad + 14, y + 82, Math.max(12, (cw - 78) * pct), 12, 6, PALETTE.amberGlow);
  ctx.textAlign = 'right';
  ctx.fillStyle = PALETTE.ink1;
  ctx.font = '600 12px sans-serif';
  ctx.fillText(`${state.oppProgress}/${state.total}`, W - pad - 16, y + 93);
}

function renderArena() {
  const pad = 16;
  const cw = W - pad * 2;
  let y = SAFE_TOP + 12;

  // 返回按钮
  ctx.textAlign = 'left';
  ctx.fillStyle = PALETTE.ink2;
  ctx.font = '600 14px sans-serif';
  ctx.fillText('‹ 返回大厅', pad, y + 16);
  addBtn(pad, y, 96, 34, () => { stopTimers(); state.screen = 'home'; render(); });

  const gMeta = GAMES.find((g) => g.id === state.gameId) || GAMES[0];
  ctx.textAlign = 'right';
  ctx.fillStyle = PALETTE.teal;
  ctx.font = '600 13px sans-serif';
  ctx.fillText(`${gMeta.name} · 我方 ${state.myScore.toFixed(1)} 分`, W - pad, y + 16);

  y += 38;
  renderOppBar(y);
  y += 136;

  // 我方进度条
  roundRect(pad, y, cw, 8, 4, PALETTE.subtle);
  const mp = Math.min(1, state.idx / state.total);
  if (mp > 0) roundRect(pad, y, Math.max(10, cw * mp), 8, 4, PALETTE.teal);
  y += 22;

  const boxH = Math.max(220, H - y - 190);
  if (state.screen === 'countdown') {
    roundRect(pad, y, cw, boxH, 24, PALETTE.soft, PALETTE.teal, 1.5);
    ctx.textAlign = 'center';
    ctx.fillStyle = PALETTE.teal;
    ctx.font = '600 16px sans-serif';
    ctx.fillText('双方已就绪，同步倒计时', W / 2, y + boxH / 2 - 58);
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 88px sans-serif';
    ctx.fillText(String(state.cdSec), W / 2, y + boxH / 2 + 28);
    ctx.fillStyle = PALETTE.ink2;
    ctx.font = '400 13px sans-serif';
    ctx.fillText(gMeta.rule, W / 2, y + boxH / 2 + 68);
    return;
  }

  if (state.screen === 'done_wait') {
    roundRect(pad, y, cw, boxH, 24, PALETTE.card, PALETTE.teal, 1.5);
    ctx.textAlign = 'center';
    ctx.fillStyle = PALETTE.teal;
    ctx.font = '600 16px sans-serif';
    ctx.fillText('你已率先完成全部题目！', W / 2, y + boxH / 2 - 42);
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 64px sans-serif';
    ctx.fillText(state.myScore.toFixed(1), W / 2, y + boxH / 2 + 24);
    ctx.fillStyle = PALETTE.ink2;
    ctx.font = '400 14px sans-serif';
    ctx.fillText('等待对手冲线揭晓最终胜负…', W / 2, y + boxH / 2 + 62);
    return;
  }

  if (state.screen === 'finished') {
    const delta = Math.round((state.myScore - state.oppScore) * 10) / 10;
    const isWin = delta > 0.05;
    roundRect(pad, y, cw, boxH + 110, 24, isWin ? PALETTE.soft : PALETTE.card, isWin ? PALETTE.teal : PALETTE.line, 2);
    ctx.textAlign = 'center';
    ctx.fillStyle = isWin ? PALETTE.teal : PALETTE.amber;
    ctx.font = '700 15px sans-serif';
    ctx.fillText(Math.abs(delta) <= 0.05 ? '势均力敌' : (isWin ? '本局胜出！' : '惜败一筹'), W / 2, y + 48);
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 24px sans-serif';
    const msg = Math.abs(delta) <= 0.05
      ? '平分秋色！'
      : (isWin ? `领先 ${state.oppName} ${Math.abs(delta).toFixed(1)} 分` : `${state.oppName}领先 ${Math.abs(delta).toFixed(1)} 分`);
    ctx.fillText(msg, W / 2, y + 84);

    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 46px sans-serif';
    ctx.fillText(state.myScore.toFixed(1), W / 2 - 84, y + 158);
    ctx.fillText(state.oppScore.toFixed(1), W / 2 + 84, y + 158);
    ctx.fillStyle = PALETTE.ink3;
    ctx.font = '700 18px sans-serif';
    ctx.fillText('VS', W / 2, y + 150);
    ctx.font = '400 13px sans-serif';
    ctx.fillText('我方', W / 2 - 84, y + 184);
    ctx.fillText(state.oppName, W / 2 + 84, y + 184);

    const bw = (cw - 48) / 2;
    const by = y + 220;
    roundRect(pad + 16, by, bw, 52, 26, PALETTE.teal);
    ctx.fillStyle = '#fdfaf3';
    ctx.font = '600 16px sans-serif';
    ctx.fillText('再战一局', pad + 16 + bw / 2, by + 32);
    addBtn(pad + 16, by, bw, 52, () => startAiMatch(state.tierId));

    roundRect(pad + 32 + bw, by, bw, 52, 26, PALETTE.card, PALETTE.line, 1.5);
    ctx.fillStyle = PALETTE.ink1;
    ctx.fillText('返回大厅', pad + 32 + bw + bw / 2, by + 32);
    addBtn(pad + 32 + bw, by, bw, 52, () => { state.screen = 'home'; render(); });
    return;
  }

  // playing
  const cur = state.trials[state.idx];
  if (!cur) return;
  const stimBg = state.flash === 'hit' ? PALETTE.soft : (state.flash === 'miss' ? '#fbe4de' : PALETTE.card);
  const stimBorder = state.flash === 'hit' ? PALETTE.teal : (state.flash === 'miss' ? PALETTE.danger : PALETTE.line);
  roundRect(pad, y, cw, boxH, 24, stimBg, stimBorder, state.flash ? 3 : 1);

  ctx.textAlign = 'center';
  ctx.fillStyle = PALETTE.ink3;
  ctx.font = '500 13px sans-serif';
  ctx.fillText(`第 ${state.idx + 1} / ${state.total} 题 · 连击 ×${state.combo}`, W / 2, y + 28);

  if (cur.kind === 'flanker') {
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 40px sans-serif';
    ctx.fillText(cur.row, W / 2, y + boxH / 2 + 16);
  } else if (cur.kind === 'switch') {
    const isP = cur.rule === 'parity';
    roundRect(W / 2 - 102, y + 54, 204, 34, 17, isP ? PALETTE.soft : PALETTE.amberSoft);
    ctx.fillStyle = isP ? PALETTE.teal : PALETTE.amber;
    ctx.font = '600 15px sans-serif';
    ctx.fillText(cur.ruleText, W / 2, y + 76);
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 68px sans-serif';
    ctx.fillText(cur.token, W / 2, y + boxH / 2 + 44);
  } else {
    ctx.fillStyle = cur.inkHex;
    ctx.font = '700 84px sans-serif';
    ctx.fillText(cur.word, W / 2, y + boxH / 2 + 34);
  }

  // 底部触控操作键（>=68px 高大按键）
  const cy = y + boxH + 18;
  if (cur.kind === 'flanker' || cur.kind === 'switch') {
    const bw = (cw - 14) / 2;
    const bh = 88;
    const lTxt = cur.kind === 'switch' ? cur.leftLabel : '← 左';
    const rTxt = cur.kind === 'switch' ? cur.rightLabel : '右 →';
    roundRect(pad, cy, bw, bh, 20, PALETTE.card, PALETTE.teal, 1.5);
    ctx.fillStyle = PALETTE.ink1;
    ctx.font = '700 20px sans-serif';
    ctx.fillText(lTxt, pad + bw / 2, cy + bh / 2 + 7);
    addBtn(pad, cy, bw, bh, () => submitAnswer('left'));

    roundRect(pad + bw + 14, cy, bw, bh, 20, PALETTE.card, PALETTE.teal, 1.5);
    ctx.fillStyle = PALETTE.ink1;
    ctx.fillText(rTxt, pad + bw + 14 + bw / 2, cy + bh / 2 + 7);
    addBtn(pad + bw + 14, cy, bw, bh, () => submitAnswer('right'));
  } else {
    const bw = (cw - 12) / 2;
    const bh = 66;
    STROOP_COLORS.forEach((c, i) => {
      const col = i % 2;
      const row = Math.floor(i / 2);
      const bx = pad + col * (bw + 12);
      const by = cy + row * (bh + 12);
      roundRect(bx, by, bw, bh, 18, PALETTE.card, c.hex, 2);
      ctx.beginPath();
      ctx.arc(bx + bw / 2 - 22, by + bh / 2, 7, 0, Math.PI * 2);
      ctx.fillStyle = c.hex;
      ctx.fill();
      ctx.fillStyle = PALETTE.ink1;
      ctx.font = '700 20px sans-serif';
      ctx.fillText(c.name, bx + bw / 2 + 8, by + bh / 2 + 7);
      addBtn(bx, by, bw, bh, () => submitAnswer(c.idx));
    });
  }
}

function render() {
  hitboxes = [];
  ctx.fillStyle = PALETTE.bg;
  ctx.fillRect(0, 0, W, H);
  if (state.screen === 'home') renderHome();
  else renderArena();

  if (state.toast) {
    roundRect(W / 2 - 128, H - 124, 256, 38, 19, 'rgba(19, 40, 48, 0.90)');
    ctx.textAlign = 'center';
    ctx.fillStyle = '#fdfaf3';
    ctx.font = '500 13px sans-serif';
    ctx.fillText(state.toast, W / 2, H - 100);
  }
}

// ---- 触摸与转发 ----
wx.onTouchStart((e) => {
  const t = e.touches && e.touches[0];
  if (!t) return;
  const x = t.clientX;
  const y = t.clientY;
  for (let i = hitboxes.length - 1; i >= 0; i -= 1) {
    const b = hitboxes[i];
    if (x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) {
      b.fn();
      break;
    }
  }
});

if (wx.showShareMenu) wx.showShareMenu({ withShareTicket: true });
if (wx.onShareAppMessage) {
  wx.onShareAppMessage(() => ({
    title: '来健脑房小游戏单挑炼气/筑基/金丹 AI，两分半测测专注力！',
  }));
}

render();
