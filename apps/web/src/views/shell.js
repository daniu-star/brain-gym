// 健脑房 v26 —— 全站统一导航壳、SVG 图标系统与微型图表

import { ensureSingletonAtmosphere } from '../fx/atmosphere.js';
import { isSoundOn, toggleSound } from '../fx/audio.js';
import { iconSvg, dimGlyphSvg } from './visuals.js';
import { renderAccountCapsule } from './auth-modal.js';

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
    else el.setAttribute(k, String(v));
  }
  for (const c of children.flat()) {
    if (c === undefined || c === null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

export function timeGreeting() {
  const hr = new Date().getHours();
  if (hr >= 5 && hr < 11) return '晨光初透';
  if (hr >= 11 && hr < 17) return '午后清澄';
  if (hr >= 17 && hr < 21) return '暮色微暖';
  return '夜色宁静';
}

export function formatLocalStamp(iso) {
  const d = iso ? new Date(iso) : new Date();
  if (Number.isNaN(d.getTime())) return '';
  const mo = String(d.getMonth() + 1).padStart(2, '0');
  const da = String(d.getDate()).padStart(2, '0');
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return `${mo}月${da}日 ${hh}:${mm}`;
}

function isRouteMatch(activeRoute, route) {
  if (activeRoute === route) return true;
  if (route === '/' && activeRoute === '/today') return true;
  if (route === '/strategy' && activeRoute === '/evidence') return true;
  return false;
}

/** 全站统一语义壳：极简导航 + 双悬停 1s 下拉菜单（训练场快练舱 / 更多）+ 移动「更多」抽屉 + 单行极轻红线页脚 */
export function editorialShell(activeRoute, mainChildren) {
  ensureSingletonAtmosphere();
  const ac = new AbortController();
  const quickRooms = [
    ['nback', '记图形', '1–2 分', '背外侧前额叶 · 工作记忆'],
    ['flanker', '看箭头', '40 秒', '前扣带回 · 抗干扰'],
    ['switch', '切规则', '50 秒', '前额—顶叶 · 规则切换'],
    ['breath', '深呼吸', '45 秒', '迷走神经 · 自主放松'],
    ['stroop', '认颜色', '40 秒', '前额叶 · 冲动抑制'],
    ['trail', '连连看', '45 秒', '视觉皮层 · 空间扫描'],
  ];

  const moreItems = [
    ['#/me', '个人中心与画像', '年龄、性别、目标与设置'],
    ['#/trend', '30 天趋势与雷达', '六维雷达、黄金时段与 N-of-1'],
    ['#/strategy', '策略复盘', '脑区图谱与对症建议'],
    ['#/report', '周期报告', '周报与月度复盘'],
    ['#/ai', '事实核验室', '规则说明与 BYOK 配置'],
    ['#/settings', '设置与数据', '换机迁移、导出与清除'],
    ['#/consent', '使用指南', '了解健脑房与日常训练方式'],
  ];

  const isTrainActive = activeRoute === '/train';
  const isMoreActive = ['/trend', '/ai', '/report', '/settings', '/consent', '/me'].includes(activeRoute);

  // 混合型「训练场 ▾」下拉：点击直进训练场，悬停滑出 6 脑区快练舱，移走停顿 1s 收起
  const trainDropdown = h(
    'div',
    { class: 'rs-dropdown rs-dropdown--rooms', 'data-dropdown': '1' },
    h(
      'a',
      {
        class: `rs-nav__link rs-dropdown__btn${isTrainActive ? ' is-active' : ''}`,
        href: '#/train',
        'aria-current': isTrainActive ? 'page' : undefined,
        'aria-haspopup': 'menu',
        'aria-expanded': 'false',
      },
      '训练场',
      iconSvg('chevron-down', 14, 'rs-ico rs-dropdown__chev'),
    ),
    h(
      'div',
      { class: 'rs-dropdown__panel rs-dropdown__panel--grid', role: 'menu', 'data-on': '0' },
      ...quickRooms.map(([gid, title, time, sub], idx) => h(
        'a',
        {
          class: 'rs-dropdown__item rs-dropdown__room',
          href: `#/train/${gid}`,
          role: 'menuitem',
          style: `--i:${idx}`,
          'data-fx-label': title,
          'data-fx-sub': sub,
        },
        dimGlyphSvg(gid, 26),
        h('span', { class: 'rs-dropdown__room-name' }, title),
        h('span', { class: 'rs-dropdown__room-time' }, time),
      )),
    ),
  );

  // 「更多 ▾」折叠菜单：悬停滑出，移走精准停顿 1s 收起
  const moreDropdown = h(
    'div',
    { class: 'rs-dropdown', 'data-dropdown': '1' },
    h(
      'button',
      {
        type: 'button',
        class: `rs-dropdown__btn${isMoreActive ? ' is-active' : ''}`,
        'aria-haspopup': 'menu',
        'aria-expanded': 'false',
      },
      '更多',
      iconSvg('chevron-down', 14, 'rs-ico rs-dropdown__chev'),
    ),
    h(
      'div',
      { class: 'rs-dropdown__panel', role: 'menu', 'data-on': '0' },
      ...moreItems.map(([href, label, sub], idx) => h(
        'a',
        {
          class: 'rs-dropdown__item',
          href,
          role: 'menuitem',
          style: `--i:${idx}`,
          'data-fx-label': label,
          'data-fx-sub': sub,
        },
        h('span', {}, label),
      )),
    ),
  );

  const navLink = (route, label, tip) => {
    const active = isRouteMatch(activeRoute, route);
    return h(
      'a',
      {
        class: `rs-nav__link${active ? ' is-active' : ''}`,
        href: `#${route}`,
        'aria-current': active ? 'page' : undefined,
        'data-fx-label': label,
        'data-fx-sub': tip,
      },
      label,
    );
  };

  const syncSoundMeta = (btn, on) => {
    const msg = on ? '晨风声景已开 · 点击静音' : '开启晨风声景';
    btn.classList.toggle('is-on', on);
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.setAttribute('aria-label', msg);
    btn.setAttribute('data-fx-label', on ? '声景开' : '静音');
    btn.setAttribute('data-fx-sub', msg);
    btn.replaceChildren(iconSvg(on ? 'sound-on' : 'sound-off', 16));
  };

  const soundBtn = h('button', {
    type: 'button',
    class: 'rs-sound-btn',
    'data-fx': 'magnet-soft',
    onClick: () => syncSoundMeta(soundBtn, toggleSound()),
  });
  syncSoundMeta(soundBtn, isSoundOn());

  const mobileChatBtn = h(
    'button',
    {
      type: 'button',
      class: 'rs-mobile-chat-btn',
      'aria-label': '打开健脑房小助手',
      onClick: () => window.dispatchEvent(new CustomEvent('resnap:toggle-chat')),
    },
    iconSvg('chat', 16),
    '助手',
  );

  let mobileSoundState;
  const mobileSheet = h(
    'div',
    { class: 'rs-mobile-sheet', role: 'dialog', 'aria-label': '更多功能菜单', hidden: '' },
    h(
      'div',
      { class: 'rs-mobile-sheet__card' },
      h(
        'div',
        { class: 'rs-mobile-sheet__head' },
        h('strong', {}, '更多功能'),
        h('button', {
          type: 'button',
          class: 'rs-mobile-sheet__close',
          'aria-label': '关闭菜单',
          onClick: () => { mobileSheet.setAttribute('hidden', ''); mobileMoreBtn.setAttribute('aria-expanded', 'false'); },
        }, iconSvg('close', 18)),
      ),
      h(
        'div',
        { class: 'rs-mobile-sheet__list' },
        ...moreItems.map(([href, label, sub]) => h(
          'a',
          {
            class: 'rs-mobile-sheet__item',
            href,
            onClick: () => { mobileSheet.setAttribute('hidden', ''); mobileMoreBtn.setAttribute('aria-expanded', 'false'); },
          },
          h('strong', {}, label),
          h('span', {}, sub),
        )),
        h(
          'button',
          {
            type: 'button',
            class: 'rs-mobile-sheet__item',
            onClick: () => {
              const on = toggleSound();
              syncSoundMeta(soundBtn, on);
              mobileSoundState.textContent = on ? '已开启' : '已静音';
            },
          },
          h('strong', {}, '晨风声景'),
          (mobileSoundState = h('span', {}, isSoundOn() ? '已开启' : '已静音')),
        ),
      ),
    ),
  );
  mobileSheet.addEventListener('click', (e) => {
    if (e.target === mobileSheet) {
      mobileSheet.setAttribute('hidden', '');
      mobileMoreBtn.setAttribute('aria-expanded', 'false');
    }
  });

  const mobileMoreBtn = h(
    'button',
    {
      type: 'button',
      class: 'rs-mobile-more-btn',
      'aria-label': '打开更多菜单',
      'aria-expanded': 'false',
      onClick: () => {
        const isHidden = mobileSheet.hasAttribute('hidden');
        if (isHidden) {
          mobileSheet.removeAttribute('hidden');
          mobileMoreBtn.setAttribute('aria-expanded', 'true');
        } else {
          mobileSheet.setAttribute('hidden', '');
          mobileMoreBtn.setAttribute('aria-expanded', 'false');
        }
      },
    },
    iconSvg('menu', 18),
  );

  const header = h(
    'header',
    { class: 'rs-header' },
    h(
      'div',
      { class: 'rs-header__inner' },
      h(
        'a',
        {
          class: 'rs-brand',
          href: '#/',
          'data-fx-label': '健脑房',
          'data-fx-sub': '回到首页',
        },
        h('span', { class: 'rs-brand__zh' }, '健脑房'),
      ),
      h(
        'nav',
        { class: 'rs-nav', 'aria-label': '主导航' },
        navLink('/', '主页', '今日课表、段位光球与六维档案'),
        navLink('/plan', '方案', 'Keep 式 14/28/56 天专属健脑计划'),
        trainDropdown,
        navLink('/rank', '排行榜', '全站与分脑区榜单'),
        navLink('/strategy', '策略复盘', '脑区图谱与对症建议'),
        moreDropdown,
      ),
      h(
        'div',
        { class: 'rs-header__tools' },
        renderAccountCapsule(ac.signal),
        soundBtn,
        mobileChatBtn,
        mobileMoreBtn,
      ),
    ),
  );

  const mobileBar = h(
    'nav',
    { class: 'rs-mobile-bar', 'aria-label': '移动底部导航' },
    ...[
      ['/', '今日', 'home'],
      ['/plan', '计划', 'calendar'],
      ['/train', '训练', 'brain'],
      ['/rank', '榜单', 'trophy'],
      ['/me', '我的', 'user'],
    ].map(([route, label, ico]) => {
      const active = isRouteMatch(activeRoute, route)
        || (route === '/plan' && activeRoute === '/onboarding')
        || (route === '/me' && ['/trend', '/strategy', '/settings', '/report', '/ai'].includes(activeRoute));
      return h(
        'a',
        {
          class: `rs-mobile-bar__a${active ? ' is-active' : ''}`,
          href: `#${route}`,
          'aria-current': active ? 'page' : undefined,
        },
        iconSvg(ico, 17),
        h('span', {}, label),
      );
    }),
  );

  const footer = h(
    'footer',
    { class: 'rs-footer' },
    h(
      'a',
      {
        class: 'rs-footer__colophon',
        href: '#/consent',
        'data-fx-label': '使用指南',
        'data-fx-sub': '了解健脑房与日常训练方式',
      },
      '健脑房 · 每天两分半，保持头脑轻盈',
    ),
  );

  const page = h(
    'div',
    { class: 'rs-page' },
    header,
    h('main', { class: 'rs-main', id: 'main', tabindex: '-1' }, ...mainChildren),
    footer,
    mobileBar,
    mobileSheet,
  );
  page.__abort = ac;
  return page;
}

/** 微型半圆光学弧仪表 */
export function buildDimArcSvg(value) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 64 36');
  svg.setAttribute('class', 'rs-dim-gauge');
  svg.setAttribute('aria-hidden', 'true');

  const has = typeof value === 'number' && Number.isFinite(value);
  const pct = has ? Math.max(0.06, Math.min(1, value / 100)) : 0;
  const arcLen = 78.54;

  const track = document.createElementNS(ns, 'path');
  track.setAttribute('d', 'M 7 31 A 25 25 0 0 1 57 31');
  track.setAttribute('fill', 'none');
  track.setAttribute('stroke', 'rgba(19, 40, 48, 0.12)');
  track.setAttribute('stroke-width', '4');
  track.setAttribute('stroke-linecap', 'round');
  svg.appendChild(track);

  if (has) {
    const fill = document.createElementNS(ns, 'path');
    fill.setAttribute('d', 'M 7 31 A 25 25 0 0 1 57 31');
    fill.setAttribute('fill', 'none');
    fill.setAttribute('stroke', value >= 65 ? '#13666e' : '#944b10');
    fill.setAttribute('stroke-width', '4');
    fill.setAttribute('stroke-linecap', 'round');
    fill.setAttribute('stroke-dasharray', `${(arcLen * pct).toFixed(1)} ${arcLen}`);
    svg.appendChild(fill);
  }
  return svg;
}

/** 7 日有机贝塞尔面积曲线（支持准星滑动） */
export function buildWaveSvg(values = [], { isPreview = false, onScrub = null, onLeave = null } = {}) {
  const labels = ['一', '二', '三', '四', '五', '昨', '今'];
  const fullLabels = ['六天前', '五天前', '四天前', '三天前', '前天', '昨天', '今天'];
  const padded = Array.from({ length: 7 }, (_, i) => {
    const idx = i - (7 - values.length);
    return idx >= 0 ? values[idx] : null;
  });

  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 420 144');
  svg.setAttribute('class', 'rs-wave-svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', isPreview ? '近七天状态曲线预览' : '近七天脑力状态曲线');

  const gradId = `rsWave${Math.random().toString(36).slice(2, 7)}`;
  const defs = document.createElementNS(ns, 'defs');
  defs.innerHTML = `
    <linearGradient id="${gradId}Fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#13666e" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="#13666e" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="${gradId}Stroke" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#13666e"/>
      <stop offset="100%" stop-color="#c97324"/>
    </linearGradient>
  `;
  svg.appendChild(defs);

  const baseLine = document.createElementNS(ns, 'line');
  baseLine.setAttribute('x1', '18');
  baseLine.setAttribute('x2', '402');
  baseLine.setAttribute('y1', '66');
  baseLine.setAttribute('y2', '66');
  baseLine.setAttribute('stroke', 'rgba(19, 40, 48, 0.14)');
  baseLine.setAttribute('stroke-dasharray', '3 6');
  svg.appendChild(baseLine);

  const valid = padded.map((v, i) => ({ v, i })).filter((p) => typeof p.v === 'number' && Number.isFinite(p.v));
  const lo = valid.length >= 2 ? Math.max(0, Math.min(...valid.map((p) => p.v)) - 10) : 30;
  const hi = valid.length >= 2 ? Math.min(100, Math.max(...valid.map((p) => p.v)) + 10) : 80;
  const span = Math.max(20, hi - lo);
  const toX = (i) => 28 + i * 60;
  const toY = (v) => 98 - ((v - lo) / span) * 66;

  const pts = valid.map((p) => ({ x: toX(p.i), y: toY(p.v), v: p.v, i: p.i, label: fullLabels[p.i] }));

  if (pts.length >= 2) {
    let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    for (let k = 1; k < pts.length; k += 1) {
      const a = pts[k - 1];
      const b = pts[k];
      const cx = ((a.x + b.x) / 2).toFixed(1);
      d += ` C ${cx} ${a.y.toFixed(1)}, ${cx} ${b.y.toFixed(1)}, ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
    }
    const areaD = `${d} L ${pts[pts.length - 1].x.toFixed(1)} 108 L ${pts[0].x.toFixed(1)} 108 Z`;
    const area = document.createElementNS(ns, 'path');
    area.setAttribute('d', areaD);
    area.setAttribute('fill', `url(#${gradId}Fill)`);
    svg.appendChild(area);

    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', d);
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', `url(#${gradId}Stroke)`);
    path.setAttribute('stroke-width', '2.6');
    path.setAttribute('stroke-linecap', 'round');
    svg.appendChild(path);

    pts.forEach((pt, idx) => {
      const isLast = idx === pts.length - 1;
      const dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', pt.x.toFixed(1));
      dot.setAttribute('cy', pt.y.toFixed(1));
      dot.setAttribute('r', isLast ? '5' : '3');
      dot.setAttribute('fill', isLast ? '#944b10' : '#13666e');
      dot.setAttribute('stroke', '#fffdf8');
      dot.setAttribute('stroke-width', '1.8');
      svg.appendChild(dot);

      if (isLast || idx === 0) {
        const t = document.createElementNS(ns, 'text');
        t.setAttribute('x', pt.x.toFixed(1));
        t.setAttribute('y', String(Math.max(15, pt.y - 11)));
        t.setAttribute('text-anchor', 'middle');
        t.setAttribute('fill', isLast ? '#132830' : '#49626e');
        t.setAttribute('font-size', '12');
        t.setAttribute('font-weight', '500');
        t.setAttribute('font-family', 'IBM Plex Mono, monospace');
        t.textContent = String(Math.round(pt.v));
        svg.appendChild(t);
      }
    });

    const scrubLine = document.createElementNS(ns, 'line');
    scrubLine.setAttribute('y1', '14');
    scrubLine.setAttribute('y2', '110');
    scrubLine.setAttribute('stroke', 'rgba(148, 75, 16, 0.55)');
    scrubLine.setAttribute('stroke-width', '1.2');
    scrubLine.setAttribute('stroke-dasharray', '3 4');
    scrubLine.style.opacity = '0';
    svg.appendChild(scrubLine);

    const scrubHalo = document.createElementNS(ns, 'circle');
    scrubHalo.setAttribute('r', '10');
    scrubHalo.setAttribute('fill', 'rgba(201, 115, 36, 0.18)');
    scrubHalo.setAttribute('stroke', '#944b10');
    scrubHalo.setAttribute('stroke-width', '1.8');
    scrubHalo.style.opacity = '0';
    svg.appendChild(scrubHalo);

    const scrubText = document.createElementNS(ns, 'text');
    scrubText.setAttribute('text-anchor', 'middle');
    scrubText.setAttribute('fill', '#132830');
    scrubText.setAttribute('font-size', '12.5');
    scrubText.setAttribute('font-weight', '500');
    scrubText.setAttribute('font-family', 'IBM Plex Mono, monospace');
    scrubText.style.opacity = '0';
    svg.appendChild(scrubText);

    svg.style.cursor = 'crosshair';
    svg.addEventListener('pointermove', (e) => {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const sx = ((e.clientX - rect.left) / rect.width) * 420;
      let nearest = pts[0];
      let best = Infinity;
      for (const pt of pts) {
        const d0 = Math.abs(pt.x - sx);
        if (d0 < best) { best = d0; nearest = pt; }
      }
      scrubLine.setAttribute('x1', nearest.x.toFixed(1));
      scrubLine.setAttribute('x2', nearest.x.toFixed(1));
      scrubLine.style.opacity = '1';
      scrubHalo.setAttribute('cx', nearest.x.toFixed(1));
      scrubHalo.setAttribute('cy', nearest.y.toFixed(1));
      scrubHalo.style.opacity = '1';
      scrubText.setAttribute('x', nearest.x.toFixed(1));
      scrubText.setAttribute('y', String(Math.max(14, nearest.y - 14)));
      scrubText.textContent = `${nearest.label} · ${Math.round(nearest.v)}`;
      scrubText.style.opacity = '1';
      onScrub?.(nearest);
    });
    svg.addEventListener('pointerleave', () => {
      scrubLine.style.opacity = '0';
      scrubHalo.style.opacity = '0';
      scrubText.style.opacity = '0';
      onLeave?.();
    });
  } else if (pts.length === 1) {
    const pt = pts[0];
    const dot = document.createElementNS(ns, 'circle');
    dot.setAttribute('cx', pt.x.toFixed(1));
    dot.setAttribute('cy', pt.y.toFixed(1));
    dot.setAttribute('r', '5.5');
    dot.setAttribute('fill', '#944b10');
    dot.setAttribute('stroke', '#fffdf8');
    dot.setAttribute('stroke-width', '2');
    svg.appendChild(dot);
  } else {
    const ghost = document.createElementNS(ns, 'path');
    ghost.setAttribute('d', 'M 28 76 C 90 66, 150 54, 210 62 C 270 70, 330 50, 388 58');
    ghost.setAttribute('fill', 'none');
    ghost.setAttribute('stroke', 'rgba(19, 102, 110, 0.36)');
    ghost.setAttribute('stroke-width', '2');
    ghost.setAttribute('stroke-dasharray', '4 6');
    ghost.setAttribute('stroke-linecap', 'round');
    svg.appendChild(ghost);
  }

  labels.forEach((lbl, i) => {
    const t = document.createElementNS(ns, 'text');
    t.setAttribute('x', String(toX(i)));
    t.setAttribute('y', '132');
    t.setAttribute('text-anchor', 'middle');
    t.setAttribute('fill', i === 6 ? '#132830' : '#49626e');
    t.setAttribute('font-weight', i === 6 ? '500' : '400');
    t.setAttribute('font-size', '13');
    t.textContent = lbl;
    svg.appendChild(t);
  });

  return svg;
}
