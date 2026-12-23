const api = require('../../utils/api');
const { STROOP_COLORS, AI_TIERS, buildPkTrials, calcLiveScore } = require('../../utils/trials');

const GAME_NAMES = { flanker: '看箭头', switch: '切规则', stroop: '认颜色' };
const GAME_RULES = {
  flanker: '忽略两侧干扰箭头，只看最中间箭头方向',
  switch: '看顶栏提示：数奇偶（奇左偶右）或字母（元左辅右）',
  stroop: '别念字义，按墨水颜色选择按钮',
};

Page({
  data: {
    elderMode: false,
    isAi: false,
    aiTierId: 'zhuji',
    aiRealm: '筑基',
    roomCode: '',
    gameId: 'flanker',
    gameName: '看箭头',
    ruleDesc: GAME_RULES.flanker,
    totalTrials: 12,
    phase: 'waiting',
    waitingGuest: false,
    myReady: false,
    myProgress: 0,
    myPct: 0,
    myScore: '0.0',
    oppName: '对手',
    oppBadge: '等待中',
    oppScore: '0.0',
    oppCombo: 0,
    oppAccPct: 0,
    oppProgress: 0,
    oppPct: 0,
    oppFootNote: '',
    oppFlashing: false,
    countdownSec: 3,
    curTrial: {},
    feedbackCls: '',
    stroopColors: STROOP_COLORS,
    winKicker: '',
    winTitle: '',
  },

  room: null,
  myRole: 'host',
  currentSeed: null,
  trials: [],
  trialIdx: 0,
  correctCount: 0,
  combo: 0,
  maxCombo: 0,
  rtSum: 0,
  trialShownAt: 0,
  locked: false,
  aiCorrect: 0,
  aiComboMax: 0,
  aiRtSum: 0,
  pollTimer: null,
  cdTimer: null,
  aiTimer: null,
  lastOppProg: -1,

  onLoad(opts) {
    const isAi = (opts && opts.mode === 'ai') || (opts && String(opts.code || '').toUpperCase() === 'AI');
    const gameId = GAME_NAMES[opts && opts.game] ? opts.game : 'flanker';
    const aiTierId = AI_TIERS[opts && opts.tier] ? opts.tier : 'zhuji';
    const roomCode = String((opts && opts.code) || '').trim().toUpperCase();
    this.setData({
      elderMode: Boolean(getApp().globalData.elderMode),
      isAi,
      aiTierId,
      aiRealm: AI_TIERS[aiTierId].realm,
      roomCode,
      gameId,
      gameName: GAME_NAMES[gameId],
      ruleDesc: GAME_RULES[gameId],
    });
    if (isAi) {
      this._initAiRoom(gameId, aiTierId, false);
    } else if (roomCode.length >= 4) {
      this._joinLiveRoom(roomCode);
    } else {
      wx.showToast({ title: '房间码无效', icon: 'none' });
    }
  },

  onUnload() {
    this._stopAllTimers();
  },

  onShareAppMessage() {
    const code = this.data.roomCode;
    return {
      title: this.data.isAi
        ? `我在健脑房单挑${this.data.oppName}，敢来一战吗？`
        : `来健脑房 1v1 实时分屏 PK（${this.data.gameName}）！房间码 ${code}`,
      path: this.data.isAi
        ? `/pages/pk/pk?mode=ai&game=${this.data.gameId}&tier=${this.data.aiTierId}`
        : `/pages/pk/pk?code=${code}`,
    };
  },

  _stopAllTimers() {
    if (this.pollTimer) { clearInterval(this.pollTimer); this.pollTimer = null; }
    if (this.cdTimer) { clearInterval(this.cdTimer); this.cdTimer = null; }
    if (this.aiTimer) { clearTimeout(this.aiTimer); this.aiTimer = null; }
  },

  _resetLocal(seed) {
    this.currentSeed = seed;
    this.trials = buildPkTrials(this.room.game_id, seed, this.room.total_trials);
    this.trialIdx = 0;
    this.correctCount = 0;
    this.combo = 0;
    this.maxCombo = 0;
    this.rtSum = 0;
    this.locked = false;
  },

  _initAiRoom(gameId, tierId, autoStart) {
    this._stopAllTimers();
    const tier = AI_TIERS[tierId] || AI_TIERS.zhuji;
    const seed = Math.floor(10000 + Math.random() * 999980000);
    this.aiCorrect = 0;
    this.aiComboMax = 0;
    this.aiRtSum = 0;
    this.myRole = 'host';
    this.room = {
      code: 'AI',
      game_id: gameId,
      total_trials: 12,
      seed,
      status: 'waiting',
      host: { joined: true, name: '我方', ready: false, progress: 0, score: 0, combo: 0, accuracy: 0, done: false },
      guest: { joined: true, name: tier.name, ready: true, progress: 0, score: 0, combo: 0, accuracy: 0, done: false },
    };
    this._resetLocal(seed);
    this.setData({
      aiTierId: tier.id,
      aiRealm: tier.realm,
      gameId,
      gameName: GAME_NAMES[gameId],
      ruleDesc: GAME_RULES[gameId],
      phase: 'waiting',
      myReady: false,
      myProgress: 0,
      myPct: 0,
      myScore: '0.0',
      oppName: tier.name,
      oppBadge: '已就位',
      oppScore: '0.0',
      oppCombo: 0,
      oppAccPct: 0,
      oppProgress: 0,
      oppPct: 0,
      oppFootNote: tier.desc,
      waitingGuest: false,
    });
    if (autoStart) this._startAiCountdown();
  },

  switchAiTier(e) {
    if (!this.data.isAi || this.data.phase !== 'waiting') return;
    this._initAiRoom(this.data.gameId, e.currentTarget.dataset.tier, false);
  },

  _startAiCountdown() {
    if (this.cdTimer) clearInterval(this.cdTimer);
    let leftMs = 2400;
    this.room.status = 'countdown';
    this.setData({ phase: 'countdown', countdownSec: 3, oppBadge: '蓄势待发' });
    this.cdTimer = setInterval(() => {
      leftMs -= 200;
      if (leftMs <= 0) {
        clearInterval(this.cdTimer);
        this.cdTimer = null;
        this.room.status = 'playing';
        this.trialShownAt = Date.now();
        this.setData({
          phase: 'playing',
          curTrial: this.trials[0],
          oppBadge: '实时竞速',
          feedbackCls: '',
        });
        this._scheduleAiStep();
      } else {
        this.setData({ countdownSec: Math.max(1, Math.ceil(leftMs / 1000)) });
      }
    }, 200);
  },

  _scheduleAiStep() {
    if (this.aiTimer) clearTimeout(this.aiTimer);
    if (!this.room || this.room.status !== 'playing' || this.room.guest.done) return;
    const tier = AI_TIERS[this.data.aiTierId] || AI_TIERS.zhuji;
    const delay = Math.round(tier.minMs + Math.random() * (tier.maxMs - tier.minMs));
    this.aiTimer = setTimeout(() => {
      if (!this.room || this.room.status !== 'playing' || this.room.guest.done) return;
      const ok = Math.random() < tier.acc;
      this.aiRtSum += delay;
      this.room.guest.progress += 1;
      let note = '';
      if (ok) {
        this.aiCorrect += 1;
        this.room.guest.combo += 1;
        if (this.room.guest.combo > this.aiComboMax) this.aiComboMax = this.room.guest.combo;
        note = this.room.guest.combo >= 3 ? `${tier.name}连击 ×${this.room.guest.combo}！` : `${tier.name}答对第 ${this.room.guest.progress} 题`;
      } else {
        this.room.guest.combo = 0;
        note = `${tier.name}答错 1 题，快超车！`;
      }
      const avgRt = this.aiRtSum / this.room.guest.progress;
      this.room.guest.accuracy = Math.round((this.aiCorrect / this.room.guest.progress) * 1000) / 1000;
      this.room.guest.score = calcLiveScore(this.aiCorrect, this.room.guest.progress, this.room.total_trials, avgRt, this.aiComboMax);
      this.room.guest.done = this.room.guest.progress >= this.room.total_trials;
      if (this.room.guest.done) note = `${tier.name}已率先完赛！`;
      this._pulseOpp(note);

      if (this.room.guest.done && this.room.host.done) {
        this.room.status = 'finished';
        this._enterFinished();
      } else if (!this.room.guest.done) {
        this._scheduleAiStep();
      }
    }, delay);
  },

  async _joinLiveRoom(code) {
    try {
      const data = await api.joinPkRoom(code);
      this.room = data;
      this.myRole = data.my_role || 'host';
      this._resetLocal(data.seed);
      this._syncFromRoom();
      this.pollTimer = setInterval(async () => {
        try {
          const next = await api.getPkRoom(code);
          this.room = next;
          this._syncFromRoom();
        } catch (_) {}
      }, 800);
    } catch (err) {
      wx.showToast({ title: err.status === 409 ? '房间已满员' : '未找到该房间', icon: 'none' });
    }
  },

  _getSides() {
    if (!this.room) return { me: {}, opp: {} };
    return this.myRole === 'guest'
      ? { me: this.room.guest, opp: this.room.host }
      : { me: this.room.host, opp: this.room.guest };
  },

  _syncFromRoom() {
    if (!this.room) return;
    const { me, opp } = this._getSides();
    const total = this.room.total_trials || 12;
    const waitingGuest = this.myRole === 'host' && !this.room.guest.joined;
    const oppChanged = this.lastOppProg >= 0 && opp.progress !== this.lastOppProg;
    this.lastOppProg = opp.progress;

    let oppBadge = '等待准备';
    if (waitingGuest) oppBadge = '待扫码/直邀';
    else if (opp.done) oppBadge = '已完赛';
    else if (this.room.status === 'playing') oppBadge = '实时竞速';
    else if (opp.ready) oppBadge = '已准备 ✓';

    const patch = {
      gameId: this.room.game_id,
      gameName: GAME_NAMES[this.room.game_id] || this.room.game_id,
      ruleDesc: GAME_RULES[this.room.game_id] || '',
      totalTrials: total,
      waitingGuest,
      myReady: Boolean(me.ready),
      oppName: opp.name || '挑战者',
      oppBadge,
      oppScore: Number(opp.score || 0).toFixed(1),
      oppCombo: opp.combo || 0,
      oppAccPct: Math.round(Number(opp.accuracy || 0) * 100),
      oppProgress: opp.progress || 0,
      oppPct: Math.min(100, Math.round(((opp.progress || 0) / total) * 100)),
      oppFootNote: opp.done ? '对手已完成全部题目！' : (this.room.status === 'playing' ? '双方同题实时同步中' : '等待双方准备开赛'),
    };
    if (oppChanged) {
      patch.oppFlashing = true;
      setTimeout(() => this.setData({ oppFlashing: false }), 400);
    }

    if (this.currentSeed !== this.room.seed) this._resetLocal(this.room.seed);

    if (this.room.status === 'finished') {
      this.setData(patch, () => this._enterFinished());
      return;
    }
    if (this.room.status === 'countdown') {
      patch.phase = 'countdown';
      patch.countdownSec = Math.max(1, Math.ceil((this.room.countdown_ms || 1000) / 1000));
    } else if (this.room.status === 'playing' && this.data.phase !== 'playing' && this.data.phase !== 'done_wait') {
      patch.phase = 'playing';
      patch.curTrial = this.trials[this.trialIdx] || {};
      this.trialShownAt = Date.now();
    }
    this.setData(patch);
  },

  _pulseOpp(note) {
    const opp = this.room.guest;
    const total = this.room.total_trials;
    this.setData({
      oppScore: Number(opp.score || 0).toFixed(1),
      oppCombo: opp.combo || 0,
      oppAccPct: Math.round(Number(opp.accuracy || 0) * 100),
      oppProgress: opp.progress || 0,
      oppPct: Math.min(100, Math.round(((opp.progress || 0) / total) * 100)),
      oppBadge: opp.done ? '已完赛' : '实时竞速',
      oppFootNote: note,
      oppFlashing: true,
    });
    setTimeout(() => this.setData({ oppFlashing: false }), 400);
  },

  async onReady() {
    wx.vibrateShort({ type: 'light' });
    if (this.data.isAi) {
      this._startAiCountdown();
      return;
    }
    try {
      this.room = await api.readyPkRoom(this.data.roomCode);
      this._syncFromRoom();
    } catch (err) {
      wx.showToast({ title: `准备失败：${err.message}`, icon: 'none' });
    }
  },

  answerBinary(e) { this._submitAnswer(e.currentTarget.dataset.val); },
  answerStroop(e) { this._submitAnswer(Number(e.currentTarget.dataset.idx)); },

  _submitAnswer(choice) {
    if (this.data.phase !== 'playing' || this.locked) return;
    const cur = this.trials[this.trialIdx];
    if (!cur) return;
    this.locked = true;
    const rt = Math.max(80, Date.now() - this.trialShownAt);
    const ok = choice === cur.answer;
    this.rtSum += rt;
    if (ok) {
      this.correctCount += 1;
      this.combo += 1;
      if (this.combo > this.maxCombo) this.maxCombo = this.combo;
    } else {
      this.combo = 0;
    }
    wx.vibrateShort({ type: ok ? 'light' : 'medium' });

    this.trialIdx += 1;
    const total = this.room.total_trials;
    const avgRt = this.rtSum / this.trialIdx;
    const sc = calcLiveScore(this.correctCount, this.trialIdx, total, avgRt, this.maxCombo);
    const acc = Math.round((this.correctCount / this.trialIdx) * 1000) / 1000;
    const done = this.trialIdx >= total;

    this.setData({
      myProgress: this.trialIdx,
      myPct: Math.min(100, Math.round((this.trialIdx / total) * 100)),
      myScore: sc.toFixed(1),
      feedbackCls: ok ? 'stim-hit' : 'stim-miss',
    });

    if (this.data.isAi) {
      this.room.host.progress = this.trialIdx;
      this.room.host.score = sc;
      this.room.host.combo = this.combo;
      this.room.host.accuracy = acc;
      this.room.host.done = done;
    } else {
      api.progressPkRoom(this.data.roomCode, { progress: this.trialIdx, score: sc, combo: this.combo, accuracy: acc, done })
        .then((next) => { this.room = next; this._syncFromRoom(); })
        .catch(() => {});
    }

    setTimeout(() => {
      if (done) {
        if (this.data.isAi && this.room.guest.done) {
          this.room.status = 'finished';
          this._enterFinished();
        } else if (this.room.status === 'finished') {
          this._enterFinished();
        } else {
          this.setData({ phase: 'done_wait' });
        }
      } else {
        this.locked = false;
        this.trialShownAt = Date.now();
        this.setData({ curTrial: this.trials[this.trialIdx], feedbackCls: '' });
      }
    }, 100);
  },

  _enterFinished() {
    if (this.aiTimer) { clearTimeout(this.aiTimer); this.aiTimer = null; }
    const { me, opp } = this._getSides();
    const myS = Number(me.score || this.data.myScore || 0);
    const oppS = Number(opp.score || this.data.oppScore || 0);
    const delta = Math.round((myS - oppS) * 10) / 10;
    const winKicker = Math.abs(delta) <= 0.05 ? '势均力敌' : (delta > 0 ? '本局胜出' : '惜败一筹');
    const winTitle = Math.abs(delta) <= 0.05
      ? '平分秋色！'
      : (delta > 0 ? `你赢了！领先 ${Math.abs(delta).toFixed(1)} 分` : `${this.data.oppName}胜出，差 ${Math.abs(delta).toFixed(1)} 分`);
    this.setData({
      phase: 'finished',
      myScore: myS.toFixed(1),
      oppScore: oppS.toFixed(1),
      winKicker,
      winTitle,
    });
  },

  async onRematch() {
    if (this.data.isAi) {
      this._initAiRoom(this.data.gameId, this.data.aiTierId, true);
      return;
    }
    try {
      this.room = await api.rematchPkRoom(this.data.roomCode);
      this._resetLocal(this.room.seed);
      this.setData({ myProgress: 0, myPct: 0, myScore: '0.0' });
      this._syncFromRoom();
    } catch (err) {
      wx.showToast({ title: `重开失败：${err.message}`, icon: 'none' });
    }
  },

  copyRoomCode() {
    wx.setClipboardData({ data: this.data.roomCode });
  },

  goTrain() { wx.switchTab({ url: '/pages/train/train' }); },
});
