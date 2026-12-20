// 屏幕渲染器：把 layout.js 的文本节点 1:1 铺到 1440×900 舞台上。
// 约定：
// - 每个文本节点都是**独立可编辑的 span**（不合并、不烘焙），与 Ardot 页 66:1 一一对应。
// - 位置/字号/行高/颜色/字体/对齐全部来自设计稿，前端不另立一套刻度。
// - 需要动效或交互的节点由视图给它加 data-fx / data-aria 标记，渲染器不猜。

import { screen } from './layout.js';
import { decoratePrototype, mountMenu, mountHitAreas } from './names.js';

const BGS = {
  '00-cover': '00-cover',
  '01-landing': '01-landing',
  '02-today': '02-today',
  '03-trend': '03-trend',
  '05-ai': '05-ai',
  '07-mobile': '07-mobile',
  '08-switch': '08-switch',
  '11-train': '11-train',
  '12-flanker': '12-flanker',
  '13-nback': '13-nback',
  '14-settle': '14-settle',
};

// 方案 A（去照片化）：深暗场与受光暖纸屏采用程序化渐变 + 108deg 光柱 + 轻噪点，
// 零 1× 模糊上采样、零外部摄影版权风险；仅 ?refstate=1 本地回归时加载烘焙底图。
const PAPER_SCREENS = new Set(['08-switch', '14-settle', '04-evidence']);
// 在方案 A 暗场底（L<0.05）下原本为亮光斑反色成的黑字不再需要反转，保持高对比暖白字
const DARK_SURFACE_KEEP_LIGHT = new Set(['66:27', '66:28', '66:29', '66:169', '66:170', '66:306']);
// 原烘焙暖金按钮上的深褐字，在方案 A 暗场底改为高对比暖金色（>13:1）
const DARK_SURFACE_CTA_GOLD = new Set(['66:65', '66:66', '66:215']);

import { a11yColor } from './a11y-colors.js';

/** ?refstate=1 = 视觉回归模式：不套对比度补偿色，截图要与设计稿逐像素对齐。 */
export function isRefState() {
  return document.documentElement.dataset.refstate === '1';
}

/** 文本节点 → span。`overrides` 可替换文案（数据驱动屏用）。 */
function textNode(n, overrides = {}) {
  const el = document.createElement('span');
  el.className = `tx tx--${n.f}`;
  el.dataset.node = n.id;
  el.textContent = overrides[n.id] ?? n.t;
  el.style.left = `${n.x}px`;
  el.style.top = `${n.y}px`;
  el.style.width = `${n.w}px`;
  el.style.minHeight = `${n.h}px`;
  el.style.fontSize = `${n.s}px`;
  el.style.lineHeight = n.lh ? `${n.lh}px` : 'normal';
  // 设计稿里少数 15px 次要文字对比度不足 AA（2.2–4.3）。补一个离线算好的
  // 同色相、仅明度微调的颜色；视觉回归模式不套，保证与定稿逐像素对齐。
  const skipInvert = !isRefState() && DARK_SURFACE_KEEP_LIGHT.has(n.id);
  const ctaGold = !isRefState() && DARK_SURFACE_CTA_GOLD.has(n.id);
  const tint = (isRefState() || skipInvert || ctaGold) ? null : a11yColor(n.id);
  el.style.color = ctaGold ? '#FFDAA8' : (tint || n.c);
  if (tint) el.dataset.a11y = '1';
  el.style.fontWeight = String(n.ww);
  if (n.a !== 'left') el.style.textAlign = n.a;
  // dx/dy：与设计稿定稿做像素校准后的基线补偿（浏览器与 Ardot 的基线模型不同）。
  // 这是「对齐设计稿」的补偿量，不是新的一套排版规则；没有校准过的节点为 0。
  const dy = n.dy ?? 0;
  if (n.dx || dy) {
    el.style.transform = `translate(${n.dx || 0}px, ${dy}px)`;
  }
  if (n.v) el.classList.add('tx--vert');
  return el;
}

/**
 * 关于「基线补偿」：试过、撤了。
 *
 * 逐节点在 ±4px 内搜最佳位移时，fs15 的 206 个节点里 197 个一致指向 dy=-1，
 * 看着像一笔稳赚的系统补偿。但整档下移 1px 之后，11 屏的排版差全部上升
 * （00-cover 1.40→1.49、11-train 1.12→1.29、07-mobile 1.22→1.37）——
 * 说明那个 -1 是抗锯齿相位差，不是位置差；逐节点搜索把边缘像素算成了位移。
 * 结论：不做基线补偿，让 CSS 按设计稿的盒顶 + 行高自己排。
 */

/**
 * 渲染一整屏。
 * @param {string} name  屏名（layout.js 里的 key）
 * @param {object} opts
 *   - overrides: { 节点id: 文案 } 数据覆盖
 *   - skip:      节点id 数组，不渲染（如占位「—」由数据层重画）
 *   - decorate:  (el, node) => void  逐节点加交互/动效标记
 *   - attrs:     { 节点id: {role, tabindex, ...} } 语义补丁
 */
export function renderScreen(name, opts = {}) {
  const { overrides = {}, decorate, attrs = {}, className = '', skip } = opts;
  // skip：成组的样本性文字（示例日期、示例协变量）在真实数据缺失时不渲染。
  // 渲染器本身不懂「谁是示例」，由视图告诉它。
  const skipSet = skip instanceof Set ? skip
    : new Set(Array.isArray(skip) ? skip : (skip ? Object.keys(skip) : []));
  const stage = document.createElement('div');
  // 同时挂 .stage：让 base.css 的等比缩放（--stage-scale）对所有屏生效，
  // 门禁脚本也用它来界定「舞台边界」。
  stage.className = `stage screen screen--${name} ${className}`.trim();
  stage.dataset.screen = name;

  const bg = document.createElement('div');
  if (isRefState() && BGS[name]) {
    bg.className = 'screen__bg';
    bg.style.backgroundImage = `url("./assets/bg/${BGS[name]}.webp")`;
  } else {
    const surface = PAPER_SCREENS.has(name) ? 'paper' : 'dark';
    bg.className = `screen__bg screen__bg--${surface}`;
  }
  stage.appendChild(bg);

  const layer = document.createElement('div');
  layer.className = 'screen__text';
  for (const n of screen(name)) {
    if (skipSet.has(n.id)) continue;
    const el = textNode(n, overrides);
    const patch = attrs[n.id];
    if (patch) {
      for (const [k, v] of Object.entries(patch)) {
        if (k === 'role' || k === 'tabindex' || k === 'ariaLabel') {
          if (k === 'ariaLabel') el.setAttribute('aria-label', v);
          else el.setAttribute(k, v);
        } else if (k === 'tag') {
          // 需要 <a>/<button> 语义时由 decorate 自己包
        } else {
          el.setAttribute(k, v);
        }
      }
    }
    if (decorate) decorate(el, n);
    // 原型自带的悬停显名 / 可点 / 磁吸 / 倾斜：统一在这里挂，视图不用一屏写一遍。
    decoratePrototype(el, name, n);
    layer.appendChild(el);
  }
  stage.appendChild(layer);
  // 「更多」下拉：条目与措辞逐字来自原型（core/names.js 的 MENUS）。
  // 训练屏没有「更多」，mountMenu 在 MENUS 里查不到就什么都不做。
  const nodeList = screen(name);
  mountHitAreas(stage, name, nodeList);
  mountMenu(stage, name, nodeList);
  return stage;
}

export default renderScreen;
