const api = require('../../utils/api');
const { drawProjectionChart } = require('../../utils/poster');

const PAIN_BASE = [
  { id: 'afternoon_fog', label: '午后犯困发沉', on: false },
  { id: 'context_switch', label: '频繁切窗忘事', on: false },
  { id: 'screen_fatigue', label: '盯屏久了眼脑发直', on: false },
  { id: 'sleep_racing', label: '睡前脑子停不下', on: false },
  { id: 'exam_recall', label: '背诵记忆容易混', on: false },
];

Page({
  data: {
    elderMode: false,
    step: 1,
    stepPct: 25,
    previewLoading: false,
    submitting: false,
    preview: null,
    ageOpts: [
      { id: 'u18', label: '18 岁以下', sub: '学习起步' },
      { id: '18_25', label: '18–25 岁', sub: '高校备考' },
      { id: '26_35', label: '26–35 岁', sub: '高压职场' },
      { id: '36_45', label: '36–45 岁', sub: '稳态续航' },
      { id: '46_59', label: '46–59 岁', sub: '精力保鲜' },
      { id: '60p', label: '60 岁以上', sub: '舒缓乐龄' },
    ],
    genderOpts: [
      { id: 'male', label: '男' },
      { id: 'female', label: '女' },
      { id: 'prefer_not', label: '不便透露' },
    ],
    roleOpts: [
      { id: 'student', label: '在校备考 / 学习', sub: '记忆巩固与考场抗干扰' },
      { id: 'office', label: '脑力职场 / 研发运营', sub: '多任务切窗与午后去脑雾' },
      { id: 'manager', label: '管理决策 / 高频会议', sub: '散会清余韵与冷静抑制' },
      { id: 'creative', label: '自由创作 / 灵活作息', sub: '自主入流与灵感保持' },
      { id: 'senior', label: '银发保活 / 优雅乐龄', sub: '舒缓节奏均衡激活六维' },
    ],
    goalOpts: [
      { id: 'focus', label: '专注抗干扰', sub: '守住注意力带宽，少被弹窗打断' },
      { id: 'memory', label: '记忆刷新力', sub: '切窗听会不易忘，提升短时暂存' },
      { id: 'speed', label: '反应提神醒脑', sub: '打破午后脑雾，提速不冲动' },
      { id: 'calm', label: '抗压与精力续航', sub: '迷走神经降噪，稳住高压清晰度' },
      { id: 'vitality', label: '长期脑力保鲜', sub: '细水长流保持六维脑力敏锐' },
    ],
    painOpts: PAIN_BASE.map((x) => ({ ...x })),
    minOpts: [
      { val: 3, label: '3 分钟', sub: '轻练' },
      { val: 6, label: '6 分钟', sub: '标准' },
      { val: 10, label: '10 分钟', sub: '强化' },
    ],
    weekOpts: [
      { val: 3, label: '3 天/周', sub: '隔日' },
      { val: 5, label: '5 天/周', sub: '推荐' },
      { val: 7, label: '每天', sub: '强化' },
    ],
    durOpts: [
      { days: 14, label: '14 天轻体验', sub: '快速建立基线与手感' },
      { days: 28, label: '28 天标准方案（推荐）', sub: 'Keep 经典 4 周进阶周期' },
      { days: 56, label: '56 天深度巩固', sub: '长期脑力稳态养成' },
    ],
    form: {
      age_group: '26_35',
      gender: 'prefer_not',
      role_scene: 'office',
      primary_goal: 'focus',
      daily_minutes: 6,
      weekly_days: 5,
      pain_points: [],
      elder_ui: false,
      cycle_care: false,
      duration_days: 28,
    },
  },

  rawProjection: null,

  onLoad() {
    this.setData({ elderMode: Boolean(getApp().globalData.elderMode) });
    api.profile().then((res) => {
      const p = res && res.profile;
      if (p && p.configured) {
        const painSet = new Set(p.pain_points || []);
        this.setData({
          'form.age_group': p.age_group || '26_35',
          'form.gender': p.gender || 'prefer_not',
          'form.role_scene': p.role_scene || 'office',
          'form.primary_goal': p.primary_goal || 'focus',
          'form.daily_minutes': p.daily_minutes || 6,
          'form.weekly_days': p.weekly_days || 5,
          'form.pain_points': p.pain_points || [],
          'form.elder_ui': Boolean(p.elder_ui),
          'form.cycle_care': Boolean(p.cycle_care),
          painOpts: PAIN_BASE.map((x) => ({ ...x, on: painSet.has(x.id) })),
        });
      }
    }).catch(() => {});
  },

  pickAge(e) {
    const id = e.currentTarget.dataset.id;
    const patch = { 'form.age_group': id };
    if (id === '60p') {
      patch['form.role_scene'] = 'senior';
      patch['form.primary_goal'] = 'vitality';
      patch['form.elder_ui'] = true;
    } else if (id === 'u18' || id === '18_25') {
      patch['form.role_scene'] = 'student';
    }
    this.setData(patch);
  },
  pickGender(e) {
    const id = e.currentTarget.dataset.id;
    this.setData({ 'form.gender': id, 'form.cycle_care': id === 'female' ? this.data.form.cycle_care : false });
  },
  onCycleCare(e) { this.setData({ 'form.cycle_care': Boolean(e.detail.value) }); },
  pickRole(e) { this.setData({ 'form.role_scene': e.currentTarget.dataset.id }); },
  pickGoal(e) { this.setData({ 'form.primary_goal': e.currentTarget.dataset.id }); },
  pickMin(e) { this.setData({ 'form.daily_minutes': Number(e.currentTarget.dataset.val) }); },
  pickWeekDays(e) { this.setData({ 'form.weekly_days': Number(e.currentTarget.dataset.val) }); },
  pickDur(e) { this.setData({ 'form.duration_days': Number(e.currentTarget.dataset.days) }); },

  togglePain(e) {
    const id = e.currentTarget.dataset.id;
    const painOpts = this.data.painOpts.map((x) => (x.id === id ? { ...x, on: !x.on } : x));
    const pain_points = painOpts.filter((x) => x.on).map((x) => x.id);
    this.setData({ painOpts, 'form.pain_points': pain_points });
  },

  prevStep() {
    if (this.data.step <= 1) return;
    const next = this.data.step - 1;
    this.setData({ step: next, stepPct: next * 25 });
  },

  nextStep() {
    const next = Math.min(4, this.data.step + 1);
    this.setData({ step: next, stepPct: next * 25 }, () => {
      if (next === 4) this.loadPreview();
    });
  },

  _profilePayload() {
    const f = this.data.form;
    return {
      age_group: f.age_group,
      gender: f.gender,
      role_scene: f.role_scene,
      primary_goal: f.primary_goal,
      daily_minutes: f.daily_minutes,
      weekly_days: f.weekly_days,
      pain_points: f.pain_points,
      elder_ui: f.elder_ui,
      cycle_care: f.cycle_care,
    };
  },

  async loadPreview() {
    this.setData({ previewLoading: true });
    try {
      const res = await api.previewPlan({
        duration_days: this.data.form.duration_days,
        profile: this._profilePayload(),
      });
      const pv = res.preview || {};
      const proj = pv.projection || {};
      const d1 = res.first_day || {};
      this.rawProjection = proj;
      this.setData({
        previewLoading: false,
        preview: {
          title: pv.title || '',
          tagline: pv.tagline || '',
          score_gain_range: proj.score_gain_range || '',
          rt_improve_range: proj.rt_improve_range || '',
          acc_improve_range: proj.acc_improve_range || '',
          honesty_note: proj.honesty_note || '',
          day1Games: (d1.games || []).map((g) => g.name).join(' + '),
          day1Habit: d1.habit ? `${d1.habit.title} — ${d1.habit.action}` : '',
        },
      }, () => this.renderChart(proj));
    } catch (err) {
      this.setData({ previewLoading: false });
      wx.showToast({ title: `预览失败：${err.message}`, icon: 'none' });
    }
  },

  renderChart(projection) {
    const q = wx.createSelectorQuery().in(this);
    q.select('#obChart').fields({ node: true, size: true }).exec((res) => {
      if (!res || !res[0] || !res[0].node) return;
      const canvas = res[0].node;
      const ctx = canvas.getContext('2d');
      const dpr = wx.getWindowInfo ? wx.getWindowInfo().pixelRatio : 2;
      const w = res[0].width || 300;
      const h = res[0].height || 160;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.scale(dpr, dpr);
      drawProjectionChart(ctx, w, h, projection);
    });
  },

  async activatePlan() {
    if (this.data.submitting) return;
    this.setData({ submitting: true });
    try {
      await api.createPlan({
        duration_days: this.data.form.duration_days,
        profile: this._profilePayload(),
      });
      if (this.data.form.elder_ui) getApp().setElderMode(true);
      wx.showToast({ title: '专属方案已启用 ✓', icon: 'success' });
      setTimeout(() => wx.switchTab({ url: '/pages/plan/plan' }), 450);
    } catch (err) {
      wx.showToast({ title: `启用失败：${err.message}`, icon: 'none' });
    } finally {
      this.setData({ submitting: false });
    }
  },
});
