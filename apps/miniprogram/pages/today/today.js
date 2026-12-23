const api = require('../../utils/api');
const { localIsoDate } = require('../../utils/request');
const { GAME_CATALOG } = require('../../utils/trials');

const CTX_DEF = [
  { id: 'sleep_ok', label: '睡够了', code: 'sleep', value: 7.5, conflict: 'sleep_low' },
  { id: 'coffee', label: '喝了咖啡', code: 'coffee', value: 1, conflict: '' },
  { id: 'overtime', label: '刚散会/加班', code: 'overtime', value: 2, conflict: '' },
  { id: 'sleep_low', label: '犯困/睡少', code: 'sleep', value: 5.5, conflict: 'sleep_ok' },
  { id: 'train', label: '有运动', code: 'train', value: 1, conflict: '' },
];

Page({
  data: {
    elderMode: false,
    hasPlan: false,
    planTodayIdx: 1,
    planTotalDays: 28,
    planPct: 0,
    planHeadline: '',
    planHabitTitle: '',
    planHabitWhen: '',
    planCta: '开始今日训练 →',
    firstGameId: 'flanker',
    habitDone: false,
    scoreDisplay: '待测',
    tierName: '未定段',
    pctDisplay: '完成任意单练定段',
    bestWindowText: '再测 1 局解锁',
    nof1Text: '打卡满 2 天解锁',
    weakestText: '完成首局生成',
    ctxTags: CTX_DEF.map((x) => ({ ...x, on: false })),
    dims: GAME_CATALOG.map((g) => ({ game_id: g.id, name: g.name, scoreText: '—', subText: g.brain })),
  },

  onShow() {
    const app = getApp();
    this.setData({ elderMode: Boolean(app.globalData.elderMode) });
    this.loadAll();
  },

  onPullDownRefresh() {
    this.loadAll().finally(() => wx.stopPullDownRefresh());
  },

  async loadAll() {
    const [profRes, insRes, planRes] = await Promise.all([
      api.gamesProfile().catch(() => null),
      api.insights().catch(() => null),
      api.currentPlan().catch(() => null),
    ]);

    const patch = {};
    if (profRes) {
      const hasScore = profRes.composite_score != null;
      patch.scoreDisplay = hasScore ? `${Math.round(profRes.composite_score)} 分` : '待测';
      patch.tierName = (profRes.tier && profRes.tier.name) || '未定段';
      patch.pctDisplay = hasScore ? `超过 ${profRes.composite_percentile || 50}% 玩家` : '完成一局即可定段';
      if (Array.isArray(profRes.dims) && profRes.dims.length) {
        patch.dims = profRes.dims.map((d) => ({
          game_id: d.game_id,
          name: d.name,
          scoreText: d.best != null ? String(Math.round(d.best)) : '—',
          subText: d.percentile != null ? `超 ${Math.round(d.percentile)}%` : d.brain,
        }));
      }
    }

    if (insRes) {
      const wins = (insRes.circadian && insRes.circadian.windows) || [];
      const bw = wins.find((w) => w.id === (insRes.circadian && insRes.circadian.best_window));
      patch.bestWindowText = bw ? `${bw.label} ${bw.range}时` : '再测 1 局解锁';
      const unlocked = (insRes.n_of_1 || []).filter((x) => x.unlocked).length;
      patch.nof1Text = unlocked ? `已解锁 ${unlocked}/4` : '打卡满 2 天解锁';
      patch.weakestText = insRes.weakest_game ? `${insRes.weakest_game.name} ${Math.round(insRes.weakest_game.current)}分` : '完成首局生成';
    }

    if (planRes && planRes.has_plan) {
      const plan = planRes.plan || {};
      const today = planRes.today_session || {};
      const stats = planRes.stats || {};
      const games = today.games || [];
      const doneSet = new Set(today.completed_games || []);
      const firstPending = games.find((g) => !doneSet.has(g.game_id)) || games[0];
      const isDone = today.status === 'done' || today.status === 'adapted_recovery';
      patch.hasPlan = true;
      patch.planTodayIdx = planRes.today_index || 1;
      patch.planTotalDays = plan.duration_days || 28;
      patch.planPct = stats.completion_pct || 0;
      patch.planHeadline = isDone
        ? `${plan.title} · 今日已达标 ✓`
        : `今日课表：${games.map((g) => g.name).join(' + ')}（约 ${today.est_minutes || 2} 分钟）`;
      patch.planHabitTitle = (today.habit && today.habit.title) || '';
      patch.planHabitWhen = (today.habit && today.habit.when) || '';
      patch.habitDone = Boolean(today.offline_habit_done);
      patch.firstGameId = (firstPending && firstPending.game_id && firstPending.game_id !== 'challenge') ? firstPending.game_id : 'flanker';
      patch.planCta = isDone ? '继续加练 →' : `开练${(firstPending && firstPending.name) || '训练'} →`;
      if (planRes.profile && planRes.profile.elder_ui) {
        getApp().setElderMode(true);
        patch.elderMode = true;
      }
    } else {
      patch.hasPlan = false;
    }

    this.setData(patch);
  },

  tapCtx(e) {
    const id = e.currentTarget.dataset.id;
    const todayIso = localIsoDate();
    const list = this.data.ctxTags.map((item) => ({ ...item }));
    const target = list.find((x) => x.id === id);
    if (!target) return;
    target.on = !target.on;
    if (target.on && target.conflict) {
      const opp = list.find((x) => x.id === target.conflict);
      if (opp) opp.on = false;
    }
    this.setData({ ctxTags: list });
    wx.vibrateShort({ type: 'light' });
    if (target.on) {
      api.putCovariate({ day: todayIso, code: target.code, value: target.value })
        .then(() => wx.showToast({ title: `已记：${target.label}`, icon: 'none' }))
        .catch(() => {});
    } else {
      api.delCovariate(target.code, todayIso).catch(() => {});
    }
  },

  async toggleHabit() {
    if (!this.data.hasPlan) return;
    const nextVal = !this.data.habitDone;
    wx.vibrateShort({ type: 'light' });
    try {
      await api.checkPlanDay(this.data.planTodayIdx, { offline_habit_done: nextVal });
      this.setData({ habitDone: nextVal });
      wx.showToast({ title: nextVal ? '实操微习惯已打卡 ✓' : '已取消打卡', icon: 'none' });
    } catch (err) {
      wx.showToast({ title: `操作失败：${err.message}`, icon: 'none' });
    }
  },

  goOnboarding() { wx.navigateTo({ url: '/pages/onboarding/onboarding' }); },
  goPlanTab() { wx.switchTab({ url: '/pages/plan/plan' }); },
  goTrainTab() { wx.switchTab({ url: '/pages/train/train' }); },
  goStrategy() { wx.navigateTo({ url: '/pages/strategy/strategy' }); },
  startTodayGame() { wx.navigateTo({ url: `/pages/game/game?id=${this.data.firstGameId}` }); },
  goGame(e) {
    const id = e.currentTarget.dataset.id || 'flanker';
    wx.navigateTo({ url: `/pages/game/game?id=${id}` });
  },
});
