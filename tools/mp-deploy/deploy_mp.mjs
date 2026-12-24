#!/usr/bin/env node
// 健脑房微信小程序官方 miniprogram-ci 一键上传 / 预览二维码脚本
// 用法：
//   node tools/mp-deploy/deploy_mp.mjs --mode upload --appid wx1234... --key D:\keys\private.wx1234.key --version 1.0.0 --desc "健脑房首版"
//   node tools/mp-deploy/deploy_mp.mjs --mode preview
// 说明：如未传 --appid / --key，会自动扫描环境变量 MP_APPID / MP_KEY_PATH 及 .secrets/private.wx*.key

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import ci from 'miniprogram-ci';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const MP_DIR = path.join(REPO_ROOT, 'apps', 'miniprogram');
const SECRETS_DIR = path.join(REPO_ROOT, '.secrets');
const VERIFY_SCRIPT = path.join(MP_DIR, 'tools', 'verify_mp.mjs');
const PROJ_CFG = path.join(MP_DIR, 'project.config.json');

function argVal(name, fallback = '') {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? String(process.argv[i + 1]).trim() : fallback;
}

function showHelp() {
  console.log(`
Brain Gym WeChat Mini Program Deployer (miniprogram-ci)

Options:
  --mode upload|preview   Default: upload
  --appid wx...           Real WeChat Mini Program AppID (or env MP_APPID)
  --key <path>            Path to private.<AppID>.key (or env MP_KEY_PATH)
  --version 1.0.0         Version string for upload (default: 1.0.0)
  --desc "..."            Upload description (default: 健脑房小程序发布)
  --robot 1               CI robot index 1..30 (default: 1)
  --help                  Show this help

Auto-discovery:
  If you save private.<AppID>.key inside ${SECRETS_DIR},
  running without flags will automatically detect both AppID and key file.
`);
}

function autoDiscoverKey() {
  if (!fs.existsSync(SECRETS_DIR)) return { appid: '', keyPath: '' };
  const files = fs.readdirSync(SECRETS_DIR);
  const match = files.find((f) => /^private\.(wx[0-9a-zA-Z]+)\.key$/i.test(f));
  if (!match) return { appid: '', keyPath: '' };
  const m = match.match(/^private\.(wx[0-9a-zA-Z]+)\.key$/i);
  return { appid: m[1], keyPath: path.join(SECRETS_DIR, match) };
}

if (process.argv.includes('--help') || process.argv.includes('-h')) {
  showHelp();
  process.exit(0);
}

const mode = argVal('mode', 'upload');
const discovered = autoDiscoverKey();
const appid = argVal('appid', process.env.MP_APPID || discovered.appid);
const keyPath = argVal('key', process.env.MP_KEY_PATH || discovered.keyPath);
const version = argVal('version', '1.0.0');
const desc = argVal('desc', '健脑房小程序发布（Keep 式方案 + 实时 1v1 + AI 修仙擂台）');
const robot = Number(argVal('robot', '1')) || 1;

if (!appid || !/^wx[0-9a-zA-Z]{10,}$/.test(appid)) {
  console.error('ERROR: Missing valid WeChat AppID (must start with "wx").');
  console.error(`Place private.<AppID>.key in ${SECRETS_DIR} or pass --appid and --key.`);
  process.exit(2);
}
if (!keyPath || !fs.existsSync(keyPath)) {
  console.error(`ERROR: Private upload key file not found: ${keyPath || '(empty)'}`);
  console.error('Download it from https://mp.weixin.qq.com -> 开发管理 -> 开发设置 -> 小程序代码上传');
  process.exit(2);
}

// 1. Pre-flight static validation
console.log('[1/3] Running Mini Program pre-flight validator...');
execFileSync(process.execPath, [VERIFY_SCRIPT], { stdio: 'inherit' });

// 2. Sync real AppID into project.config.json (safe, non-secret identifier)
const cfg = JSON.parse(fs.readFileSync(PROJ_CFG, 'utf8'));
if (cfg.appid !== appid) {
  cfg.appid = appid;
  fs.writeFileSync(PROJ_CFG, `${JSON.stringify(cfg, null, 2)}\n`, 'utf8');
  console.log(`[2/3] Updated project.config.json appid -> ${appid}`);
} else {
  console.log(`[2/3] project.config.json appid already set (${appid})`);
}

// 3. Execute miniprogram-ci
const project = new ci.Project({
  appid,
  type: 'miniProgram',
  projectPath: MP_DIR,
  privateKeyPath: keyPath,
  ignores: ['node_modules/**/*', 'tools/**/*', 'README.md'],
});

const setting = {
  es6: true,
  es7: true,
  minify: true,
  minifyJS: true,
  minifyWXSS: true,
  minifyWXML: true,
  autoPrefixWXSS: true,
};

if (mode === 'preview') {
  fs.mkdirSync(SECRETS_DIR, { recursive: true });
  const qrOut = path.join(SECRETS_DIR, 'mp-preview.png');
  console.log('[3/3] Generating WeChat Mini Program preview QR code...');
  const res = await ci.preview({
    project,
    desc,
    setting,
    qrcodeFormat: 'image',
    qrcodeOutputDest: qrOut,
    robot,
    onProgressUpdate: (p) => {
      if (p && p.message) console.log(`  - ${p.message}`);
    },
  });
  console.log('PREVIEW_OK:', qrOut);
  console.log('SUBPACKAGE_INFO:', JSON.stringify(res?.subPackageInfo || []));
} else {
  console.log(`[3/3] Uploading version ${version} to WeChat MP Console...`);
  const res = await ci.upload({
    project,
    version,
    desc,
    setting,
    robot,
    onProgressUpdate: (p) => {
      if (p && p.message) console.log(`  - ${p.message}`);
    },
  });
  console.log(`UPLOAD_OK: version=${version} appid=${appid}`);
  console.log('SUBPACKAGE_INFO:', JSON.stringify(res?.subPackageInfo || []));
  console.log('Next: Open https://mp.weixin.qq.com -> 版本管理 -> set as 体验版 or submit for review.');
}
