// 回神 Resnap —— 轻量 Web Audio 声景与零偏置木质按键音引擎（零外部音频文件）
// 纪律：默认静音（不打扰办公环境），由用户主动点击解锁；
// 局内按键音无论对错 100% 同一频率与包络，绝不引入正负反馈偏置。

const KEY_PREF = 'resnap.sound';
let ctx = null;
let windNode = null;
let windGain = null;
let windLfo = null;
let enabled = false;

try {
  enabled = localStorage.getItem(KEY_PREF) === '1';
} catch { /* ignore */ }

function ensureCtx() {
  if (!ctx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    ctx = new AC();
  }
  if (ctx.state === 'suspended') {
    ctx.resume().catch(() => {});
  }
  return ctx;
}

export function isSoundOn() {
  return enabled;
}

export function setSoundOn(next) {
  enabled = Boolean(next);
  try { localStorage.setItem(KEY_PREF, enabled ? '1' : '0'); } catch { /* ignore */ }
  if (enabled) startAmbient();
  else stopAmbient();
  return enabled;
}

export function toggleSound() {
  return setSoundOn(!enabled);
}

/** 18ms 柔和木质/玻璃中性轻响（用于键盘按下微确认，对错完全一致） */
export function playKeyClick() {
  if (!enabled) return;
  const ac = ensureCtx();
  if (!ac) return;
  const now = ac.currentTime;
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  osc.type = 'triangle';
  osc.frequency.setValueAtTime(520, now);
  osc.frequency.exponentialRampToValueAtTime(240, now + 0.022);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(0.065, now + 0.003);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.028);
  osc.connect(gain);
  gain.connect(ac.destination);
  osc.start(now);
  osc.stop(now + 0.032);
}

/** 柔和的 0.1Hz 晨风低通粉红噪声（8s 等功率交叉淡化循环 + LFO 呼吸起伏，无接缝爆音） */
export function startAmbient() {
  if (!enabled || windNode) return;
  const ac = ensureCtx();
  if (!ac) return;
  const len = ac.sampleRate * 8;
  const fadeLen = Math.floor(ac.sampleRate * 0.4);
  const raw = new Float32Array(len + fadeLen);
  let b0 = 0; let b1 = 0; let b2 = 0;
  for (let i = 0; i < raw.length; i += 1) {
    const white = Math.random() * 2 - 1;
    b0 = 0.997 * b0 + white * 0.029;
    b1 = 0.985 * b1 + white * 0.032;
    b2 = 0.950 * b2 + white * 0.048;
    raw[i] = (b0 + b1 + b2 + white * 0.012) * 0.16;
  }
  const buf = ac.createBuffer(1, len, ac.sampleRate);
  const out = buf.getChannelData(0);
  for (let i = 0; i < len; i += 1) out[i] = raw[i];
  for (let i = 0; i < fadeLen; i += 1) {
    const t = i / fadeLen;
    out[i] = raw[i] * Math.sin(t * Math.PI * 0.5) + raw[len + i] * Math.cos(t * Math.PI * 0.5);
  }

  const src = ac.createBufferSource();
  src.buffer = buf;
  src.loop = true;

  const filter = ac.createBiquadFilter();
  filter.type = 'lowpass';
  filter.frequency.value = 390;

  const lfo = ac.createOscillator();
  const lfoGain = ac.createGain();
  lfo.type = 'sine';
  lfo.frequency.value = 0.1;
  lfoGain.gain.value = 95;
  lfo.connect(lfoGain);
  lfoGain.connect(filter.frequency);
  lfo.start();

  const gain = ac.createGain();
  gain.gain.setValueAtTime(0.0001, ac.currentTime);
  gain.gain.linearRampToValueAtTime(0.04, ac.currentTime + 1.2);

  src.connect(filter);
  filter.connect(gain);
  gain.connect(ac.destination);
  src.start();
  windNode = src;
  windGain = gain;
  windLfo = lfo;
}

export function stopAmbient() {
  if (!windNode) return;
  try {
    if (windGain && ctx) {
      windGain.gain.linearRampToValueAtTime(0.0001, ctx.currentTime + 0.35);
    }
    const n = windNode;
    const l = windLfo;
    setTimeout(() => {
      try { n.stop(); } catch { /* ignore */ }
      try { l?.stop(); } catch { /* ignore */ }
    }, 380);
  } catch { /* ignore */ }
  windNode = null;
  windGain = null;
  windLfo = null;
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) stopAmbient();
  else if (enabled) startAmbient();
});

/** 3-2-1 准备与最后 5 秒轻滴答提示音（遵循声景开关） */
export function playCountdownTick(urgent = false) {
  if (!enabled) return;
  const ac = ensureCtx();
  if (!ac) return;
  const now = ac.currentTime;
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  osc.type = 'sine';
  osc.frequency.setValueAtTime(urgent ? 880 : 620, now);
  osc.frequency.exponentialRampToValueAtTime(urgent ? 660 : 480, now + 0.045);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(urgent ? 0.07 : 0.045, now + 0.004);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.055);
  osc.connect(gain);
  gain.connect(ac.destination);
  osc.start(now);
  osc.stop(now + 0.06);
}

/** 命中微响（随连击轻升半音，增强节奏爽感） */
export function playHitPop(combo = 1) {
  if (!enabled) return;
  const ac = ensureCtx();
  if (!ac) return;
  const now = ac.currentTime;
  const semi = Math.min(8, Math.max(0, combo - 1));
  const freq = 523.25 * (2 ** (semi / 12));
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  osc.type = 'triangle';
  osc.frequency.setValueAtTime(freq, now);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(0.055, now + 0.005);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.09);
  osc.connect(gain);
  gain.connect(ac.destination);
  osc.start(now);
  osc.stop(now + 0.1);
}
