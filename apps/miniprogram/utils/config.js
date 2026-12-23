// 健脑房小程序环境配置（支持生产 Vercel / 本机 127.0.0.1 / 局域网真机调试一键切换）

const PRESETS = {
  prod: 'https://brain-gym-nine.vercel.app/api',
  local: 'http://127.0.0.1:8000',
};

const ENV_KEY = 'resnap.mp.env';
const CUSTOM_KEY = 'resnap.mp.custom_base';

function getEnvMode() {
  try {
    const v = wx.getStorageSync(ENV_KEY);
    if (v === 'local' || v === 'custom' || v === 'prod') return v;
  } catch (_) {}
  return 'prod';
}

function setEnvMode(mode) {
  if (!['prod', 'local', 'custom'].includes(mode)) return;
  try { wx.setStorageSync(ENV_KEY, mode); } catch (_) {}
}

function getCustomBase() {
  try { return String(wx.getStorageSync(CUSTOM_KEY) || '').trim(); } catch (_) { return ''; }
}

function setCustomBase(url) {
  const clean = String(url || '').trim().replace(/\/+$/, '');
  try { wx.setStorageSync(CUSTOM_KEY, clean); } catch (_) {}
  return clean;
}

function getApiBase() {
  const mode = getEnvMode();
  if (mode === 'custom') {
    const custom = getCustomBase();
    if (custom) return custom;
  }
  return PRESETS[mode] || PRESETS.prod;
}

module.exports = {
  PRESETS,
  getEnvMode,
  setEnvMode,
  getCustomBase,
  setCustomBase,
  getApiBase,
};
