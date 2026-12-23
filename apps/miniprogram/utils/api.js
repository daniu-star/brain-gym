// 健脑房小程序全量业务 API 客户端（100% 复用现有 FastAPI 后端）

const { request, getAnonKey, setToken } = require('./request');

const api = {
  health: () => request('GET', '/health'),

  // 档案与成绩
  gamesProfile: () => request('GET', '/games/profile'),
  submitGameScore: (body) => request('POST', '/games/score', { ...body, anon_key: getAnonKey() }),
  leaderboard: (game = 'all', includeSeeds = true) =>
    request('GET', `/leaderboard?game=${encodeURIComponent(game)}&include_seeds=${includeSeeds ? 'true' : 'false'}`),
  putNickname: (nickname) => request('PUT', '/me/nickname', { nickname, anon_key: getAnonKey() }),

  // 个人特征画像与 Keep 式长期方案
  profile: () => request('GET', '/me/profile'),
  putProfile: (body) => request('PUT', '/me/profile', { ...body, anon_key: getAnonKey() }),
  previewPlan: (body) => request('POST', '/me/plan/preview', { ...body, anon_key: getAnonKey() }),
  createPlan: (body) => request('POST', '/me/plan', { ...body, anon_key: getAnonKey() }),
  currentPlan: () => request('GET', '/me/plan/current'),
  checkPlanDay: (dayIndex, body) =>
    request('POST', `/me/plan/days/${dayIndex}/check`, { ...body, anon_key: getAnonKey() }),
  adaptPlan: (body) => request('POST', '/me/plan/adapt', { ...body, anon_key: getAnonKey() }),

  // 情境协变量、策略复盘、洞察与 AI 问答
  putCovariate: (body) => request('POST', '/me/covariates', { ...body, anon_key: getAnonKey() }),
  delCovariate: (code, day) => request('DELETE', `/me/covariates/${code}?day=${day}`),
  strategy: () => request('GET', '/me/strategy'),
  insights: () => request('GET', '/me/insights'),
  aiChat: (message, role = 'explainer') =>
    request('POST', '/me/ai/chat', { message, role, anon_key: getAnonKey() }),

  // 1v1 实时分屏擂台
  createPkRoom: (body) => request('POST', '/pk/rooms', { ...body, anon_key: getAnonKey() }),
  joinPkRoom: (code) => request('POST', `/pk/rooms/${encodeURIComponent(code)}/join`, { anon_key: getAnonKey() }),
  getPkRoom: (code) => request('GET', `/pk/rooms/${encodeURIComponent(code)}`),
  readyPkRoom: (code) => request('POST', `/pk/rooms/${encodeURIComponent(code)}/ready`, { anon_key: getAnonKey() }),
  progressPkRoom: (code, body) =>
    request('POST', `/pk/rooms/${encodeURIComponent(code)}/progress`, { ...body, anon_key: getAnonKey() }),
  rematchPkRoom: (code) => request('POST', `/pk/rooms/${encodeURIComponent(code)}/rematch`, { anon_key: getAnonKey() }),

  // 账号体系（小程序走 Bearer Token 持久化）
  authMe: () => request('GET', '/auth/me'),
  async authLogin(body) {
    const res = await request('POST', '/auth/login', { ...body, guest_anon_key: getAnonKey() });
    if (res && res.access_token) setToken(res.access_token);
    return res;
  },
  async authRegister(body) {
    const res = await request('POST', '/auth/register', { ...body, guest_anon_key: getAnonKey() });
    if (res && res.access_token) setToken(res.access_token);
    return res;
  },
  async authLogout() {
    try { await request('POST', '/auth/logout', {}); } catch (_) {}
    setToken('');
  },
};

module.exports = api;
