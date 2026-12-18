/* ============================================================
   回神 · 动效层（v14）
   纯增补：不改 app.js 的渲染逻辑，只在每次渲染后装饰 DOM。
   关闭：body[data-motion="off"]；触屏自动关；训练/测量页自动关。
   ============================================================ */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const fine = matchMedia('(pointer:fine)').matches;
  const reduced = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  let motionOn = fine && !reduced;

  /* ---------- 光标 ---------- */
  const ring = document.createElement('div'); ring.id = 'cur-ring';
  const dot = document.createElement('div'); dot.id = 'cur-dot';
  document.body.append(ring, dot);
  let px = innerWidth / 2, py = innerHeight / 2, rx = px, ry = py, cursorReady = false;

  let lastT = 0;
  function cursorLoop(t) {
    const dt = Math.min(48, t - (lastT || t) || 16.7); lastT = t;
    const k = 1 - Math.exp(-dt / 85);
    rx += (px - rx) * k; ry += (py - ry) * k;
    ring.style.transform = `translate3d(${rx}px,${ry}px,0)`;
    dot.style.transform = `translate3d(${px}px,${py}px,0)`;
    requestAnimationFrame(cursorLoop);
  }
  function setCursorState(s) {
    if (document.body.dataset.cursorState === s) return;
    document.body.dataset.cursorState = s;
  }
  addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    px = e.clientX; py = e.clientY;
    if (!cursorReady) {
      cursorReady = true; document.body.dataset.cursor = 'on'; requestAnimationFrame(cursorLoop);
      ring.style.opacity = dot.style.opacity = '1';
    }
    const el = e.target instanceof Element ? e.target : null;
    const isText = el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.closest('.mono,code'));
    const isLink = el && !isText && el.closest('a,button,[role="button"],[data-magnet],.rx .row,.key,.tier');
    /* 文本态：整层淡出，把系统 I-beam 交还（规格 §1.1 方案 A） */
    if (isText) document.body.removeAttribute('data-cursor');
    else if (cursorReady) document.body.dataset.cursor = 'on';
    setCursorState(isText ? 'text' : isLink ? 'link' : 'default');
  }, { passive: true });
  addEventListener('pointerleave', () => { ring.style.opacity = dot.style.opacity = '0'; });
  addEventListener('pointerenter', () => { if (cursorReady) ring.style.opacity = dot.style.opacity = '1'; });

  /* ---------- 悬停显名 ---------- */
  const tag = document.createElement('div'); tag.id = 'hover-tag';
  document.body.append(tag);
  let tagTimer = 0, tagEl = null;

  function labelOf(el) {
    const n = el.dataset.name;
    if (n) return { t: n, s: el.dataset.sub || '' };
    const h = el.querySelector('h1,h2,h3,.eyebrow,.tag');
    const t = (h && h.textContent.trim()) || el.textContent.trim().replace(/\s+/g, ' ');
    return { t: t.slice(0, 18), s: el.dataset.sub || '' };
  }
  function showTag(el) {
    const { t, s } = labelOf(el);
    if (!t) return;
    tag.innerHTML = `${t}${s ? `<span class="sub">${s}</span>` : ''}`;
    tag.classList.add('on');
  }
  addEventListener('pointerover', e => {
    const el = e.target.closest?.('[data-name]');
    if (!motionOn || !el) return;
    clearTimeout(tagTimer);
    if (tagEl && tagEl !== el) tagEl.classList.remove('is-hot');
    tagEl = el; el.classList.add('is-hot');
    const g = el.closest('[data-reveal-group]');
    $$('[data-reveal-group].is-hovering').forEach(x => { if (x !== g) x.classList.remove('is-hovering'); });
    if (g) g.classList.add('is-hovering');
    showTag(el);
    placeTag(el);
  }, { passive: true });
  /* 显名锚定：物件下方 8px，贴边则夹住，底部不够翻到上方（不跟随光标） */
  function placeTag(el) {
    const w = tag.offsetWidth, h = tag.offsetHeight;
    const r = el.getBoundingClientRect();
    const below = r.bottom + 8 + h < innerHeight;
    const top = below ? r.bottom + 8 : Math.max(8, r.top - 8 - h);
    const left = Math.min(innerWidth - w / 2 - 8, Math.max(w / 2 + 8, r.left + r.width / 2));
    tag.style.left = left + 'px';
    tag.style.top = top + 'px';
  }
  addEventListener('scroll', () => { if (tagEl && tag.classList.contains('on')) placeTag(tagEl); }, { passive: true });
  addEventListener('pointerout', e => {
    const el = e.target.closest?.('[data-name]');
    if (!el) return;
    const to = e.relatedTarget;
    if (to && el.contains(to)) return;
    tagTimer = setTimeout(() => {
      tag.classList.remove('on');
      el.classList.remove('is-hot');
      const g = el.closest('[data-reveal-group]'); if (g) g.classList.remove('is-hovering');
      if (tagEl === el) tagEl = null;
    }, 90);
  }, { passive: true });

  /* ---------- 下拉菜单 ---------- */
  function wireMenu() {
    $$('.has-menu').forEach(box => {
      if (box.dataset.wired) return; box.dataset.wired = '1';
      const btn = $('button,[data-menu]', box) || box.firstElementChild;
      let closeT = 0;
      const open = () => { clearTimeout(closeT); box.classList.add('open'); btn.setAttribute('aria-expanded', 'true'); };
      const close = (delay = 500) => {
        clearTimeout(closeT);
        closeT = setTimeout(() => { box.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); }, delay);
      };
      box.addEventListener('pointerenter', open);
      box.addEventListener('pointerleave', () => close(500));
      box.addEventListener('focusin', open);
      box.addEventListener('focusout', e => { if (!box.contains(e.relatedTarget)) close(120); });
      btn.addEventListener('click', e => {
        e.preventDefault();
        box.classList.contains('open') ? close(0) : open();
      });
      box.addEventListener('keydown', e => {
        if (e.key === 'Escape') { close(0); btn.focus(); }
        if (e.key === 'ArrowDown') { e.preventDefault(); open(); $('.menu a', box)?.focus(); }
      });
    });
  }

  /* ---------- 聚光灯 ---------- */
  const spot = document.createElement('div'); spot.id = 'spot';
  document.body.append(spot);
  let spotOn = false, lastSpot = 0, litEl = null;
  addEventListener('pointermove', e => {
    if (!motionOn || e.pointerType !== 'mouse') return;
    const t = performance.now();
    if (t - lastSpot < 24) return; lastSpot = t;
    spot.style.setProperty('--spot-x', e.clientX + 'px');
    spot.style.setProperty('--spot-y', e.clientY + 'px');
    if (!spotOn) { spot.classList.add('on'); spotOn = true; }
    const hit = document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-spot-item]') || null;
    if (hit !== litEl) {
      if (litEl) litEl.classList.remove('lit');
      litEl = hit;
      if (litEl) litEl.classList.add('lit');
    }
  }, { passive: true });
  addEventListener('pointerleave', () => { spot.classList.remove('on'); spotOn = false; if (litEl) litEl.classList.remove('lit'); });

  /* ---------- 滚动渐显 ---------- */
  const io = new IntersectionObserver(es => {
    es.forEach(en => {
      if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
    });
  }, { rootMargin: '0px 0px -10% 0px', threshold: 0.12 });

  /* ---------- 倾斜 ---------- */
  function wireTilt() {
    $$('[data-tilt]').forEach(el => {
      if (el.dataset.tilted) return; el.dataset.tilted = '1';
      const max = parseFloat(el.dataset.tilt || '2.4');
      el.addEventListener('pointermove', e => {
        if (!motionOn || e.pointerType !== 'mouse') return;
        const r = el.getBoundingClientRect();
        const nx = (e.clientX - r.left) / r.width - .5;
        const ny = (e.clientY - r.top) / r.height - .5;
        el.classList.add('tilting');
        el.style.transform = `perspective(1100px) rotateX(${(-ny * max).toFixed(2)}deg) rotateY(${(nx * max).toFixed(2)}deg) translateZ(0) scale(1.012)`;
      });
      el.addEventListener('pointerleave', () => {
        el.classList.remove('tilting');
        el.style.transform = 'perspective(1100px) rotateX(0deg) rotateY(0deg) scale(1)';
      });
    });
  }

  /* ---------- 磁吸 ---------- */
  function wireMagnet() {
    $$('[data-magnet]').forEach(el => {
      if (el.dataset.mag) return; el.dataset.mag = '1';
      const R = parseFloat(el.dataset.magnet || '64'), MAX = 5;
      el.addEventListener('pointermove', e => {
        if (!motionOn || e.pointerType !== 'mouse') return;
        const r = el.getBoundingClientRect();
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        const dx = e.clientX - cx, dy = e.clientY - cy;
        const d = Math.hypot(dx, dy);
        if (d > R) return;
        const u0 = 1 - d / R; const u2 = u0 * u0 * (3 - 2 * u0) * .42;
        el.classList.add('magnet-on');
        el.style.transform = `translate3d(${clamp(dx * u2, -MAX, MAX).toFixed(2)}px,${clamp(dy * u2, -MAX, MAX).toFixed(2)}px,0)`;
      });
      el.addEventListener('pointerleave', () => {
        el.classList.remove('magnet-on');
        el.style.transform = 'translate3d(0,0,0)';
      });
    });
  }

  /* ---------- 装饰 ---------- */
  const seen = new WeakSet();
  function decorate() {
    const view = $('#view'); if (!view) return;
    // 组：处方列表 / 五维 / 卡片网格 / hero
    const rx = $('.rx', view); if (rx) rx.dataset.revealGroup = '';
    const hero = $('.hero', view); if (hero) { hero.dataset.revealGroup = ''; hero.dataset.spotItem = ''; }
    $$('.rx .row', view).forEach((row, i) => {
      if (seen.has(row)) return; seen.add(row);
      row.dataset.name = ($('b', row)?.textContent || '').trim().slice(0, 14) || '处方项';
      row.dataset.sub = ($('small', row)?.textContent || '').trim().slice(0, 18);
      row.dataset.spotItem = '';
    });
    $$('.bs', view).forEach(el => {
      if (seen.has(el)) return; seen.add(el);
      el.dataset.name = ($('.k', el)?.textContent || '').trim().slice(0, 14);
      el.dataset.sub = ($('.v', el)?.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 18);
      el.dataset.spotItem = '';
    });
    $$('.card,.tier,.claim,.rp', view).forEach(el => {
      if (seen.has(el)) return; seen.add(el);
      const h = el.querySelector('h2,h3,.tag,.eyebrow');
      const t = (h?.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 16);
      if (t) { el.dataset.name = t; el.dataset.sub = el.querySelector('.sub,.meta')?.textContent?.trim().slice(0, 20) || ''; }
      el.dataset.spotItem = '';
      if (!el.classList.contains('reveal')) { el.classList.add('reveal'); io.observe(el); }
    });
    $$('.btn,.iconbtn,.key,.hero-glass .hg-btn,.hg-btn', view).forEach(el => {
      if (seen.has(el)) return; seen.add(el);
      el.dataset.magnet = '64';
    });
    $$('.poster,.plate', view).forEach(el => { el.dataset.tilt = el.dataset.tilt || '2.4'; });
    $$('.card', view).forEach(el => { if (!el.dataset.tilt) el.dataset.tilt = '2.2'; });
    $$('section, .grid-2, .stats, .five, .hero', view).forEach(el => {
      if (seen.has(el)) return; seen.add(el);
      if (el.closest('.tx,.train')) return;
      if (!el.classList.contains('reveal')) { el.classList.add('reveal'); io.observe(el); }
    });
    $$('h1,h2,.bignum', view).forEach(el => {
      if (seen.has(el)) return; seen.add(el);
      if (!el.closest('[data-name]')) { el.classList.add('reveal'); io.observe(el); }
    });
    $$('[data-stagger]', view).forEach(el => io.observe(el));
    wireMenu(); wireTilt(); wireMagnet();
  }


  /* ---------- 暖雾带随滚动位移 ---------- */
  let syTick = 0;
  addEventListener('scroll', () => {
    if (syTick) return;
    syTick = requestAnimationFrame(() => {
      document.body.style.setProperty('--sy', String(window.scrollY || 0));
      syTick = 0;
    });
  }, { passive: true });

  /* ---------- 路由感知 ---------- */
  function routeMode() {
    const h = location.hash || '#/today';
    const quiet = h.startsWith('#/train') || h.startsWith('#/assess');
    document.body.dataset.motion = quiet || !motionOn ? 'off' : 'on';
    if (quiet) { spot.classList.remove('on'); spotOn = false; tag.classList.remove('on'); }
  }


  /* ---------- 动效开关 ---------- */
  const mBtn = $('#motionBtn');
  if (mBtn) {
    mBtn.setAttribute('aria-pressed', String(motionOn));
    mBtn.addEventListener('click', () => {
      const next = !motionOn;
      window.__motion.set(next);
      mBtn.setAttribute('aria-pressed', String(next));
      if (!next) { document.body.dataset.cursor = 'off'; ring.style.opacity = dot.style.opacity = '0'; }
      else if (cursorReady) { document.body.dataset.cursor = 'on'; ring.style.opacity = dot.style.opacity = '1'; }
    });
  }

  const mo = new MutationObserver(() => requestAnimationFrame(decorate));
  addEventListener('DOMContentLoaded', () => {
    mo.observe($('#view') || document.body, { childList: true, subtree: true });
    routeMode(); decorate();
    addEventListener('hashchange', () => { routeMode(); setTimeout(decorate, 30); });
  });

  /* ---------- 对外 ---------- */
  window.__motion = {
    set(on) {
      motionOn = on && fine && !reduced;
      routeMode();
      if (!motionOn) { spot.classList.remove('on'); spotOn = false; }
    },
    get on() { return motionOn; },
  };
})();
