const api = require('../../utils/api');
const config = require('../../utils/config');
const req = require('../../utils/request');

const ENV_LABELS = { prod: '生产 Vercel', local: '本机 127.0.0.1', custom: '局域网自定义' };

Page({
  data: {
    elderMode: false,
    authenticated: false,
    displayName: '健脑房访客',
    authSub: '游客记录存本机；登录可与 Web 端同步',
    anonShort: '',
    showLogin: false,
    authBusy: false,
    username: '',
    password: '',
    profileConfigured: false,
    profileTitle: '尚未建立个人特征画像',
    ageLabel: '',
    genderLabel: '',
    goalLabel: '',
    dailyMinutes: 6,
    weeklyDays: 5,
    showDebug: false,
    envMode: 'prod',
    envLabel: '生产 Vercel',
    apiBase: '',
    customBase: '',
    pingResult: '',
    debugLogs: [],
  },

  rawProfile: null,

  onShow() {
    const envMode = config.getEnvMode();
    const k = req.getAnonKey();
    this.setData({
      elderMode: Boolean(getApp().globalData.elderMode),
      anonShort: `${k.slice(0, 12)}…${k.slice(-4)}`,
      envMode,
      envLabel: ENV_LABELS[envMode] || envMode,
      apiBase: config.getApiBase(),
      customBase: config.getCustomBase(),
      debugLogs: req.getDebugLogs(),
    });
    this.loadInfo();
  },

  async loadInfo() {
    const [authRes, profRes] = await Promise.all([
      api.authMe().catch(() => null),
      api.profile().catch(() => null),
    ]);
    const patch = { debugLogs: req.getDebugLogs() };
    if (authRes && authRes.authenticated) {
      patch.authenticated = true;
      patch.displayName = authRes.nickname || authRes.username || '正式用户';
      patch.authSub = `@${authRes.username} · 云端与 Web 端实时同步`;
    } else {
      patch.authenticated = false;
      patch.displayName = '健脑房访客';
      patch.authSub = '游客记录仅存本机，登录后全端同步';
    }
    if (profRes && profRes.profile && profRes.profile.configured) {
      const p = profRes.profile;
      this.rawProfile = p;
      patch.profileConfigured = true;
      patch.profileTitle = `${p.age_label} · ${p.role_label}`;
      patch.ageLabel = p.age_label || '';
      patch.genderLabel = p.gender_label || '';
      patch.goalLabel = p.goal_label || '';
      patch.dailyMinutes = p.daily_minutes || 6;
      patch.weeklyDays = p.weekly_days || 5;
    } else {
      patch.profileConfigured = false;
      patch.profileTitle = '尚未建立个人特征画像';
    }
    this.setData(patch);
  },

  toggleLoginForm() { this.setData({ showLogin: !this.data.showLogin }); },
  onUserIn(e) { this.setData({ username: e.detail.value.trim() }); },
  onPassIn(e) { this.setData({ password: e.detail.value }); },

  async doLogin() {
    if (this.data.authBusy) return;
    if (this.data.username.length < 3 || this.data.password.length < 6) {
      wx.showToast({ title: '请输入用户名（≥3位）和密码（≥6位）', icon: 'none' });
      return;
    }
    this.setData({ authBusy: true });
    try {
      await api.authLogin({ identifier: this.data.username, password: this.data.password, merge_guest: 'merge' });
      wx.showToast({ title: '登录成功 ✓', icon: 'success' });
      this.setData({ showLogin: false, password: '' });
      this.loadInfo();
    } catch (err) {
      wx.showToast({ title: `登录失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ authBusy: false });
    }
  },

  async doRegister() {
    if (this.data.authBusy) return;
    if (this.data.username.length < 3 || this.data.password.length < 6) {
      wx.showToast({ title: '用户名需 ≥3 位，密码 ≥6 位', icon: 'none' });
      return;
    }
    this.setData({ authBusy: true });
    try {
      await api.authRegister({ username: this.data.username, password: this.data.password });
      wx.showToast({ title: '注册并继承记录 ✓', icon: 'success' });
      this.setData({ showLogin: false, password: '' });
      this.loadInfo();
    } catch (err) {
      wx.showToast({ title: `注册失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ authBusy: false });
    }
  },

  async doLogout() {
    await api.authLogout();
    wx.showToast({ title: '已退出登录', icon: 'none' });
    this.loadInfo();
  },

  copyAnon() {
    wx.setClipboardData({ data: req.getAnonKey() });
  },

  onElderSwitch(e) {
    const on = Boolean(e.detail.value);
    getApp().setElderMode(on);
    this.setData({ elderMode: on });
    if (this.rawProfile) {
      api.putProfile({
        age_group: this.rawProfile.age_group,
        gender: this.rawProfile.gender,
        role_scene: this.rawProfile.role_scene,
        primary_goal: this.rawProfile.primary_goal,
        daily_minutes: this.rawProfile.daily_minutes,
        weekly_days: this.rawProfile.weekly_days,
        pain_points: this.rawProfile.pain_points || [],
        elder_ui: on,
        cycle_care: Boolean(this.rawProfile.cycle_care),
      }).catch(() => {});
    }
  },

  goOnboarding() { wx.navigateTo({ url: '/pages/onboarding/onboarding' }); },
  goStrategy() { wx.navigateTo({ url: '/pages/strategy/strategy' }); },
  goPlanTab() { wx.switchTab({ url: '/pages/plan/plan' }); },

  toggleDebug() {
    this.setData({ showDebug: !this.data.showDebug, debugLogs: req.getDebugLogs() });
  },

  switchEnv(e) {
    const mode = e.currentTarget.dataset.env;
    config.setEnvMode(mode);
    this.setData({
      envMode: mode,
      envLabel: ENV_LABELS[mode] || mode,
      apiBase: config.getApiBase(),
      pingResult: '',
    });
    wx.showToast({ title: `已切换至 ${ENV_LABELS[mode]}`, icon: 'none' });
  },

  onCustomIn(e) { this.setData({ customBase: e.detail.value }); },
  saveCustomBase() {
    const clean = config.setCustomBase(this.data.customBase);
    this.setData({ customBase: clean, apiBase: config.getApiBase() });
    wx.showToast({ title: '已保存自定义 API', icon: 'none' });
  },

  async pingHealth() {
    const t0 = Date.now();
    try {
      const r = await api.health();
      const ms = Date.now() - t0;
      this.setData({
        pingResult: `连通成功 (${ms}ms) · db=${r.db || 'ok'} · ver=${r.version || ''}`,
        debugLogs: req.getDebugLogs(),
      });
    } catch (err) {
      this.setData({
        pingResult: `连接失败：${err.message}（若在开发者工具请确认已勾选「不校验合法域名」）`,
        debugLogs: req.getDebugLogs(),
      });
    }
  },

  refreshLogs() { this.setData({ debugLogs: req.getDebugLogs() }); },

  resetGuest() {
    const fresh = req.resetAnonKey();
    this.setData({ anonShort: `${fresh.slice(0, 12)}…${fresh.slice(-4)}`, authenticated: false });
    wx.showToast({ title: '已切换全新游客档案', icon: 'none' });
    this.loadInfo();
  },
});
