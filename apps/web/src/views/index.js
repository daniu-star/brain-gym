// 健脑房 v26 —— 精简屏视图注册表（已清零 110 KB+ v1–v22 废弃静态导入）

import todayView from './today.js?v=40';
import evidenceView from './evidence.js?v=40';
import trendView from './trend.js?v=35';
import aiView from './ai.js';
import trainView from './train.js?v=39';
import rankView from './rank.js';
import challengeView from './challenge.js?v=37';
import pkRoomView from './pk-room.js?v=39';
import onboardingView from './onboarding.js?v=39';
import planView from './plan.js?v=40';
import meView from './me.js?v=39';
import settleView from './settle.js';
import {
  createNbackChamberView,
  createFlankerChamberView,
  createSwitchChamberView,
} from './focus-tasks.js?v=34';
import {
  createBreathView,
  createStroopView,
  createTrailView,
} from './micro-games.js?v=34';

const cover = todayView;
const landing = todayView;
const mobile = todayView;
const trend = trendView;
const evidence = evidenceView;
const ai = aiView;
const train = trainView;
const rank = rankView;
const challenge = challengeView;
const pkRoom = pkRoomView;
const onboarding = onboardingView;
const plan = planView;
const me = meView;
const switchScreen = () => createSwitchChamberView();
const flanker = () => createFlankerChamberView();
const nback = () => createNbackChamberView({ mode: 'assess' });
const nbackTrain = () => createNbackChamberView({ mode: 'train' });
const breath = () => createBreathView();
const stroop = () => createStroopView();
const trail = () => createTrailView();
const settle = settleView;

export {
  cover, landing, trend, evidence, ai, train, rank, challenge, pkRoom, onboarding, plan, me,
  switchScreen, flanker, nback, nbackTrain, breath, stroop, trail, settle, mobile, todayView,
};
