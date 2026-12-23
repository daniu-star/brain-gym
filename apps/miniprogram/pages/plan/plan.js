const api = require('../../utils/api');
const { drawProjectionChart, drawCheckinPoster } = require('../../utils/poster');

const DIFF_CN = { easy: '简单', normal: '普通', hard: '困难' };

Page({
  data: {
    elderMode: false,
    loaded: false,
    hasPlan: false,
    todayIndex: 1,
    durationDays: 28,
    phaseName: '',
    planTitle: '',
    ageLabel: '',
    roleLabel: '',
    dailyMinutes: 6,
    weeklyDays: 5,
    completedDays: 0,
    habitsDone: 0,
    completionPct: 0,
    todayFocus: '',
    todaySummary: '',
    isDayDone: false,
    smartRecommended: false,
    smartReason: '',
    missedDaysCount: 0,
    adaptReason: '',
    todayGames: [],
    todayMilestone: null,
    habitTitle: '',
    habitWhen: '',
    habitAction: '',
    habitDone: false,
    targetRange: '',
    scoreGainRange: '',
    rtImproveRange: '',
    accImproveRange: '',
    honestyNote: '',
    weekList: [1, 2, 3, 4],
    activeWeek: 1,
    weekDays: [],
  },

  rawPlanData: null,

  onShow() {
    this.setData({ elderMode: Boolean(getApp().globalData.elderMode) });
    this.loadPlan();
  },

  onPullDownRefresh() {
    this.loadPlan().finally(() => wx.stopPullDownRefresh());
  },

  async loadPlan() {
    try {
      const res = await api.currentPlan();
      this.rawPlanData = res;
      if (!res || !res.has_plan) {
        this.setData({ loaded: true, hasPlan: false });
        return;
      }
      this.applyPlanData(res);
    } catch (err) {
      this.setData({ loaded: true });
      wx.showToast({ title: `加载失败：${err.message}`, icon: 'none' });
    }
  },

  applyPlanData(res) {
    const plan = res.plan || {};
    const prof = res.profile || {};
    const stats = res.stats || {};
    const today = res.today_session || {};
    const proj = plan.projection || {};
    const smart = res.smart_adapt || {};
    const doneSet = new Set(today.completed_games || []);
    const isDayDone = today.status === 'done' || today.status === 'adapted_recovery';
    const totalWeeks = Math.max(2, Math.ceil((plan.duration_days || 28) / 7));
    const weekList = Array.from({ length: totalWeeks }, (_, i) => i + 1);
    const activeWeek = Math.min(totalWeeks, Math.max(1, Math.ceil((res.today_index || 1) / 7)));

    this.setData({
      loaded: true,
      hasPlan: true,
      todayIndex: res.today_index || 1,
      durationDays: plan.duration_days || 28,
      phaseName: today.phase_name || '',
      planTitle: plan.title || '专属健脑方案',
      ageLabel: prof.age_label || '',
      roleLabel: prof.role_label || '',
      dailyMinutes: plan.daily_minutes || 6,
      weeklyDays: plan.weekly_days || 5,
      completedDays: stats.completed_days || 0,
      habitsDone: stats.habits_done || 0,
      completionPct: stats.completion_pct || 0,
      todayFocus: today.focus_label || '',
      todaySummary: `预计 ${today.est_minutes || 2} 分钟站内训练 + 1 项现实微习惯`,
      isDayDone,
      smartRecommended: Boolean(smart.recommended),
      smartReason: smart.reason || '',
      missedDaysCount: Number(res.missed_days_count || 0),
      adaptReason: today.adapt_reason || '',
      todayGames: (today.games || []).map((g) => ({
        ...g,
        diffCn: DIFF_CN[g.difficulty] || g.difficulty,
        done: doneSet.has(g.game_id) || (g.game_id === 'challenge' && isDayDone),
      })),
      todayMilestone: today.milestone || null,
      habitTitle: (today.habit && today.habit.title) || '',
      habitWhen: (today.habit && today.habit.when) || '',
      habitAction: (today.habit && today.habit.action) || '',
      habitDone: Boolean(today.offline_habit_done),
      targetRange: `${Math.round(proj.target_low || 75)}–${Math.round(proj.target_high || 85)} 分`,
      scoreGainRange: proj.score_gain_range || '+6 ~ +11 分',
      rtImproveRange: proj.rt_improve_range || '-30 ~ -75 ms',
      accImproveRange: proj.acc_improve_range || '+4% ~ +9%',
      honestyNote: proj.honesty_note || '',
      weekList,
      activeWeek,
    }, () => {
      this.renderWeekDays(activeWeek);
      this.renderChart(proj);
    });
  },

  renderWeekDays(wk) {
    const allDays = (this.rawPlanData && this.rawPlanData.days) || [];
    const list = allDays.filter((d) => d.week === wk).map((d) => {
      const done = d.status === 'done' || d.status === 'adapted_recovery';
      return {
        day_index: d.day_index,
        is_today: Boolean(d.is_today),
        dayTag: d.is_today ? '今天' : (done ? '已达标' : d.focus_label),
        gamesText: (d.games || []).map((g) => g.name).join(' + '),
        habitTitle: (d.habit && d.habit.title) || '',
        rightText: d.day_score != null ? `${Math.round(d.day_score)}分` : `${d.est_minutes || 2}分`,
      };
    });
    this.setData({ activeWeek: wk, weekDays: list });
  },

  pickWeek(e) {
    const wk = Number(e.currentTarget.dataset.week || 1);
    this.renderWeekDays(wk);
  },

  renderChart(projection) {
    const q = wx.createSelectorQuery().in(this);
    q.select('#projCanvas').fields({ node: true, size: true }).exec((res) => {
      if (!res || !res[0] || !res[0].node) return;
      const canvas = res[0].node;
      const ctx = canvas.getContext('2d');
      const dpr = wx.getWindowInfo ? wx.getWindowInfo().pixelRatio : 2;
      const w = res[0].width || 320;
      const h = res[0].height || 170;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.scale(dpr, dpr);
      drawProjectionChart(ctx, w, h, projection);
    });
  },

  async toggleHabit() {
    wx.vibrateShort({ type: 'light' });
    try {
      const next = await api.checkPlanDay(this.data.todayIndex, { offline_habit_done: !this.data.habitDone });
      this.rawPlanData = next;
      this.applyPlanData(next);
    } catch (err) {
      wx.showToast({ title: `操作失败：${err.message}`, icon: 'none' });
    }
  },

  async applySmartRecovery() {
    await this._adapt('recovery', this.data.smartReason);
  },

  async applyManualRecovery() {
    await this._adapt('recovery', '手动切换为轻量恢复课（深呼吸降噪 + 轻唤醒），保住节奏不断档');
  },

  async shiftMissed() {
    await this._adapt('shift_missed');
  },

  async _adapt(action, reason) {
    wx.vibrateShort({ type: 'light' });
    try {
      const next = await api.adaptPlan({ action, reason });
      this.rawPlanData = next;
      this.applyPlanData(next);
      wx.showToast({ title: action === 'shift_missed' ? '已无痛顺延课表 ✓' : '已切换为恢复课 ✓', icon: 'none' });
    } catch (err) {
      wx.showToast({ title: `调课失败：${err.message}`, icon: 'none' });
    }
  },

  savePoster() {
    if (!this.rawPlanData) return;
    wx.showLoading({ title: '生成打卡海报…' });
    const q = wx.createSelectorQuery().in(this);
    q.select('#posterCanvas').fields({ node: true }).exec((res) => {
      if (!res || !res[0] || !res[0].node) {
        wx.hideLoading();
        wx.showToast({ title: '画布初始化失败', icon: 'none' });
        return;
      }
      const canvas = res[0].node;
      canvas.width = 750;
      canvas.height = 1040;
      const ctx = canvas.getContext('2d');
      drawCheckinPoster(ctx, this.rawPlanData);
      wx.canvasToTempFilePath({
        canvas,
        fileType: 'png',
        success(fileRes) {
          wx.hideLoading();
          wx.saveImageToPhotosAlbum({
            filePath: fileRes.tempFilePath,
            success() {
              wx.showToast({ title: '已保存到手机相册 ✓', icon: 'success' });
            },
            fail() {
              // 权限未授或模拟器时改为预览图片（长按即可保存或发好友）
              wx.previewImage({ urls: [fileRes.tempFilePath] });
            },
          });
        },
        fail() {
          wx.hideLoading();
          wx.showToast({ title: '海报导出失败', icon: 'none' });
        },
      });
    });
  },

  goOnboarding() { wx.navigateTo({ url: '/pages/onboarding/onboarding' }); },

  startGame(e) {
    const id = e.currentTarget.dataset.id || 'flanker';
    const target = id === 'challenge' ? 'flanker' : id;
    wx.navigateTo({ url: `/pages/game/game?id=${target}` });
  },

  startMilestone() {
    const m = this.data.todayMilestone;
    if (!m) return;
    if (m.kind === 'ai_pk') {
      const tier = m.href.includes('jindan') ? 'jindan' : (m.href.includes('zhuji') ? 'zhuji' : 'lianqi');
      wx.navigateTo({ url: `/pages/pk/pk?mode=ai&game=flanker&tier=${tier}` });
    } else {
      wx.navigateTo({ url: '/pages/game/game?id=flanker' });
    }
  },
});
