// 手机屏（07-mobile）：设计稿里唯一一张手机画板。
//
// 与桌面 /today 的差别只有两处：字号是按 390×844 画的、底部是字号很小的四个 tab。
// 文字仍然全部来自 layout.js（设计稿），这里只做三件事：
//   1) 把会变的数字换成真实值（没测过就显示「—」，绝不回落到设计稿的示例 57）
//   2) 把「开始 / 今天练这个 / 四个 tab」接上路由
//   3) 藏掉一句只有在有历史数据时才成立的话（「0–100 · 比上次高 1」里的 +1 是示例值，
//      没有改写它的权限，所以宁可不显示）
import { renderScreen } from '../core/render.js';
import { get, set, selectors } from '../store.js';
import { api } from '../api.js';

// ?refstate=1 只在开发机（localhost/127.0.0.1）上生效：这是视觉回归用的设计稿同款数据，
// 线上任何用户都能开就等于在生产里展示假数据。
const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]', '0.0.0.0']);
const REFSTATE = (() => {
  try {
    return LOCAL_HOSTS.has(location.hostname) && new URLSearchParams(location.search).has('refstate');
  } catch {
    return false;
  }
})();

const START = '66:307';
const TAB = { '66:438': '#/m', '66:439': '#/train', '66:440': '#/trend', '66:441': '#/evidence' };
const CARD = ['66:305', '66:306'];
const DELTA_NOTE = '66:301';

function view() {
  // 数字一律走 selectors：视图不许自己算，也不许直接从 state 掏。
  const idx = selectors.index();
  const has = idx !== null && idx !== undefined;
  const overrides = {
    // 没测过 → 「—」；测过 → 真实余额。状态词同理。
    '66:299': has ? String(idx) : '—',
    '66:300': has ? (selectors.status() || '—') : '—',
  };
  if (!REFSTATE) {
    // 设计稿「0–100 · 比上次高 1」里的 +1 是示例值，没有改写它的权限：
    // 有数据就只保留有依据的刻度标签，没有数据就整句清空（不新编「低/持平」）。
    overrides[DELTA_NOTE] = has ? '0–100' : '';
  }
  const decorate = (el, node) => {
    if (node.id === START) {
      el.style.cursor = 'pointer';
      el.dataset.go = '#/assess';
      el.dataset.fx = 'hover';
    } else if (TAB[node.id]) {
      el.style.cursor = 'pointer';
      el.dataset.go = TAB[node.id];
      el.dataset.fx = 'hover';
    } else if (CARD.includes(node.id)) {
      el.style.cursor = 'pointer';
      el.dataset.go = '#/train';
      el.dataset.fx = 'hover';
    }
  };
  return renderScreen('07-mobile', { overrides, decorate });
}

function hooks(el) {
  if (REFSTATE) return; // 视觉回归用设计稿同款数据，别去打接口
  // 每次进屏重拉一次，避免「跑完测量回到这里还是旧分数」。
  // 注意：早先这里拿 get().index 当「上一次的值」，但 store 里存的是 get().today，
  // 于是 before 恒 "x|x"、永远不等于 now，replaceWith 又调 hooks → 无限重渲染
  // （实测 159 次请求/秒）。比较必须用 store 里真实存的那个对象。
  const before = JSON.stringify(get().today ?? null);
  api
    .today()
    .then((data) => {
      if (!el.isConnected) return;
      if (JSON.stringify(data ?? null) === before) return;
      set({ today: data ?? null });
      const next = view();
      el.replaceWith(next);
    })
    .catch(() => {});
}

export default function mobileView(state) {
  const el = view(state);
  hooks(el);
  return el;
}
