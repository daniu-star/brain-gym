// 健脑房 v26 —— 引导入口（去重首屏请求 + 完整键盘可达 + 实验臂挂载）

import { set, get, setUi, selectors, countTrainingFeedback } from './store.js';
import { installEffects } from './fx/index.js';
import router from './router.js';
import api, { DEMO } from './api.js';
import {
  todayView, trend, evidence, ai, train, rank, challenge,
  switchScreen, flanker, nbackTrain, breath, stroop, trail, settle,
} from './views/index.js';

const lazyPage = (exportName) => (ctx) => {
  let disposed = false;
  const wrap = document.createElement('div');
  wrap.className = 'rp-doc';
  wrap.__cleanup = () => { disposed = true; };
  import('./views/pages.js').then((mod) => {
    if (disposed) return;
    const view = mod[exportName]?.(ctx);
    if (!view) return;
    if (wrap.parentNode) wrap.replaceWith(view);
    else wrap.replaceChildren(view);
  });
  return wrap;
};

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '::1', '[::1]', '0.0.0.0']);
const REFSTATE = (() => {
  try {
    return LOCAL_HOSTS.has(location.hostname) && new URLSearchParams(location.search).has('refstate');
  } catch { return false; }
})();
try {
  if (REFSTATE) document.documentElement.dataset.refstate = '1';
} catch { /* ignore */ }

function enhanceA11y() {
  const nodes = document.querySelectorAll('[data-go], [role="link"], [role="button"]');
  for (const el of nodes) {
    if (el.dataset.a11yKey === '1') continue;
    if (el.matches('a[href], button, input, select, textarea')) continue;
    el.dataset.a11yKey = '1';
    if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '0');
    if (!el.hasAttribute('role')) el.setAttribute('role', el.dataset.go ? 'link' : 'button');
  }
}

const normPath = (p) => {
  const s = (p || '').replace(/^#+/, '');
  const t = s.length > 1 ? s.replace(/\/+$/, '') : s;
  return t || '/';
};

function applyAriaCurrent(stage, path) {
  const here = normPath(path);
  const root = stage || document;
  for (const el of root.querySelectorAll('[data-go]')) {
    if (normPath(el.dataset.go) === here) el.setAttribute('aria-current', 'page');
    else el.removeAttribute('aria-current');
  }
}

let ariaObserver = null;
function watchAriaCurrent(stage, path) {
  if (ariaObserver) { ariaObserver.disconnect(); ariaObserver = null; }
  const root = document.getElementById('app') || stage || document;
  if (!root || typeof MutationObserver !== 'function') return;
  let queued = false;
  ariaObserver = new MutationObserver(() => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      enhanceA11y();
      applyAriaCurrent(root, path);
    });
  });
  ariaObserver.observe(root, { childList: true, subtree: true });
  applyAriaCurrent(root, path);
}

function motionEnabled() {
  return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    && window.matchMedia('(hover: hover)').matches;
}

function toast(message, ms = 2400) {
  const app = document.getElementById('app');
  if (!app) return;
  const el = document.createElement('div');
  el.className = 'toast';
  el.setAttribute('role', 'status');
  el.textContent = message;
  app.appendChild(el);
  requestAnimationFrame(() => el.classList.add('is-on'));
  setTimeout(() => {
    el.classList.remove('is-on');
    setTimeout(() => el.remove(), 220);
  }, ms);
}

function exposeDebug() {
  if (!LOCAL_HOSTS.has(location.hostname)) return;
  if (!new URLSearchParams(location.search).has('debug')) return;
  globalThis.__resnap = { get, selectors, countTrainingFeedback };
}

async function boot() {
  exposeDebug();
  setUi({ motionOn: motionEnabled() }, { type: 'init' });

  router.define('/', todayView);
  router.define('/cover', todayView);
  router.define('/today', todayView);
  router.define('/m', todayView);
  router.define('/trend', trend);
  router.define('/rank', rank);
  router.define('/strategy', evidence);
  router.define('/evidence', evidence);
  router.define('/evidence/:code', evidence);
  router.define('/ai', ai);
  router.define('/train', train);
  router.define('/train/switch', switchScreen);
  router.define('/train/flanker', flanker);
  router.define('/train/nback', nbackTrain);
  router.define('/train/breath', breath);
  router.define('/train/stroop', stroop);
  router.define('/train/trail', trail);
  router.define('/challenge', challenge);
  router.define('/assess', challenge);
  router.define('/result/:id', settle);
  router.define('/consent', lazyPage('consentView'));
  router.define('/settings', lazyPage('settingsView'));
  router.define('/report', lazyPage('reportView'));
  router.define('/share/:slug', lazyPage('shareView'));
  router.define('*', todayView);

  applyExperimentArms();

  document.addEventListener('click', (e) => {
    const hit = e.target.closest?.('[data-go]');
    if (hit?.dataset.go) location.hash = `#${hit.dataset.go.replace(/^#+/, '')}`;
  });

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    if (e.repeat) return;
    const el = e.target.closest?.('[data-go], [role="link"], [role="button"]');
    if (!el) return;
    if (el.matches('button, a[href], input, select, textarea')) return;
    if (e.key === ' ' && el.getAttribute('role') !== 'button') return;
    if (el.dataset.go) {
      e.preventDefault();
      location.hash = `#${el.dataset.go.replace(/^#+/, '')}`;
    }
  });

  router.onRoute((path, stage) => {
    installEffects(path);
    watchAriaCurrent(stage, path);
    requestAnimationFrame(enhanceA11y);
  });
  router.start();

  // 仅当不在主页（主页自身已并发拉取 gamesProfile + today）且非训练页时，静默同步一次 today
  try {
    const mounted = get().ui.route;
    if (mounted !== '/' && mounted !== '/today' && mounted !== '/m' && !router.isTrainingRoute(mounted)) {
      const data = REFSTATE ? DEMO.today : await api.today();
      set({ today: data });
    }
  } catch { /* ignore */ }
  document.documentElement.dataset.ready = '1';
}

function recoverAfterFailure(err) {
  console.error('[brain-gym]', err);
  for (const el of document.querySelectorAll('[inert]')) el.removeAttribute('inert');
  document.documentElement.dataset.recovered = '1';
}

window.addEventListener('unhandledrejection', (e) => recoverAfterFailure(e.reason));
window.addEventListener('error', (e) => recoverAfterFailure(e.error ?? e.message));

boot();

export { toast, get };

async function applyExperimentArms() {
  try {
    const { arms } = await api.abAssign();
    document.documentElement.dataset.fxArm = arms?.['fx.density'] ?? 'control';
  } catch {
    document.documentElement.dataset.fxArm = 'control';
  }
}
