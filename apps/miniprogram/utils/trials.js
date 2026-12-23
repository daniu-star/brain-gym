// 健脑房小程序纯逻辑题库与 AI 对手引擎（确定性 mulberry32，与 Web 端同 seed 100% 互通！）

const GAME_CATALOG = [
  { id: 'nback', name: '记图形', role: '工作记忆', brain: '背外侧前额叶', time: '约 1 分', desc: '短时记忆刷新，切窗不易忘。' },
  { id: 'flanker', name: '看箭头', role: '抗干扰', brain: '前扣带回 ACC', time: '40 秒', desc: '滤除四周干扰，锁定中心方向。' },
  { id: 'switch', name: '切规则', role: '规则切换', brain: '前额—顶叶网络', time: '50 秒', desc: '清掉上件事余韵，顺滑换挡。' },
  { id: 'breath', name: '深呼吸', role: '自主放松', brain: '迷走神经 · 脑岛', time: '45 秒', desc: '吸 4 秒、呼 6 秒，松下紧绷。' },
  { id: 'stroop', name: '认颜色', role: '冲动抑制', brain: '前额叶 · 扣带回', time: '40 秒', desc: '别念字、选墨色，午后提神。' },
  { id: 'trail', name: '连连看', role: '空间扫描', brain: '顶叶—视觉皮层', time: '45 秒', desc: '交替连线，散一散盯屏的累。' },
];

const STROOP_COLORS = [
  { idx: 0, name: '红', hex: '#b0381e' },
  { idx: 1, name: '蓝', hex: '#1a5a84' },
  { idx: 2, name: '绿', hex: '#1b6f56' },
  { idx: 3, name: '橙', hex: '#b55400' },
];

const NBACK_SHAPES = [
  { id: 'circle', glyph: '●', label: '圆' },
  { id: 'square', glyph: '■', label: '方' },
  { id: 'triangle', glyph: '▲', label: '三角' },
  { id: 'diamond', glyph: '◆', label: '菱形' },
  { id: 'star', glyph: '★', label: '星' },
];

const AI_TIERS = {
  lianqi: {
    id: 'lianqi',
    realm: '炼气',
    name: '炼气 AI',
    title: '炼气 · 小试灵识',
    sub: '热身·约55分',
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
    sub: '均衡·约75分',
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
    sub: '极速·约92分',
    desc: '落子如电、几无错漏，须高速连击方能一较高下。',
    minMs: 490,
    maxMs: 820,
    acc: 0.94,
  },
};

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

function buildPkTrials(gameId, seed, total = 12) {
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
        conflict: !congruent,
      });
    }
    return list;
  }

  if (gameId === 'switch') {
    let rule = rng() < 0.5 ? 'parity' : 'letter';
    for (let i = 0; i < total; i += 1) {
      const switched = i > 0 && rng() < 0.55;
      if (switched) rule = rule === 'parity' ? 'letter' : 'parity';
      const num = 1 + Math.floor(rng() * 8);
      const isVowel = rng() < 0.5;
      const letter = isVowel ? pick(VOWELS) : pick(CONSONANTS);
      const answer = rule === 'parity'
        ? (num % 2 === 1 ? 'left' : 'right')
        : (isVowel ? 'left' : 'right');
      list.push({
        kind: 'switch',
        rule,
        ruleText: rule === 'parity' ? '本轮看数字：奇 ← / 偶 →' : '本轮看字母：元音 ← / 辅音 →',
        leftLabel: rule === 'parity' ? '← 奇数' : '← 元音',
        rightLabel: rule === 'parity' ? '偶数 →' : '辅音 →',
        token: `${letter}${num}`,
        answer,
        switched,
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
      conflict: wordIdx !== inkIdx,
    });
  }
  return list;
}

function buildNbackTrials(nLevel = 1, total = 14, seed = Date.now()) {
  const rng = mulberry32(seed);
  const seq = [];
  for (let i = 0; i < total; i += 1) {
    let shapeIdx;
    let isMatch = false;
    if (i >= nLevel && rng() < 0.38) {
      shapeIdx = seq[i - nLevel].shapeIdx;
      isMatch = true;
    } else {
      shapeIdx = Math.floor(rng() * NBACK_SHAPES.length);
      if (i >= nLevel && shapeIdx === seq[i - nLevel].shapeIdx) {
        shapeIdx = (shapeIdx + 1) % NBACK_SHAPES.length;
      }
    }
    seq.push({
      kind: 'nback',
      shapeIdx,
      glyph: NBACK_SHAPES[shapeIdx].glyph,
      label: NBACK_SHAPES[shapeIdx].label,
      isMatch,
      canJudge: i >= nLevel,
    });
  }
  return seq;
}

function buildTrailNodes(countPairs = 6, seed = Date.now()) {
  const rng = mulberry32(seed);
  const labels = [];
  for (let i = 1; i <= countPairs; i += 1) {
    labels.push(String(i));
    labels.push(String.fromCharCode(64 + i));
  }
  const nodes = labels.map((label, order) => ({ label, order, done: false }));
  // Fisher-Yates 洗牌呈现在 3x4 或 4x4 网格
  for (let i = nodes.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    const tmp = nodes[i];
    nodes[i] = nodes[j];
    nodes[j] = tmp;
  }
  return { nodes, sequence: labels };
}

function calcLiveScore(correct, answered, total, avgRtMs, comboMax) {
  if (answered <= 0) return 0;
  const acc = correct / answered;
  const speedBonus = Math.max(0, Math.min(1, (1600 - avgRtMs) / 1150));
  const comboBonus = Math.min(1, comboMax / Math.max(6, total * 0.7));
  const raw = acc * 68 + speedBonus * 20 + comboBonus * 12;
  return Math.round(Math.max(0, Math.min(99.5, raw)) * 10) / 10;
}

module.exports = {
  GAME_CATALOG,
  STROOP_COLORS,
  NBACK_SHAPES,
  AI_TIERS,
  mulberry32,
  buildPkTrials,
  buildNbackTrials,
  buildTrailNodes,
  calcLiveScore,
};
