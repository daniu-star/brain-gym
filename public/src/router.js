// 回神 Resnap —— 路由
// - hash 路由：`#/today`、`#/train/nback`、`#/evidence/C-3`
// - 守卫：未同意 → #/consent；未知 → 404 屏
// - 转场：普通路由 160ms（opacity + 8px 上移）；**训练路由 0ms**（反成瘾红线）

import { get, set, setUi } from './store.js';
import * as C from './core/constants.js';
import { isNarrow } from './core/viewport.js';
import { setAtmosphereHidden } from './fx/atmosphere.js';
import { ensureGlobalChatbot } from './views/chatbot.js';

const routes = new Map();
let current = null;
let currentStage = null;
let onRender = null;
let inFlight = false;      // startViewTransition 进行中：快速连点时不重复开新的

const ROUTE_TITLES = {
  '/': '健脑房 · 每天两分半脑力状态追踪',
  '/today': '主页 · 健脑房',
  '/m': '主页 · 健脑房',
  '/trend': '30 天趋势 · 健脑房',
  '/rank': '全站榜单 · 健脑房',
  '/strategy': '策略复盘 · 健脑房',
  '/evidence': '策略复盘 · 健脑房',
  '/ai': '事实核验室 · 健脑房',
  '/train': '训练场 · 健脑房',
  '/plan': '专属长期方案 · 健脑房',
  '/onboarding': '定制健脑方案 · 健脑房',
  '/me': '个人中心 · 健脑房',
  '/pk': '1v1 实时分屏擂台 · 健脑房',
  '/challenge': '每日三关连闯 · 健脑房',
  '/assess': '每日三关连闯 · 健脑房',
  '/consent': '使用指南 · 健脑房',
  '/settings': '设置与换机 · 健脑房',
  '/report': '周期报告 · 健脑房',
};

const TRAINING = new Set(C.TRAINING_ROUTES);

export function define(path, view) {
  routes.set(path, view);
}

export function onRoute(fn) {
  onRender = fn;
}

function parse() {
  const raw = (location.hash || '#/today').replace(/^#/, '') || '/today';
  const [path] = raw.split('?');
  const parts = path.split('/').filter(Boolean);
  // 精确匹配优先，再按 :param 匹配
  if (routes.has(path)) return { path, view: routes.get(path), params: {} };
  for (const [tpl, view] of routes) {
    if (!tpl.includes(':')) continue;
    const tp = tpl.split('/').filter(Boolean);
    if (tp.length !== parts.length) continue;
    const params = {};
    let ok = true;
    for (let i = 0; i < tp.length; i += 1) {
      if (tp[i].startsWith(':')) {
        try { params[tp[i].slice(1)] = decodeURIComponent(parts[i]); }
        catch { params[tp[i].slice(1)] = parts[i]; }
      } else if (tp[i] !== parts[i]) { ok = false; break; }
    }
    if (ok) return { path, view, params };
  }
  return { path, view: routes.get('*') ?? null, params: {} };
}

export function go(path, { replace = false } = {}) {
  const hash = `#${path}`;
  if (location.hash === hash) return render();
  if (replace) history.replaceState(null, '', hash);
  else location.hash = hash;
  return undefined;
}

export function isTrainingRoute(path = get().ui.route) {
  return path === '/assess' || path === '/challenge' || path.startsWith('/train/') || path.startsWith('/pk/');
}

export function render() {
  const { path, view, params } = parse();
  const app = document.getElementById('app');
  if (!app) return;
  if (!view) {
    // 原型里没有「页面不存在」这一屏，所以这里不写任何提示字（`*` 路由也会兜到 /today）。
    app.innerHTML = '';
    return;
  }

  // 路由切换前先清理上一屏的定时器、键盘监听、AbortController 与在途任务，根治孤儿 run 与监听泄漏
  if (currentStage) {
    try { currentStage.__abort?.abort(); } catch { /* ignore */ }
    try { currentStage.__assessStop?.(); } catch { /* ignore */ }
    try { currentStage.__nbackTrainStop?.(); } catch { /* ignore */ }
    try { currentStage.__stopTraining?.(); } catch { /* ignore */ }
    try { currentStage.__cleanup?.(); } catch { /* ignore */ }
    currentStage = null;
  }

  const training = isTrainingRoute(path);
  const prev = current;
  current = path;
  document.title = ROUTE_TITLES[path] || (path.startsWith('/pk/') ? '1v1 实时分屏擂台 · 健脑房' : '健脑房');
  setUi({ route: path }, { type: 'route', path, training });

  const node = view({ params, state: get(), training });
  const stage = node instanceof HTMLElement ? node : node?.el ?? node;
  if (!stage) return;

  if (training) {
    // 统一 /challenge 与 /assess 的 training 属性，确保开场与答题门禁口径一致
    stage.dataset.mode = 'training';
    stage.classList.add('is-training');
  }

  // 转场：训练路由直接换，不做任何过渡
  if (!training && prev && prev !== path && get().ui.motionOn) {
    stage.classList.add('route-enter');
    requestAnimationFrame(() => {
      requestAnimationFrame(() => stage.classList.remove('route-enter'));
    });
  }

  // 看板页是固定 1440×900 的舞台；文档页（报告/设置/同意/分享）要能自然滚动
  const isBoard = !!stage.querySelector?.('.screen') || stage.classList?.contains('screen') || stage.classList?.contains('stage');
  // 窄屏（手机）即使看板页也要能纵向滚动：手机画板 390×844 比视口高，
  // 用 fixed+overflow:hidden 会把底部栏切掉。
  const narrow = isNarrow();
  app.dataset.layout = isBoard && !narrow ? 'board' : 'doc';
  document.body.dataset.layout = app.dataset.layout;
  if (prev && prev !== path) {
    window.scrollTo(0, 0);
  }
  // transform 不影响布局占位：1440 宽的舞台缩到 390 时，文档仍然会被撑到 1440（出现横向滚动条）。
  // 所以外面套一层「按缩放后尺寸」的裁剪盒，宽度由 fitStage 写回。
  const vp = document.createElement('div');
  vp.className = 'vp';
  vp.appendChild(stage);
  setAtmosphereHidden(training);
  ensureGlobalChatbot().setHidden(training || path === '/ai' || path === '/evidence' || path === '/strategy');
  const swap = () => {
    app.replaceChildren(vp);
    currentStage = stage;
    onRender?.(path, stage);
    const main = stage.querySelector('#main') ?? stage;
    if (!main.hasAttribute('tabindex')) main.setAttribute('tabindex', '-1');
    if (!training) main.focus({ preventScroll: true });
  };
  // 直接替换 DOM，配合 CSS .route-enter 实现干脆转场，杜绝 startViewTransition 切页残影与竞态
  swap();
}

export function start() {
  window.addEventListener('hashchange', () => render());
  if (!location.hash) history.replaceState(null, '', '#/today');
  render();
}

export default { define, onRoute, go, render, start, isTrainingRoute };
