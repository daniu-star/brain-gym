// 健脑房 v27 —— 极简 30 天趋势（去重复引导 + 光纸 KPI 微倾卡 + 悬停披露波动口径）

import { api } from '../api.js';
import { editorialShell, h } from './shell.js';
import {
  buildRadarSection,
  buildCircadianSection,
  buildNOf1Section,
  buildRx7dSection,
} from './insights-ui.js?v=35';

const MDC = 4.4;

function build30DaySvg(points = []) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 880 210');
  svg.style.cssText = 'display:block;width:100%;height:210px;';

  const defs = document.createElementNS(ns, 'defs');
  defs.innerHTML = `
    <linearGradient id="t30Fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#13666e" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="#13666e" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="t30Stroke" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#13666e"/>
      <stop offset="100%" stop-color="#c97324"/>
    </linearGradient>
  `;
  svg.appendChild(defs);

  const base = document.createElementNS(ns, 'line');
  base.setAttribute('x1', '46'); base.setAttribute('x2', '854');
  base.setAttribute('y1', '104'); base.setAttribute('y2', '104');
  base.setAttribute('stroke', 'rgba(19,40,48,0.12)');
  base.setAttribute('stroke-dasharray', '3 6');
  svg.appendChild(base);

  if (!points.length) {
    const ghost = document.createElementNS(ns, 'path');
    ghost.setAttribute('d', 'M 46 122 C 190 100, 330 116, 480 94 C 640 72, 740 88, 854 76');
    ghost.setAttribute('fill', 'none');
    ghost.setAttribute('stroke', 'rgba(19,102,110,0.34)');
    ghost.setAttribute('stroke-width', '2.2');
    ghost.setAttribute('stroke-dasharray', '5 7');
    svg.appendChild(ghost);
    return svg;
  }

  const vals = points.map((p) => Number(p.index));
  const lo = Math.max(0, Math.min(...vals, 50) - 10);
  const hi = Math.min(100, Math.max(...vals, 95) + 5);
  const span = Math.max(20, hi - lo);
  const n = points.length;

  [Math.round(hi), Math.round((hi + lo) / 2), Math.round(lo)].forEach((tv) => {
    const ty = 162 - ((tv - lo) / span) * 120;
    const gl = document.createElementNS(ns, 'line');
    gl.setAttribute('x1', '46'); gl.setAttribute('x2', '854');
    gl.setAttribute('y1', ty.toFixed(1)); gl.setAttribute('y2', ty.toFixed(1));
    gl.setAttribute('stroke', 'rgba(19,40,48,0.09)');
    gl.setAttribute('stroke-dasharray', '3 6');
    svg.appendChild(gl);
    const tl = document.createElementNS(ns, 'text');
    tl.setAttribute('x', '38'); tl.setAttribute('y', (ty + 4).toFixed(1));
    tl.setAttribute('text-anchor', 'end');
    tl.setAttribute('fill', '#49626e');
    tl.setAttribute('font-size', '13');
    tl.setAttribute('font-family', 'IBM Plex Mono, monospace');
    tl.textContent = String(tv);
    svg.appendChild(tl);
  });

  const pts = points.map((p, i) => ({
    x: n === 1 ? 450 : 58 + (i / (n - 1)) * 786,
    y: 162 - ((Number(p.index) - lo) / span) * 120,
    v: Number(p.index),
    date: p.date || '',
  }));

  if (pts.length === 1) {
    const p0 = pts[0];
    const halo = document.createElementNS(ns, 'circle');
    halo.setAttribute('cx', p0.x.toFixed(1)); halo.setAttribute('cy', p0.y.toFixed(1));
    halo.setAttribute('r', '18');
    halo.setAttribute('fill', 'rgba(19,102,110,0.12)');
    svg.appendChild(halo);

    const scoreTag = document.createElementNS(ns, 'text');
    scoreTag.setAttribute('x', p0.x.toFixed(1));
    scoreTag.setAttribute('y', (p0.y - 24).toFixed(1));
    scoreTag.setAttribute('text-anchor', 'middle');
    scoreTag.setAttribute('fill', '#132830');
    scoreTag.setAttribute('font-size', '14');
    scoreTag.setAttribute('font-weight', '500');
    scoreTag.setAttribute('font-family', 'IBM Plex Mono, monospace');
    scoreTag.textContent = `${p0.date.slice(5)} · ${Math.round(p0.v)}`;
    svg.appendChild(scoreTag);
  } else if (pts.length >= 2) {
    let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    for (let k = 1; k < pts.length; k += 1) {
      const a = pts[k - 1]; const b = pts[k];
      const cx = ((a.x + b.x) / 2).toFixed(1);
      d += ` C ${cx} ${a.y.toFixed(1)}, ${cx} ${b.y.toFixed(1)}, ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
    }
    const area = document.createElementNS(ns, 'path');
    area.setAttribute('d', `${d} L ${pts[pts.length - 1].x.toFixed(1)} 172 L ${pts[0].x.toFixed(1)} 172 Z`);
    area.setAttribute('fill', 'url(#t30Fill)');
    svg.appendChild(area);

    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', d);
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', 'url(#t30Stroke)');
    path.setAttribute('stroke-width', '2.6');
    path.setAttribute('stroke-linecap', 'round');
    svg.appendChild(path);
  }

  pts.forEach((pt, idx) => {
    const isLast = idx === pts.length - 1;
    const dot = document.createElementNS(ns, 'circle');
    dot.setAttribute('cx', pt.x.toFixed(1));
    dot.setAttribute('cy', pt.y.toFixed(1));
    dot.setAttribute('r', isLast ? '5.5' : '3.2');
    dot.setAttribute('fill', isLast ? '#944b10' : '#13666e');
    dot.setAttribute('stroke', '#fffdf8');
    dot.setAttribute('stroke-width', '1.8');
    svg.appendChild(dot);
  });

  const line = document.createElementNS(ns, 'line');
  line.setAttribute('y1', '18'); line.setAttribute('y2', '174');
  line.setAttribute('stroke', 'rgba(148,75,16,0.55)');
  line.setAttribute('stroke-dasharray', '3 4');
  line.style.opacity = '0';
  svg.appendChild(line);

  const label = document.createElementNS(ns, 'text');
  label.setAttribute('text-anchor', 'middle');
  label.setAttribute('fill', '#132830');
  label.setAttribute('font-size', '13');
  label.setAttribute('font-weight', '500');
  label.setAttribute('font-family', 'IBM Plex Mono, monospace');
  label.style.opacity = '0';
  svg.appendChild(label);

  svg.style.cursor = 'crosshair';
  svg.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect();
    if (!r.width) return;
    const sx = ((e.clientX - r.left) / r.width) * 880;
    let best = pts[0]; let dist = Infinity;
    for (const pt of pts) {
      const dd = Math.abs(pt.x - sx);
      if (dd < dist) { dist = dd; best = pt; }
    }
    line.setAttribute('x1', best.x.toFixed(1));
    line.setAttribute('x2', best.x.toFixed(1));
    line.style.opacity = '1';
    label.setAttribute('x', Math.max(70, Math.min(810, best.x)).toFixed(1));
    label.setAttribute('y', String(Math.max(18, best.y - 14)));
    label.textContent = `${best.date.slice(5)} · ${Math.round(best.v)}`;
    label.style.opacity = '1';
  });
  svg.addEventListener('pointerleave', () => {
    line.style.opacity = '0';
    label.style.opacity = '0';
  });

  return svg;
}

function buildTrendEl(trendData = null) {
  const pts = trendData?.points ?? [];
  const count = pts.length;
  const cur = count ? pts[count - 1] : null;
  const prev = count > 1 ? pts[count - 2] : null;
  const delta = trendData?.delta ?? (cur && prev ? cur.index - prev.index : null);
  const moved = delta !== null && Math.abs(delta) >= MDC;
  const deltaStr = delta === null ? '—' : (delta > 0 ? `+${delta.toFixed(1)}` : delta.toFixed(1));

  const head = h(
    'section',
    { class: 'rs-sub-head', 'data-reveal': 'down' },
    h('h1', { class: 'rs-h2' }, count ? `近 30 天变化 ${deltaStr}` : '近 30 天趋势'),
  );

  const chartSection = h(
    'section',
    {
      class: 'rs-trend-stage',
      'data-reveal': 'up',
      'data-fx-spot': '1',
      'data-fx-label': count >= 2 ? '30 天走势' : (count === 1 ? '已点亮首日基准点' : '30 天趋势待点亮'),
      'data-fx-sub': count >= 2 ? '滑动准星查看每日脑力得分' : '明天再测 1 次即可连成个人曲线',
    },
    build30DaySvg(pts),
  );

  const summaryRail = h(
    'section',
    { class: 'rs-rail', 'data-fx-spot-group': '1', 'data-reveal-group': '1' },
    h(
      'div',
      {
        class: 'rs-rail__item',
        'data-fx': 'tilt',
        'data-tilt-scale': 'subtle',
        'data-fx-spot': '1',
        'data-reveal': 'up',
        'data-reveal-delay': '0',
        'data-fx-label': '最近得分',
        'data-fx-sub': cur ? `记录于 ${cur.date}` : '完成任意一局即可记录',
      },
      h('div', { class: 'rs-dim-card__label' }, '最近得分'),
      h('div', { class: `rs-dim-card__num${cur ? '' : ' is-empty'}` }, cur ? String(Math.round(cur.index)) : '—'),
      h('div', { class: 'rs-dim-card__sub' }, cur ? `记录于 ${cur.date}` : '完成一局即可点亮'),
    ),
    h(
      'div',
      {
        class: 'rs-rail__item',
        'data-fx': 'tilt',
        'data-tilt-scale': 'subtle',
        'data-fx-spot': '1',
        'data-reveal': 'up',
        'data-reveal-delay': '48',
        'data-fx-label': '较前次变化',
        'data-fx-sub': moved ? `已超过日常波动门槛 ±${MDC} 分` : `日常波动门槛 ±${MDC} 分，当前在正常区间`,
      },
      h('div', { class: 'rs-dim-card__label' }, '较前次'),
      h('div', { class: `rs-dim-card__num${delta !== null ? '' : ' is-empty'}` }, deltaStr),
      h('div', { class: 'rs-dim-card__sub' }, `波动门槛 ±${MDC} 分`),
    ),
    h(
      'div',
      {
        class: 'rs-rail__item',
        'data-fx': 'tilt',
        'data-tilt-scale': 'subtle',
        'data-fx-spot': '1',
        'data-reveal': 'up',
        'data-reveal-delay': '96',
        'data-fx-label': '活跃天数',
        'data-fx-sub': '近 30 天融合三关挑战与单练记录',
      },
      h('div', { class: 'rs-dim-card__label' }, '活跃天数'),
      h('div', { class: `rs-dim-card__num${count ? '' : ' is-empty'}` }, String(count)),
      h('div', { class: 'rs-dim-card__sub' }, '融合挑战与单练'),
    ),
  );

  const ctas = h(
    'div',
    { class: 'rs-open-links', 'data-reveal': 'up', style: 'margin-top:32px;' },
    h(
      'a',
      {
        class: 'rs-btn rs-btn--primary',
        href: '#/challenge',
        'data-fx': 'magnet',
        'data-fx-label': '每日三关挑战',
        'data-fx-sub': '约 2.5 分钟 · 记录今日新点位',
      },
      h('span', { class: 'rs-btn__label' }, '开始三关挑战 →'),
    ),
  );

  return [head, chartSection, summaryRail, ctas];
}

export default function trendView() {
  let disposed = false;
  let lastTrend = null;
  let lastInsights = null;
  const host = h('div', {}, ...buildTrendEl(null));
  const insHost = h('div', { class: 'ins-stack' });
  const shell = editorialShell('/trend', [host, insHost]);
  shell.__cleanup = () => { disposed = true; };

  const renderInsights = () => {
    if (disposed || !lastInsights) return;
    insHost.replaceChildren(
      buildRadarSection(lastInsights.radar || [], lastInsights.weakest_game),
      buildCircadianSection(lastInsights.circadian),
      buildNOf1Section(lastInsights.n_of_1 || [], lastInsights.today, reloadInsights),
      buildRx7dSection(lastInsights.rx_7d || []),
    );
  };

  const reloadInsights = () => {
    api.insights().then((ins) => {
      if (disposed || !ins) return;
      lastInsights = ins;
      renderInsights();
    }).catch(() => {});
  };

  Promise.all([
    api.trend(30).catch(() => null),
    api.insights().catch(() => null),
  ]).then(([data, ins]) => {
    if (disposed) return;
    if (data) {
      lastTrend = data;
      host.replaceChildren(...buildTrendEl(lastTrend));
    }
    if (ins) {
      lastInsights = ins;
      renderInsights();
    }
  });

  return shell;
}
