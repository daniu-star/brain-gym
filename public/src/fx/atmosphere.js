// 健脑房 v27 —— 纯净暖光柔焦背景引擎（去条带噪点 + 低功耗 bokeh 晨尘 + 训练屏真停帧）

export function getTimeOfDay() {
  const hr = new Date().getHours();
  if (hr >= 5 && hr < 11) return 'dawn';
  if (hr >= 11 && hr < 17) return 'noon';
  if (hr >= 17 && hr < 21) return 'dusk';
  return 'night';
}

function makeSprite(rgb, size = 56) {
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const g = c.getContext('2d');
  const half = size / 2;
  const grad = g.createRadialGradient(half, half, 0, half, half, half);
  grad.addColorStop(0, `rgba(${rgb[0]},${rgb[1]},${rgb[2]},0.82)`);
  grad.addColorStop(0.45, `rgba(${rgb[0]},${rgb[1]},${rgb[2]},0.24)`);
  grad.addColorStop(1, `rgba(${rgb[0]},${rgb[1]},${rgb[2]},0)`);
  g.fillStyle = grad;
  g.fillRect(0, 0, size, size);
  return c;
}

export function startAtmosphereCanvas(canvas) {
  if (!canvas) return { stop: () => {}, setPaused: () => {}, setTod: () => {} };
  const ctx = canvas.getContext('2d', { alpha: true });
  if (!ctx) return { stop: () => {}, setPaused: () => {}, setTod: () => {} };

  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isMobile = () => window.innerWidth <= 760 || matchMedia('(pointer: coarse)').matches;
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);

  const sprites = [
    makeSprite([236, 166, 78]),
    makeSprite([48, 154, 164]),
    makeSprite([255, 249, 236]),
    makeSprite([86, 174, 146]),
  ];

  let w = 0;
  let h = 0;
  let raf = 0;
  let running = true;
  let paused = false;
  let lastDraw = 0;
  const motes = [];

  const initMotes = () => {
    motes.length = 0;
    const count = reduced ? 8 : (isMobile() ? 10 : 20);
    for (let i = 0; i < count; i += 1) {
      const bokeh = i % 4 === 0;
      motes.push({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.4) * (bokeh ? 0.14 : 0.10),
        vy: -(0.08 + Math.random() * 0.14),
        r: bokeh ? (22 + Math.random() * 24) : (3.5 + Math.random() * 4.5),
        baseAlpha: bokeh ? (0.10 + Math.random() * 0.06) : (0.22 + Math.random() * 0.14),
        phase: Math.random() * Math.PI * 2,
        freq: 0.0007 + Math.random() * 0.0009,
        sp: sprites[i % sprites.length],
      });
    }
  };

  const resize = () => {
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = Math.max(1, Math.floor(w * dpr));
    canvas.height = Math.max(1, Math.floor(h * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    initMotes();
  };

  const cancelLoop = () => {
    if (raf) { cancelAnimationFrame(raf); raf = 0; }
  };

  const scheduleLoop = () => {
    if (!running || paused || document.hidden || !canvas.isConnected) {
      cancelLoop();
      return;
    }
    if (!raf) raf = requestAnimationFrame(frame);
  };

  const frame = (t) => {
    raf = 0;
    if (!running || paused || document.hidden || !canvas.isConnected) return;
    // 30fps 温和呼吸帧率，零高刷耗电，且避免丝带横切文字
    if (t - lastDraw >= 32 || lastDraw === 0) {
      lastDraw = t;
      ctx.clearRect(0, 0, w, h);
      for (const m of motes) {
        if (!reduced) {
          m.x += m.vx + Math.sin(t * m.freq + m.phase) * 0.12;
          m.y += m.vy;
          if (m.y < -m.r * 2) { m.y = h + m.r * 2; m.x = Math.random() * w; }
          if (m.x < -m.r * 2) m.x = w + m.r * 2;
          if (m.x > w + m.r * 2) m.x = -m.r * 2;
        }
        const pulse = 0.72 + 0.28 * Math.sin(t * m.freq * 1.6 + m.phase);
        ctx.globalAlpha = m.baseAlpha * pulse;
        ctx.drawImage(m.sp, m.x - m.r, m.y - m.r, m.r * 2, m.r * 2);
      }
      ctx.globalAlpha = 1;
    }
    if (!reduced) raf = requestAnimationFrame(frame);
  };

  const onVisibility = () => {
    if (document.hidden) cancelLoop();
    else scheduleLoop();
  };

  resize();
  window.addEventListener('resize', resize, { passive: true });
  document.addEventListener('visibilitychange', onVisibility);
  scheduleLoop();

  return {
    setPaused(next) {
      paused = Boolean(next);
      if (paused) cancelLoop();
      else scheduleLoop();
    },
    setTod() {},
    stop() {
      running = false;
      cancelLoop();
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', onVisibility);
    },
  };
}

let singleton = null;

function createBotanicalSvg() {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 1440 900');
  svg.setAttribute('preserveAspectRatio', 'xMidYMid slice');
  svg.setAttribute('class', 'rs-atmo__leaves');
  svg.innerHTML = `
    <g fill="#13343d" fill-opacity="0.04">
      <path d="M-20 -10 C90 40, 180 120, 240 240 C170 210, 90 150, 20 80 C60 150, 120 230, 150 320 C90 270, 30 200, -20 120 Z"/>
      <path d="M1460 120 C1340 160, 1240 250, 1180 370 C1250 340, 1340 280, 1410 210 C1360 280, 1300 360, 1270 450 C1340 400, 1410 320, 1460 230 Z"/>
    </g>
  `;
  return svg;
}

function createDialSvg() {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 1440 900');
  svg.setAttribute('preserveAspectRatio', 'xMidYMid slice');
  svg.setAttribute('class', 'rs-atmo__dial');
  svg.innerHTML = `
    <g fill="none" stroke="rgba(19, 102, 110, 0.08)" stroke-width="1">
      <circle cx="1080" cy="380" r="260" stroke-dasharray="3 10"/>
      <circle cx="1080" cy="380" r="410"/>
      <path d="M 120 760 A 520 520 0 0 1 680 180" stroke="rgba(184, 101, 27, 0.10)" stroke-dasharray="4 10"/>
    </g>
  `;
  return svg;
}

export function ensureSingletonAtmosphere() {
  const tod = getTimeOfDay();
  document.documentElement.dataset.tod = tod;

  if (!singleton || !singleton.wrap.isConnected) {
    const wrap = document.createElement('div');
    wrap.className = 'rs-atmo';
    wrap.setAttribute('aria-hidden', 'true');

    const orbA = document.createElement('div'); orbA.className = 'rs-atmo__orb rs-atmo__orb--amber';
    const orbB = document.createElement('div'); orbB.className = 'rs-atmo__orb rs-atmo__orb--sky';
    const orbC = document.createElement('div'); orbC.className = 'rs-atmo__orb rs-atmo__orb--mint';

    const canvas = document.createElement('canvas');
    canvas.className = 'rs-atmo__canvas';

    const rays = document.createElement('div'); rays.className = 'rs-atmo__rays';
    const grain = document.createElement('div'); grain.className = 'rs-atmo__grain';

    wrap.append(orbA, orbB, orbC, canvas, createBotanicalSvg(), createDialSvg(), rays, grain);
    document.body.prepend(wrap);

    const ctrl = startAtmosphereCanvas(canvas);
    singleton = { wrap, ctrl };
  }

  singleton.wrap.style.display = '';
  singleton.ctrl.setPaused(false);
  singleton.ctrl.setTod(tod);
  return singleton;
}

export function setAtmosphereHidden(hidden) {
  if (!singleton) return;
  singleton.wrap.style.display = hidden ? 'none' : '';
  singleton.ctrl.setPaused(hidden);
}
