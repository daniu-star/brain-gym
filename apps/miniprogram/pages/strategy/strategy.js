const api = require('../../utils/api');

Page({
  data: {
    elderMode: false,
    profText: '',
    profCta: '',
    hasPlan: false,
    headline: '正在加载策略复盘…',
    diagnosis: '',
    indexDisplay: '—',
    cases: [],
    eatMore: [],
    question: '',
    asking: false,
    aiReply: '',
  },

  onShow() {
    this.setData({ elderMode: Boolean(getApp().globalData.elderMode) });
    this.loadStrategy();
  },

  async loadStrategy() {
    try {
      const res = await api.strategy();
      const sum = res.summary || {};
      const up = res.user_profile || {};
      const ap = res.active_plan || null;
      let profText = '当前展示通用建议，建档后按年龄与角色定制';
      let profCta = '去建档 →';
      if (up.configured) {
        profText = `已定制：${up.age_label || ''} · ${up.role_label || ''}${ap ? ` · 方案 D${ap.day_index}/${ap.duration_days}` : ''}`;
        profCta = ap ? '回课表 →' : '定方案 →';
      }
      this.setData({
        profText,
        profCta,
        hasPlan: Boolean(ap),
        headline: sum.headline || '今日轻清单',
        diagnosis: sum.diagnosis || '',
        indexDisplay: sum.index != null ? String(Math.round(sum.index)) : '—',
        cases: res.cases || [],
        eatMore: res.eat_more || [],
      });
    } catch (err) {
      wx.showToast({ title: `加载失败：${err.message}`, icon: 'none' });
    }
  },

  goPlanOrOnboard() {
    if (this.data.hasPlan) wx.switchTab({ url: '/pages/plan/plan' });
    else wx.navigateTo({ url: '/pages/onboarding/onboarding' });
  },

  onAskInput(e) { this.setData({ question: e.detail.value }); },
  quickAsk(e) {
    this.setData({ question: e.currentTarget.dataset.q }, () => this.sendAsk());
  },

  async sendAsk() {
    const q = this.data.question.trim();
    if (!q || this.data.asking) return;
    this.setData({ asking: true });
    try {
      const res = await api.aiChat(q);
      this.setData({ aiReply: res.reply || '暂无回复', question: '' });
    } catch (err) {
      wx.showToast({ title: `问答失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ asking: false });
    }
  },
});
