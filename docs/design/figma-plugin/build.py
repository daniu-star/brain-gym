# -*- coding: utf-8 -*-
"""生成 Figma 本地插件：把 C2 语言重建成可编辑图层（文案位全部留占位）。"""
import json, os

BASE = "D:/健脑/docs/design/figma-plugin"
B64 = json.load(open("D:/健脑/docs/design/pdf/figma-b64.json", encoding="utf-8"))
OUT = f"{BASE}/code.js"

JS = r"""
// 回神 Resnap · Figma 原型生成器（本地插件，无需联网）
// 用法：Figma 桌面版 → 插件 → 开发 → 从 manifest 导入 → 运行
(async () => {
  const B64 = __B64__;

  const bytes = (s) => {
    const bin = atob(s), n = bin.length, u = new Uint8Array(n);
    for (let i = 0; i < n; i++) u[i] = bin.charCodeAt(i);
    return u;
  };
  const C = (hex, a) => {
    const h = hex.replace('#', '');
    const r = parseInt(h.slice(0, 2), 16) / 255;
    const g = parseInt(h.slice(2, 4), 16) / 255;
    const b = parseInt(h.slice(4, 6), 16) / 255;
    return a === undefined ? { r, g, b } : { r, g, b, a };
  };
  const solid = (hex, a) => ({ type: 'SOLID', color: C(hex), opacity: a === undefined ? 1 : a });

  // ---- 字体（缺失自动降级）----
  const tryLoad = async (family, styles) => {
    for (const st of styles) {
      try { await figma.loadFontAsync({ family, style: st }); return { family, style: st }; } catch (e) {}
    }
    return null;
  };
  let SERIF = await tryLoad('Noto Serif SC', ['Bold', 'SemiBold', 'Black', 'Medium']);
  let SANS = await tryLoad('Noto Sans SC', ['Regular', 'Normal']);
  let SANS_M = await tryLoad('Noto Sans SC', ['Medium', 'Bold']);
  let MONO = await tryLoad('IBM Plex Mono', ['Regular', 'Medium']);
  if (!SERIF) { await figma.loadFontAsync({ family: 'Inter', style: 'Bold' }); SERIF = { family: 'Inter', style: 'Bold' }; }
  if (!SANS) { await figma.loadFontAsync({ family: 'Inter', style: 'Regular' }); SANS = { family: 'Inter', style: 'Regular' }; }
  if (!SANS_M) SANS_M = SANS;
  if (!MONO) MONO = SANS;

  const IMG = {};
  for (const k in B64) IMG[k] = figma.createImage(bytes(B64[k]));

  // ---- 基础构件 ----
  const rect = (parent, name, x, y, w, h, fill, radius) => {
    const n = figma.createRectangle();
    n.name = name; n.x = x; n.y = y; n.resize(w, h);
    n.fills = fill ? [fill] : [];
    if (radius) n.cornerRadius = radius;
    parent.appendChild(n);
    return n;
  };
  const frame = (parent, name, x, y, w, h, fill, radius) => {
    const n = figma.createFrame();
    n.name = name; n.x = x; n.y = y; n.resize(w, h);
    n.fills = fill ? [fill] : [];
    if (radius) n.cornerRadius = radius;
    n.clipsContent = true;
    parent.appendChild(n);
    return n;
  };
  const photo = (parent, name, key, x, y, w, h) => {
    const n = figma.createRectangle();
    n.name = name; n.x = x; n.y = y; n.resize(w, h);
    n.fills = [{ type: 'IMAGE', imageHash: IMG[key].hash, scaleMode: 'FILL' }];
    parent.appendChild(n);
    return n;
  };
  const text = (parent, name, chars, x, y, opt) => {
    const o = opt || {};
    const t = figma.createText();
    t.name = name;
    t.fontName = o.font || SANS;
    t.characters = chars;
    t.fontSize = o.size || 16;
    t.fills = [solid(o.color || '#F2ECDE', o.alpha)];
    if (o.ls !== undefined) t.letterSpacing = { value: o.ls, unit: 'PIXELS' };
    if (o.lh) t.lineHeight = { value: o.lh, unit: 'PIXELS' };
    parent.appendChild(t);
    if (o.w) { t.textAutoResize = 'HEIGHT'; t.resize(o.w, 10); }
    else t.textAutoResize = 'WIDTH_AND_HEIGHT';
    t.x = x; t.y = y;
    return t;
  };
  const glass = (parent, name, x, y, w, h, r) => {
    const n = frame(parent, name, x, y, w, h, solid('#141318', 0.34), r || 40);
    n.effects = [
      { type: 'BACKGROUND_BLUR', radius: 26, visible: true },
      { type: 'DROP_SHADOW', color: C('#000000', 0.42), offset: { x: 0, y: 40 }, radius: 90, spread: 0, visible: true, blendMode: 'NORMAL' },
      { type: 'INNER_SHADOW', color: C('#FFFFFF', 0.16), offset: { x: 0, y: 1 }, radius: 0, spread: 0, visible: true, blendMode: 'NORMAL' },
    ];
    n.strokes = [solid('#FFF6EC', 0.22)];
    n.strokeWeight = 1; n.strokeAlign = 'INSIDE';
    return n;
  };
  const glow = (parent, x, y, w, h, hex, a) => {
    const n = figma.createEllipse();
    n.name = 'light/glow'; n.x = x; n.y = y; n.resize(w, h);
    n.fills = [{ type: 'GRADIENT_RADIAL', gradientTransform: [[1, 0, 0], [0, 1, 0]],
      gradientStops: [{ position: 0, color: C(hex, a) }, { position: 1, color: C(hex, 0) }] }];
    parent.appendChild(n);
    return n;
  };
  const scrimV = (parent, x, y, w, h, a1, a2) => {
    const n = figma.createRectangle();
    n.name = 'scrim/vertical'; n.x = x; n.y = y; n.resize(w, h);
    n.fills = [{ type: 'GRADIENT_LINEAR', gradientTransform: [[0, 1, 0], [-1, 0, 0]],
      gradientStops: [{ position: 0, color: C('#09080B', a1) }, { position: 1, color: C('#09080B', a2) }] }];
    parent.appendChild(n);
    return n;
  };
  const scrimH = (parent, x, y, w, h, a1, a2) => {
    const n = figma.createRectangle();
    n.name = 'scrim/horizontal'; n.x = x; n.y = y; n.resize(w, h);
    n.fills = [{ type: 'GRADIENT_LINEAR', gradientTransform: [[1, 0, 0], [0, 1, 0]],
      gradientStops: [{ position: 0, color: C('#09080B', a1) }, { position: 1, color: C('#09080B', a2) }] }];
    parent.appendChild(n);
    return n;
  };
  const cta = (parent, x, y, w, h, label, ghost) => {
    const n = frame(parent, ghost ? 'btn/secondary' : 'btn/primary', x, y, w, h, null, 999);
    if (ghost) { n.fills = []; n.strokes = [solid('#FFF6EC', 0.30)]; n.strokeWeight = 1; n.strokeAlign = 'INSIDE'; }
    else n.fills = [{ type: 'GRADIENT_LINEAR', gradientTransform: [[1, 0, 0], [0, 1, 0]],
      gradientStops: [{ position: 0, color: C('#FFC79E') }, { position: 1, color: C('#FF925F') }] }];
    const t = text(n, 'copy/按钮', label, 0, 0, { size: 18, font: SANS_M, color: ghost ? '#F2ECDE' : '#2A1408', alpha: ghost ? 0.9 : 1 });
    t.textAutoResize = 'WIDTH_AND_HEIGHT';
    t.x = Math.round((w - t.width) / 2); t.y = Math.round((h - t.height) / 2);
    return n;
  };
  const svg = (parent, name, str, x, y) => {
    const n = figma.createNodeFromSvg(str); n.name = name; n.x = x; n.y = y;
    parent.appendChild(n);
    return n;
  };

  // ---- 页面 ----
  const page = figma.createPage();
  page.name = '回神 Resnap · 原型 v1';
  figma.currentPage = page;
  const root = frame(page, 'canvas', 0, 0, 8300, 1600, solid('#0B0A0C'));
  root.clipsContent = false;

  const screen = (name, x, y, w, h, key) => {
    const s = frame(root, name, x, y, w, h, solid('#0E0D10'), 0);
    if (key) photo(s, 'bg/photo', key, 0, 0, w, h);
    return s;
  };

  // ── 01 落地 · 夜 ─────────────────────────────────────────────
  const s1 = screen('01 落地 · 夜', 0, 0, 1440, 1024, 'landing');
  scrimH(s1, 0, 0, 1440, 1024, 0.78, 0.06);
  glow(s1, -260, -300, 1100, 1100, '#FFA874', 0.30);
  glow(s1, 900, 520, 900, 900, '#7FD4C6', 0.10);

  text(s1, 'copy/眉标', '第一次来 · 6 分钟', 96, 150, { size: 16, font: MONO, ls: 2, alpha: 0.9 });
  text(s1, 'copy/H1', '在这写主标题', 96, 190, { size: 168, font: SERIF, ls: -6, lh: 172 });
  text(s1, 'copy/副标', '一句话说清它是干什么的', 96, 560, { size: 27, color: '#F2ECDE', alpha: 0.88 });
  cta(s1, 96, 660, 268, 62, '按钮文字');
  cta(s1, 386, 663, 220, 56, '次按钮', true);

  const facts = [['不说', '「第一行」'], ['4 分钟', '「第二行」'], ['±0.9', '「第三行」']];
  facts.forEach((f, i) => {
    const yy = 850;
    text(s1, 'copy/fact-大-' + i, f[0], 96 + i * 250, yy, { size: 22, font: MONO, alpha: 0.95 });
    text(s1, 'copy/fact-小-' + i, f[1], 96 + i * 250, yy + 34, { size: 15, alpha: 0.66 });
  });

  const g1 = glass(s1, 'glass/状态面板', 848, 130, 512, 612, 44);
  text(g1, 'copy/标签', '此刻', 44, 40, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  text(g1, 'copy/大字', '偏涩', 44, 78, { size: 58, font: SERIF, ls: -1 });
  text(g1, 'copy/说明', '一句解释，不超过一行', 44, 168, { size: 17, alpha: 0.85 });
  ['记忆', '注意', '速度'].forEach((n, i) => {
    const yy = 250 + i * 92;
    text(g1, 'copy/维度-' + i, n, 44, yy, { size: 17, alpha: 0.85 });
    text(g1, 'copy/区间-' + i, '58–72', 300, yy - 6, { size: 24, font: MONO });
    rect(g1, 'bar/轨道-' + i, 44, yy + 36, 424, 6, solid('#F2ECDE', 0.14), 999);
    rect(g1, 'bar/填充-' + i, 44, yy + 36, 300 - i * 60, 6, solid('#FFB98A', 0.9), 999);
  });
  text(g1, 'copy/角标', '更细的看 →', 44, 536, { size: 17, color: '#FFC79E' });

  // ── 02 今天 · 夜 ─────────────────────────────────────────────
  const s2 = screen('02 今天 · 夜', 1520, 0, 1440, 1024, 'today');
  scrimH(s2, 0, 0, 1440, 1024, 0.74, 0.10);
  glow(s2, -200, -260, 900, 900, '#FFA874', 0.22);
  const g2 = glass(s2, 'glass/顶栏', 88, 56, 1264, 76, 999);
  text(g2, 'copy/品牌', '回神', 34, 22, { size: 22, font: SERIF });
  text(g2, 'copy/连续', '本周 3/3 次', 900, 26, { size: 16, font: MONO, alpha: 0.8 });
  text(g2, 'copy/时间', '14:10', 1120, 26, { size: 16, font: MONO, alpha: 0.8 });

  text(s2, 'copy/标签', '今天', 96, 200, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s2, 'copy/H1', '偏涩', 96, 232, { size: 132, font: SERIF, ls: -3, lh: 140 });
  text(s2, 'copy/说明', '一句判断，不超过一行', 96, 400, { size: 20, alpha: 0.86 });
  cta(s2, 96, 470, 300, 60, '开始今日训练');
  text(s2, 'copy/元信息', '4 分钟 · 3 个模块', 96, 548, { size: 16, alpha: 0.7 });

  const g3 = glass(s2, 'glass/今日处方', 700, 196, 652, 560, 44);
  text(g3, 'copy/标签', '今天三件', 40, 36, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  ['位置记忆', '持续注意', '任务切换'].forEach((n, i) => {
    const yy = 86 + i * 150;
    text(g3, 'copy/任务-' + i, n, 40, yy, { size: 21, font: SANS_M });
    text(g3, 'copy/时长-' + i, i === 1 ? '90 秒' : '60 秒', 520, yy + 4, { size: 16, font: MONO, alpha: 0.7 });
    rect(g3, 'divider-' + i, 40, yy + 116, 572, 1, solid('#FFF6EC', 0.10));
  });

  rect(s2, 'band/底', 88, 820, 1264, 96, solid('#F2ECDE', 0.05), 24);
  ['58–72', '46–61', '42–49'].forEach((r, i) => {
    text(s2, 'copy/区间-' + i, r, 120 + i * 300, 852, { size: 24, font: MONO });
  });
  text(s2, 'copy/趋势入口', '看趋势 →', 1120, 856, { size: 17, color: '#FFC79E' });

  // ── 03 结算 · 夜 ─────────────────────────────────────────────
  const s3 = screen('03 结算 · 夜', 3040, 0, 1440, 1024, 'settle');
  scrimH(s3, 0, 0, 1440, 1024, 0.72, 0.20);
  glow(s3, 760, -200, 900, 900, '#FFA874', 0.18);
  text(s3, 'copy/眉标', '第 12 天', 96, 120, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s3, 'copy/H1', '清了一次', 96, 156, { size: 132, font: SERIF, ls: -3, lh: 140 });
  text(s3, 'copy/变化', '+0.3', 600, 250, { size: 28, font: MONO, color: '#D6F25F' });
  text(s3, 'copy/说明', '这次算数了吗：暂未超过测量误差', 96, 312, { size: 20, alpha: 0.88 });
  cta(s3, 96, 380, 240, 58, '看依据', true);

  const g4 = glass(s3, 'glass/五维对比', 796, 120, 548, 620, 44);
  text(g4, 'copy/标签', '五项', 40, 34, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  ['记忆', '注意', '速度', '切换', '情景'].forEach((n, i) => {
    const yy = 84 + i * 96;
    text(g4, 'copy/维度-' + i, n, 40, yy, { size: 18, alpha: 0.9 });
    rect(g4, 'bar/轨道-' + i, 40, yy + 34, 340, 6, solid('#F2ECDE', 0.14), 999);
    rect(g4, 'bar/填充-' + i, 40, yy + 34, 250 - i * 18, 6, solid('#FFB98A', 0.9), 999);
    rect(g4, 'bar/上次刻线-' + i, 40 + 220 - i * 16, yy + 28, 2, 18, solid('#F2ECDE', 0.55));
    text(g4, 'copy/值-' + i, '76', 430, yy - 4, { size: 22, font: MONO });
  });
  text(g4, 'copy/角标', '点＝今天　竖线＝上次', 40, 566, { size: 15, alpha: 0.6 });

  ['今天做的', '比以前', '下一步'].forEach((n, i) => {
    const x = 96 + i * 424;
    const c = glass(s3, 'glass/小结-' + i, x, 700, 396, 190, 28);
    text(c, 'copy/标题-' + i, n, 30, 26, { size: 17, alpha: 0.8 });
    text(c, 'copy/内容-' + i, '占位内容', 30, 68, { size: 22 });
  });
  text(s3, 'copy/脚注', '今天练了 3 个模块 · 4 分 10 秒', 96, 936, { size: 15, alpha: 0.6 });

  // ── 04 趋势 · 夜 ─────────────────────────────────────────────
  const s4 = screen('04 趋势 · 夜', 4560, 0, 1440, 1024, 'trend');
  scrimH(s4, 0, 0, 1440, 1024, 0.76, 0.12);
  glow(s4, -180, 300, 800, 800, '#FFA874', 0.16);
  text(s4, 'copy/眉标', '近 30 天', 96, 130, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s4, 'copy/H1', '68', 92, 168, { size: 150, font: MONO, ls: -4, lh: 158 });
  text(s4, 'copy/说明', '脑力状态分 · 含 80% 区间', 96, 360, { size: 20, alpha: 0.85 });
  ['区间 58–72', '基线 64', '复测 4 次'].forEach((n, i) => {
    text(s4, 'copy/统计-' + i, n, 96, 420 + i * 46, { size: 17, alpha: 0.78 });
  });
  const g5 = glass(s4, 'glass/趋势图', 700, 130, 652, 560, 44);
  text(g5, 'copy/标签', '区间带 · 虚线＝基线', 36, 30, { size: 15, font: MONO, alpha: 0.75 });
  const path = [];
  const ys = [212, 200, 218, 190, 176, 184, 166, 172, 158, 150, 160, 142];
  ys.forEach((v, i) => path.push((36 + i * 47) + ',' + (v + 60)));
  const band = [];
  ys.forEach((v, i) => band.push((36 + i * 47) + ',' + (v + 60 - 26)));
  ys.slice().reverse().forEach((v, i) => band.push((36 + (11 - i) * 47) + ',' + (v + 60 + 26)));
  svg(g5, 'chart/区间带', '<svg width="580" height="440" xmlns="http://www.w3.org/2000/svg">' +
    '<polygon points="' + band.join(' ') + '" fill="#FFB98A" fill-opacity="0.16"/>' +
    '<polyline points="' + path.join(' ') + '" fill="none" stroke="#FFB98A" stroke-width="2.4" stroke-linecap="round"/>' +
    '<line x1="36" y1="252" x2="556" y2="252" stroke="#F2ECDE" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="5 7"/>' +
    ys.map((v, i) => '<circle cx="' + (36 + i * 47) + '" cy="' + (v + 60) + '" r="3.4" fill="#F6F2E9"/>').join('') +
    '</svg>', 36, 76);

  ['睡眠', '咖啡', '运动'].forEach((n, i) => {
    const x = 96 + i * 424;
    const c = glass(s4, 'glass/协变量-' + i, x, 730, 396, 176, 28);
    text(c, 'copy/名称-' + i, n, 28, 24, { size: 17, alpha: 0.8 });
    text(c, 'copy/值-' + i, '占位', 28, 64, { size: 24, font: MONO });
  });

  // ── 05 分享卡 + 06 移动 ──────────────────────────────────────
  const s5 = screen('05 分享卡', 6080, 0, 368, 640, 'share');
  scrimV(s5, 0, 0, 368, 640, 0.30, 0.72);
  text(s5, 'copy/品牌', '回神', 26, 26, { size: 15, font: MONO, ls: 3, alpha: 0.85 });
  text(s5, 'copy/H1', '今天\n清了一次', 26, 470, { size: 40, font: SERIF, lh: 46 });
  text(s5, 'copy/附注', '占位一句', 26, 590, { size: 14, alpha: 0.7 });

  const s6 = screen('06 移动 · 今天', 6560, 0, 390, 844, 'today');
  scrimV(s6, 0, 0, 390, 844, 0.62, 0.86);
  text(s6, 'copy/品牌', '回神', 24, 28, { size: 15, font: MONO, ls: 3, alpha: 0.85 });
  text(s6, 'copy/标签', '今天', 24, 120, { size: 14, font: MONO, ls: 3, alpha: 0.85 });
  text(s6, 'copy/H1', '偏涩', 20, 150, { size: 96, font: SERIF, ls: -2, lh: 104 });
  text(s6, 'copy/说明', '一句判断', 24, 280, { size: 17, alpha: 0.86 });
  cta(s6, 24, 360, 342, 58, '开始今日训练');
  const g6 = glass(s6, 'glass/五维', 24, 470, 342, 250, 28);
  ['记忆', '注意', '速度'].forEach((n, i) => {
    const yy = 24 + i * 74;
    text(g6, 'copy/维度-' + i, n, 24, yy, { size: 15, alpha: 0.85 });
    rect(g6, 'bar/轨道-' + i, 24, yy + 30, 294, 5, solid('#F2ECDE', 0.14), 999);
    rect(g6, 'bar/填充-' + i, 24, yy + 30, 210 - i * 40, 5, solid('#FFB98A', 0.9), 999);
  });
  rect(s6, 'tab/底', 0, 764, 390, 80, solid('#0E0D10', 0.88));
  ['今天', '趋势', '我'].forEach((n, i) => {
    text(s6, 'copy/tab-' + i, n, 60 + i * 120, 796, { size: 15, alpha: i === 0 ? 0.95 : 0.5 });
  });


  // ── 07 基线开场 ─────────────────────────────────────────────
  const s7 = screen('07 基线 · 开场', 0, 1120, 1440, 1024, 'today');
  scrimH(s7, 0, 0, 1440, 1024, 0.76, 0.10);
  glow(s7, -240, -200, 900, 900, '#FFA874', 0.24);
  text(s7, 'copy/眉标', '第一次来 · 6 分钟', 96, 140, { size: 16, font: MONO, ls: 3, alpha: 0.9 });
  text(s7, 'copy/H1', '在这写主标题', 96, 176, { size: 96, font: SERIF, ls: -3, lh: 104 });
  text(s7, 'copy/副标', '两行以内说明它测什么', 96, 400, { size: 22, alpha: 0.86 });
  cta(s7, 96, 470, 268, 62, '按钮文字');
  ['测什么', '为什么', '能停吗'].forEach((n, i) => {
    const yy = 600 + i * 96;
    text(s7, 'copy/问题-' + i, n, 96, yy, { size: 18, font: SANS_M, alpha: 0.95 });
    text(s7, 'copy/回答-' + i, '一行回答，不超过 30 字', 236, yy, { size: 17, alpha: 0.72 });
    rect(s7, 'divider-' + i, 96, yy + 66, 560, 1, solid('#FFF6EC', 0.10));
  });
  const g7 = glass(s7, 'glass/五段', 748, 140, 596, 700, 44);
  text(g7, 'copy/标签', '五段', 44, 40, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  ['工作记忆', '注意控制', '加工速度', '认知灵活', '情景记忆'].forEach((n, i) => {
    const yy = 100 + i * 108;
    text(g7, 'copy/段名-' + i, n, 44, yy, { size: 19 });
    text(g7, 'copy/时长-' + i, i === 2 ? '60 秒' : '90 秒', 470, yy + 4, { size: 16, font: MONO, alpha: 0.66 });
    rect(g7, 'bar/轨道-' + i, 44, yy + 42, 508, 6, solid('#F2ECDE', 0.12), 999);
    rect(g7, 'bar/填充-' + i, 44, yy + 42, 508 - i * 46, 6, solid('#FFB98A', 0.85), 999);
  });

  // ── 08 基线 · 结果 ──────────────────────────────────────────
  const s8 = screen('08 基线 · 结果', 1520, 1120, 1440, 1024, 'trend');
  scrimH(s8, 0, 0, 1440, 1024, 0.78, 0.12);
  text(s8, 'copy/眉标', '你的基线 · 日期', 96, 140, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s8, 'copy/H1', '五条区间，\n不是一个分数。', 96, 176, { size: 92, font: SERIF, ls: -3, lh: 100 });
  text(s8, 'copy/说明', '一行解释区间是什么', 96, 430, { size: 20, alpha: 0.82 });
  cta(s8, 96, 500, 300, 60, '开始今天的 4 分钟');
  const g8 = glass(s8, 'glass/五项区间', 700, 140, 644, 700, 44);
  text(g8, 'copy/标签', '五项', 44, 38, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  ['工作记忆', '注意控制', '加工速度', '认知灵活', '情景记忆'].forEach((n, i) => {
    const yy = 100 + i * 116;
    text(g8, 'copy/维度-' + i, n, 44, yy, { size: 19 });
    text(g8, 'copy/区间-' + i, '58–72', 470, yy - 4, { size: 24, font: MONO });
    rect(g8, 'bar/轨道-' + i, 44, yy + 44, 556, 8, solid('#F2ECDE', 0.12), 999);
    rect(g8, 'bar/区间-' + i, 44 + 120 + i * 10, yy + 44, 300 - i * 34, 8, solid('#FFB98A', 0.85), 999);
  });

  // ── 09 第 7 天 ──────────────────────────────────────────────
  const s9 = screen('09 第 7 天', 3040, 1120, 1440, 1024, 'trend');
  scrimH(s9, 0, 0, 1440, 1024, 0.80, 0.20);
  text(s9, 'copy/眉标', '第 7 天', 96, 150, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s9, 'copy/H1', '先别急着\n下结论。', 96, 192, { size: 112, font: SERIF, ls: -3, lh: 120 });
  ['状态', '误差'].forEach((n, i) => {
    text(s9, 'copy/数值-' + i, i === 0 ? '偏涩' : '±0.9', 96 + i * 220, 500, { size: 34, font: MONO });
    text(s9, 'copy/说明-' + i, n, 96 + i * 220, 556, { size: 15, alpha: 0.6 });
  });
  for (let i = 0; i < 7; i++) {
    rect(s9, 'dot/' + i, 96 + i * 26, 640, 14, 14, solid(i < 5 ? '#FFC79E' : '#F2ECDE', i < 5 ? 0.95 : 0.22), 999);
  }
  const g9 = glass(s9, 'glass/为什么', 846, 150, 512, 640, 44);
  text(g9, 'copy/标题', '为什么不是七天', 44, 40, { size: 19 });
  ['第一条理由', '第二条理由', '第三条理由'].forEach((n, i) => {
    const yy = 110 + i * 140;
    text(g9, 'copy/序号-' + i, '0' + (i + 1), 44, yy, { size: 16, font: MONO, alpha: 0.5 });
    text(g9, 'copy/理由-' + i, n, 44, yy + 30, { size: 17, w: 420, alpha: 0.85 });
  });

  // ── 10 第 14 天 ─────────────────────────────────────────────
  const s10 = screen('10 第 14 天', 4560, 1120, 1440, 1024, 'settle');
  scrimH(s10, 0, 0, 1440, 1024, 0.78, 0.26);
  text(s10, 'copy/眉标', '第 14 天', 96, 110, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s10, 'copy/H1', '四周了，来看这四件事。', 96, 146, { size: 72, font: SERIF, ls: -2, lh: 80 });
  [['区间变化', '58–72 → 63–76'], ['你的判断', '占位'], ['一个反例', '占位'], ['迁移', '占位']].forEach((c, i) => {
    const x = 96 + (i % 2) * 620, y = 300 + Math.floor(i / 2) * 268;
    const g = glass(s10, 'glass/卡-' + i, x, y, 604, 236, 32);
    text(g, 'copy/标题-' + i, c[0], 34, 30, { size: 15, font: MONO, ls: 2, alpha: 0.72 });
    text(g, 'copy/主值-' + i, c[1], 34, 68, { size: 34, font: MONO });
    text(g, 'copy/备注-' + i, '一句解释', 34, 148, { size: 16, alpha: 0.72 });
  });
  text(s10, 'copy/脚注', '占位结论句', 96, 900, { size: 17, alpha: 0.7 });

  // ── 11 脑力拉伸 ─────────────────────────────────────────────
  const s11 = screen('11 脑力拉伸', 6080, 1120, 1440, 1024, 'settle');
  scrimH(s11, 0, 0, 1440, 1024, 0.76, 0.14);
  text(s11, 'copy/眉标', '脑力拉伸 · 90 秒', 96, 140, { size: 16, font: MONO, ls: 3, alpha: 0.85 });
  text(s11, 'copy/H1', '把眼睛\n从屏幕上拿开。', 96, 176, { size: 92, font: SERIF, ls: -3, lh: 100 });
  ['20 秒', '40 秒', '30 秒'].forEach((n, i) => {
    const p = frame(s11, 'chip/' + i, 96 + i * 116, 500, 108, 44, solid('#F2ECDE', 0.12), 999);
    text(p, 'copy/时长-' + i, n, 30, 12, { size: 16, font: MONO });
  });
  const g11 = glass(s11, 'glass/现在做', 828, 140, 530, 744, 44);
  text(g11, 'copy/标签', '现在做', 44, 38, { size: 15, font: MONO, ls: 3, alpha: 0.8 });
  text(g11, 'copy/计时', '00:34', 44, 76, { size: 64, font: SERIF, ls: -1, lh: 70 });
  text(g11, 'copy/当前', '占位：正在做的动作', 44, 166, { size: 16, alpha: 0.8 });
  ['第一个动作', '第二个动作', '第三个动作'].forEach((n, i) => {
    const yy = 240 + i * 140;
    text(g11, 'copy/动作-' + i, n, 44, yy, { size: 19 });
    text(g11, 'copy/动作说明-' + i, n + '的说明', 44, yy + 38, { size: 15, alpha: 0.65 });
  });

  // ── 12 四种时刻 ─────────────────────────────────────────────
  const s12 = frame(root, '12 四种时刻', 0, 2240, 1440, 1024, solid('#121114'));
  glow(s12, 500, -200, 900, 900, '#FFA874', 0.14);
  text(s12, 'copy/眉标', '系统态', 96, 110, { size: 16, font: MONO, ls: 3, alpha: 0.8 });
  text(s12, 'copy/H1', '没数据的时候，也不慌。', 96, 146, { size: 72, font: SERIF, ls: -2, lh: 80 });
  [['空', '第一次的空白页'], ['加载', '骨架，不是转圈'], ['错误', '出错了怎么办'], ['离线', '待同步']].forEach((c, i) => {
    const x = 96 + (i % 2) * 620, y = 300 + Math.floor(i / 2) * 268;
    const g = glass(s12, 'glass/态-' + i, x, y, 604, 236, 32);
    text(g, 'copy/标题-' + i, c[0], 34, 32, { size: 19 });
    text(g, 'copy/说明-' + i, c[1], 34, 78, { size: 16, w: 420, alpha: 0.75 });
    text(g, 'copy/动作-' + i, '一个动作', 34, 172, { size: 16, color: '#FFC79E' });
  });

  // ── 13 内容后台 ─────────────────────────────────────────────
  const s13 = frame(root, '13 内容后台', 1520, 2240, 1440, 1024, solid('#121114'));
  text(s13, 'copy/眉标', '内容后台', 96, 96, { size: 16, font: MONO, ls: 3, alpha: 0.8 });
  text(s13, 'copy/H1', '上线之前，先过这三道。', 96, 132, { size: 64, font: SERIF, ls: -2, lh: 72 });
  ['模块', '平行版本', '状态'].forEach((h, i) => {
    text(s13, 'copy/表头-' + i, h, 96 + i * 300, 280, { size: 15, font: MONO, ls: 2, alpha: 0.6 });
  });
  rect(s13, 'divider/表头', 96, 306, 900, 1, solid('#FFF6EC', 0.14));
  for (let i = 0; i < 5; i++) {
    const yy = 330 + i * 84;
    text(s13, 'copy/模块-' + i, '模块名 ' + (i + 1), 96, yy, { size: 17 });
    text(s13, 'copy/版本-' + i, '3 个版本', 396, yy + 2, { size: 16, font: MONO, alpha: 0.75 });
    text(s13, 'copy/状态-' + i, i === 2 ? '灰度' : '在跑', 696, yy + 2, { size: 16, alpha: 0.75 });
    rect(s13, 'divider/行-' + i, 96, yy + 60, 900, 1, solid('#FFF6EC', 0.08));
  }
  const g13 = glass(s13, 'glass/灰度', 1060, 280, 284, 200, 28);
  text(g13, 'copy/标签', '灰度', 28, 24, { size: 15, alpha: 0.75 });
  text(g13, 'copy/值', '40%', 28, 60, { size: 44, font: MONO });
  text(g13, 'copy/脚注', '按设备桶', 28, 140, { size: 15, alpha: 0.6 });
  const g13b = glass(s13, 'glass/上线三查', 1060, 500, 284, 240, 28);
  text(g13b, 'copy/标签', '上线三查', 28, 24, { size: 15, alpha: 0.75 });
  text(g13b, 'copy/正文', '① 序列可复算\n② 锚题重叠 ≥40\n③ 回滚开关就位', 28, 62, { size: 15, w: 228, lh: 28, alpha: 0.8 });

  // 用法说明
  const note = glass(root, '说明 · 文案位', 7000, 0, 620, 420, 32);
  text(note, 'copy/标题', '怎么用这份稿', 36, 32, { size: 22, font: SANS_M });
  text(note, 'copy/正文', '所有 copy/ 开头的图层都是文案位。\n直接改文字即可，字号、行高、字距已设好。\n照片层命名 bg/photo，可整层替换。\n玻璃面板已带 BACKGROUND_BLUR。', 36, 82, { size: 16, w: 548, lh: 30, alpha: 0.86 });

  figma.viewport.scrollAndZoomIntoView([root]);
  figma.closePlugin('已生成 13 屏 · 文案位已就位');
})();
"""

js = JS.replace("__B64__", json.dumps(B64))
os.makedirs(BASE, exist_ok=True)
open(OUT, "w", encoding="utf-8").write(js)

manifest = {
    "name": "回神 Resnap · 原型生成器",
    "id": "resnap-prototype-builder",
    "api": "1.0.0",
    "main": "code.js",
    "editorType": ["figma"],
}
open(f"{BASE}/manifest.json", "w", encoding="utf-8").write(json.dumps(manifest, ensure_ascii=False, indent=2))
print("code.js", len(js) // 1024, "KB")
