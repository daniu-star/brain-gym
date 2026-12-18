/* ============================================================
   回神 Resnap · v20 交互层
   六件事：指向角标 / 名称牌 / 下拉 / 聚光灯 / 入场 / 倾斜 / 磁吸
   铁律：只动视觉层，永不动命中框；测量屏（body[data-measure]）全关。
   ============================================================ */
(function () {
  'use strict';

  var RM = window.matchMedia('(prefers-reduced-motion: reduce)');
  var FINE = window.matchMedia('(hover: hover) and (pointer: fine)');
  var MEASURE = document.body.hasAttribute('data-measure');

  function on(el, ev, fn, opt) { el.addEventListener(ev, fn, opt || false); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function each(list, fn) { Array.prototype.forEach.call(list, fn); }

  /* ---------------- 1. 指向角标 ----------------
     不替换系统光标。可点对象悬停时，四角浮出 4 段细线（印刷对位标记）。
     好处：不产生第二焦点、不丢掉系统箭头、不引入常驻 rAF。 */
  function initCursor() {
    if (MEASURE) return;
    each(document.querySelectorAll('a[href], button, .cropable'), function (el) {
      if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
      if (!el.querySelector(':scope > .crop')) {
        var i = document.createElement('span');
        i.className = 'crop';
        i.setAttribute('aria-hidden', 'true');
        i.innerHTML = '<i></i><i></i><i></i><i></i>';
        el.appendChild(i);
      }
    });
  }

  /* ---------------- 2. 名称牌：锚在对象边上，不跟光标 ---------------- */
  function initNameplates() {
    if (MEASURE) return;
    var hosts = document.querySelectorAll('[data-name]');
    if (!hosts.length) return;

    var plate = document.createElement('div');
    plate.className = 'nameplate';
    plate.setAttribute('role', 'tooltip');
    document.body.appendChild(plate);
    var timer = 0;

    function place(host) {
      var r = host.getBoundingClientRect();
      var w = plate.offsetWidth, h = plate.offsetHeight;
      var x = r.right + 14, y = r.top + (r.height - h) / 2;
      if (x + w > window.innerWidth - 16) x = r.left - w - 14;
      if (x < 16) { x = r.left; y = r.top - h - 10; }
      if (y < 16) y = r.bottom + 10;
      plate.style.left = x + 'px';
      plate.style.top = y + 'px';
    }
    function show(host) {
      clearTimeout(timer);
      plate.textContent = host.getAttribute('data-name');
      place(host);
      plate.classList.add('on');
    }
    function hide() {
      clearTimeout(timer);
      timer = setTimeout(function () { plate.classList.remove('on'); }, 120);
    }

    each(hosts, function (host) {
      if (!host.getAttribute('aria-label')) host.setAttribute('aria-label', host.getAttribute('data-name'));
      on(host, 'pointerenter', function () { show(host); });
      on(host, 'pointerleave', hide);
      on(host, 'focusin', function () { show(host); });
      on(host, 'focusout', hide);
    });
    on(window, 'scroll', hide, { passive: true });
  }

  /* ---------------- 3. 下拉：移开后 0.2s 收 ----------------
     0.2s 是老板指定的。为防「手抖出界」误收，面板与触发器之间留 10px 接缝，
     且指针在两者之间移动时计时器会被重新清掉。 */
  function initDropdowns() {
    if (MEASURE) return;
    each(document.querySelectorAll('[data-menu]'), function (t) {
      var panel = document.getElementById(t.getAttribute('data-menu'));
      if (!panel) return;
      var t0 = 0;
      function open() { clearTimeout(t0); panel.classList.add('open'); }
      function closeSoon() {
        clearTimeout(t0);
        t0 = setTimeout(function () { panel.classList.remove('open'); }, 200);
      }
      on(t, 'pointerenter', open);
      on(t, 'pointerleave', closeSoon);
      on(panel, 'pointerenter', open);
      on(panel, 'pointerleave', closeSoon);
      on(t, 'focusin', open);
      on(t, 'focusout', closeSoon);
      on(document, 'keydown', function (e) {
        if (e.key === 'Escape') { clearTimeout(t0); panel.classList.remove('open'); }
      });
    });
  }

  /* ---------------- 4. 聚光灯：以被指向的对象为圆心 ----------------
     alpha 全程 ≤ .055，半径 620px。低对比度区不装（本稿只有深色屏用）。 */
  function initSpotlight() {
    if (MEASURE || RM.matches || !FINE.matches) return;
    var host = document.querySelector('[data-spot]');
    if (!host) return;
    var lit = document.querySelector('.spotlight');
    if (!lit) return;

    var off = 0, raf = 0, px = 0, py = 0;

    var sel = '[data-spot-on], .panel, .card, .row, .key, .btn, .orb, .plate-card';
    function paint() {
      raf = 0;
      lit.style.setProperty('--sx', px.toFixed(0) + 'px');
      lit.style.setProperty('--sy', py.toFixed(0) + 'px');
    }
    on(host, 'pointermove', function (e) {
      var t = e.target.closest ? e.target.closest(sel) : null;
      if (!t) {
        /* 不在任何对象上：光池退回光标本身，亮度减半（不制造全屏压暗） */
        lit.style.opacity = '';
        if (lit.classList.contains('on')) lit.classList.remove('on');
        return;
      }
      clearTimeout(off);
      var r = t.getBoundingClientRect();
      px = r.left + r.width / 2;
      py = r.top + r.height / 2;
      if (!raf) raf = requestAnimationFrame(paint);
      if (!lit.classList.contains('on')) lit.classList.add('on');
    });
    on(host, 'pointerleave', function () {
      clearTimeout(off);
      off = setTimeout(function () { lit.classList.remove('on'); }, 220);
    });
  }

  /* ---------------- 5. 入场渐显 ----------------
     位移 16px / 520ms。已在首屏内的直接显示（内容优先），
     兜底 1.2s 强制可见（JS 出错也不许出现空白）。 */
  function initReveal() {
    if (MEASURE) return;
    var els = document.querySelectorAll('[data-reveal]');
    if (!els.length) return;
    if (RM.matches || !('IntersectionObserver' in window)) {
      each(els, function (e) { e.classList.add('is-in'); });
      return;
    }
    each(els, function (e) {
      var r = e.getBoundingClientRect();
      if (r.top < window.innerHeight * 0.94 && r.bottom > 0) {
        var d = parseInt(e.getAttribute('data-delay') || '0', 10);
        setTimeout(function () { e.classList.add('is-in'); }, d);
        return;
      }
      io.observe(e);
    });
    var io = new IntersectionObserver(function (entries) {
      each(entries, function (en) {
        if (!en.isIntersecting) return;
        var d = parseInt(en.target.getAttribute('data-delay') || '0', 10);
        setTimeout(function () { en.target.classList.add('is-in'); }, d);
        io.unobserve(en.target);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -2% 0px' });

    setTimeout(function () {
      each(document.querySelectorAll('[data-reveal]:not(.is-in)'), function (e) { e.classList.add('is-in'); });
    }, 1200);
  }

  /* ---------------- 6. 倾斜：最大 1.8°，只给不含正文的卡片 ----------------
     1.8° 是「看得出体积、又不会把字形揉出水波纹」的上限。
     内层反向补偿，让文字保持基本水平。 */
  function initTilt() {
    if (MEASURE || RM.matches || !FINE.matches) return;
    var MAX = 1.8;
    each(document.querySelectorAll('[data-tilt]'), function (c) {
      var inner = c.querySelector('.tilt-inner');
      on(c, 'pointermove', function (e) {
        var r = c.getBoundingClientRect();
        var nx = (e.clientX - r.left) / r.width - 0.5;
        var ny = (e.clientY - r.top) / r.height - 0.5;
        c.classList.add('is-tilting');
        c.style.transform = 'perspective(1200px) rotateY(' + (nx * MAX * 2).toFixed(2) + 'deg) rotateX(' + (-ny * MAX * 2).toFixed(2) + 'deg)';
        if (inner) inner.style.transform = 'rotateY(' + (-nx * MAX * 1.4).toFixed(2) + 'deg) rotateX(' + (ny * MAX * 1.4).toFixed(2) + 'deg)';
      });
      on(c, 'pointerleave', function () {
        c.classList.remove('is-tilting');
        c.style.transform = '';
        if (inner) inner.style.transform = '';
      });
    });
  }

  /* ---------------- 7. 磁吸：到「矩形边缘」的距离，位移写在内容层 ---------------- */
  function initMagnet() {
    if (MEASURE || RM.matches || !FINE.matches) return;
    var R = 76, MAXD = 6;
    var items = document.querySelectorAll('.magnet');
    if (!items.length) return;
    var running = false, px = -9999, py = -9999;

    function step() {
      running = false;
      each(items, function (it) {
        var r = it.getBoundingClientRect();
        var ex = Math.max(r.left - px, 0, px - r.right);
        var ey = Math.max(r.top - py, 0, py - r.bottom);
        var d = Math.sqrt(ex * ex + ey * ey);
        var target = it.querySelector('.magnet-inner') || it.firstElementChild;
        if (!target) return;
        if (d < R) {
          var cx = clamp(px, r.left, r.right), cy = clamp(py, r.top, r.bottom);
          var dx = cx - (r.left + r.width / 2), dy = cy - (r.top + r.height / 2);
          var L = Math.sqrt(dx * dx + dy * dy) || 1;
          var t = 1 - d / R;
          var s = (t * t * (3 - 2 * t)) * MAXD;
          it.classList.add('is-pulling');
          target.style.transform = 'translate3d(' + (dx / L * s).toFixed(2) + 'px,' + (dy / L * s).toFixed(2) + 'px,0)';
        } else if (it.classList.contains('is-pulling')) {
          it.classList.remove('is-pulling');
          target.style.transform = '';
        }
      });
    }
    on(document, 'pointermove', function (e) {
      px = e.clientX; py = e.clientY;
      if (!running) { running = true; requestAnimationFrame(step); }
    }, { passive: true });
  }

  function boot() {
    document.documentElement.classList.add('js-motion');
    initCursor(); initNameplates(); initDropdowns(); initSpotlight();
    initReveal(); initTilt(); initMagnet();
  }
  if (document.readyState === 'loading') on(document, 'DOMContentLoaded', boot);
  else boot();
})();
