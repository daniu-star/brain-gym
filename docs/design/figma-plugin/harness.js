// 无头校验：用假的 figma API 跑一遍 code.js，抓运行时错误与节点数
const fs = require('fs');
const vm = require('vm');

let created = 0, errors = [], pages = 0;
const mk = (type) => {
  created++;
  const o = {
    type, name: '', x: 0, y: 0, width: 0, height: 0,
    fills: [], effects: [], strokes: [], strokeWeight: 1, strokeAlign: 'INSIDE',
    cornerRadius: 0, clipsContent: true, characters: '', fontSize: 16,
    fontName: null, letterSpacing: null, lineHeight: null,
    textAutoResize: 'WIDTH_AND_HEIGHT',
    resize(w, h) { o.width = w; o.height = h; return o; },
    appendChild(c) {
      if (!c || typeof c !== 'object') errors.push('appendChild 收到非对象: ' + c);
      return c;
    },
    set characters2(v) {}, 
  };
  Object.defineProperty(o, 'characters', {
    get() { return o._chars || ''; },
    set(v) {
      o._chars = v;
      o.width = (String(v).length || 1) * (o.fontSize || 16) * 0.52;
      o.height = (o.fontSize || 16) * (o.lineHeight && o.lineHeight.value ? o.lineHeight.value / (o.fontSize || 16) : 1.3);
    },
  });
  if (type === 'IMAGE') {}
  return o;
};

const figma = {
  createPage() { pages++; return mk('PAGE'); },
  createFrame() { return mk('FRAME'); },
  createRectangle() { return mk('RECTANGLE'); },
  createText() { return mk('TEXT'); },
  createEllipse() { return mk('ELLIPSE'); },
  createImage(bytes) {
    if (!bytes || !bytes.length) errors.push('createImage 收到空字节');
    return { hash: 'h' + (created++) + '-len' + (bytes ? bytes.length : 0) };
  },
  createNodeFromSvg(str) {
    if (!/^<svg/.test(str)) errors.push('createNodeFromSvg 非 svg: ' + String(str).slice(0, 40));
    return mk('SVG');
  },
  loadFontAsync(f) {
    if (!f || !f.family) errors.push('loadFontAsync 缺 family');
    if (f.family === 'Noto Serif SC' || f.family === 'Noto Sans SC' || f.family === 'IBM Plex Mono') {
      return Promise.reject(new Error('模拟缺字体'));
    }
    return Promise.resolve();
  },
  viewport: { scrollAndZoomIntoView() {} },
  closePlugin(msg) { console.log('closePlugin:', msg); },
  get currentPage() { return mk('PAGE'); },
  set currentPage(v) {},
};

const ctx = { figma, atob, console, Uint8Array, Math, JSON, String, parseInt, Promise };
const code = fs.readFileSync('code.js', 'utf8');
try {
  vm.createContext(ctx);
  vm.runInContext(code, ctx, { timeout: 20000 });
  setTimeout(() => {
    console.log('节点创建数:', created, '| 页面数:', pages, '| 错误:', errors.length);
    if (errors.length) { errors.slice(0, 8).forEach(e => console.log('  ✗', e)); process.exit(1); }
    console.log('运行时校验通过');
  }, 600);
} catch (e) {
  console.log('运行时异常:', e.message);
  process.exit(1);
}
