const api = require('../../utils/api');
const { GAME_CATALOG } = require('../../utils/trials');

Page({
  data: {
    elderMode: false,
    pkGame: 'flanker',
    roomCode: '',
    creating: false,
    pkGames: [
      { id: 'flanker', name: '看箭头' },
      { id: 'switch', name: '切规则' },
      { id: 'stroop', name: '认颜色' },
    ],
    games: GAME_CATALOG,
  },

  onShow() {
    this.setData({ elderMode: Boolean(getApp().globalData.elderMode) });
  },

  pickPkGame(e) {
    wx.vibrateShort({ type: 'light' });
    this.setData({ pkGame: e.currentTarget.dataset.id });
  },

  onCodeInput(e) {
    this.setData({ roomCode: String(e.detail.value || '').toUpperCase().replace(/[^A-Z0-9]/g, '') });
  },

  async createRoom() {
    if (this.data.creating) return;
    this.setData({ creating: true });
    try {
      const res = await api.createPkRoom({ game_id: this.data.pkGame, total_trials: 12 });
      wx.navigateTo({ url: `/pages/pk/pk?code=${res.code}` });
    } catch (err) {
      wx.showToast({ title: `建房失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ creating: false });
    }
  },

  joinRoom() {
    const code = this.data.roomCode.trim();
    if (code.length < 4) {
      wx.showToast({ title: '请输入 6 位房间码', icon: 'none' });
      return;
    }
    wx.navigateTo({ url: `/pages/pk/pk?code=${code}` });
  },

  startAiPk(e) {
    wx.vibrateShort({ type: 'light' });
    const tier = e.currentTarget.dataset.tier || 'zhuji';
    wx.navigateTo({ url: `/pages/pk/pk?mode=ai&game=${this.data.pkGame}&tier=${tier}` });
  },

  goGame(e) {
    const id = e.currentTarget.dataset.id || 'flanker';
    wx.navigateTo({ url: `/pages/game/game?id=${id}` });
  },
});
