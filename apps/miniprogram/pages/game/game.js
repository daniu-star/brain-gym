const api = require('../../utils/api');
const {
  GAME_CATALOG,
  STROOP_COLORS,
  buildPkTrials,
  buildNbackTrials,
  buildTrailNodes,
  calcLiveScore,
} = require('../../utils/trials');

const RULES = {
  flanker: '忽略两侧干扰箭头，只按最中间箭头的方向作答。',
  switch: '看上方提示牌：看数字选奇/偶，看字母选元音/辅音。',
  stroop: '别念字的含义，只按字体的墨水颜色选择按钮。',
  nback: '记住上一个出现的图形；判断当前图形是否与上一个相同。',
  breath: '吸气 4 秒、呼气 6 秒，共 4 轮（约 40 秒）放松神经系统。',
  trail: '按 1 → A → 2 → B → 3 → C … 交替顺序依次点击所有方块。',
};

Page({
  data: {
    elderMode: false,
    gameId: 'flanker',
    gameMeta: GAME_CATALOG[1],
    ruleDesc: RULES.flanker,
    difficulty: 'normal',
    phase: 'ready',
    progressText: '0/12',
    progPct: 0,
    combo: 0,
    feedbackCls: '',
    curTrial: {},
    stroopColors: STROOP_COLORS,
    nbackHint: '',
    breathPhase: 'inhale',
    breathSec: 4,
    breathCycle: 1,
    trailNodes: [],
    trailNextLabel: '1',
    trailDoneCount: 0,
    trailTotal: 12,
    saving: false,
    resultScore: '0.0',
    resultSub: '',
    planNotice: '',
  },

  trials: [],
  trialIdx: 0,
  trialShownAt: 0,
  runStartAt: 0,
  correctCount: 0,
  comboMax: 0,
  rtSum: 0,
  locked: false,
  telemetryTrials: [],
  trailSeq: [],
  trailPos: 0,
  trailWrong: 0,
  breathTimer: null,

  onLoad(opts) {
    const id = (opts && opts.id) || 'flanker';
    const meta = GAME_CATALOG.find((g) => g.id === id) || GAME_CATALOG[1];
    this.setData({
      elderMode: Boolean(getApp().globalData.elderMode),
      gameId: meta.id,
      gameMeta: meta,
      ruleDesc: RULES[meta.id] || '',
    });
    wx.setNavigationBarTitle({ title: `${meta.name} · 健脑房` });
  },

  onUnload() {
    this._clearTimers();
  },

  _clearTimers() {
    if (this.breathTimer) { clearInterval(this.breathTimer); this.breathTimer = null; }
  },

  pickDiff(e) {
    this.setData({ difficulty: e.currentTarget.dataset.d });
  },

  startRun() {
    this._clearTimers();
    const id = this.data.gameId;
    const diff = this.data.difficulty;
    const total = diff === 'easy' ? 10 : (diff === 'hard' ? 16 : 12);
    this.trialIdx = 0;
    this.correctCount = 0;
    this.comboMax = 0;
    this.rtSum = 0;
    this.locked = false;
    this.telemetryTrials = [];
    this.runStartAt = Date.now();

    if (id === 'breath') {
      this._startBreath();
      return;
    }

    if (id === 'trail') {
      const pairs = diff === 'easy' ? 5 : (diff === 'hard' ? 7 : 6);
      const { nodes, sequence } = buildTrailNodes(pairs, Date.now());
      this.trailSeq = sequence;
      this.trailPos = 0;
      this.trailWrong = 0;
      this.trialShownAt = Date.now();
      this.setData({
        phase: 'playing',
        combo: 0,
        progPct: 0,
        progressText: `0/${sequence.length}`,
        trailNodes: nodes,
        trailNextLabel: sequence[0],
        trailDoneCount: 0,
        trailTotal: sequence.length,
      });
      return;
    }

    if (id === 'nback') {
      const nLevel = diff === 'hard' ? 2 : 1;
      this.trials = buildNbackTrials(nLevel, total, Date.now());
      this.trialIdx = nLevel; // 先看起始项提示
      const firstHint = `起始参考：${this.trials.slice(0, nLevel).map((t) => `${t.glyph}${t.label}`).join(' → ')}（现在开始判断）`;
      this.trialShownAt = Date.now();
      this.setData({
        phase: 'playing',
        combo: 0,
        progPct: 0,
        progressText: `1/${this.trials.length - nLevel}`,
        curTrial: this.trials[this.trialIdx],
        nbackHint: firstHint,
        feedbackCls: '',
      });
      return;
    }

    this.trials = buildPkTrials(id, Date.now(), total);
    this.trialShownAt = Date.now();
    this.setData({
      phase: 'playing',
      combo: 0,
      progPct: 0,
      progressText: `1/${total}`,
      curTrial: this.trials[0],
      feedbackCls: '',
    });
  },

  _startBreath() {
    let cycle = 1;
    let phase = 'inhale';
    let sec = 4;
    const totalTicks = 4 * 10;
    let elapsed = 0;
    this.setData({
      phase: 'playing',
      breathCycle: cycle,
      breathPhase: phase,
      breathSec: sec,
      progPct: 0,
      progressText: '1/4 轮',
    });
    this.breathTimer = setInterval(() => {
      elapsed += 1;
      sec -= 1;
      if (sec <= 0) {
        if (phase === 'inhale') {
          phase = 'exhale';
          sec = 6;
          wx.vibrateShort({ type: 'light' });
        } else {
          cycle += 1;
          if (cycle > 4) {
            this._clearTimers();
            this._finishRun(84, 1.0, 600, 4, []);
            return;
          }
          phase = 'inhale';
          sec = 4;
          wx.vibrateShort({ type: 'light' });
        }
      }
      this.setData({
        breathCycle: cycle,
        breathPhase: phase,
        breathSec: sec,
        progPct: Math.min(100, Math.round((elapsed / totalTicks) * 100)),
        progressText: `${cycle}/4 轮`,
      });
    }, 1000);
  },

  answerBinary(e) {
    this._handleTrialAnswer(e.currentTarget.dataset.val);
  },

  answerStroop(e) {
    this._handleTrialAnswer(Number(e.currentTarget.dataset.idx));
  },

  answerNback(e) {
    const sayMatch = Number(e.currentTarget.dataset.match) === 1;
    const cur = this.trials[this.trialIdx];
    if (!cur || this.locked) return;
    this._handleTrialAnswer(sayMatch, Boolean(cur.isMatch));
  },

  _handleTrialAnswer(choice, explicitTarget) {
    if (this.data.phase !== 'playing' || this.locked) return;
    const cur = this.trials[this.trialIdx];
    if (!cur) return;
    this.locked = true;
    const rt = Math.max(120, Date.now() - this.trialShownAt);
    const target = explicitTarget !== undefined ? explicitTarget : cur.answer;
    const ok = choice === target;
    this.rtSum += rt;
    let nextCombo = this.data.combo;
    if (ok) {
      this.correctCount += 1;
      nextCombo += 1;
      if (nextCombo > this.comboMax) this.comboMax = nextCombo;
    } else {
      nextCombo = 0;
    }
    this.telemetryTrials.push({
      hit: ok,
      correct_reject: false,
      false_alarm: !ok,
      rt_ms: rt,
      conflict: cur.conflict,
      switched: cur.switched,
    });
    wx.vibrateShort({ type: ok ? 'light' : 'medium' });

    const totalCount = this.trials.length;
    this.trialIdx += 1;
    const answered = this.telemetryTrials.length;
    const denominator = this.data.gameId === 'nback' ? (totalCount - (this.data.difficulty === 'hard' ? 2 : 1)) : totalCount;
    const done = this.trialIdx >= totalCount;

    this.setData({
      combo: nextCombo,
      feedbackCls: ok ? 'stim-hit' : 'stim-miss',
      progPct: Math.min(100, Math.round((answered / Math.max(1, denominator)) * 100)),
    });

    setTimeout(() => {
      if (done) {
        const avgRt = Math.round(this.rtSum / Math.max(1, answered));
        const acc = this.correctCount / Math.max(1, answered);
        const sc = calcLiveScore(this.correctCount, answered, denominator, avgRt, this.comboMax);
        this._finishRun(sc, acc, avgRt, this.comboMax, this.telemetryTrials);
      } else {
        this.locked = false;
        this.trialShownAt = Date.now();
        const prev = this.trials[this.trialIdx - 1];
        this.setData({
          curTrial: this.trials[this.trialIdx],
          progressText: `${answered + 1}/${denominator}`,
          feedbackCls: '',
          nbackHint: this.data.gameId === 'nback' && prev ? `上一个已藏起 · 判断是否匹配` : '',
        });
      }
    }, 110);
  },

  tapTrailNode(e) {
    if (this.data.phase !== 'playing') return;
    const label = e.currentTarget.dataset.label;
    const expected = this.trailSeq[this.trailPos];
    if (label === expected) {
      const rt = Math.max(160, Date.now() - this.trialShownAt);
      this.trialShownAt = Date.now();
      this.rtSum += rt;
      this.correctCount += 1;
      const nextCombo = this.data.combo + 1;
      if (nextCombo > this.comboMax) this.comboMax = nextCombo;
      this.telemetryTrials.push({ hit: true, rt_ms: rt });
      this.trailPos += 1;
      wx.vibrateShort({ type: 'light' });

      const nodes = this.data.trailNodes.map((n) => (n.label === label ? { ...n, done: true } : n));
      if (this.trailPos >= this.trailSeq.length) {
        const total = this.trailSeq.length + this.trailWrong;
        const avgRt = Math.round(this.rtSum / this.trailSeq.length);
        const acc = this.trailSeq.length / Math.max(1, total);
        const sc = calcLiveScore(this.trailSeq.length, total, this.trailSeq.length, avgRt, this.comboMax);
        this._finishRun(sc, acc, avgRt, this.comboMax, this.telemetryTrials);
      } else {
        this.setData({
          trailNodes: nodes,
          trailNextLabel: this.trailSeq[this.trailPos],
          trailDoneCount: this.trailPos,
          combo: nextCombo,
          progPct: Math.round((this.trailPos / this.trailSeq.length) * 100),
          progressText: `${this.trailPos}/${this.trailSeq.length}`,
        });
      }
    } else {
      this.trailWrong += 1;
      this.telemetryTrials.push({ hit: false, false_alarm: true, rt_ms: 400 });
      this.setData({ combo: 0 });
      wx.vibrateShort({ type: 'medium' });
      wx.showToast({ title: `应点「${expected}」`, icon: 'none', duration: 600 });
    }
  },

  async _finishRun(localScore, acc, avgRt, maxCombo, trials) {
    const durationSec = Math.max(5, Math.round((Date.now() - this.runStartAt) / 1000));
    this.setData({
      phase: 'done',
      saving: true,
      resultScore: Number(localScore).toFixed(1),
      resultSub: `正确率 ${Math.round(acc * 100)}% · 均时 ${avgRt}ms · 最高连击 ×${maxCombo}`,
      planNotice: '',
    });

    try {
      const res = await api.submitGameScore({
        game_id: this.data.gameId,
        difficulty: this.data.gameId === 'breath' ? 'easy' : this.data.difficulty,
        score: Number(localScore),
        accuracy: Number(acc.toFixed(3)),
        avg_rt_ms: avgRt,
        max_combo: maxCombo,
        duration_sec: durationSec,
        trials: trials.length ? trials : undefined,
      });
      const peerStr = res.age_peer_percentile != null ? ` · 同龄超越 ${Math.round(res.age_peer_percentile)}%` : '';
      const planNote = res.plan_update
        ? (res.plan_update.day_completed
          ? `已自动核销长期方案 Day ${res.plan_update.day_index}/${res.plan_update.duration_days} 今日训练 ✓`
          : `已计入长期方案 Day ${res.plan_update.day_index} 进度`)
        : '';
      this.setData({
        saving: false,
        resultScore: Number(res.score).toFixed(1),
        resultSub: `全站超 ${Math.round(res.percentile || 50)}%${peerStr} · 正确率 ${Math.round((res.accuracy || acc) * 100)}%`,
        planNotice: planNote,
      });
    } catch (_) {
      this.setData({ saving: false });
    }
  },

  goBack() { wx.navigateBack({ fail: () => wx.switchTab({ url: '/pages/train/train' }) }); },
});
