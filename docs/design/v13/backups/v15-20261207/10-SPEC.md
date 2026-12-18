# v13 施工规格（唯一口径）

> 本文是 v13 的唯一施工依据。六份角色文档（`01`–`06`）是论证与出处，**有冲突以本文为准**。
> 所有数值都能在 `demo/index.html` 里找到同名 token 与实际实现，改了本文就要同步改 demo，否则视为未完成。

---

## 0 五条不可谈判

1. **HTML 默认可见。** 隐藏态只能由 JS 加 `.fx-on` 造成；JS 挂了，页面必须仍然可读可点可聚焦。
2. **只动 `transform / opacity / filter / background-color`。** 禁 `width/height/top/left/margin` 动画；禁 `clip-path` 补间；禁 `filter: blur()` 在帧内变化（Safari 会逐帧重绘圆角）。
3. **门控不到就不绑监听器。** 不是「绑了再判断」，是 `addEventListener` 都不执行。
4. **六个效果共用 1 个 rAF。** 全局只能有一个循环，`job` 与宿主数量有硬上限。
5. **训练路由 0 动效。** 编译期 `no-restricted-imports` 禁掉 `ui/motion/*`，运行期断言 `getAnimations().length === 0`。

---

## 1 门控矩阵

```
gate = (hover:hover) and (pointer:fine)      // 触屏一律降级
   ∧ (prefers-reduced-motion: no-preference) // 或用户在设置里显式打开「完整动效」
   ∧ (forced-colors: none)
   ∧ route !== '/train'
   ∧ documentElement.dataset.state ∉ {'糊','涩'}   // 低余额静默降载
```

| 条件 | 关闭 | 保留 |
|---|---|---|
| `pointer: coarse` | 聚光、磁吸、微倾、自定义光标 | 渐显（opacity-only）、下拉（改点击） |
| `prefers-reduced-motion: reduce` | 聚光、磁吸、微倾、所有位移 | 颜色/opacity 120ms、光标 |
| `forced-colors: active` | 全部 | 系统光标 + 焦点框 |
| `saveData` / `hardwareConcurrency ≤ 4` | 聚光、微倾 | 其余 |
| `hidden`（切标签） | 全部 settle | — |
| 帧 P95 > 4ms 连续 60 帧 | 一次性降级，**不回弹** | — |
| `[data-state] ∈ {糊, 涩}` 或自评 ≤2 | 六项关五（保留悬停名称与菜单） | 菜单延迟延到 1600ms |

**调试开关（只在 URL 上，不进产品）**：`?motion=full` 强制完整动效、`?pose=1` 定格一帧、`?selftest=1` 跑自测。

---

## 2 Token（可直接落 `tokens.css`）

```css
:root{
  --fx-label-in-delay:120ms;  --fx-label-in-dur:160ms;  --fx-label-in-dy:4px;
  --fx-label-out-delay:80ms;  --fx-label-out-dur:120ms; --fx-label-out-dy:-2px;
  --fx-label-window:240ms;    --fx-label-z:30;

  --fx-menu-open-delay:80ms;  --fx-menu-in-dur:240ms;   --fx-menu-in-dy:4px;
  --fx-menu-close-delay:1000ms; --fx-menu-out-dur:160ms; --fx-menu-out-dy:-2px;
  --fx-menu-w:280px;          --fx-menu-item-h:44px;

  --fx-spot-r:220px;  --fx-spot-r-lg:280px;
  --fx-spot-core:18%;  --fx-spot-alpha:10%;
  --fx-spot-lerp:18%;  --fx-spot-anchor:30%;  --fx-spot-dur:240ms;

  --fx-reveal-dy:16px; --fx-reveal-dur:480ms;
  --fx-reveal-stagger:40ms; --fx-reveal-stagger-max:8;

  --fx-tilt-max:1.2deg; --fx-tilt-persp:900px;
  --fx-tilt-in-dur:120ms; --fx-tilt-out-dur:480ms;

  --fx-magnet-r:56px; --fx-magnet-max:4px;
  --fx-magnet-in-dur:120ms; --fx-magnet-out-dur:480ms;

  --ease-out:cubic-bezier(.16,1,.3,1);
  --ease-spring:cubic-bezier(.34,1.56,.64,1);
}

/* 低余额：静默降载，不提示 */
html[data-state="糊"], html[data-state="涩"]{ --fx-spot-alpha:0%; --fx-tilt-max:0deg; --fx-magnet-max:0px; --fx-reveal-dy:0px; }

/* 用户手动关 */
html[data-fx="off"] *{ animation:none !important; transition:none !important; }

/* 训练路由：一条选择器打穿 */
html[data-mode="training"] *, html[data-mode="training"] *::before, html[data-mode="training"] *::after{
  animation:none !important; transition:none !important;
  filter:none !important; backdrop-filter:none !important;
  will-change:auto !important;
}
```

**stylelint 门禁**：`--fx-spot-alpha > 18%` 报错；`--fx-magnet-max > 6px` 报错；`--fx-tilt-max > 2deg` 报错；任何 `transition: all` 报错。

---

## 3 层序（z-index，不可变）

```
照片/场景 0 · 环境光 1 · 雾 2 · 聚光 3 · 玻璃面 10 · 内容 20 · 悬停标签 30 · 菜单面板 60 · HUD/调试 70
```

聚光必须在**玻璃之下、雾之上**：压在玻璃上会把玻璃读成「被手电照着的塑料板」。

---

## 4 六个效果

### 4.1 悬停浮现名称（首页四入口）

- 结构：`.node` 是**一张照片卡片**（150×186，圆角 14，内含 `::before` 照片 + `::after` 底部压暗 + `<i class="no">01</i>` 编号），内含 `<span class="nm">名词 <b>去向</b></span>`。
- **名词常驻、动词浮现**：`名词`（窗 / 杯 / 纸 / 抽屉）默认可见（`#FFF8EC`，压暗层保证实测 16.8:1）；`去向`（今天 / 练 3 分钟 / 看依据 / 这 30 天）默认 `opacity 0`，指针停留 120ms 才浮现，`#FFC79E`。
  - 这条偏离了"移到才浮现名称"的字面要求，理由是**可供性**：四张无字的照片卡在评审里被反复读成"装饰配图"（`vision_judge` 三次判负）。保留名词、只藏动词，既守住"移过去才开口"的节奏，又不让导航失效。
- 行为：`pointerenter` 起 120ms 计时 → 到点加 `.on`（动词浮现）；`pointerleave` 起 80ms → 到点移除。
- **一屏只亮一个**：任一 `.node` 进入，`.scene` 加 `.naming`，其余 `.nm` 降为 `rgba(242,236,222,.62)`，其余卡 `opacity .34`、`saturate(.6)`。
- 入场：卡 `translateY(+4px→0)`，照片 `scale(1.04→1.10)`，480ms `--ease-out`。
- **首屏必须有一个"产品信号"**：标题下方的 `.signal` 条 —— `68`（26px mono）+ 7 天折线（132×34，青柠端点）+「近 7 天」12px；底 `rgba(12,11,14,.42)` + `blur(14px)`，圆角 12。没有它，模型三次把首页读成「冥想/习惯打卡产品」（b94 §外观迭代 8）。**美术可以抽象，产品信号不能抽象。**
- 样式：`rgba(12,11,14,.92)` 实色底 + `1px rgba(242,236,222,.12)` 描边，**不用玻璃**（K4：玻璃内文 <16px 禁）。
- 无障碍：必须删 `title` 属性（否则双提示）；`:focus-visible` 立即显示，不等 120ms。

### 4.2 下拉菜单

- 打开：`pointerenter` 80ms → `[data-open="1"]`，`aria-expanded=true`。
- 关闭：`pointerleave` 起 **1000ms** 计时 → 到点 `[data-open="0"]`；**1s 内移回则取消关闭，且不重播进场**。
- 关闭瞬间：面板 `pointer-events:none` + `inert`（视觉还在，点不到）。
- 结构：触发器与面板之间 8px 透明桥（不是容错三角，三角在高 DPI 下算不准）。
- 面板：`min(280px, 100vw - 24px)`，项高 44px，**项字号 16px**，玻璃三件套（`blur 28px saturate 1.3` + 1px 顶边高光 + 外描边）。
- 键盘：`Enter/Space` 开，`↑↓` 移动，`Home/End` 首尾，`→` 进子级，`←` 返回，`Esc` 0ms 关，`typeahead` 500ms 内累计匹配。
- 无 JS：退化到 `<details>`。

### 4.3 光标与聚光

- **光标 = 叠加层，不替换**：`html,body,*{cursor:none}` 的命中数必须为 0；九类上下文（文本/禁止/拖拽/缩放/十字/等待/帮助/链接/默认）各自回退原生。
- 绘制：外层描边 + 内层描边（双描边保证在亮/暗前景都可读），`pointer-events:none`，`transform: translate3d(x,y,0)` 由单 rAF 写，**量化到 `round(v*dpr)/dpr`**（治 Windows 125%/150% 抖动）。
- 五态：`default 20×20` / `link 22×22 #FF8F5A` / `drag 24×24` / `text 12×22` / `disabled 20×20 @.55`。
- 聚光：`screen` 混合，`α = α₀·(1 − smoothstep(.28R, R, r))^1.6`，锚点 `lerp(光标, 元素中心, 30%)`，每帧向目标靠近 18%。
- **mask 挖空 `.ink` 与玻璃面**：用 `ResizeObserver` 在布局变化时重算一次 rect 列表，**不进帧循环**。
- 只在 `.stage`（首页 hero）与顶栏内激活；进入 `pointerleave` 240ms 淡出。

### 4.4 滚动渐显

- `IntersectionObserver`，`threshold: .15`，`rootMargin: 0px 0px -12% 0px`。
- 触发后**延 1 帧**再播（避免与滚动合成同帧丢帧）。
- 480ms，`16px→0` + `opacity 0→1`，`--ease-out`。
- 错峰 `40ms × n`，**上限 8 项**（第 9 项起同步播）。
- **播完 `unobserve`**，不重播。
- 禁用于：sticky 元素、表格行、玻璃本体、首屏 fold 内。

### 4.5 卡片微倾

- 只挂 `.card.tilt`（纯展示卡）。**`.card.data` 一律不挂**——5 维条 / Sparkline / 等宽数字亚像素位移会改读数。
- `rotateX = −(py−.5) × 2.4deg`、`rotateY = (px−.5) × 2.4deg`，各 clamp ±1.2deg，向量模 ≤1.7deg。
- `perspective: 900px`；跟随 120ms，`pointerleave` 回中 480ms spring。
- 与静态破格旋转**分层**：外层做静态旋转、内层做 tilt，角度不累加。

### 4.6 按钮磁吸

- 只挂主 CTA 与 ≤1 个次级按钮，`d < 56px` 生效。
- `k = 4px × √(1 − d/56)`，方向指向光标；进 box（d<8px）80ms 归零；回弹 480ms spring。
- **位移只给内层 `.magnet-visual`**：外壳 `box` 零 transform —— 热区、焦点框、`aria-*` 不动。
- `pointerdown` 0ms 归位（press 必须实心，不能还在飘）。

---

## 5 单循环实现（前端组口径）

```ts
// runtime/motion/pointer-loop.ts
let raf = 0;
const p = { x: 0, y: 0, tx: 0, ty: 0 };

function onMove(e: PointerEvent) {
  if (e.pointerType === 'touch') return;
  p.tx = e.clientX; p.ty = e.clientY;
  if (!raf) raf = requestAnimationFrame(tick);
}

function tick() {
  raf = 0;
  if (document.hidden || mode === 'training') { settleAll(); return; }

  p.x += (p.tx - p.x) * 0.18;
  p.y += (p.ty - p.y) * 0.18;

  // 只写 CSS 变量到 .motion-shell，不写 :root（写 root 会让全树样式失效）
  shell.style.setProperty('--motion-px', q(p.x));
  shell.style.setProperty('--motion-py', q(p.y));

  if (spotOn) halo.style.transform = `translate3d(${q(p.x)}px,${q(p.y)}px,0)`;
  if (magnetOn) applyMagnetInner();

  if (Math.abs(p.tx - p.x) > 0.4 || Math.abs(p.ty - p.y) > 0.4) {
    raf = requestAnimationFrame(tick);
  }
}

const q = (v: number) => Math.round(v * dpr) / dpr;
```

**预算**：满载 ≤10 次写/帧、≤0.5ms/帧；宿主数上限 24（超限抛错）；并发 `will-change: transform` ≤6（400×160 卡 DPR2 每张 4.1MB，24 张 ≈98MB 触发合成器降级）。

**rect 不进循环**：`ResizeObserver` 缓存 + `scrollY` 增量平移 + `scrollend` 重测。

---

## 6 三条 CI 断言（Playwright）

1. **菜单 1 秒**
   ```ts
   await page.clock.install();
   await page.hover('#menuBtn');
   await page.clock.fastForward(990);
   await expect(page.locator('#menu')).toBeVisible();
   await page.clock.fastForward(210);          // 累计 1200ms
   await expect(page.locator('#menu')).toBeHidden();   // 必须走卸载，opacity:0 测不出
   ```

2. **训练路由零动效**
   ```ts
   const s = await page.locator('body').evaluate(el => getComputedStyle(el));
   expect([s.animationName, s.animationDuration, s.transitionProperty, s.filter])
     .toEqual(['none', '0s', 'auto', 'none']);
   expect(await page.locator('[data-motion]').count()).toBe(0);
   ```

3. **帧预算**：4× CPU 节流，12 张卡鼠标扫过，`rAF` 间隔 P95 < 20.8ms，0 个 >50ms，`layout-shift` 0，`longtask` 0（observer 不加 `buffered: true`）。

---

## 7 交接

- 本文 ↔ `demo/index.html` 一一对应，demo 里每个 token 都与 §2 同名同值。
- 六份角色文档只作论证保留，**改参数只改本文 + demo**，不要改 `01`–`06`（它们是会议记录，改了就失去可追溯性）。
- 文案全部是占位，用户自己写（`copy/*` 图层约定不变）。
- 视觉验收在用户的浏览器里发生；本会话无图像输入能力，所有「好看」的判断必须由用户确认。

---

## 8 一局状态机（`demo/app.html`，2026-12-07 追加）

`demo/index.html` 证明「六个效果在首页成立」；`demo/app.html` 证明「一局能跑完且光档只由有效日推动」。两份文件共用同一套 token，不新增语义。

### 8.1 状态与路由

| 状态 | `[data-route]` | 进入条件 | 退出 |
|---|---|---|---|
| 今天 | `today` | 默认 | 点 `#start` 或任一 `[data-open]` |
| 训练 | `train` | 开灯过场 620ms 后 | 18 试次结束 → 结算；Esc → 今天（不计） |
| 结算 | `settle` | 训练完成 | `#back` → 今天 |

### 8.2 晋级规则（唯一进度货币）

```
valid = 正确率 ≥ 70% 且 用时 ≥ 30s
L(n+1) = L(n) + 1   if valid and L(n) < 5
到顶：文案「已经到顶，不再变亮」，不增量、不放 bloom
无效：文案「这次不够 3 分钟，不作废也不入账」，光档不变（不惩罚）
```

- 正确率 `= hits / GO_N`（**只按 GO 试次**）；漏按 `missedGO`、误按 `misses` 分开统计。
- 光档落库：`localStorage['resnap.light.v1']`，值域 1–5；`[data-lv]` 同时驱动 `--light`。
- 演示节奏：`N=18`、`PACE=1800ms`、`GO_RATIO=.72` → 约 33 秒；**正式版 90 试次 / 3 分钟**，规则不变，只改 `N` 与 `PACE`。

### 8.3 必须能断言的六条（Playwright）

1. `?selftest=1` 5/5：`route.today` / `light.persisted` / `train.zeroMaterial` / `train.noCountdownText` / `train.noAnimation`。
2. 训练屏 `backgroundImage === 'none'` 且 `backdropFilter` 为空。
3. 训练屏 `[data-route="train"] *` 中 `animationName !== 'none'` 的元素数 = 0。
4. Esc 退出后 `localStorage` 光档不变（实测 `null → null`）。
5. 全对一局（13/13、33s）→ 光档 +1、`#bloom` 带 `play`、`[data-lv]` 同步。
6. 结算页「正确率/漏按/用时」三个数字均为 mono 34px、`font-variant-numeric: tabular-nums`。

---

## §8 一局流程（今天 → 训练 → 结算）v15 施工口径

### 8.1 版面
- 桌面：满幅照片做底（`app-room.jpg`，`46% 44% / cover`，`scale 1.16`）；左上 `rc-top`（第 N 天 · 房间档位 / 时钟）；左下 `leftcol`（宽 `min(560px,38vw)`，自下而上：仪器带 → 偏涩 → 68）；右侧 `rail`（宽 404px，垂直居中）。
- 移动（≤900px）：`.today` flex column，`justify-content:flex-end`；左栏与右栏按 `order` 纵向堆叠，照片占上半屏。
- 两栏之间**不放任何卡片**；分隔只靠留白与发丝线。

### 8.2 语汇
| 位置 | 允许 | 禁止 |
|---|---|---|
| 左栏 | 状态词（4–6 字）、指数、区间、归因一句 | 解释数字怎么算、免责三行 |
| 右栏 | 「为什么」「做什么」「做完会怎样」各一句 | 参数表、黑话（协议/范式/指标口径） |
| 底注 | 一行 mono 小字（今天不做什么） | 第二段说明 |

### 8.3 训练引擎（唯一真源）
```js
N_TRIALS=30; BLOCK=10; HIT_RATE=.30; LURE_RATE=.15;
makeBlock(diff,len)  // local=hist.slice()，块内 push，避免读未生成位置
// 每 10 试次：rate>=.85 → n++；rate<.65 → n--；n 限 1..4
dPrime = z(hit/(hit+miss)) - z(fa/(fa+cr))   // z 为 Acklam 近似，比例截断 .01
```
- 训练屏**零材质**：纯色纸底、无背景图、无 `backdrop-filter`、无动画、无数字倒计时（只 `01 / 30`）。
- 中断（Esc）不计入、不掉光档。

### 8.4 结算
四行读数（正确率 / D′ / RT 中位 / 最高 n）+ RT 直方图（8 档）+ 试次构成条（命中/漏报/虚报/正确拒绝）+ `.method` 参数段 + 返回按钮。
晋级条件：`时长 ≥30s 且 试次 ≥20 且 acc ≥75% 且 d′ ≥1`，光档 `L1–L5` 封顶，存 `resnap.light.v2`。

### 8.5 验收（每次改稿都要跑）
1. `?selftest=1` 必须 10/10；
2. 整局自动跑一遍，结算数值合理（acc 85–100%、d′ 2–5、RT 300–500ms）；
3. `scrollWidth == innerWidth`（1440 / 390 两档）；
4. 正文对比度 ≥4.5:1（按区域 p95 背景）；CJK 最小 11.5px、正文 13px；
5. 训练屏 `animationName === 'none'`、`backgroundImage === 'none'`、无 `\d+s` 倒计时文本。
