// 健脑房微信小程序全局入口
const config = require('./utils/config');
const req = require('./utils/request');

App({
  globalData: {
    elderMode: false,
    profile: null,
    activePlan: null,
  },

  onLaunch() {
    this.globalData.elderMode = Boolean(wx.getStorageSync('resnap.elder') === '1');
    // 确保匿名键初始化完成
    req.getAnonKey();
    console.info('[brain-gym-mp] launched | env=', config.getEnvMode(), '| api=', config.getApiBase());
  },

  setElderMode(on) {
    const flag = Boolean(on);
    this.globalData.elderMode = flag;
    try {
      wx.setStorageSync('resnap.elder', flag ? '1' : '0');
    } catch (_) {}
  },
});
