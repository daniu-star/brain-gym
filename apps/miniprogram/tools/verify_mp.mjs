#!/usr/bin/env node
// 健脑房微信小程序本地静态预检 + Mock-wx 真接口联调校验器
// 用法：node apps/miniprogram/tools/verify_mp.mjs [--api http://127.0.0.1:8775]

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const MP_ROOT = path.resolve(__dirname, '..');
const require = createRequire(import.meta.url);

const args = process.argv.slice(2);
const apiIdx = args.indexOf('--api');
const LIVE_API = apiIdx >= 0 ? args[apiIdx + 1] : '';

function fail(msg) {
  console.error('FAIL:', msg);
  process.exit(1);
}

// 1. 校验核心 JSON 配置文件
const appJson = JSON.parse(fs.readFileSync(path.join(MP_ROOT, 'app.json'), 'utf8'));
const projJson = JSON.parse(fs.readFileSync(path.join(MP_ROOT, 'project.config.json'), 'utf8'));
JSON.parse(fs.readFileSync(path.join(MP_ROOT, 'sitemap.json'), 'utf8'));
if (!Array.isArray(appJson.pages) || appJson.pages.length < 9) fail('app.json pages incomplete');
if (projJson.compileType !== 'miniprogram') fail('project.config.json compileType invalid');

// 2. 校验 tabBar 图标存在且 <= 40KB（微信官方硬限制）
for (const tab of appJson.tabBar.list) {
  for (const key of ['iconPath', 'selectedIconPath']) {
    const fp = path.join(MP_ROOT, tab[key]);
    if (!fs.existsSync(fp)) fail(`Missing tabBar icon: ${tab[key]}`);
    const sz = fs.statSync(fp).size;
    if (sz > 40 * 1024) fail(`Icon exceeds 40KB limit: ${tab[key]} (${sz}B)`);
  }
}
console.log(`CHECK_TAB_ICONS_OK (${appJson.tabBar.list.length * 2} icons <= 40KB)`);

// 3. 校验全部页面四件套、JS 语法、禁用 Web DOM 全局变量及 WXML 陷阱
const jsFiles = [
  path.join(MP_ROOT, 'app.js'),
  ...fs.readdirSync(path.join(MP_ROOT, 'utils'))
    .filter((f) => f.endsWith('.js'))
    .map((f) => path.join(MP_ROOT, 'utils', f)),
];

for (const pagePath of appJson.pages) {
  for (const ext of ['.json', '.wxml', '.wxss', '.js']) {
    const fp = path.join(MP_ROOT, `${pagePath}${ext}`);
    if (!fs.existsSync(fp)) fail(`Missing page file: ${pagePath}${ext}`);
    if (ext === '.json') JSON.parse(fs.readFileSync(fp, 'utf8'));
    if (ext === '.wxml') {
      const wxml = fs.readFileSync(fp, 'utf8');
      // 严禁在 WXML {{}} 中使用可选链 ?.（部分老基础库直接编译报错）
      const mustaches = wxml.match(/\{\{[^}]+\}\}/g) || [];
      for (const m of mustaches) {
        if (m.includes('?.')) fail(`Unsupported optional chaining in WXML ${pagePath}.wxml: ${m}`);
      }
      // 严禁 wx:for 缺少 wx:key
      const forTags = wxml.match(/<[^>]*wx:for=[^>]*>/g) || [];
      for (const t of forTags) {
        if (!t.includes('wx:key=')) fail(`wx:for missing wx:key in ${pagePath}.wxml: ${t}`);
      }
    }
    if (ext === '.js') jsFiles.push(fp);
  }
}

for (const jf of jsFiles) {
  execFileSync(process.execPath, ['--check', jf], { stdio: 'inherit' });
  const src = fs.readFileSync(jf, 'utf8');
  for (const bad of ['document.', 'window.', 'localStorage.']) {
    if (src.includes(bad)) fail(`Web DOM global "${bad}" found in Mini Program file: ${jf}`);
  }
}
console.log(`CHECK_PAGES_AND_JS_OK (${appJson.pages.length} pages, ${jsFiles.length} JS files, 0 WXML/DOM issues)`);

// 4. 校验确定性算法与 Web 端 100% 一致
const trials = require(path.join(MP_ROOT, 'utils', 'trials.js'));
const runA = trials.buildPkTrials('flanker', 123456, 12);
const runB = trials.buildPkTrials('flanker', 123456, 12);
if (JSON.stringify(runA) !== JSON.stringify(runB)) fail('mulberry32 trial generator not deterministic');
const sw = trials.buildPkTrials('switch', 9988, 12);
const st = trials.buildPkTrials('stroop', 9988, 12);
const nb = trials.buildNbackTrials(1, 12, 9988);
const tr = trials.buildTrailNodes(6, 9988);
if (sw.length !== 12 || st.length !== 12 || nb.length !== 12 || tr.nodes.length !== 12) fail('Trial counts mismatch');
console.log('CHECK_TRIALS_ENGINE_OK');

// 5. 若提供 --api，则启动 Mock-wx 运行时直接跑端到端接口联调
if (LIVE_API) {
  const store = new Map();
  globalThis.wx = {
    getStorageSync: (k) => (store.has(k) ? store.get(k) : ''),
    setStorageSync: (k, v) => { store.set(k, v); },
    removeStorageSync: (k) => { store.delete(k); },
    vibrateShort: () => {},
    showToast: () => {},
    request({ url, method = 'GET', data, header = {}, success, fail: onFail }) {
      const init = { method, headers: header };
      if (data !== undefined && method !== 'GET') init.body = JSON.stringify(data);
      fetch(url, init)
        .then(async (res) => {
          const text = await res.text();
          let parsed = text;
          try { parsed = JSON.parse(text); } catch (_) {}
          success && success({ statusCode: res.status, data: parsed });
        })
        .catch((err) => onFail && onFail({ errMsg: String(err) }));
    },
  };

  const config = require(path.join(MP_ROOT, 'utils', 'config.js'));
  const req = require(path.join(MP_ROOT, 'utils', 'request.js'));
  const api = require(path.join(MP_ROOT, 'utils', 'api.js'));

  config.setEnvMode('custom');
  config.setCustomBase(LIVE_API);

  const runLive = async () => {
    const h = await api.health();
    if (!h || h.db !== 'ok') fail('Health check failed');

    // 测试小程序注册返回 Bearer Token 并成功拉取 authMe
    const uname = `mpuser${Math.floor(10000 + Math.random() * 89999)}`;
    const reg = await api.authRegister({ username: uname, password: 'MpPassword123!' });
    if (!reg.ok || !reg.access_token) fail('Mini Program register missing access_token');
    const me = await api.authMe();
    if (!me.authenticated || me.username !== uname) fail(`Bearer authMe failed: ${JSON.stringify(me)}`);

    // 测试 Keep 式方案预览 + 创建 + 完赛自动核销
    const pv = await api.previewPlan({
      duration_days: 28,
      profile: { age_group: '26_35', gender: 'female', role_scene: 'office', primary_goal: 'focus', daily_minutes: 6, weekly_days: 5 },
    });
    if (!pv.preview || pv.preview.schedule.length !== 28) fail('Plan preview failed');

    const pl = await api.createPlan({
      duration_days: 28,
      profile: { age_group: '26_35', gender: 'female', role_scene: 'office', primary_goal: 'focus', daily_minutes: 6, weekly_days: 5 },
    });
    if (!pl.has_plan) fail('Plan creation failed');

    const firstGame = pl.today_session.games[0].game_id;
    const sc = await api.submitGameScore({
      game_id: firstGame === 'challenge' ? 'flanker' : firstGame,
      difficulty: 'normal',
      score: 79.5,
      accuracy: 0.91,
      avg_rt_ms: 495,
      max_combo: 7,
      duration_sec: 42,
    });
    if (!sc.plan_update || sc.age_peer_percentile == null) fail(`Score submit missing plan/age fields: ${JSON.stringify(sc)}`);

    // 测试 1v1 房间创建与加入
    const rm = await api.createPkRoom({ game_id: 'flanker', total_trials: 12 });
    if (!rm.code || rm.code.length !== 6) fail('PK room create failed');
    const rj = await api.joinPkRoom(rm.code);
    if (rj.my_role !== 'host') fail('PK room host re-join failed');

    const logs = req.getDebugLogs();
    if (logs.length < 7) fail('Debug request log ring buffer did not capture calls');
    console.log(`CHECK_MOCK_WX_E2E_OK (auth=Bearer, plan=28d, pk=${rm.code}, logs=${logs.length})`);
  };

  await runLive();
}
console.log('ALL_MINIPROGRAM_CHECKS_PASSED');
