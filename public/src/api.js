// 健脑房 v26 —— 接口层
// 安全升级：
// - 全站统一通过 X-Anon-Key 请求头传递匿名标识，彻底避免凭据泄露进 URL Query / 访问日志。
// - 支持跨设备恢复码导入（setAnonKey）与写请求 Idempotency-Key 防重复落库。
// - 首屏 api.today() 自动并发去重，避免重复拉取。

const BASE = (globalThis.__RESNAP_API__ ?? '/api').replace(/\/$/, '');
const TIMEOUT_MS = 6000;
const RETRY_DELAYS = [200];

export function localIsoDate(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

let degraded = false;
export const isDegraded = () => degraded;
export const isDemo = () => degraded;

function uuid() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

const ANON_KEY = 'resnap.anon';
export function anonKey() {
  let k = null;
  try { k = localStorage.getItem(ANON_KEY); } catch { /* 隐私模式 */ }
  if (!k) {
    k = `anon-${uuid()}`;
    try { localStorage.setItem(ANON_KEY, k); } catch { /* 忽略 */ }
  }
  return k;
}

export function setAnonKey(nextKey) {
  const clean = String(nextKey || '').trim();
  if (clean.length < 8 || clean.length > 64) return false;
  try {
    localStorage.setItem(ANON_KEY, clean);
    return true;
  } catch {
    return false;
  }
}

export function resetGuestAnonKey() {
  const fresh = `anon-${uuid()}`;
  try {
    localStorage.setItem(ANON_KEY, fresh);
  } catch { /* 忽略 */ }
  return fresh;
}

function extractApiError(rawText, status) {
  let parsedDetail = '';
  try {
    const j = JSON.parse(rawText);
    const d = j?.detail;
    if (typeof d === 'string') {
      parsedDetail = d;
    } else if (Array.isArray(d) && d.length > 0) {
      const first = d[0] || {};
      const loc = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1] || '') : '';
      const type = String(first.type || '');
      if (loc === 'email' || (loc === 'identifier' && type.includes('email'))) {
        parsedDetail = 'invalid_email';
      } else if (loc === 'username') {
        parsedDetail = 'invalid_username';
      } else if (loc === 'password' || loc === 'new_password') {
        parsedDetail = 'password_length_invalid';
      } else if (loc === 'otp_code') {
        parsedDetail = 'invalid_otp_code';
      } else if (typeof first.msg === 'string' && first.msg.trim()) {
        parsedDetail = first.msg.trim();
      } else {
        parsedDetail = 'invalid_request';
      }
    } else if (d && typeof d === 'object') {
      if (typeof d.code === 'string') parsedDetail = d.code;
      else if (typeof d.message === 'string') parsedDetail = d.message;
      else if (typeof d.detail === 'string') parsedDetail = d.detail;
      else parsedDetail = 'invalid_request';
    } else if (typeof j?.message === 'string') {
      parsedDetail = j.message;
    }
  } catch {
    parsedDetail = String(rawText || '').slice(0, 200).trim();
  }
  if (!parsedDetail || parsedDetail === '[object Object]') {
    parsedDetail = status === 422 ? 'invalid_request' : `http_${status}`;
  }
  return parsedDetail;
}

async function once(method, path, body, idemKey, extraHeaders = {}, timeoutMs = TIMEOUT_MS) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(BASE + path, {
      method,
      credentials: 'include',
      headers: {
        'content-type': 'application/json',
        'x-anon-key': anonKey(),
        ...(idemKey ? { 'idempotency-key': idemKey } : {}),
        ...extraHeaders,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl.signal,
    });
    if (!res.ok) {
      const detail = await res.text().catch(() => '');
      const parsedDetail = extractApiError(detail, res.status);
      const err = new Error(parsedDetail || `${method} ${path} → ${res.status}`);
      err.status = res.status;
      err.code = parsedDetail;
      throw err;
    }
    return res.status === 204 ? null : res.json();
  } finally {
    clearTimeout(timer);
  }
}

async function request(method, path, body, { extraHeaders = {}, timeoutMs = TIMEOUT_MS, retry = true } = {}) {
  const idemKey = method === 'GET' ? null : uuid();
  let lastErr;
  const maxTries = retry ? RETRY_DELAYS.length : 0;
  for (let i = 0; i <= maxTries; i += 1) {
    try {
      const data = await once(method, path, body, idemKey, extraHeaders, timeoutMs);
      degraded = false;
      return data;
    } catch (e) {
      lastErr = e;
      // 4xx 业务/鉴权错误绝不标记为全局服务降级
      if (e.status && e.status < 500 && e.status !== 429) {
        degraded = false;
        break;
      }
      if (i < maxTries) {
        await new Promise((r) => setTimeout(r, RETRY_DELAYS[i]));
      }
    }
  }
  if (!lastErr?.status || lastErr.status >= 500 || lastErr.status === 429) degraded = true;
  throw lastErr;
}

export const DEMO = {
  today: {
    index: 57,
    status: '发闷',
    dims: { wm: 61, ac: 54, spd: 58, flex: null, mem: null },
    week: [49, 51, 52, 55, 54, 56, 57],
    lastSessionAt: null,
    plan: { task: 'nback', minutes: 3, label: '开始今日三关挑战' },
    demo: true,
  },
};

let inflightToday = null;

export const api = {
  health: () => request('GET', '/health'),

  async today() {
    if (inflightToday) return inflightToday;
    inflightToday = (async () => {
      try {
        return await request('GET', '/me/today');
      } catch {
        return { index: null, status: null, dims: null, demo: false, offline: true };
      } finally {
        inflightToday = null;
      }
    })();
    return inflightToday;
  },

  sessions: (body) => request('POST', '/sessions', { ...body, anon_key: anonKey() }),
  trials: (id, rows) => request('POST', `/sessions/${id}/trials`, { trials: rows }),
  complete: (id) => request('POST', `/sessions/${id}/complete`),
  abandon: (id) => request('POST', `/sessions/${id}/abandon`),
  result: (id) => request('GET', `/sessions/${id}/result`),
  session: (id) => request('GET', `/sessions/${id}`),
  trend: (range = 30) => request('GET', `/me/trend?range=${range}`),
  insights: () => request('GET', '/me/insights'),

  claims: () => request('GET', '/evidence/claims'),
  claimDetail: (id) => request('GET', `/evidence/claims/${encodeURIComponent(id)}`),
  abAssign: () => request('POST', '/ab/assign', { anon_key: anonKey() }),

  aiFacts: (role = 'explainer') => request('POST', '/me/ai/facts', { role, anon_key: anonKey() }),
  aiCheck: (role, sentences, {
    modelAttempted = true, byokPresent = false, requestSent = false, modelError = null, latencyMs = null,
  } = {}) =>
    request('POST', '/me/ai/check', {
      role,
      sentences,
      anon_key: anonKey(),
      model_attempted: modelAttempted,
      byok_present: byokPresent,
      request_sent: requestSent,
      model_error: modelError,
      latency_ms: latencyMs,
    }),
  aiEvents: () => request('GET', '/me/ai/events'),
  aiChat: (message, role = 'explainer') =>
    request('POST', '/me/ai/chat', { message, role, anon_key: anonKey() }),
  byokProxy: ({ endpoint, model, messages, temperature = 0.35, max_tokens = 360, apiKey }) =>
    request(
      'POST',
      '/me/ai/byok-proxy',
      { endpoint, model, messages, temperature, max_tokens },
      { extraHeaders: { 'x-user-api-key': apiKey }, timeoutMs: 26000, retry: false },
    ),

  strategy: () => request('GET', '/me/strategy'),
  strategyHistory: () => request('GET', '/me/strategy/history'),

  submitGameScore: (body) =>
    request('POST', '/games/score', { ...body, anon_key: anonKey() }),
  gamesProfile: () => request('GET', '/games/profile'),
  leaderboard: (game = 'all', includeSeeds = true) =>
    request('GET', `/leaderboard?game=${encodeURIComponent(game)}&include_seeds=${includeSeeds ? 'true' : 'false'}`),
  putNickname: (nickname) =>
    request('PUT', '/me/nickname', { nickname, anon_key: anonKey() }),

  saveChallengeRun: (body) =>
    request('POST', '/challenges/run', { ...body, anon_key: anonKey() }),
  latestChallengeRun: () => request('GET', '/challenges/latest'),

  createPkChallenge: (body) =>
    request('POST', '/pk/challenges', { ...body, anon_key: anonKey() }, { retry: false }),
  getPkChallenge: (slug) =>
    request('GET', `/pk/challenges/${encodeURIComponent(slug)}`, undefined, { retry: false }),
  acceptPkChallenge: (slug, body) =>
    request('POST', `/pk/challenges/${encodeURIComponent(slug)}/accept`, { ...body, anon_key: anonKey() }, { retry: false }),

  createPkRoom: (body) =>
    request('POST', '/pk/rooms', { ...body, anon_key: anonKey() }, { retry: false }),
  joinPkRoom: (code) =>
    request('POST', `/pk/rooms/${encodeURIComponent(code)}/join`, { anon_key: anonKey() }, { retry: false }),
  getPkRoom: (code) =>
    request('GET', `/pk/rooms/${encodeURIComponent(code)}`, undefined, { retry: false }),
  readyPkRoom: (code) =>
    request('POST', `/pk/rooms/${encodeURIComponent(code)}/ready`, { anon_key: anonKey() }, { retry: false }),
  progressPkRoom: (code, body) =>
    request('POST', `/pk/rooms/${encodeURIComponent(code)}/progress`, { ...body, anon_key: anonKey() }, { retry: false }),
  rematchPkRoom: (code) =>
    request('POST', `/pk/rooms/${encodeURIComponent(code)}/rematch`, { anon_key: anonKey() }, { retry: false }),

  profile: () => request('GET', '/me/profile'),
  putProfile: (body) =>
    request('PUT', '/me/profile', { ...body, anon_key: anonKey() }, { retry: false }),
  previewPlan: (body) =>
    request('POST', '/me/plan/preview', { ...body, anon_key: anonKey() }, { retry: false }),
  createPlan: (body) =>
    request('POST', '/me/plan', { ...body, anon_key: anonKey() }, { retry: false }),
  currentPlan: () => request('GET', '/me/plan/current'),
  checkPlanDay: (dayIndex, body) =>
    request('POST', `/me/plan/days/${dayIndex}/check`, { ...body, anon_key: anonKey() }, { retry: false }),
  adaptPlan: (body) =>
    request('POST', '/me/plan/adapt', { ...body, anon_key: anonKey() }, { retry: false }),

  share: (slug) => request('GET', `/share/${encodeURIComponent(slug)}`),
  createShare: (body) => request('POST', '/share/cards', { ...body, anon_key: anonKey() }),
  consent: () => request('POST', '/me/consent', { anon_key: anonKey() }),

  authMe: () => request('GET', '/auth/me', undefined, { retry: false }),
  checkUsername: (username) =>
    request('GET', `/auth/check-username?username=${encodeURIComponent(String(username || '').trim())}`, undefined, { retry: false }),
  sendOtp: (email, purpose = 'register') =>
    request('POST', '/auth/send-otp', { email, purpose }, { retry: false, timeoutMs: 12000 }),
  register: (body) =>
    request('POST', '/auth/register', { ...body, guest_anon_key: anonKey() }, { retry: false }),
  login: (body) =>
    request('POST', '/auth/login', { ...body, guest_anon_key: anonKey() }, { retry: false }),
  mergeGuest: (guest_anon_key, action) =>
    request('POST', '/auth/merge-guest', { guest_anon_key, action }, { retry: false }),
  resetPassword: (body) =>
    request('POST', '/auth/reset-password', body, { retry: false }),
  logout: () => request('POST', '/auth/logout', {}, { retry: false }),

  history: (game = 'all', limit = 40) =>
    request('GET', `/me/history?game=${encodeURIComponent(game)}&limit=${limit}`),
  deleteHistoryItem: (scoreId) =>
    request('DELETE', `/me/history/${encodeURIComponent(scoreId)}`, undefined, { retry: false }),
  clearHistory: () => request('POST', '/me/clear-history', {}, { retry: false }),
  deleteAccount: (body) => request('POST', '/me/delete-account', body, { retry: false }),

  me: () => request('GET', '/me'),
  settings: (patch) => request('PUT', '/me/settings', { ...patch, anon_key: anonKey() }),
  exportAll: () => request('POST', '/me/export', { anon_key: anonKey() }),
  removeMe: () => request('DELETE', '/me'),
  notify: (on) => request('PUT', `/me/notify?on=${on ? 'true' : 'false'}`),
  report: (kind = 'week') => request('GET', `/me/reports/${kind}`),
  covariates: () => request('GET', '/me/covariates'),
  putCovariate: (body) => request('POST', '/me/covariates', { ...body, anon_key: anonKey() }),
  delCovariate: (code, day) => request('DELETE', `/me/covariates/${code}?day=${day}`),
  trackEvent: (name, props = {}) =>
    request('POST', '/events', { name, props, anon_key: anonKey() }).catch(() => {}),
};

export default api;
