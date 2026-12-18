/* ============================================================
   回神 Resnap · v17 交互层
   六个效果 + 自定义光标。参数与 motion-spec.json 对齐。
   铁律：任何效果都不移动命中框，只动视觉层。
   ============================================================ */
(function () {
  'use strict';

  var RM = window.matchMedia('(prefers-reduced-motion: reduce)');
  var FINE = window.matchMedia('(hover: hover) and (pointer: fine)');
  var MEASURE = document.body.hasAttribute('data-measure');

  function on(el, ev, fn, opt) { el.addEventListener(ev, fn, opt || false); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function smoothstep(e0, e1, x) {
    var t = clamp((x - e0) / (e1 - e0), 0, 1);
    return t * t * (3 - 2 * t);
  }

  /* ---------------- 1. 指向痕迹：不替换系统光标（印刷对位标记由 CSS 完成）
     方案一：光标仍是系统箭头，只在可点物四角浮出 4 段 14px 墨线角标。
     依据 reviews/07-cursor-motion.md A.2：不产生第二焦点、不夺取系统箭头、
     不引入 rAF 常驻循环；48px² 描边面积 vs 20px 环 62.8px²。 ---------------- */
  function initCursor() { /* CSS-only, see .crop in base.css */ }

  /* ---------------- 2. 悬停才显示名称 ---------------- */
  function initNameplates() {
    if (MEASURE) return;
    var hosts = document.querySelectorAll('[data-name]');
    if (!hosts.length) return;
    var plate = document.createElement('div'); plate.className = 'nameplate';
    document.body.appendChild(plate);
    var timer = 0;

    Array.prototype.forEach.call(hosts, function (host) {
      on(host, 'pointerenter', function () {
        clearTimeout(timer);
        plate.textContent = host.getAttribute('data-name');
        // 锚在对象的右侧或上侧，不跟光标（更安静，也不会遮住内容）
        var r = host.getBoundingClientRect();
        var x = r.right + 12, y = r.top + 2;
        if (x + plate.offsetWidth > window.innerWidth - 12) { x = r.left - plate.offsetWidth - 12; }
        if (x < 12) { x = r.left; y = r.top - plate.offsetHeight - 8; }
        plate.style.left = x + 'px'; plate.style.top = y + 'px';
        plate.classList.add('show');
      });
      on(host, 'pointerleave', function () {
        timer = setTimeout(function () { plate.classList.remove('show'); }, 120);
      });
    });
  }

  /* ---------------- 3. 下拉菜单：移开后 0.5s 才收 ---------------- */
  function initDropdowns() {
    var trg = document.querySelectorAll('[data-menu]');
    if (!trg.length) return;
    Array.prototype.forEach.call(trg, function (t) {
      var id = t.getAttribute('data-menu');
      var panel = document.getElementById(id);
      if (!panel) return;
      var t0 = 0;
      function open() { clearTimeout(t0); panel.classList.add('open'); t0 = 0; }
      function closeSoon() {
        clearTimeout(t0);
        t0 = setTimeout(function () { panel.classList.remove('open'); }, 500);
      }
      on(t, 'pointerenter', open); on(t, 'pointerleave', closeSoon);
      on(panel, 'pointerenter', open); on(panel, 'pointerleave', closeSoon);
      on(t, 'focus', open); on(t, 'blur', closeSoon);
      on(document, 'keydown', function (e) { if (e.key === 'Escape') { clearTimeout(t0); panel.classList.remove('open'); } });
    });
  }

  /* ---------------- 4. 聚光灯：以被指向物为圆心，不动光标 ---------------- */
  var spot = null, spotOn = false, spotTimer = null;

  function initSpotlight() {
    if (MEASURE || RM.matches) return;
    var host = document.querySelector('[data-spot]');
    if (!host) return;
    spot = document.createElement('div');
    spot.className = 'spotlight';
    spot.setAttribute('aria-hidden', 'true');
    spot.innerHTML = '<div class="dim"></div><div class="warm"></div>';
    document.body.appendChild(spot);

    function place(el) {
      if (!el) return;
      var r = el.getBoundingClientRect();
      spot.style.transform = 'translate3d(' + (r.left + r.width / 2 - window.innerWidth / 2).toFixed(1) + 'px,' + (r.top + r.height / 2 - window.innerHeight / 2).toFixed(1) + 'px,0)';
    }
    var sel = '[data-magnet],.card,.rx,.block,.d,.plan,.ledger-row,.key,.choose';
    on(host, 'pointerover', function (e) {
      var t = e.target.closest && e.target.closest(sel);
      if (!t) return;
      if (spotTimer) { clearTimeout(spotTimer); spotTimer = null; }
      place(t);
      if (!spotOn) { spotOn = true; spot.classList.add('on'); }
    });
    on(host, 'pointerleave', function () {
      if (spotTimer) clearTimeout(spotTimer);
      spotTimer = setTimeout(function () { spotOn = false; spot.classList.remove('on'); }, 180);
    });
  }

  /* ---------------- 5. 滚动渐显 ---------------- */
  function initReveal() {
    var els = document.querySelectorAll('[data-reveal]');
    if (!els.length) return;
    if (RM.matches || !('IntersectionObserver' in window)) {
      Array.prototype.forEach.call(els, function (e) { e.classList.add('is-in'); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var d = parseInt(en.target.getAttribute('data-delay') || '0', 10);
        setTimeout(function () { en.target.classList.add('is-in'); }, d);
        io.unobserve(en.target);
      });
      if (en.boundingClientRect.height > innerHeight * 0.62 && en.intersectionRatio < 0.18) {
        en.target.classList.add('is-in'); io.unobserve(en.target);
      }
    }, { threshold: [0.18, 0.3], rootMargin: '0px 0px -4% 0px' });
    Array.prototype.forEach.call(els, function (e) {
      // 已在首屏内的直接入场，避免「加载了却看不见」
      var r = e.getBoundingClientRect();
      if (r.top < innerHeight * 0.92 && r.bottom > 0) { e.classList.add('is-in'); return; }
      io.observe(e);
    });
    // 兜底：2.6s 后仍未入场的强制可见（JS/IO 异常不得让内容消失）
    setTimeout(function () {
      Array.prototype.forEach.call(document.querySelectorAll('[data-reveal]:not(.is-in)'), function (e) { e.classList.add('is-in'); });
    }, 2600);
  }

  /* ---------------- 6. 倾斜卡片：最大 2.4°，文字反向补偿 ---------------- */
  function initTilt() {
    if (MEASURE || RM.matches || !FINE.matches) return;
    var cards = document.querySelectorAll('.tilt');
    var MAX = 2.4;
    Array.prototype.forEach.call(cards, function (c) {
      var inner = c.querySelector('.tilt-inner');
      on(c, 'pointermove', function (e) {
        var r = c.getBoundingClientRect();
        var nx = (e.clientX - r.left) / r.width - 0.5;
        var ny = (e.clientY - r.top) / r.height - 0.5;
        c.classList.add('is-tilting');
        c.style.transform = 'perspective(1100px) rotateY(' + (nx * MAX * 2).toFixed(2) + 'deg) rotateX(' + (-ny * MAX * 2).toFixed(2) + 'deg) translateZ(0)';
        c.style.boxShadow = '0 ' + (10 + ny * 8) + 'px ' + (28 + ny * 20) + 'px rgba(46,38,26,' + (0.09 - ny * 0.03) + '), 0 ' + (34 + ny * 24) + 'px ' + (80 + ny * 40) + 'px rgba(46,38,26,.055)';
        if (inner) inner.style.transform = 'rotateY(' + (-nx * MAX * 2).toFixed(2) + 'deg) rotateX(' + (ny * MAX * 2).toFixed(2) + 'deg)';
      });
      on(c, 'pointerleave', function () {
        c.classList.remove('is-tilting');
        c.style.transform = '';
        c.style.boxShadow = '';
        if (inner) inner.style.transform = '';
      });
    });
  }

  /* ---------------- 7. 磁吸按钮：位移写在内容层，命中框不动 ---------------- */
  function initMagnet() {
    if (MEASURE || RM.matches || !FINE.matches) return;
    var R = 72, MAXD = 5;
    var items = document.querySelectorAll('.magnet');
    if (!items.length) return;
    var running = false, px = -999, py = -999;
    on(document, 'pointermove', function (e) { px = e.clientX; py = e.clientY; if (!running) { running = true; requestAnimationFrame(step); } }, { passive: true });
    function step() {
      running = false;
      Array.prototype.forEach.call(items, function (it) {
        var r = it.getBoundingClientRect();
        // 取「到矩形边缘」的距离，而不是到中心：小按钮与宽按钮判定一致
        var ex = Math.max(r.left - px, 0, px - r.right);
        var ey = Math.max(r.top - py, 0, py - r.bottom);
        var d = Math.sqrt(ex * ex + ey * ey);
        var target = it.querySelector('.magnet-inner') || it.firstElementChild || it;
        if (d < R) {
          var cx = Math.min(Math.max(px, r.left), r.right), cy = Math.min(Math.max(py, r.top), r.bottom);
          var dx = cx - (r.left + r.width / 2), dy = cy - (r.top + r.height / 2);
          var L = Math.sqrt(dx * dx + dy * dy) || 1;
          var t = Math.min(1, Math.max(0, 1 - d / R));
          var s = (t * t * (3 - 2 * t)) * MAXD;
          it.classList.add('is-pulling');
          target.style.transform = 'translate3d(' + (dx / L * s).toFixed(2) + 'px,' + (dy / L * s).toFixed(2) + 'px,0)';
        } else if (it.classList.contains('is-pulling')) {
          it.classList.remove('is-pulling');
          target.style.transform = '';
        }
      });
    }
  }

  /* ---------------- 启动 ---------------- */
  function boot() {
    initCursor(); initNameplates(); initDropdowns(); initSpotlight();
    initSpotlight(); initReveal(); initTilt(); initMagnet();
  }
  if (document.readyState === 'loading') on(document, 'DOMContentLoaded', boot); else boot();
})();
