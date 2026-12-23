const api = require('../../utils/api');

const TABS = [
  { id: 'all', name: '综合榜' },
  { id: 'nback', name: '记图形' },
  { id: 'flanker', name: '看箭头' },
  { id: 'switch', name: '切规则' },
  { id: 'stroop', name: '认颜色' },
  { id: 'trail', name: '连连看' },
  { id: 'breath', name: '深呼吸' },
];

Page({
  data: {
    elderMode: false,
    tabs: TABS,
    activeGame: 'all',
    loading: false,
    rows: [],
    myRow: null,
    countText: '',
  },

  onShow() {
    this.setData({ elderMode: Boolean(getApp().globalData.elderMode) });
    this.loadBoard();
  },

  onPullDownRefresh() {
    this.loadBoard().finally(() => wx.stopPullDownRefresh());
  },

  pickTab(e) {
    const id = e.currentTarget.dataset.id || 'all';
    if (id === this.data.activeGame) return;
    this.setData({ activeGame: id });
    this.loadBoard();
  },

  async loadBoard() {
    this.setData({ loading: true });
    try {
      const res = await api.leaderboard(this.data.activeGame, true);
      const myUid = res.my_user_id || '';
      const raw = res.rows || res.items || [];
      const rows = raw.slice(0, 30).map((r) => ({
        rank: r.rank,
        user_id: r.user_id,
        nickname: r.nickname || '脑力玩家',
        score: Number(r.score || 0).toFixed(1),
        percentile: Math.round(Number(r.percentile || 50)),
        tierName: (r.tier && r.tier.name) || '初醒',
        isMe: Boolean(myUid && r.user_id === myUid),
      }));
      const myRow = rows.find((r) => r.isMe) || null;
      this.setData({ rows, myRow, countText: `共 ${raw.length} 位上榜` });
    } catch (err) {
      wx.showToast({ title: `榜单加载失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ loading: false });
    }
  },
});
