# 04 前端审查（回神 Resnap）

快照：2026-12-14 19:30 · main.js/router.js/viewport.js 于 19:0x 已被 Lead 修改；本报告实测在快照时点复现。实测：8011 + 8000，Playwright/Chromium，视口 375/768/1024/1280/1440/1920。

## P0

**1【P0】手机端打开即死循环：/me/today 约 159 req/s**
证据｜`views/mobile.js:54` `before` 取 `get().index`（state 顶层无 index，恒 `"x|x"`），`:55` 恒真，`:58` 递归 `hooks()`。mock index=57 时实测 1s 161 次、3s 479 次；index=null 时仅 3 次不循环。真实用户测量过一次即触发。
修法｜改 `get().today?.index`，比较前 `set({today:data})`，替换后不再递归。

**2【P0】离开测量屏不停止 run：吞空格 + 20.6s 后强跳**
证据｜`views/assess.js:121` 定义 `__assessStop` 全仓 0 调用；`router.js:57` render 无清理。fast 测量中切 `#/today`：在 /today 按 Space `defaultPrevented=true`；20.6s 后 hash 被改为 `#/result/<id>`、stage 变 14-settle，后台仍 POST trials×2+complete。
修法｜路由离开调用 `stage.__*Stop()` + `api.abandon`；stop 内解绑 keydown、flush。

**3【P0】doc 布局不能滚：长页与手机底部都拿不到**
证据｜`styles/base.css:33` `body{overflow:hidden}`；`main.js:79-80` 只设 `app[data-layout=doc]`（base.css:84 overflow:visible）。实测 1440×900 landing `sh=2010/ch=900`，wheel/Space/PageDown/End 后 scrollY=0，27/43 个节点在首屏下不可达（含 ¥0/¥18、AI 解读）；375×667 `#/today` sh=846 同，底部 4 个 tab（66:438-441，top 774-800）不可见。`.vp` 未裁切（outsideVpCount=0、overflowBottom=-79）。
修法｜doc 模式放开 `html,body` 滚动（或换滚动容器），不要只改 #app。

**4【P0】窄屏直开详情页不缩放：375 宽渲染 1440×900 舞台**
证据｜`main.js:46-52` `w=.screen.offsetWidth`（设计宽 1440）、`narrow = w<=480` 判的是设计宽而非视口。375×812 直开 `#/trend/#/evidence/#/ai/#/train` 得 scale=1、vp 1440×900、`dataset.narrow=0`，只看得到左侧 26%；触发一次 resize 才变 0.85。与 `viewport.isNarrow()`（innerWidth<1100）自相矛盾。
修法｜narrow 用 `viewport.isNarrow()`，首帧前先测量或按 DESIGN_W 兜底。

**5【P0】接口全挂时页面显示设计稿假数据，无任何离线提示**
证据｜`__RESNAP_API__=127.0.0.1:8999` 实测：`#/result/deadbeef` 显示 `NO.012/57/发闷/上次 56`；`#/evidence` 显示「4 条主动放弃…」示例条；`#/ai` 显示「余额是 57，比昨天高 1 分」；alerts=[]。三处 catch 只 warn：`evidence.js:114`、`ai.js:115`、`views/index.js` settle 空 catch。
修法｜失败渲染「离线/不可用」态并隐藏数字，或全局 offline banner。

## P1

**6【P1】动效 rAF 永不停 + 训练屏残留光标层**
证据｜`fx/index.js:322-325` `installed` 只判一次，`:46` `subs.size` 恒>0（cursor/spot/tilt/magnet 永久 add）；`:114` 加 `fx-cursor-on`。实测 /today→/train→/assess：count=4、rAF 61 帧/s、`html.fx-cursor-on=true`、body `cursor:none`，训练屏仍如此。
修法｜路由切换置 `installed=false` 并真正 teardown（监听/class/DOM），训练路由不装。

**7【P1】quiet 臂竞态：A/B 动效开关实测不生效**
证据｜`main.js` `applyExperimentArms` 异步 POST `/ab/assign` 写 `dataset.fxArm`，而 `router.start()` 同步触发 `installEffects`。mock 延迟 350ms：首屏 arm=quiet 但 count=4、spot=1；对照（先进训练屏再回 /today）才 count=3、spot=0。
修法｜arm 到达后再 install，或 install 时等待 arm。

**8【P1】/trials 失败无兜底：unhandledrejection 无人接，页面卡死**
证据｜`runtime/nback.js:66` `flush()` 不 await 且无 catch。拦截 `**/trials`→500 实测 2 条 unhandled：`POST /sessions/<id>/trials ? 500`，栈 `flush (nback.js:66)`；页面停在「第 1 段 · 11 / 48」，无提示无重试、无 /complete。src 内 0 处 `unhandledrejection`，`main.js:201` 只有 window error 且仅 console.error。
修法｜加 `onunhandledrejection`→toast；flush 失败重试并给出退出/重测入口。

**9【P1】1024×768 强制 0.85 后横向溢出不可滚，「更多」在视口外**
证据｜`main.js:64-66` MIN_SCALE=0.85。`#/trend` 实测 vp=1224×765：1024 时 scrollWidth 1224>clientWidth 1024（768 时 1224>768），wheelX/横扫 scrollX=0；trigger rect `[1221,80,31,22]` 不可见，elementFromPoint 落空；键盘 focus 后 scrollX=200 可聚焦，但 Enter/Space 都打不开（`fx/index.js:175-199` 仅 pointerover）。
修法｜不是可接受溢出：doc 布局需横向可滚（或 0.85 以下仍缩、另设字号地板），并让菜单支持键盘。

**10【P1】skip-link 破坏 hash 路由**
证据｜`index.html:19` `href="#main"`。`#/trend` 上 focus `.skip-link` 按 Enter→hash 变 `#main`→命中 `*` fallback→ `screen--02-today`（被弹到别的页；从 /assess 触发还会叠加孤儿 run）。
修法｜改 `href="#"`+焦点脚本，或 router 显式忽略 `#main`。

**11【P1】畸形 hash 卡死无兜底**
证据｜`router.js:37` `decodeURIComponent` 无 try。`location.hash='#/result/%E0'` 抛 pageerror `URI malformed`，hash 与 03-trend 屏僵持。
修法｜try/catch 后 replace 到 `/today`。

**12【P1】一次 `#/today` 加载 /me/today 请求 4 次**
证据｜`main.js:184` boot 拉一次 → `:189` 再 render → `views/today.js:25` 视图又拉，加重试。实测 #/today 41 请求、`/me/today`×4；`#/result` 的 result 接口 5 次；#/m 离线 8 次。
修法｜boot 取一次注入 store，视图优先读 store，不各自 refresh。

**13【P1】后端挂住时首屏 25.4s 白等，无骨架/超时提示**
证据｜`api.js:8-9` 8s×3 + `[200,600]`。黑洞 server 实测：25.4s 才 `ready=1`，期间 `/me/today` 7 次、`/ab/assign` 3 次，页面只有「—」。
修法｜骨架屏 + 3s 软超时提示；GET 不重试或只重试 1 次。

**14【P1】训练进度写死 /48，fast 冒烟永远走不满**
证据｜`assess.js:82`、`train-nback.js:79` 写死 `第 ${seg} 段 · ${done} / 48`；`?fast=1` 会话实测 `trials:12`，界面仍「12 / 48」。
修法｜用 session 返回的 blocks/trials 渲染。

**15【P1】训练屏建会话失败静默卡死**
证据｜`views/training.js` flanker/switch 调 `opts.onError?.()`，而 `views/index.js` 未传 onError。离线 `#/train/flanker` 停在「24 试次」设计屏，无错误、无返回入口。
修法｜统一错误态 + 重试按钮。

## P2

**16【P2】`?refstate` 语义不一致且不隔离接口**
证据｜`main.js:17`、`today.js:20`、`mobile.js:13` 用 `has()`；`trend.js:88-91` 用 `get()==='1'`。实测 `?refstate#/trend`：svgPaths=0（无示例线）但 refattr=1（不套对比度补偿）＝混合态；且 refstate 下仍打 `/me/trend`×2、`/me/covariates`×2。
修法｜统一 `has()`，refstate 下短路接口。

**17【P2】路由 title 恒为一个值**
证据｜src 内 0 处 `document.title` 赋值；`#/today #/trend #/evidence #/ai #/train #/m` 实测全为「回神 Resnap · 每天四分钟」。
修法｜onRoute 按 path 设 title。

**18【P2】dev 静态头重复且无缓存协商**
证据｜`scripts/dev.py:98` 与 `:110-114` 各发一次 Cache-Control（`_cc_sent` 从未置位）；gzip 响应实测两条 `cache-control: no-store`；无 ETag/Last-Modified，同一 12292B `main.js` 连拉 3 次全 200。
修法｜只发一次；加 ETag + 304。

**19【P2】13.4MB PNG 死资源 + 未用代码**
证据｜`apps/web/assets/bg/*.png` 12 个共 13,427,322B，全仓 0 处 `.png` 引用（实际加载 webp，`core/render.js:94`）。未用：`store.js:40 subscribe`、`main.js:89 toast`（`:208` 导出）、`api.isDegraded`、12 个 api 方法（health/me/settings/notify/share/exportAll…）、3 处 import（`views/index.js:14` isDemo、`ai.js:12` DIMS、`assess.js:9` isDemo）。首页实测 40 请求 134KB。
修法｜删 PNG 与未用导出/方法，避免被误引用。

**20【P2】BYOK 面板 key 明文、无 label**
证据｜`main.js:218-226` `box.innerHTML` 静态模板 + localStorage 明文存 key；实测 `?debug=1#/today` `.byok` 的 `<label>` 数 0、inputs 3、buttons 1。
修法｜加 label/aria-label，key 换 sessionStorage 或 WebCrypto 加密。

## 已修（Lead 19:0x，供核对）

- 长板压字：原 `#/` 1440×2010 被缩到 0.448（15px→6.7px）→ 现按宽度铺满（scale=1），不再按高度硬塞；但由此暴露 P0-3（滚不动）。
- 1024/768 缩放：原 1024 宽时 15px→10.7px（0.711）→ 现 MIN_SCALE=0.85（12.75px），768/1024 走手机画板。
- 现测 scale：375 详情页 0.85、768×1024 0.85、1024×768 0.85、1280×900 0.889、1440×900 1、1920×1080 1.2（1440 下 15px 保持 15px，1920 下 18px）。
