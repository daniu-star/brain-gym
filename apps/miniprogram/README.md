# 健脑房 · 原生微信小程序终端版（`apps/miniprogram`）

原生 WXML + WXSS + JS 零构建工程，**无需 `npm install` 或额外打包工具**，直接导入微信开发者工具即可运行与热重载；后端 100% 复用现有 FastAPI（支持生产 Vercel 与本机服务一键热切换）。

---

## 一、30 秒导入与运行（微信开发者工具）

1. 打开 **微信开发者工具** → 选择 **导入项目**。
2. 目录选择：`D:\健脑\apps\miniprogram`。
3. AppID 选择：
   - **纯本地体验/演示**：直接沿用 `project.config.json` 中的 `touristappid`（测试号），无需注册即可进入模拟器调试。
   - **真机预览与微信好友直邀 1v1 PK**：填入你申请的个人/测试小程序 AppID（支持微信「转发给好友」卡片直达房间）。
4. 右上角 **详情 → 本地设置**，确认勾选 **「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」**（`project.private.config.json` 已默认关闭校验）。
5. 点击编译，即可看到与移动端 PWA 一脉相承的 5 栏界面：**今日 / 计划 / 训练 / 榜单 / 我的**。

---

## 二、如何高效调试（三套联调方案）

小程序内置了 **「我的 → 终端调试与联调工具」**，无需改一行代码即可在线切环境与查日志：

| 调试场景 | 切换方式 | 适用时机 |
| :--- | :--- | :--- |
| **直连线上生产后端（默认）** | 选中 `生产 Vercel`（`https://brain-gym-nine.vercel.app/api`） | 日常 UI 微调、演示给指导老师看、无需起本地 Python |
| **本机联调新接口** | 电脑运行 `uvicorn app.main:app --host 0.0.0.0 --port 8000`（目录 `apps/api`），小程序切 `本机 127.0.0.1` | 同步修改后端 Python 接口与小程序前端时 |
| **手机真机联调本机后端** | 手机与电脑连同一 Wi-Fi，在小程序切 `局域网自定义` 填入 `http://<电脑局域网IP>:8000`，并在手机真机右上角点 `...` → **打开调试** | 验证真实触控震动、Canvas 2D 打卡海报保存相册、微信好友 1v1 转发 |

- 点 **「测速 /health」**：立即验证当前网络是否打通后端并显示延迟（ms）与数据库状态。
- 点 **「刷新日志」**：面板内置最近 20 条网络请求日志环（时间、方法、路径、HTTP 状态码、耗时与报错原文），真机不开电脑也能秒定位报错。

### 不开微信开发者工具也能跑的自动化预检
每次改完小程序代码，在仓库根目录直接跑：
```powershell
node apps/miniprogram/tools/verify_mp.mjs
```
3 秒内自动核验：
- `app.json` / `project.config.json` / `sitemap.json` 合法性
- 全部 9 个页面四件套完整性与 JS 语法（`node --check`）
- 10 枚底栏 PNG 图标均 `<= 40KB`（微信硬性上限）
- 扫描 WXML 禁用语法（禁止老基础库报错的可选链 `?.`、禁止缺少 `wx:key` 的 `wx:for`）
- 扫描 JS 禁用 Web 全局对象（禁止误写 `document.` / `window.` / `localStorage.`）
- 校验 `utils/trials.js` 与 Web 端同 `seed` 题目序列 100% 一致（支持 Web 与小程序跨端 1v1 联机！）

如需顺便连本机 FastAPI 跑全链路 Mock-`wx` 真接口 E2E：
```powershell
node apps/miniprogram/tools/verify_mp.mjs --api http://127.0.0.1:8000
```

---

## 三、常见调试避坑与修改优化清单

1. **Cookie 无法持久化导致登录态丢失（已根治）**
   - 微信小程序 `wx.request` 不自动维护浏览器 Cookie。
   - 本工程在 `utils/request.js` 统一附带 `X-Client-Platform: miniprogram`，后端 `auth.py` 识别后返回 `access_token`，小程序持久化到本地并在后续请求携带 `Authorization: Bearer <token>`（Web 端仍严格走 HttpOnly Cookie，互不影响）。
2. **`wx.navigateTo` 跳底栏页静默失效（已规范）**
   - 跳 `today / plan / train / rank / me` 必须用 `wx.switchTab`；跳 `onboarding / game / pk / strategy` 用 `wx.navigateTo`。
3. **性能优化：`setData` 最小颗粒度原则**
   - 在 `pages/game/game.js` 与 `pages/pk/pk.js` 中，题库数组 `this.trials`、遥测数组 `this.telemetryTrials`、轮询句柄全部挂在 Page 实例属性上，**不放进 `data`**；每次作答只 `setData` 变化字段（`curTrial` / `progPct` / `feedbackCls`），单次通信 `< 1 KB`，确保老款安卓机 60fps 零掉帧。
4. **Canvas 2D 兼容性与高清适配**
   - `utils/poster.js` 放弃新 API `ctx.roundRect()`，改用全基础库兼容的 `arcTo` 封装，并在绘制预期曲线时按 `pixelRatio` 缩放避免真机发虚。
   - 导出打卡海报调用 `wx.saveImageToPhotosAlbum` 时，若用户未授相册权限或处于模拟器环境，自动降级为 `wx.previewImage`（长按即可保存或发朋友圈）。
5. **定时器泄漏防护**
   - `game.js`（深呼吸计时器）与 `pk.js`（800ms 轮询、倒计时、AI 出题定时器）全部在 `onUnload()` 集中清理，防止退回训练场后后台空跑请求。
6. **正式提审上架准备（如后续发布到微信正式版）**
   - 在微信公众平台 → 开发管理 → 开发设置 → **服务器域名** 中配置已 ICP 备案的 HTTPS 域名（如修复证书后的 `https://www.jiannaofang.top` 或自定义备案域名反代到 Vercel），并将 `utils/config.js` 的 `PRESETS.prod` 切换为该备案域名。
   - 在隐私保护指引中声明「剪贴板（复制房间码/恢复码）」与「相册写入（仅用户主动点保存打卡海报时触发）」。
