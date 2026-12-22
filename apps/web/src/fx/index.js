// 健脑房 v27 —— 专属「棱镜光滴」光标与六大光学微交互引擎
// 1. 全站唯一按需 rAF 循环：静止且弹簧收敛后自动停帧（0% 空闲耗电）。
// 2. 零帧内 querySelectorAll、缓存未变形 baseRect、纯 GPU transform/opacity/translate。
// 3. 点击/键盘下拉菜单与视觉指针动效解耦，确保移动端与减弱动效 100% 可用；训练答题态一票否决。

import { MOTION_VETO_SELECTORS } from '../core/constants.js';

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (t) => t * t * (3 - 2 * t);
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const noHover = () => matchMedia('(hover: none)').matches || matchMedia('(pointer: coarse)').matches || innerWidth <= 760;

export function effectsAllowed(route) {
  if (reduced() || noHover()) return false;
  if (route === '/assess' || route === '/challenge' || route.startsWith('/train/')) return false;
  if (MOTION_VETO_SELECTORS?.length && document.querySelector('[data-mode="training"]')) return false;
  return true;
}

/* ==================== 全局菜单控制（独立于指针特效，确保触屏与减弱动效可用） ==================== */
let menusInstalled = false;

function ensureDropdownMenus() {
  if (menusInstalled) return;
  menusInstalled = true;

  const timers = new WeakMap();
  const GRACE_MS = 200;
  const trail = [];

  const getPanel = (wrap) => wrap?.querySelector?.('.fx-menu, .rs-dropdown__panel');
  const getTrigger = (wrap) => wrap?.querySelector?.('[aria-haspopup="menu"], .rs-dropdown__btn');

  const closeNow = (wrap) => {
    const panel = getPanel(wrap);
    if (!panel) return;
    clearTimeout(timers.get(wrap));
    timers.delete(wrap);
    panel.dataset.on = '0';
    panel.dataset.grace = '0';
    wrap.dataset.open = '0';
    getTrigger(wrap)?.setAttribute('aria-expanded', 'false');
  };

  const open = (wrap) => {
    const panel = getPanel(wrap);
    if (!panel) return;
    clearTimeout(timers.get(wrap));
    timers.delete(wrap);
    for (const other of document.querySelectorAll('[data-dropdown], [data-menu]')) {
      if (other !== wrap) closeNow(other);
    }
    panel.dataset.grace = '0';
    panel.dataset.on = '1';
    wrap.dataset.open = '1';
    getTrigger(wrap)?.setAttribute('aria-expanded', 'true');
  };

  const inAimCone = (wrap) => {
    if (trail.length < 2) return false;
    const panel = getPanel(wrap);
    if (!panel || panel.dataset.on !== '1') return false;
    const pr = panel.getBoundingClientRect();
    const prev = trail[0];
    const cur = trail[trail.length - 1];
    // 指针正向下移向面板顶边（含 ±16px 宽容角）时，不急于启动关门倒计时
    return cur.y > prev.y && cur.y < pr.top + 8 && cur.x >= pr.left - 18 && cur.x <= pr.right + 18;
  };

  const scheduleClose = (wrap) => {
    const panel = getPanel(wrap);
    if (!panel || panel.dataset.on !== '1') return;
    clearTimeout(timers.get(wrap));
    panel.dataset.grace = '1';
    const delay = inAimCone(wrap) ? Math.max(GRACE_MS, 420) : GRACE_MS;
    const id = setTimeout(() => {
      if (wrap.matches(':hover') || panel.matches(':hover')) {
        panel.dataset.grace = '0';
        return;
      }
      closeNow(wrap);
    }, delay);
    timers.set(wrap, id);
  };

  document.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse') return;
    trail.push({ x: e.clientX, y: e.clientY });
    if (trail.length > 3) trail.shift();
  }, { passive: true });

  document.addEventListener('pointerover', (e) => {
    if (e.pointerType !== 'mouse' || reduced()) return;
    const wrap = e.target?.closest?.('[data-dropdown], [data-menu]');
    if (wrap) open(wrap);
  }, { passive: true });

  document.addEventListener('pointerout', (e) => {
    if (e.pointerType !== 'mouse' || reduced()) return;
    const wrap = e.target?.closest?.('[data-dropdown], [data-menu]');
    if (!wrap) return;
    const rel = e.relatedTarget;
    if (rel && wrap.contains(rel)) return;
    // 若直接滑向另一个下拉菜单，立即交棒，不留双菜单重叠
    if (rel?.closest?.('[data-dropdown], [data-menu]')) {
      closeNow(wrap);
      return;
    }
    scheduleClose(wrap);
  }, { passive: true });

  document.addEventListener('click', (e) => {
    const btn = e.target?.closest?.('[data-dropdown] button[aria-haspopup="menu"], [data-menu] > button');
    if (btn) {
      const wrap = btn.closest('[data-dropdown], [data-menu]');
      const panel = getPanel(wrap);
      if (panel?.dataset.on === '1') closeNow(wrap);
      else open(wrap);
      return;
    }
    const item = e.target?.closest?.('.fx-menu__item, .rs-dropdown__item');
    if (item) {
      const wrap = item.closest('[data-dropdown], [data-menu]');
      if (wrap) closeNow(wrap);
      return;
    }
    if (!e.target?.closest?.('[data-dropdown], [data-menu]')) {
      for (const w of document.querySelectorAll('[data-dropdown], [data-menu]')) closeNow(w);
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      for (const w of document.querySelectorAll('[data-dropdown], [data-menu]')) closeNow(w);
    }
  });
}

/* ==================== 共享单 rAF 调度循环（按需启停，静止 0% CPU） ==================== */
function createLoop() {
  const p = {
    x: -999,
    y: -999,
    vx: 0,
    vy: 0,
    seen: false,
    inside: false,
    down: false,
    magnet: { strength: 0, pullX: 0, pullY: 0, angle: 0 },
  };
  const subs = new Set();
  const probe = globalThis.__fxProbe || null;
  let raf = 0;
  let last = 0;
  let idleFrames = 0;

  const wake = () => {
    idleFrames = 0;
    if (!raf && subs.size) {
      last = 0;
      raf = requestAnimationFrame(tick);
    }
  };

  const tick = (t) => {
    raf = 0;
    const dt = last ? Math.min(48, Math.max(4, t - last)) : 16;
    last = t;
    const t0 = probe ? performance.now() : 0;
    let busy = false;
    for (const fn of subs) {
      if (fn(dt, p) === true) busy = true;
    }
    p.vx *= 0.72;
    p.vy *= 0.72;
    if (probe) probe.push(performance.now() - t0);
    if (busy || probe) {
      idleFrames = 0;
      if (subs.size) raf = requestAnimationFrame(tick);
    } else if (idleFrames < 12 && subs.size) {
      idleFrames += 1;
      raf = requestAnimationFrame(tick);
    }
  };

  const onMove = (e) => {
    if (e.pointerType && e.pointerType !== 'mouse' && e.pointerType !== 'pen') return;
    if (p.seen) {
      p.vx = e.clientX - p.x;
      p.vy = e.clientY - p.y;
    }
    p.x = e.clientX;
    p.y = e.clientY;
    p.seen = true;
    p.inside = true;
    wake();
  };
  const onDown = () => { p.down = true; wake(); };
  const onUp = () => { p.down = false; wake(); };
  const onLeave = () => { p.inside = false; wake(); };

  return {
    p,
    subs,
    wake,
    add(fn) {
      subs.add(fn);
      wake();
      return () => subs.delete(fn);
    },
    start() {
      addEventListener('pointermove', onMove, { passive: true });
      addEventListener('pointerdown', onDown, { passive: true });
      addEventListener('pointerup', onUp, { passive: true });
      document.documentElement.addEventListener('pointerleave', onLeave, { passive: true });
    },
    stop() {
      subs.clear();
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      removeEventListener('pointermove', onMove);
      removeEventListener('pointerdown', onDown);
      removeEventListener('pointerup', onUp);
      document.documentElement.removeEventListener('pointerleave', onLeave);
    },
  };
}

/* ==================== 1. 专属光标：棱镜光滴 · 日晷微芒（7 态纯 GPU） ==================== */
function createCursor(loop, host) {
  const core = document.createElement('div');
  core.className = 'fx-cursor__core';
  const halo = document.createElement('div');
  halo.className = 'fx-cursor__halo';
  const ripple = document.createElement('div');
  ripple.className = 'fx-cursor__ripple';
  const layer = document.createElement('div');
  layer.className = 'fx-cursor';
  layer.dataset.ready = '0';
  layer.dataset.state = 'idle-move';
  layer.dataset.idle = 'none';
  layer.append(ripple, halo, core);
  host.append(layer);

  let rx = -999;
  let ry = -999;
  let rvx = 0;
  let rvy = 0;
  let initialized = false;
  let nativeFallback = false;
  let hoverKind = 'idle-move';
  let softTimer = null;
  let sleepTimer = null;

  const INPUTS = 'input, textarea, select, option, [contenteditable="true"], [role="textbox"], [role="combobox"], [role="slider"], [disabled], [aria-disabled="true"], [data-cursor="native"]';
  const LANDMARK = '.rs-brain-region, .rs-orb-free, [data-fx-spot], [data-fx-label], .rs-wave-svg';
  const HOT = 'a, button, [data-go], [role="button"], [role="link"]';

  const setNative = (flag) => {
    if (flag === nativeFallback) return;
    nativeFallback = flag;
    layer.dataset.hidden = flag ? 'true' : 'false';
    document.documentElement.classList.toggle('fx-cursor-off', flag);
  };

  const bumpIdle = () => {
    if (layer.dataset.idle !== 'none') layer.dataset.idle = 'none';
    clearTimeout(softTimer);
    clearTimeout(sleepTimer);
    softTimer = setTimeout(() => { layer.dataset.idle = 'soft'; }, 5000);
    sleepTimer = setTimeout(() => { layer.dataset.idle = 'sleep'; }, 12000);
  };

  const onOver = (e) => {
    const t = e.target;
    if (!t || !t.closest) return;
    const isInput = !!t.closest(INPUTS);
    const hasSel = window.getSelection?.()?.type === 'Range';
    setNative(isInput || hasSel);
    if (isInput || hasSel) {
      hoverKind = 'idle-move';
      return;
    }
    if (t.closest(LANDMARK)) hoverKind = 'landmark';
    else if (t.closest(HOT)) hoverKind = 'hot';
    else hoverKind = 'idle-move';
  };

  const onMove = (e) => {
    if (e.pointerType && e.pointerType !== 'mouse' && e.pointerType !== 'pen') return;
    bumpIdle();
    const nearEdge = e.clientX >= document.documentElement.clientWidth - 1
      || e.clientY >= document.documentElement.clientHeight - 1;
    const hasSel = window.getSelection?.()?.type === 'Range';
    if (nearEdge || hasSel) {
      setNative(true);
    } else if (nativeFallback && !e.target?.closest?.(INPUTS)) {
      setNative(false);
    }
  };

  const onDown = (e) => {
    if (nativeFallback) return;
    bumpIdle();
    ripple.style.transform = `translate3d(${e.clientX}px, ${e.clientY}px, 0)`;
    ripple.classList.remove('is-rippling');
    void ripple.offsetWidth;
    ripple.classList.add('is-rippling');
  };

  const onBlur = () => {
    layer.dataset.ready = '0';
  };

  document.addEventListener('pointerover', onOver, { passive: true });
  addEventListener('pointermove', onMove, { passive: true });
  addEventListener('pointerdown', onDown, { passive: true });
  addEventListener('blur', onBlur);

  const offLoop = loop.add((dt, p) => {
    if (!p.seen || !p.inside) {
      layer.dataset.ready = '0';
      return false;
    }
    if (!initialized) {
      rx = p.x;
      ry = p.y;
      initialized = true;
    }
    layer.dataset.ready = '1';
    layer.dataset.press = p.down ? 'true' : 'false';

    const mag = p.magnet;
    const isMag = mag && mag.strength > 0.14;
    const nextState = isMag ? 'magnet' : hoverKind;
    if (layer.dataset.state !== nextState) layer.dataset.state = nextState;

    const sec = Math.min(0.032, dt / 1000);
    const targetX = isMag ? p.x + mag.pullX * 0.34 : p.x;
    const targetY = isMag ? p.y + mag.pullY * 0.34 : p.y;
    // 玉光环临界阻尼弹簧（k=320, d=28）：既有柔韧拖拽感又零抖动
    rvx += (320 * (targetX - rx) - 28 * rvx) * sec;
    rvy += (320 * (targetY - ry) - 28 * rvy) * sec;
    rx += rvx * sec;
    ry += rvy * sec;

    const cx = isMag ? p.x + mag.pullX * 0.18 : p.x;
    const cy = isMag ? p.y + mag.pullY * 0.18 : p.y;
    const coreScale = p.down ? 0.62 : (nextState === 'hot' ? 0.68 : (nextState === 'landmark' ? 1.08 : 1.0));
    core.style.transform = `translate3d(${cx.toFixed(1)}px, ${cy.toFixed(1)}px, 0) scale(${coreScale})`;

    const speed = Math.hypot(p.vx, p.vy);
    let haloScaleX = 0.66;
    let haloScaleY = 0.66;
    let haloRot = 0;
    let haloOp = 0.68;

    if (nextState === 'magnet') {
      haloScaleX = 0.96 * (1 + 0.22 * mag.strength);
      haloScaleY = 0.96 * (1 - 0.14 * mag.strength);
      haloRot = mag.angle;
      haloOp = 0.96;
    } else if (nextState === 'landmark') {
      haloScaleX = p.down ? 1.02 : 1.24;
      haloScaleY = p.down ? 1.02 : 1.24;
      haloOp = 0.95;
    } else if (nextState === 'hot') {
      haloScaleX = p.down ? 0.80 : 1.0;
      haloScaleY = p.down ? 0.80 : 1.0;
      haloOp = 0.92;
    } else if (speed > 8) {
      const stretch = Math.min(1, (speed - 8) / 28);
      haloScaleX = 0.66 * (1 + 0.25 * stretch);
      haloScaleY = 0.66 * (1 - 0.18 * stretch);
      haloRot = Math.atan2(p.vy, p.vx) * (180 / Math.PI);
      haloOp = 0.78;
    }

    halo.style.opacity = haloOp.toFixed(3);
    halo.style.transform = `translate3d(${rx.toFixed(2)}px, ${ry.toFixed(2)}px, 0) rotate(${haloRot.toFixed(1)}deg) scale(${haloScaleX.toFixed(3)}, ${haloScaleY.toFixed(3)})`;

    return Math.abs(rx - targetX) > 0.12 || Math.abs(ry - targetY) > 0.12 || Math.hypot(rvx, rvy) > 0.4 || speed > 0.5;
  });

  document.documentElement.classList.add('fx-cursor-on');

  return () => {
    offLoop();
    clearTimeout(softTimer);
    clearTimeout(sleepTimer);
    document.removeEventListener('pointerover', onOver);
    removeEventListener('pointermove', onMove);
    removeEventListener('pointerdown', onDown);
    removeEventListener('blur', onBlur);
    document.documentElement.classList.remove('fx-cursor-on', 'fx-cursor-off');
    layer.remove();
  };
}

/* ==================== 2. 悬停反馈效果（暖白磨砂浮标 + 脑区/建筑联动） ==================== */
function createHoverLabel(host) {
  const el = document.createElement('div');
  el.className = 'fx-label';
  el.setAttribute('aria-hidden', 'true');
  el.dataset.on = '0';
  const dot = document.createElement('span');
  dot.className = 'fx-label__dot';
  const mainTxt = document.createElement('strong');
  mainTxt.className = 'fx-label__main';
  const subTxt = document.createElement('span');
  subTxt.className = 'fx-label__sub';
  el.append(dot, mainTxt, subTxt);
  host.append(el);

  let current = null;
  let showTimer = null;
  const SEL = '[data-fx-label], [data-name], [data-label]';

  const getAnchorRect = (target) => {
    if (target.dataset.fxAnchor === 'path') {
      const pathEl = target.querySelector('path');
      if (pathEl) return pathEl.getBoundingClientRect();
    }
    return target.getBoundingClientRect();
  };

  const position = (target) => {
    const brainCard = target.closest?.('.rs-brain-card');
    if (brainCard) {
      const cr = brainCard.getBoundingClientRect();
      const cx = clamp(cr.left + cr.width / 2, 140, innerWidth - 140);
      const y = Math.min(innerHeight - 48, cr.bottom + 8);
      el.style.setProperty('--lx', `${Math.round(cx)}px`);
      el.style.setProperty('--ly', `${Math.round(y)}px`);
      return;
    }
    const r = getAnchorRect(target);
    const halfW = Math.max(110, (el.offsetWidth || 220) / 2 + 12);
    const cx = clamp(r.left + r.width / 2, halfW, Math.max(halfW, innerWidth - halfW));
    const placeTop = r.bottom + 54 > innerHeight;
    const y = placeTop ? Math.max(12, r.top - 44) : r.bottom + 10;
    el.style.setProperty('--lx', `${Math.round(cx)}px`);
    el.style.setProperty('--ly', `${Math.round(y)}px`);
  };

  const hide = () => {
    clearTimeout(showTimer);
    showTimer = null;
    if (current) {
      delete current.dataset.fxHovered;
      current = null;
    }
    el.dataset.on = '0';
  };

  const showFor = (t, delayMs = 55) => {
    if (!t || t === current) return;
    if (document.querySelector('.rs-auth-overlay, .rc-drawer[data-open="1"]')) return;
    const text = (t.dataset.fxLabel || t.dataset.name || t.dataset.label || '').trim();
    if (!text) return;
    const sub = (t.dataset.fxSub || '').trim();
    clearTimeout(showTimer);
    if (current) delete current.dataset.fxHovered;
    current = t;
    t.dataset.fxHovered = '1';
    showTimer = setTimeout(() => {
      if (current !== t || !t.isConnected) return;
      mainTxt.textContent = text;
      subTxt.textContent = sub;
      subTxt.style.display = sub ? '' : 'none';
      position(t);
      el.dataset.on = '1';
    }, delayMs);
  };

  const onOver = (e) => {
    const t = e.target?.closest?.(SEL);
    if (t) showFor(t, 55);
  };
  const onOut = (e) => {
    if (!current) return;
    const rel = e.relatedTarget;
    if (rel && current.contains(rel)) return;
    if (e.target?.closest?.(SEL) === current) hide();
  };
  const onFocusIn = (e) => {
    const t = e.target?.closest?.(SEL);
    if (t) showFor(t, 20);
  };
  const onFocusOut = (e) => {
    if (current && e.target?.closest?.(SEL) === current) hide();
  };

  document.addEventListener('pointerover', onOver, { passive: true });
  document.addEventListener('pointerout', onOut, { passive: true });
  document.addEventListener('focusin', onFocusIn, { passive: true });
  document.addEventListener('focusout', onFocusOut, { passive: true });
  window.addEventListener('scroll', hide, { passive: true });
  window.addEventListener('hashchange', hide, { passive: true });

  return () => {
    hide();
    document.removeEventListener('pointerover', onOver);
    document.removeEventListener('pointerout', onOut);
    document.removeEventListener('focusin', onFocusIn);
    document.removeEventListener('focusout', onFocusOut);
    window.removeEventListener('scroll', hide);
    window.removeEventListener('hashchange', hide);
    el.remove();
  };
}

/* ==================== 3. 光标聚光灯效果（双伪元素暖光 + 72px 邻卡余光 + 组聚焦） ==================== */
function createSpotlight(loop, host) {
  const spot = document.createElement('div');
  spot.className = 'fx-spot';
  spot.setAttribute('aria-hidden', 'true');
  host.append(spot);

  let cards = [];
  let activeCard = null;
  let activeGroup = null;
  let scanQueued = false;
  let atmoRef = document.querySelector('.rs-atmo');

  const refreshCards = () => {
    scanQueued = false;
    cards = [...document.querySelectorAll('[data-fx-spot]')];
    atmoRef = document.querySelector('.rs-atmo');
  };
  const queueRefresh = () => {
    if (scanQueued) return;
    scanQueued = true;
    requestAnimationFrame(refreshCards);
  };

  refreshCards();
  const mo = new MutationObserver(queueRefresh);
  mo.observe(document.getElementById('app') || document.body, { childList: true, subtree: true });

  const setActive = (card) => {
    if (card === activeCard) return;
    if (activeCard) activeCard.dataset.spotOn = '0';
    activeCard = card || null;
    if (activeCard) activeCard.dataset.spotOn = '1';

    const nextGroup = activeCard?.closest?.('[data-fx-spot-group]') || null;
    if (nextGroup !== activeGroup) {
      if (activeGroup) activeGroup.dataset.hasSpot = '0';
      activeGroup = nextGroup;
      if (activeGroup) activeGroup.dataset.hasSpot = '1';
    }
  };

  const onOver = (e) => setActive(e.target?.closest?.('[data-fx-spot]') || null);
  const onLeave = () => {
    setActive(null);
    for (const c of cards) c.dataset.spotNear = '0';
    spot.dataset.on = 'false';
  };

  document.addEventListener('pointerover', onOver, { passive: true });
  document.documentElement.addEventListener('pointerleave', onLeave, { passive: true });

  const SPILL = 72;

  const offLoop = loop.add((_dt, p) => {
    if (!p.seen || !p.inside) {
      spot.dataset.on = 'false';
      return false;
    }
    spot.style.transform = `translate3d(${p.x}px, ${p.y}px, 0)`;
    spot.dataset.on = activeCard ? 'true' : 'dim';

    // 轻微景深视差（复用缓存 ref，读后再写避免强制回流）
    if (atmoRef && innerWidth > 0 && innerHeight > 0) {
      const nx = (p.x / innerWidth - 0.5) * 2;
      const ny = (p.y / innerHeight - 0.5) * 2;
      atmoRef.style.setProperty('--px', `${(-nx * 10).toFixed(1)}px`);
      atmoRef.style.setProperty('--py', `${(-ny * 8).toFixed(1)}px`);
    }

    const reads = [];
    for (let i = 0; i < cards.length; i += 1) {
      const c = cards[i];
      if (!c.isConnected) continue;
      reads.push({ c, r: c.getBoundingClientRect() });
    }
    let updated = 0;
    for (let i = 0; i < reads.length; i += 1) {
      const { c, r } = reads[i];
      const dx = Math.max(0, r.left - p.x, p.x - r.right);
      const dy = Math.max(0, r.top - p.y, p.y - r.bottom);
      const edgeDist = Math.hypot(dx, dy);
      if (edgeDist <= SPILL && updated < 6) {
        c.style.setProperty('--mx', `${(p.x - r.left).toFixed(1)}px`);
        c.style.setProperty('--my', `${(p.y - r.top).toFixed(1)}px`);
        c.dataset.spotNear = '1';
        updated += 1;
      } else if (c.dataset.spotNear === '1') {
        c.dataset.spotNear = '0';
      }
    }
    return false;
  });

  return () => {
    offLoop();
    mo.disconnect();
    document.removeEventListener('pointerover', onOver);
    document.documentElement.removeEventListener('pointerleave', onLeave);
    setActive(null);
    spot.remove();
  };
}

/* ==================== 4. 四向滚动渐显（独立 translate + 纵横双观察器 + 1400ms 安全看门狗） ==================== */
function createReveal() {
  document.documentElement.classList.add('fx-reveal-on');

  const revealEl = (el) => {
    if (!el || el.dataset.revealOn === '1') return;
    const delay = Math.min(220, Number(el.dataset.revealDelay || 0));
    if (delay > 0) el.style.setProperty('--reveal-delay', `${delay}ms`);
    el.dataset.revealOn = '1';
  };

  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      revealEl(e.target);
      io.unobserve(e.target);
    }
  }, { threshold: 0.05, rootMargin: '-24px 0px -24px 0px' });

  const scrollerIOs = new WeakMap();
  const bindScrollers = () => {
    for (const sc of document.querySelectorAll('[data-reveal-scroller]')) {
      if (scrollerIOs.has(sc)) continue;
      const sio = new IntersectionObserver((entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          revealEl(e.target);
          sio.unobserve(e.target);
        }
      }, { root: sc, threshold: 0.1, rootMargin: '0px 24px 0px 24px' });
      scrollerIOs.set(sc, sio);
      for (const child of sc.querySelectorAll('[data-reveal]')) {
        sio.observe(child);
      }
    }
  };

  let lastScrollY = window.scrollY;
  let lastScrollX = window.scrollX;

  const scan = () => {
    bindScrollers();
    const dy = window.scrollY - lastScrollY;
    const dx = window.scrollX - lastScrollX;
    lastScrollY = window.scrollY;
    lastScrollX = window.scrollX;

    const pendingInView = [];
    for (const el of document.querySelectorAll('[data-reveal]:not([data-reveal-on="1"])')) {
      if (el.dataset.reveal === 'auto') {
        if (Math.abs(dx) > Math.abs(dy)) el.dataset.reveal = dx >= 0 ? 'right' : 'left';
        else el.dataset.reveal = dy < 0 ? 'down' : 'up';
      }
      const r = el.getBoundingClientRect();
      const inView = r.top < innerHeight + 40 && r.bottom > -40 && r.left < innerWidth + 40 && r.right > -40;
      if (inView) {
        pendingInView.push(el);
      } else if (!el.dataset.revealBound) {
        el.dataset.revealBound = '1';
        io.observe(el);
      }
    }
    // 双 rAF 触发入场，让首屏与异步 replaceChildren 节点丝滑渐显而非硬切
    if (pendingInView.length) {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          for (const el of pendingInView) {
            revealEl(el);
            io.unobserve(el);
          }
        });
      });
    }
  };

  scan();
  let scanTimer = null;
  const debouncedScan = () => {
    clearTimeout(scanTimer);
    scanTimer = setTimeout(scan, 16);
  };

  const mo = new MutationObserver(debouncedScan);
  mo.observe(document.getElementById('app') || document.body, { childList: true, subtree: true });

  // 一次性安全兜底：仅在扫描后 1200ms 触发一次，避免常驻 setInterval
  let watchdogTimer = null;
  const scheduleWatchdog = () => {
    clearTimeout(watchdogTimer);
    watchdogTimer = setTimeout(() => {
      for (const el of document.querySelectorAll('[data-reveal]:not([data-reveal-on="1"])')) {
        const r = el.getBoundingClientRect();
        if (r.top < innerHeight + 24 && r.bottom > -24) revealEl(el);
      }
    }, 1200);
  };
  scheduleWatchdog();

  let atmoEl = document.querySelector('.rs-atmo');
  const mo2Scan = () => {
    atmoEl = document.querySelector('.rs-atmo');
    debouncedScan();
    scheduleWatchdog();
  };
  mo.disconnect();
  const moWrap = new MutationObserver(mo2Scan);
  moWrap.observe(document.getElementById('app') || document.body, { childList: true, subtree: true });

  const onScroll = () => {
    scan();
    if (atmoEl && atmoEl.isConnected) {
      const shift = Math.max(-64, Math.min(64, -window.scrollY * 0.06));
      atmoEl.style.setProperty('--parallax-y', `${shift.toFixed(1)}px`);
    }
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', debouncedScan, { passive: true });

  return () => {
    document.documentElement.classList.remove('fx-reveal-on');
    clearTimeout(scanTimer);
    clearTimeout(watchdogTimer);
    io.disconnect();
    moWrap.disconnect();
    window.removeEventListener('scroll', onScroll);
    window.removeEventListener('resize', debouncedScan);
  };
}

/* ==================== 5. 倾斜卡片效果（小角度 2.0°–3.0° + 临界阻尼归零 + 镜面扫光） ==================== */
function createTilt(loop) {
  const state = new Map();
  let hovered = null;
  let insideInnerMagnet = false;

  const PERSPECTIVE = 900;

  const getLimits = (el) => {
    const sc = el.dataset.tiltScale;
    if (sc === 'orb') return { maxX: 4.0, maxY: 4.0 };
    if (sc === 'subtle') return { maxX: 2.8, maxY: 3.4 };
    return { maxX: 3.4, maxY: 4.0 };
  };

  const ensure = (el) => {
    let st = state.get(el);
    if (!st) {
      st = { rx: 0, ry: 0, vx: 0, vy: 0, trx: 0, try: 0, rect: null };
      state.set(el, st);
    }
    return st;
  };

  const invalidateRects = () => {
    for (const st of state.values()) st.rect = null;
  };

  const onOver = (e) => {
    const card = e.target?.closest?.('[data-fx="tilt"]');
    insideInnerMagnet = !!(card && e.target?.closest?.('[data-fx="magnet"], [data-fx="magnet-soft"]'));
    if (card !== hovered) {
      if (hovered) {
        const st = ensure(hovered);
        st.trx = 0;
        st.try = 0;
      }
      hovered = card || null;
      if (hovered) {
        const st = ensure(hovered);
        // 缓存未变形基准 rect，根治边缘反馈抖动
        if (Math.abs(st.rx) < 0.05 && Math.abs(st.ry) < 0.05) {
          st.rect = hovered.getBoundingClientRect();
        }
      }
      loop.wake();
    }
  };

  const onLeave = () => {
    insideInnerMagnet = false;
    if (hovered) {
      const st = ensure(hovered);
      st.trx = 0;
      st.try = 0;
      hovered = null;
      loop.wake();
    }
  };

  document.addEventListener('pointerover', onOver, { passive: true });
  document.documentElement.addEventListener('pointerleave', onLeave, { passive: true });
  window.addEventListener('scroll', invalidateRects, { passive: true });
  window.addEventListener('resize', invalidateRects, { passive: true });

  const offLoop = loop.add((dt, p) => {
    let busy = false;
    const sec = dt / 1000;

    if (hovered && hovered.isConnected && p.seen && p.inside) {
      const st = ensure(hovered);
      const r = st.rect || hovered.getBoundingClientRect();
      st.rect = r;
      if (r.width > 0 && r.height > 0) {
        const nx = clamp((p.x - (r.left + r.width / 2)) / (r.width / 2), -1, 1);
        const ny = clamp((p.y - (r.top + r.height / 2)) / (r.height / 2), -1, 1);
        const lim = getLimits(hovered);
        const damp = insideInnerMagnet ? 0.30 : 1.0;
        st.trx = -ny * lim.maxX * damp;
        st.try = nx * lim.maxY * damp;
      }
    }

    for (const [el, st] of state) {
      if (!el.isConnected) { state.delete(el); continue; }
      const returning = st.trx === 0 && st.try === 0;
      // 悬停跟手（k=180,c=26）；离开临界阻尼（k=140,c=23.7，零余震归零）
      const k = returning ? 140 : 180;
      const c = returning ? 23.7 : 26;
      const ax = k * (st.trx - st.rx) - c * st.vx;
      const ay = k * (st.try - st.ry) - c * st.vy;
      st.vx += ax * sec;
      st.vy += ay * sec;
      st.rx += st.vx * sec;
      st.ry += st.vy * sec;

      const mag = Math.hypot(st.rx, st.ry);
      if (returning && mag < 0.015 && Math.hypot(st.vx, st.vy) < 0.02) {
        st.rx = 0; st.ry = 0; st.vx = 0; st.vy = 0;
        el.style.transform = '';
        el.style.removeProperty('--sheen-op');
        el.style.removeProperty('--tilt-ry');
        state.delete(el);
      } else {
        const hoverScale = returning ? 1 : 1.015;
        el.style.transform = `perspective(${PERSPECTIVE}px) rotateX(${st.rx.toFixed(3)}deg) rotateY(${st.ry.toFixed(3)}deg) scale(${hoverScale})`;
        el.style.setProperty('--tilt-ry', st.ry.toFixed(2));
        el.style.setProperty('--sheen-op', Math.min(0.42, mag * 0.13).toFixed(3));
        busy = true;
      }
    }
    return busy;
  });

  return () => {
    offLoop();
    document.removeEventListener('pointerover', onOver);
    document.documentElement.removeEventListener('pointerleave', onLeave);
    window.removeEventListener('scroll', invalidateRects);
    window.removeEventListener('resize', invalidateRects);
    for (const [el] of state) {
      if (el.isConnected) {
        el.style.transform = '';
        el.style.removeProperty('--sheen-op');
        el.style.removeProperty('--tilt-ry');
      }
    }
    state.clear();
    hovered = null;
  };
}

/* ==================== 6. 磁吸按钮效果（边框外距无死区 + 欠阻尼弹簧回归 + 共享矢量） ==================== */
function createMagnet(loop) {
  const state = new Map();
  let els = [];
  let scanQueued = false;

  const refreshEls = () => {
    scanQueued = false;
    els = [...document.querySelectorAll('[data-fx="magnet"], [data-fx="magnet-soft"]')];
  };
  const queueRefresh = () => {
    if (scanQueued) return;
    scanQueued = true;
    requestAnimationFrame(refreshEls);
  };

  refreshEls();
  const mo = new MutationObserver(queueRefresh);
  mo.observe(document.body, { childList: true, subtree: true });

  const offLoop = loop.add((dt, p) => {
    let busy = false;
    const sec = dt / 1000;
    let bestMag = { strength: 0, pullX: 0, pullY: 0, angle: 0 };

    const reads = [];
    for (let i = 0; i < els.length; i += 1) {
      const el = els[i];
      if (!el.isConnected) continue;
      reads.push({ el, r: el.getBoundingClientRect() });
    }

    for (let i = 0; i < reads.length; i += 1) {
      const { el, r } = reads[i];
      let st = state.get(el);
      if (!st) {
        st = { x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0 };
        state.set(el, st);
      }

      const isSoft = el.dataset.fx === 'magnet-soft';
      const margin = isSoft ? 44 : 68;
      const maxX = isSoft ? 6.5 : 11.0;
      const maxY = isSoft ? 5.0 : 8.5;
      const labelRatio = isSoft ? 0.36 : 0.48;

      if (p.seen && p.inside) {
        // 减去自身当前位移以获得静止基准框，避免磁吸正反馈抖动
        const baseL = r.left - st.x;
        const baseR = r.right - st.x;
        const baseT = r.top - st.y;
        const baseB = r.bottom - st.y;
        const edgeDx = Math.max(0, baseL - p.x, p.x - baseR);
        const edgeDy = Math.max(0, baseT - p.y, p.y - baseB);
        const edgeDist = Math.hypot(edgeDx, edgeDy);

        if (edgeDist < margin && r.width > 0 && r.height > 0) {
          const falloff = smoothstep(1 - edgeDist / margin);
          const cx = (baseL + baseR) / 2;
          const cy = (baseT + baseB) / 2;
          const nx = clamp((p.x - cx) / Math.max(24, r.width / 2), -1, 1);
          const ny = clamp((p.y - cy) / Math.max(20, r.height / 2), -1, 1);
          const pressScale = p.down ? 0.35 : 1;
          st.tx = nx * maxX * falloff * pressScale;
          st.ty = ny * maxY * falloff * pressScale;

          if (falloff > bestMag.strength) {
            bestMag = {
              strength: falloff,
              pullX: cx - p.x,
              pullY: cy - p.y,
              angle: Math.atan2(cy - p.y, cx - p.x) * (180 / Math.PI),
            };
            // 限幅供光标牵引使用
            const len = Math.hypot(bestMag.pullX, bestMag.pullY) || 1;
            const cap = Math.min(len, 18);
            bestMag.pullX = (bestMag.pullX / len) * cap;
            bestMag.pullY = (bestMag.pullY / len) * cap;
          }
        } else {
          st.tx = 0;
          st.ty = 0;
        }
      } else {
        st.tx = 0;
        st.ty = 0;
      }

      const returning = st.tx === 0 && st.ty === 0;
      // 吸附紧致（k=220,c=24），释放弹性回正（k=280,c=17）
      const k = returning ? 280 : 220;
      const c = returning ? 17 : 24;
      st.vx += (k * (st.tx - st.x) - c * st.vx) * sec;
      st.vy += (k * (st.ty - st.y) - c * st.vy) * sec;
      st.x += st.vx * sec;
      st.y += st.vy * sec;

      const inner = el.querySelector('.rs-btn__label');
      if (returning && Math.abs(st.x) < 0.04 && Math.abs(st.y) < 0.04 && Math.hypot(st.vx, st.vy) < 0.06) {
        st.x = 0; st.y = 0; st.vx = 0; st.vy = 0;
        el.style.transform = '';
        if (inner) inner.style.transform = '';
      } else {
        el.style.transform = `translate3d(${st.x.toFixed(2)}px, ${st.y.toFixed(2)}px, 0)`;
        if (inner) inner.style.transform = `translate3d(${(st.x * labelRatio).toFixed(2)}px, ${(st.y * labelRatio).toFixed(2)}px, 0)`;
        busy = true;
      }
    }

    p.magnet = bestMag;
    return busy;
  });

  return () => {
    offLoop();
    mo.disconnect();
    for (const [el] of state) {
      if (el.isConnected) {
        el.style.transform = '';
        const inner = el.querySelector('.rs-btn__label');
        if (inner) inner.style.transform = '';
      }
    }
    state.clear();
  };
}

/* ==================== 装配与卸载 ==================== */
let active = null;

export function installEffects(route, host = document.body) {
  ensureDropdownMenus();

  if (!effectsAllowed(route)) {
    stopEffects();
    return null;
  }
  if (active) return active;

  const loop = createLoop();
  loop.start();

  const teardowns = [
    createMagnet(loop),
    ...(globalThis.__ENABLE_CUSTOM_CURSOR ? [createCursor(loop, host)] : []),
    createHoverLabel(host),
    createSpotlight(loop, host),
    createReveal(),
    createTilt(loop),
  ];

  let stopped = false;
  const stop = () => {
    if (stopped) return;
    stopped = true;
    for (let i = teardowns.length - 1; i >= 0; i -= 1) {
      try { teardowns[i](); } catch { /* ignore */ }
    }
    loop.stop();
    document.documentElement.classList.remove('fx-cursor-on', 'fx-cursor-off');
    if (active === stop) active = null;
  };
  active = stop;

  globalThis.__resnapFx = {
    count: () => (stopped ? 0 : loop.subs.size),
    active: () => active !== null,
  };
  return stop;
}

export function stopEffects() {
  if (active) active();
}

export const isEffectsActive = () => active !== null;
