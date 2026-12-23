// 健脑房 v27 —— 画廊级视觉家具库（零外链 SVG 系统）
// 1. 统一 1.5px 线性图标库
// 2. 6 阶脑力段位棱镜徽章（初醒 → 宗师）
// 3. 6 枚分脑区几何微图腾 dimGlyphSvg（零内部小字，支撑首页六维砖与训练场五房）
// 4. 6 大脑区纯无字皮层交互图谱（静止零杂字，悬停弹出脑区名与当前分）
// 5. 6 款游戏纯几何玩法微缩图（去掉底部 12px 解释小字）
// 6. 段位光学进度环（主页能量球）

const NS = 'http://www.w3.org/2000/svg';

function svgEl(viewBox, cls, inner, attrs = {}) {
  const el = document.createElementNS(NS, 'svg');
  el.setAttribute('viewBox', viewBox);
  if (cls) el.setAttribute('class', cls);
  el.setAttribute('aria-hidden', attrs.ariaLabel ? 'false' : 'true');
  if (attrs.ariaLabel) {
    el.setAttribute('role', 'img');
    el.setAttribute('aria-label', attrs.ariaLabel);
  }
  if (attrs.width) el.setAttribute('width', String(attrs.width));
  if (attrs.height) el.setAttribute('height', String(attrs.height));
  el.innerHTML = inner;
  return el;
}

/* ==================== 1. 统一 1.5px 线性图标 ==================== */
const ICONS = {
  'sound-on': '<path d="M4 10h3.5L12 6.5v11L7.5 14H4z" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.8a7.4 7.4 0 0 1 0 10.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  'sound-off': '<path d="M4 10h3.5L12 6.5v11L7.5 14H4z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M15.5 9.5l5 5m0-5l-5 5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  'chevron-down': '<path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  'chevron-up': '<path d="M6 15l6-6 6 6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
  'arrow-right': '<path d="M5 12h14m-5-5l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  'arrow-left': '<path d="M19 12H5m5-5l-5 5 5 5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  spark: '<path d="M12 3l2.2 6.2L20.5 12l-6.3 2.2L12 21l-2.2-6.8L3.5 12l6.3-2.8L12 3z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>',
  pause: '<rect x="6.5" y="5" width="3.8" height="14" rx="1.2" fill="currentColor"/><rect x="13.7" y="5" width="3.8" height="14" rx="1.2" fill="currentColor"/>',
  play: '<path d="M7.5 5.5l11 6.5-11 6.5z" fill="currentColor" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>',
  close: '<path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  settings: '<circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M12 3.5v2.2M12 18.3v2.2M4.8 7.8l1.9 1.1M17.3 15.1l1.9 1.1M4.8 16.2l1.9-1.1M17.3 8.9l1.9-1.1" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  trophy: '<path d="M7 4h10v4.5a5 5 0 0 1-10 0V4zM7 6H4.5a2 2 0 0 0 0 4H7M17 6h2.5a2 2 0 0 1 0 4H17M12 13.5V18M8.5 20h7" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
  flame: '<path d="M12 3c2.8 3.2 5.5 6.2 5.5 10a5.5 5.5 0 1 1-11 0c0-2.5 1.3-4.7 2.8-6.4.2 1.6 1 2.7 2 3.2C11.4 7.6 11.4 5.2 12 3z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>',
  brain: '<path d="M9 5.5a3.5 3.5 0 0 0-3.2 4.9A3.2 3.2 0 0 0 6 16a3 3 0 0 0 3 3h2V5.5H9zM15 5.5a3.5 3.5 0 0 1 3.2 4.9A3.2 3.2 0 0 1 18 16a3 3 0 0 1-3 3h-2V5.5h2z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>',
  trend: '<path d="M4 17l5-5 4 3 7-8M15.5 7H20v4.5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  key: '<circle cx="8.5" cy="12" r="3.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M12 12h8M17 12v3M20 12v2.2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  home: '<path d="M4 10.5L12 4l8 6.5V19a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19v-8.5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>',
  compass: '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M15.2 8.8l-2 5.4-5.4 2 2-5.4 5.4-2z" fill="currentColor" fill-opacity="0.2" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>',
  chat: '<path d="M5 6.5h14a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 19 17.5h-7.5L7 20.5v-3H5A1.5 1.5 0 0 1 3.5 16V8A1.5 1.5 0 0 1 5 6.5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  calendar: '<rect x="4" y="5.5" width="16" height="14.5" rx="2.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 3.5v3.5M16 3.5v3.5M4 10h16M8.5 14h2.5M13.5 14h2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  user: '<circle cx="12" cy="8.5" r="3.6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M5 19.5c1.4-3.2 4-4.8 7-4.8s5.6 1.6 7 4.8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
};

export function iconSvg(name, size = 16, cls = 'rs-ico') {
  return svgEl('0 0 24 24', cls, ICONS[name] || ICONS.spark, { width: size, height: size });
}

/* ==================== 2. 6 阶脑力段位定制棱镜徽章 ==================== */
const TIER_META = {
  未定段: { stroke: '#4c6672', inner: '<circle cx="16" cy="16" r="8" stroke-dasharray="3 3" stroke="currentColor" stroke-width="1.6" fill="none"/>' },
  初醒: { stroke: '#4c6672', inner: '<circle cx="16" cy="16" r="9" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.6"/><circle cx="16" cy="16" r="3.5" fill="currentColor"/>' },
  澄明: { stroke: '#2c5a6c', inner: '<polygon points="16,5 26,16 16,27 6,16" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><circle cx="16" cy="16" r="3" fill="currentColor"/>' },
  锐焦: { stroke: '#1b6f56', inner: '<polygon points="16,4 27,12 23,26 9,26 5,12" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M16 9l3.5 7-3.5 5-3.5-5z" fill="currentColor"/>' },
  破壁: { stroke: '#1a5a84', inner: '<polygon points="16,3.5 27,10 27,22 16,28.5 5,22 5,10" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><polygon points="16,9 22,16 16,23 10,16" fill="currentColor" fill-opacity="0.72"/>' },
  洞见: { stroke: '#13666e', inner: '<polygon points="16,3 28,16 16,29 4,16" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.6"/><polygon points="16,7.5 23.5,16 16,24.5 8.5,16" fill="currentColor" fill-opacity="0.34" stroke="currentColor" stroke-width="1.3"/><circle cx="16" cy="16" r="3.2" fill="#9a4f12"/>' },
  宗师: { stroke: '#9a4f12', inner: '<polygon points="16,2.5 20,10 28.5,11.2 22.2,17.2 23.8,25.8 16,21.6 8.2,25.8 9.8,17.2 3.5,11.2 12,10" fill="currentColor" fill-opacity="0.22" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><circle cx="16" cy="15.5" r="3.4" fill="currentColor"/>' },
};

export function tierBadgeSvg(tierName = '未定段', size = 22) {
  const m = TIER_META[tierName] || TIER_META['未定段'];
  const el = svgEl('0 0 32 32', 'rs-tier-badge', m.inner, { width: size, height: size, ariaLabel: `${tierName}段位徽章` });
  el.style.color = m.stroke;
  return el;
}

/* ==================== 3. 6 枚专属双色几何微图腾（零内部小字） ==================== */
const DIM_GLYPHS = {
  nback: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#dff0ef" fill-opacity="0.72"/>
    <circle cx="15.5" cy="20" r="6.8" fill="none" stroke="#13666e" stroke-width="1.7"/>
    <circle cx="24.5" cy="20" r="6.8" fill="#fae9d2" fill-opacity="0.82" stroke="#944b10" stroke-width="1.7"/>
    <path d="M16 11.2 C18.5 8.5, 22.5 8.5, 24.5 11.2" fill="none" stroke="#944b10" stroke-width="1.4" stroke-linecap="round"/>
  `,
  flanker: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#dff0ef" fill-opacity="0.72"/>
    <path d="M8.5 20h4.5M27 20h4.5M20 8.5v4.5M20 27v4.5" stroke="#13666e" stroke-opacity="0.48" stroke-width="1.5" stroke-linecap="round"/>
    <circle cx="20" cy="20" r="6.5" fill="none" stroke="#13666e" stroke-width="1.6"/>
    <path d="M17.5 20h5m-2-2.2l2.2 2.2-2.2 2.2" fill="none" stroke="#944b10" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  `,
  switch: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#fae9d2" fill-opacity="0.72"/>
    <circle cx="15" cy="20" r="6.5" fill="#fffdf8" stroke="#944b10" stroke-width="1.7"/>
    <rect x="19" y="13.5" width="12.5" height="12.5" rx="3.5" fill="#dff0ef" fill-opacity="0.88" stroke="#13666e" stroke-width="1.7"/>
  `,
  breath: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#dcf2ea" fill-opacity="0.76"/>
    <circle cx="20" cy="20" r="11" fill="none" stroke="#1b6f56" stroke-opacity="0.34" stroke-width="1.4" stroke-dasharray="3 3"/>
    <circle cx="20" cy="20" r="7" fill="#1b6f56" fill-opacity="0.16" stroke="#1b6f56" stroke-width="1.6"/>
    <circle cx="20" cy="20" r="2.8" fill="#1b6f56"/>
  `,
  stroop: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#fae9d2" fill-opacity="0.68"/>
    <path d="M20 9.5 C25 16, 27.5 19.6, 27.5 23.2 A7.5 7.5 0 1 1 12.5 23.2 C12.5 19.6, 15 16, 20 9.5 Z" fill="#13666e" fill-opacity="0.18" stroke="#13666e" stroke-width="1.65" stroke-linejoin="round"/>
    <circle cx="22" cy="23" r="3" fill="#b0381e"/>
  `,
  trail: `
    <rect x="2" y="2" width="36" height="36" rx="11" fill="#dff0ef" fill-opacity="0.72"/>
    <path d="M11 26 L16.5 14 L23.5 24 L29 13" fill="none" stroke="#13666e" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="11" cy="26" r="2.6" fill="#13666e"/>
    <circle cx="16.5" cy="14" r="2.6" fill="#13666e"/>
    <circle cx="23.5" cy="24" r="3" fill="#944b10"/>
    <circle cx="29" cy="13" r="2.6" fill="#fffdf8" stroke="#13666e" stroke-width="1.5"/>
  `,
};

export function dimGlyphSvg(gameId = 'nback', size = 36) {
  return svgEl('0 0 40 40', 'rs-dim-glyph', DIM_GLYPHS[gameId] || DIM_GLYPHS.nback, {
    width: size,
    height: size,
  });
}

/* ==================== 4. 6 大脑区纯无字皮层交互图谱（静止无杂字，悬停浮出脑区名） ==================== */
const BRAIN_REGIONS = [
  {
    id: 'nback', dim: 'wm', label: '背外侧前额叶', game: '记图形', role: '工作记忆',
    href: '#/train/nback',
    d: 'M78 106 C82 72, 112 52, 148 54 C162 55, 174 62, 178 76 C168 96, 152 108, 126 112 C102 115, 86 114, 78 106 Z',
    ax: 124, ay: 82,
  },
  {
    id: 'flanker', dim: 'ac', label: '前扣带回 ACC', game: '看箭头', role: '抗干扰聚焦',
    href: '#/train/flanker',
    d: 'M132 108 C154 96, 184 86, 214 92 C226 95, 232 104, 228 114 C206 122, 172 124, 144 122 C134 121, 128 114, 132 108 Z',
    ax: 184, ay: 106,
  },
  {
    id: 'stroop', dim: 'spd', label: '前额叶 · 冲动抑制', game: '认颜色', role: '快速辨色',
    href: '#/train/stroop',
    d: 'M64 146 C62 124, 70 108, 86 108 C108 108, 128 118, 136 136 C132 152, 114 162, 88 162 C72 162, 65 156, 64 146 Z',
    ax: 96, ay: 138,
  },
  {
    id: 'switch', dim: 'ac', label: '前额—顶叶网络', game: '切规则', role: '规则切换',
    href: '#/train/switch',
    d: 'M178 60 C208 50, 248 54, 276 74 C284 84, 282 102, 266 110 C240 112, 216 98, 188 86 C178 80, 174 68, 178 60 Z',
    ax: 236, ay: 80,
  },
  {
    id: 'breath', dim: 'ac', label: '脑岛 · 迷走神经', game: '深呼吸', role: '自主降温',
    href: '#/train/breath',
    d: 'M144 134 C166 126, 206 128, 224 144 C232 156, 226 174, 202 182 C176 186, 152 178, 140 162 C134 150, 136 138, 144 134 Z',
    ax: 184, ay: 158,
  },
  {
    id: 'trail', dim: 'spd', label: '顶叶—视觉皮层', game: '连连看', role: '视空间扫描',
    href: '#/train/trail',
    d: 'M266 106 C294 94, 326 106, 336 136 C340 158, 326 180, 298 184 C272 186, 250 170, 246 146 C244 128, 252 114, 266 106 Z',
    ax: 294, ay: 146,
  },
];

export function buildBrainMapCard({ weakCode = 'wm', dimScores = {}, hasScore = false, title = '脑区图谱' } = {}) {
  const wrap = document.createElement('figure');
  wrap.className = 'rs-brain-card';
  wrap.setAttribute('data-fx', 'tilt');
  wrap.setAttribute('data-tilt-scale', 'subtle');
  wrap.setAttribute('data-fx-spot', '1');
  wrap.setAttribute('data-reveal', 'right');

  const head = document.createElement('figcaption');
  head.className = 'rs-brain-card__head';
  head.innerHTML = `<span class="rx-kicker">${title}</span><span class="rs-brain-card__legend"><em><i class="is-teal"></i>在线</em><em><i class="is-amber"></i>优先激活</em></span>`;

  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 400 244');
  svg.setAttribute('class', 'rs-brain-svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', '健脑房六大脑区交互图谱，悬停任意脑区查看详情并点击直达单练');

  const defs = `
    <defs>
      <radialGradient id="brHalo" cx="50%" cy="48%" r="54%">
        <stop offset="0%" stop-color="#e9c896" stop-opacity="0.34"/>
        <stop offset="62%" stop-color="#7ec4c8" stop-opacity="0.16"/>
        <stop offset="100%" stop-color="#f6efe2" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <ellipse cx="198" cy="122" rx="178" ry="102" fill="url(#brHalo)"/>
    <path d="M58 148 C52 104, 78 58, 134 44 C188 30, 258 38, 304 68 C342 94, 354 142, 336 178 C318 206, 276 208, 248 196 C234 214, 206 218, 190 202 C178 214, 174 226, 172 234 L154 232 C156 214, 158 198, 146 186 C106 186, 64 176, 58 148 Z"
      fill="#fffdf8" fill-opacity="0.88" stroke="#132830" stroke-opacity="0.14" stroke-width="1.4"/>
    <path d="M126 62 C142 82, 140 104, 122 120 M198 54 C206 76, 198 96, 180 112 M268 78 C264 106, 246 126, 224 136 M94 144 C122 146, 148 144, 170 136"
      fill="none" stroke="#132830" stroke-opacity="0.08" stroke-width="1.1" stroke-linecap="round"/>
  `;
  svg.innerHTML = defs;

  // 触屏端回显底条（桌面端通过 CSS 隐藏，保持零杂字）
  const captionBar = document.createElement('div');
  captionBar.className = 'rs-brain-card__foot';
  const setActiveDesc = (reg) => {
    const score = dimScores[reg.dim];
    const scoreTxt = typeof score === 'number' ? ` · ${Math.round(score)} 分` : '';
    captionBar.innerHTML = `<span><strong>${reg.game}</strong> · ${reg.label}${scoreTxt}</span><a href="${reg.href}" class="rx-tl-act">单练 →</a>`;
  };

  let defaultReg = BRAIN_REGIONS[0];
  BRAIN_REGIONS.forEach((reg) => {
    const isWeak = hasScore && reg.dim === weakCode;
    if (isWeak && defaultReg === BRAIN_REGIONS[0]) defaultReg = reg;
    const fillCol = isWeak ? '#c97324' : '#13666e';
    const fillOp = isWeak ? '0.38' : '0.22';
    const strokeCol = isWeak ? '#9a4f12' : '#13666e';
    const score = dimScores[reg.dim];
    const scoreTxt = typeof score === 'number' ? ` · ${Math.round(score)} 分` : '';

    const g = document.createElementNS(NS, 'g');
    g.setAttribute('class', `rs-brain-region${isWeak ? ' is-weak' : ''}`);
    g.setAttribute('tabindex', '0');
    g.setAttribute('role', 'button');
    g.setAttribute('data-fx-label', reg.game);
    g.setAttribute('data-fx-sub', `${reg.label} · ${reg.role}${scoreTxt}`);
    g.setAttribute('data-fx-anchor', 'path');
    g.setAttribute('aria-label', `${reg.game}：${reg.label}（${reg.role}${scoreTxt}），点击直达单练`);
    g.innerHTML = `
      <path d="${reg.d}" fill="${fillCol}" fill-opacity="${fillOp}" stroke="${strokeCol}" stroke-width="${isWeak ? '1.8' : '1.2'}" stroke-opacity="${isWeak ? '0.88' : '0.52'}"/>
      <circle cx="${reg.ax}" cy="${reg.ay}" r="${isWeak ? '4.2' : '3'}" fill="${strokeCol}" fill-opacity="0.88"/>
    `;
    const activate = () => {
      svg.classList.add('has-hover');
      svg.querySelectorAll('.rs-brain-region').forEach((n) => n.classList.remove('is-focus'));
      g.classList.add('is-focus');
      setActiveDesc(reg);
    };
    const deactivate = () => {
      svg.classList.remove('has-hover');
      g.classList.remove('is-focus');
    };
    g.addEventListener('pointerenter', activate);
    g.addEventListener('pointerleave', deactivate);
    g.addEventListener('focus', activate);
    g.addEventListener('blur', deactivate);
    g.addEventListener('click', () => {
      const isTouch = matchMedia('(hover: none), (pointer: coarse)').matches;
      if (isTouch && !g.classList.contains('is-focus')) {
        // 触屏首次点击先高亮展示脑区底条说明，第二次点击或点底条按钮才跳转
        activate();
        return;
      }
      location.hash = reg.href;
    });
    g.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); location.hash = reg.href; }
    });
    svg.appendChild(g);
  });

  setActiveDesc(defaultReg);
  wrap.append(head, svg, captionBar);
  return wrap;
}

/* ==================== 5. 6 款游戏纯几何微缩示意图（去除底部解释小字） ==================== */
const GAME_MINIS = {
  nback: `
    <rect x="18" y="54" width="44" height="44" rx="12" fill="#fffdf8" stroke="#13666e" stroke-opacity="0.35" stroke-width="1.6"/>
    <circle cx="40" cy="76" r="12" fill="#13666e" fill-opacity="0.72"/>
    <path d="M68 76h14" stroke="#4c6672" stroke-width="1.5" stroke-dasharray="3 3"/>
    <rect x="88" y="54" width="44" height="44" rx="12" fill="#fffdf8" stroke="#132830" stroke-opacity="0.22" stroke-width="1.5"/>
    <polygon points="110,64 122,86 98,86" fill="#4c6672" fill-opacity="0.55"/>
    <path d="M138 76h14" stroke="#4c6672" stroke-width="1.5" stroke-dasharray="3 3"/>
    <rect x="158" y="48" width="52" height="56" rx="14" fill="#fae9d2" stroke="#9a4f12" stroke-width="2"/>
    <circle cx="184" cy="76" r="14" fill="#9a4f12"/>
    <path d="M40 46 C72 16, 152 16, 184 40" fill="none" stroke="#9a4f12" stroke-width="1.8" stroke-dasharray="4 4"/>
  `,
  flanker: `
    <g font-family="IBM Plex Mono, monospace" font-size="26" font-weight="500" text-anchor="middle">
      <text x="40" y="88" fill="#4c6672" fill-opacity="0.52">←</text>
      <text x="76" y="88" fill="#4c6672" fill-opacity="0.52">←</text>
      <rect x="94" y="52" width="40" height="52" rx="10" fill="#dff0ef" stroke="#13666e" stroke-width="2"/>
      <text x="114" y="87" fill="#132830" font-weight="700">→</text>
      <text x="152" y="88" fill="#4c6672" fill-opacity="0.52">←</text>
      <text x="188" y="88" fill="#4c6672" fill-opacity="0.52">←</text>
    </g>
    <path d="M114 30v14M114 112v14" stroke="#9a4f12" stroke-width="2" stroke-linecap="round"/>
  `,
  switch: `
    <circle cx="72" cy="78" r="36" fill="#fae9d2" fill-opacity="0.72" stroke="#9a4f12" stroke-width="2"/>
    <circle cx="72" cy="78" r="14" fill="#b0381e"/>
    <path d="M112 78h16m-5-5l5 5-5 5" fill="none" stroke="#132830" stroke-width="1.8" stroke-linecap="round"/>
    <rect x="134" y="42" width="72" height="72" rx="16" fill="#dff0ef" fill-opacity="0.86" stroke="#13666e" stroke-width="2"/>
    <rect x="156" y="64" width="28" height="28" rx="6" fill="#13666e"/>
  `,
  breath: `
    <circle cx="114" cy="78" r="54" fill="#dff0ef" fill-opacity="0.46" stroke="#13666e" stroke-dasharray="4 5" stroke-width="1.5"/>
    <circle cx="114" cy="78" r="36" fill="#fae9d2" fill-opacity="0.68" stroke="#9a4f12" stroke-width="1.8"/>
    <circle cx="114" cy="78" r="18" fill="#13666e" fill-opacity="0.86"/>
    <text x="114" y="83" text-anchor="middle" fill="#fffdf8" font-size="12" font-weight="600">4·6</text>
  `,
  stroop: `
    <rect x="46" y="30" width="136" height="74" rx="18" fill="#fffdf8" stroke="#13666e" stroke-opacity="0.26" stroke-width="1.6"/>
    <text x="114" y="82" text-anchor="middle" fill="#13666e" font-family="Noto Serif SC, serif" font-size="44" font-weight="700">红</text>
    <g transform="translate(52,118)">
      <rect x="0" y="0" width="26" height="14" rx="7" fill="#b0381e"/>
      <rect x="34" y="0" width="26" height="14" rx="7" fill="#13666e" stroke="#132830" stroke-width="1.6"/>
      <rect x="68" y="0" width="26" height="14" rx="7" fill="#1b6f56"/>
      <rect x="102" y="0" width="26" height="14" rx="7" fill="#c97324"/>
    </g>
  `,
  trail: `
    <path d="M44 106 L86 50 L138 94 L184 46" fill="none" stroke="#13666e" stroke-width="2" stroke-dasharray="5 4"/>
    <g font-family="IBM Plex Mono, monospace" font-size="13" font-weight="700" text-anchor="middle">
      <circle cx="44" cy="106" r="15" fill="#13666e"/><text x="44" y="111" fill="#fffdf8">1</text>
      <circle cx="86" cy="50" r="15" fill="#13666e"/><text x="86" y="55" fill="#fffdf8">A</text>
      <circle cx="138" cy="94" r="15" fill="#fae9d2" stroke="#9a4f12" stroke-width="2"/><text x="138" y="99" fill="#9a4f12">2</text>
      <circle cx="184" cy="46" r="15" fill="#fffdf8" stroke="#132830" stroke-opacity="0.35" stroke-width="1.5"/><text x="184" y="51" fill="#132830">B</text>
    </g>
  `,
};

export function gameMiniSvg(gameId = 'nback') {
  return svgEl('0 0 228 150', 'tr-spot__mini', GAME_MINIS[gameId] || GAME_MINIS.nback, {
    ariaLabel: `${gameId} 玩法示意`,
  });
}

/* ==================== 6. 主页能量球段位进度光环 ==================== */
export function orbProgressSvg(progressPct = 0, color = '#13666e') {
  const safeColor = /^#[0-9a-fA-F]{3,8}$/.test(String(color || '').trim()) ? String(color).trim() : '#13666e';
  const r = 114;
  const circ = 2 * Math.PI * r;
  const pct = Math.max(0.06, Math.min(1, (Number(progressPct) || 0) / 100));
  const dash = (circ * pct).toFixed(1);
  return svgEl(
    '0 0 256 256',
    'rs-orb-ring-svg',
    `
      <circle cx="128" cy="128" r="${r}" fill="none" stroke="rgba(19,40,48,0.08)" stroke-width="2.6"/>
      <circle cx="128" cy="128" r="${r}" fill="none" stroke="${safeColor}" stroke-width="3.6" stroke-linecap="round"
        stroke-dasharray="${dash} ${circ.toFixed(1)}" transform="rotate(-90 128 128)"/>
    `,
  );
}
