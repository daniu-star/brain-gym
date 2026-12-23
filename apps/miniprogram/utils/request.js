// 健脑房小程序网络请求封装：支持 X-Anon-Key、Bearer Token、幂等键与内置调试日志环

const config = require('./config');

const ANON_KEY = 'resnap.anon';
const TOKEN_KEY = 'resnap.token';
const DEBUG_LOGS = [];
const MAX_LOGS = 20;

function genId() {
  const hex = () => Math.floor(Math.random() * 0x10000).toString(16).padStart(4, '0');
  return `${hex()}${hex()}-${hex()}-4${hex().slice(1)}-a${hex().slice(1)}-${hex()}${hex()}${hex()}`;
}

function getAnonKey() {
  let k = '';
  try { k = String(wx.getStorageSync(ANON_KEY) || '').trim(); } catch (_) {}
  if (k.length < 8) {
    k = `anon-mp-${genId().slice(0, 24)}`;
    try { wx.setStorageSync(ANON_KEY, k); } catch (_) {}
  }
  return k;
}

function setAnonKey(nextKey) {
  const clean = String(nextKey || '').trim();
  if (clean.length < 8 || clean.length > 64) return false;
  try {
    wx.setStorageSync(ANON_KEY, clean);
    return true;
  } catch (_) {
    return false;
  }
}

function resetAnonKey() {
  const fresh = `anon-mp-${genId().slice(0, 24)}`;
  try {
    wx.setStorageSync(ANON_KEY, fresh);
    wx.removeStorageSync(TOKEN_KEY);
  } catch (_) {}
  return fresh;
}

function getToken() {
  try { return String(wx.getStorageSync(TOKEN_KEY) || '').trim(); } catch (_) { return ''; }
}

function setToken(token) {
  try {
    if (token) wx.setStorageSync(TOKEN_KEY, String(token));
    else wx.removeStorageSync(TOKEN_KEY);
  } catch (_) {}
}

function localIsoDate(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function extractError(data, statusCode) {
  if (data && typeof data === 'object') {
    const d = data.detail;
    if (typeof d === 'string' && d.trim()) return d.trim();
    if (Array.isArray(d) && d.length > 0) {
      const first = d[0] || {};
      if (typeof first.msg === 'string') return first.msg;
      return 'invalid_request';
    }
    if (d && typeof d === 'object' && typeof d.message === 'string') return d.message;
    if (typeof data.message === 'string') return data.message;
  }
  if (typeof data === 'string' && data.trim()) return data.trim().slice(0, 140);
  return `http_${statusCode || 0}`;
}

function pushLog(entry) {
  DEBUG_LOGS.unshift(entry);
  if (DEBUG_LOGS.length > MAX_LOGS) DEBUG_LOGS.length = MAX_LOGS;
}

function getDebugLogs() {
  return DEBUG_LOGS.slice();
}

function request(method, path, body, opts = {}) {
  const base = config.getApiBase();
  const url = `${base}${path}`;
  const t0 = Date.now();
  const headers = {
    'content-type': 'application/json',
    'x-anon-key': getAnonKey(),
    'x-client-platform': 'miniprogram',
  };
  const token = getToken();
  if (token) headers.authorization = `Bearer ${token}`;
  if (method !== 'GET') headers['idempotency-key'] = genId();
  if (opts.extraHeaders) Object.assign(headers, opts.extraHeaders);

  return new Promise((resolve, reject) => {
    wx.request({
      url,
      method,
      data: body === undefined ? undefined : body,
      header: headers,
      timeout: opts.timeoutMs || 10000,
      success(res) {
        const ms = Date.now() - t0;
        const ok = res.statusCode >= 200 && res.statusCode < 300;
        pushLog({
          at: new Date().toTimeString().slice(0, 8),
          method,
          path,
          status: res.statusCode,
          ms,
          ok,
          err: ok ? '' : extractError(res.data, res.statusCode),
        });
        if (ok) {
          resolve(res.data);
        } else {
          const err = new Error(extractError(res.data, res.statusCode));
          err.status = res.statusCode;
          err.code = err.message;
          reject(err);
        }
      },
      fail(e) {
        const ms = Date.now() - t0;
        const msg = (e && e.errMsg) || 'network_error';
        pushLog({
          at: new Date().toTimeString().slice(0, 8),
          method,
          path,
          status: 0,
          ms,
          ok: false,
          err: msg,
        });
        const err = new Error(msg);
        err.status = 0;
        err.code = 'network_error';
        reject(err);
      },
    });
  });
}

module.exports = {
  getAnonKey,
  setAnonKey,
  resetAnonKey,
  getToken,
  setToken,
  localIsoDate,
  getDebugLogs,
  request,
};
