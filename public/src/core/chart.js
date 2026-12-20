// 趋势折线：从真实测量点画线。
//
// 设计稿里这条线是**烘在底图上的**（Ardot 页 66:1 的 03-trend 底图）。
// 前端不能沿用那条线：它画的是设计稿的示例数据，一个还没测过的用户打开趋势页，
// 会看到一条自己没走过的走势 —— 这就是「拿示例冒充数据」，是产品的红线。
// 所以底图里的示例线已经用 `tools/erase_trend.py` 擦掉，这里负责画真的。
//
// 坐标与设计稿一致：SVG viewBox 0 0 1440 396，容器在屏底部 96px、高 396px，
// 于是 y_svg + 408 就是屏幕坐标、x_svg 就是屏幕坐标。

const VB_W = 1440;
const VB_H = 396;

/**
 * 折线图在屏上的占位（唯一真源）。
 * render.css 只管样式、不再写 bottom/height —— 否则「图在屏幕哪里」会有两处说法，
 * 改一处忘另一处，标注就会贴到线的外面去。视图挂图时用 applyChartBox() 下发。
 */
export const CHART_BOX = Object.freeze({ bottom: 96, height: VB_H });
export const STAGE_H = 900;

/** 屏顶到 SVG 顶的距离（标注要用它换算屏幕坐标）。 */
export const chartTop = (stageH = STAGE_H) => stageH - CHART_BOX.bottom - CHART_BOX.height;

export function applyChartBox(host) {
  host.style.bottom = `${CHART_BOX.bottom}px`;
  host.style.height = `${CHART_BOX.height}px`;
}
const X_LEFT = 120;
const X_RIGHT = 1320;
// 余额 0–100 映射到图上的纵向范围（留出上下边距，线不会贴边）
const Y_FOR_100 = 92;
const Y_FOR_0 = 320;

/** 余额 → SVG y（导出给视图用：标注要贴在点上）。y 越小越高。 */
export function yOf(index) {
  const v = Math.max(0, Math.min(100, Number(index)));
  return Y_FOR_0 - (Y_FOR_0 - Y_FOR_100) * (v / 100);
}

/** 第 i 个点在 x 轴上的位置（等距，不做时间缩放：设计稿也是等距）。 */
export function xOf(i, n) {
  if (n <= 1) return X_RIGHT;
  return X_LEFT + (X_RIGHT - X_LEFT) * (i / (n - 1));
}

function pathOf(indices) {
  const n = indices.length;
  return indices
    .map((v, i) => `${i === 0 ? 'M' : 'L'}${xOf(i, n).toFixed(1)},${yOf(v).toFixed(1)}`)
    .join(' ');
}

/**
 * 设计稿里那条示例线的原样路径。
 *
 * 只在 `?refstate=1`（视觉回归）时使用：回归要跟设计稿逐像素对齐，
 * 而设计稿画的就是这 20 个点。真实用户走 `chartSvg(points, {example:false})`，
 * 永远不会看到这条线。
 */
const EXAMPLE_D = 'M120,296 L186,292 L252,296 L318,262 L384,266 L450,262 L516,238 L582,242 '
  + 'L648,214 L714,218 L780,196 L846,200 L912,178 L978,182 L1044,162 L1110,166 '
  + 'L1176,140 L1242,144 L1320,132';

const SVG_NS = 'http://www.w3.org/2000/svg';

function el(name, attrs) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

/**
 * 画趋势图。
 *
 * @param {number[]} points 余额序列（旧→新）
 * @param {{example?: boolean}} [opts] example=true 时画设计稿示例线（仅视觉回归用）
 * @returns {SVGElement}
 */
export function chartSvg(points, opts = {}) {
  const svg = el('svg', { viewBox: `0 0 ${VB_W} ${VB_H}`, 'preserveAspectRatio': 'none',
                          'aria-hidden': 'true', class: 'trend-chart' });

  const defs = el('defs', {});
  defs.innerHTML = `
    <linearGradient id="trend-band" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="rgba(255,206,150,.16)"/>
      <stop offset="100%" stop-color="rgba(255,206,150,0)"/>
    </linearGradient>
    <linearGradient id="trend-line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="rgba(255,232,196,.30)"/>
      <stop offset="42%" stop-color="rgba(255,214,170,.72)"/>
      <stop offset="100%" stop-color="rgba(255,242,220,.95)"/>
    </linearGradient>`;
  svg.appendChild(defs);

  // 一个点都画不出来的时候：不画线、不画带子，只留空的坐标轴（底图里已有）
  const seq = Array.isArray(points) ? points.filter((v) => Number.isFinite(Number(v))) : [];
  if (opts.example) {
    svg.appendChild(el('path', {
      // 带子：线的下方到门槛高度
      d: EXAMPLE_D + ' L1320,196 L120,196 Z',
      fill: 'url(#trend-band)', opacity: '.55',
    }));
    svg.appendChild(el('path', {
      d: EXAMPLE_D, fill: 'none', stroke: 'url(#trend-line)',
      'stroke-width': 1.6, 'stroke-linejoin': 'round', 'stroke-linecap': 'round',
      class: 'trend-chart__line',
    }));
    for (const [cx, cy, r, color] of [[384, 262, 3.2, '#FFE0B4'], [1044, 162, 3.2, '#FFE0B4']]) {
      svg.appendChild(el('circle', { cx, cy, r, fill: color }));
    }
    svg.appendChild(el('circle', { cx: 1320, cy: 132, r: 4.6, fill: '#D9603A' }));
    svg.appendChild(el('circle', { cx: 1320, cy: 132, r: 12, fill: 'none',
                                   stroke: 'rgba(217,96,58,.42)', 'stroke-width': 1 }));
    return svg;
  }

  // 两个点不连线：两点必成一条「趋势」，但它是两次测量之间的差值，不是走势。
  // 设计稿的图例已经写了「一个点是 1 次测量」，门槛 4.4 也只有三次同向才叫抬了一档，
  // 所以第三次测量之前只画点、不画线 —— 不给人看一条不存在的趋势。
  if (seq.length >= 3) {
    const d = pathOf(seq);
    // 带子：只取线的下方一点，不做「门槛以内」的填充（那是示例稿的装饰语义）
    const n = seq.length;
    const yBase = Y_FOR_0;
    svg.appendChild(el('path', {
      d: `${d} L${xOf(n - 1, n).toFixed(1)},${yBase} L${X_LEFT},${yBase} Z`,
      fill: 'url(#trend-band)', opacity: '.5',
    }));
    svg.appendChild(el('path', {
      d, fill: 'none', stroke: 'url(#trend-line)',
      'stroke-width': 1.6, 'stroke-linejoin': 'round', 'stroke-linecap': 'round',
      class: 'trend-chart__line',
    }));
  }

  // 记号：最近一次用朱砂点（与设计稿的「今天」一致），更早的点用小点
  seq.forEach((v, i) => {
    const cx = xOf(i, seq.length).toFixed(1);
    const cy = yOf(v).toFixed(1);
    const isLast = i === seq.length - 1;
    if (isLast) {
      svg.appendChild(el('circle', { cx, cy, r: 4.6, fill: '#D9603A' }));
      svg.appendChild(el('circle', { cx, cy, r: 12, fill: 'none',
                                     stroke: 'rgba(217,96,58,.42)', 'stroke-width': 1 }));
    } else if (seq.length <= 7) {
      svg.appendChild(el('circle', { cx, cy, r: 3.2, fill: '#FFE0B4' }));
    }
  });

  return svg;
}
