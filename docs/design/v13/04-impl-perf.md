# 04 · 首页 / 外壳六效果 · 实现与性能账

> 前置：`DESIGN-SYSTEM-v2.md` §8（token / 降级 / 禁用）、§13.2–13.5（分层 / 门禁 / 选型）；`redlines-training.md` T1–T9。
> 范围：`(marketing)` + `(app)`。**`(train)` 一行不挂、一个字节不进 chunk。** 门禁：单帧 ≤4ms(P95) · 首屏 JS ≤350KB(gzip) · 任务开始 ≤800ms · 训练路由材质组件 0 · `data-mode="training"` 下四类动效属性全 0。

## 0 冲突裁决（§8.6 禁光斑、§8.4 按钮无位移 → 三条越线收口）

| 越线项 | 裁决 | 写进 review checklist 的边界 |
|---|---|---|
| 光标聚光灯 | 准用：仅首页 hero + 外壳顶栏 | 1 层；`radial-gradient` 只绘制一次，之后只动 `transform`；半径 ≤480px；opacity ≤0.14；`(train)` 禁入 |
| 微倾 / 磁吸 | 微倾仅 `(app)` 列表卡；磁吸仅主 CTA | 微倾 ≤3°、同屏 ≤6 卡、不缩放；磁吸位移 ≤1.5px 且保留 §8.4 hover 底色（滚动渐显本在 §8.4，无需裁决） |

默认 `motion.rich = true`；越线三条挂在同一 flag 上，出事一键回落成「悬停名称 + 渐显 + 下拉开合」= §8.6 合规态。

## 1 架构决策

**层归属**（`domain`/`ports` 零 DOM，`runtime` 可摸 DOM 但不 import React）：

| 关注点 | 落点 | 理由 |
|---|---|---|
| 循环、指针状态、host 注册 | `src/runtime/motion/pointer-loop.ts` | 帧循环属 runtime（engineering §1：rAF/canvas/input 都在此层），训练页帧诊断可复用 |
| 环境探测 | `ports/environment.ts` + `adapters/web/environment.ts` | 只暴露 `{reducedMotion, hoverFine, coarse, cores, saveData, dpr, hidden}` 纯数据；weapp 壳换实现 |
| 降级判定 | `src/domain/motion/policy.ts` | 纯函数 `resolveBudget(env, frameStats): Budget`，Vitest 表驱动跑 §6，**不需要浏览器** |
| React 绑定 / 样式 | `src/ui/motion/*` + 同名 `.css` | 只有 `useEffect` 订阅与 ref 转发，判定逻辑不进组件 |

**驱动选型**（一效果一驱动，绝不给每个效果各开一个循环）：

| 效果 | 驱动 | 为什么不选别的 |
|---|---|---|
| 悬停浮现名称 | CSS `transition`（§8.4 120ms） | 零 JS、可打断 |
| 悬停下拉开合 | `pointerenter/leave` + `setTimeout(1000)` 状态机 | CSS `transition-delay` 假时钟测不到、键盘不可达；不用 `:hover` 链 |
| 光标聚光灯 | 共享指针循环 → 写 CSS 变量 → 合成层 `translate3d` | 不用 `background-position`（每帧重绘整层）；不用 `filter: blur`（重栅格，训练红线也禁 filter） |
| 滚动渐显 | `IntersectionObserver`（`rootMargin:'0px 0px -10%'`） | 不用 ScrollTrigger（+11KB 且接管滚动）；IO 回调不占帧 |
| 微倾 / 磁吸 | 共享指针循环 → 逐 host 写 `transform` | 不在 `mousemove` 里直接写 DOM（触发 style 抖动、不受帧节流） |
| 自定义光标 | **CSS `cursor: url()`** | 不用 `cursor:none`+JS 跟随层：合成器光标在扫描输出时绘制，JS 永远晚 1–2 帧，120Hz 可见漂移 |

**零依赖核算**（本方案不引入任何库）：GSAP core ~23KB(gzip) 且自带 ticker=第二个 rAF 抢帧，§13.5 只许它进 3 个叙事文件；ScrollTrigger +11KB 接管滚动，与 `content-visibility` 打架；Motion v11 ~34KB 每帧走 React 状态=整卡重渲染，直接违反「只写 transform」；Lenis ~3KB 劫持滚动。结论：**0 依赖，自研 ~430 行 / ≤5KB gzip**（CI 断 6KB）。

**三条硬规**：① `(train)` 的 `no-restricted-imports` 把 `@/ui/motion/*` 与 `@/components/material/*` 并列禁掉，CI 追加断言训练 chunk 不含字面量 `--motion-px`；② 循环首行是闸门，`data-mode="training"` 或 `document.hidden` → `settleAll()` 并停表（兜底 §13.2 第 2 条）；③ per-frame 只准写 `transform`/`opacity`，出现 `filter/top/left/width/box-shadow` 的 PR 打回。

## 2 文件清单

```
apps/web/src/
├─ domain/motion/policy.ts            # resolveBudget()：环境+帧统计 → Budget，纯函数零 DOM
├─ ports/environment.ts + adapters/web/environment.ts   # EnvProfile 接口 + matchMedia/navigator/DPR 探测
├─ runtime/motion/pointer-loop.ts     # 唯一 rAF 循环、host 注册表、rect 缓存、帧预算采样
├─ runtime/motion/frame-stats.ts      # rAF 间隔 P95 / 长帧计数（默认 off，QA flag 开）
├─ ui/motion/MotionShell.tsx          # 挂 shell 容器 + 订阅循环；training 路由 return null
├─ ui/motion/hooks.ts                 # useHoverReveal / useHoverMenu(1000ms) / useReveal(IO+60ms 错峰)
├─ ui/motion/hosts.ts                 # registerTilt/registerMagnet（24 上限，超限拒绝注册）
├─ ui/motion/motion-shell.css         # CSS 变量、transition、@media 降级、@supports 兜底
└─ assets/cursor/resnap-arrow.svg     # 32×32 单文件矢量光标（无 DPR 问题）
apps/web/e2e/motion.spec.ts           # §7 三条断言
```

## 3 单循环伪代码

```ts
// runtime/motion/pointer-loop.ts —— 全站唯一指针循环
let px = -1, py = -1, lx = -1, ly = -1, moved = false, raf = 0, idle = 0, dpr = devicePixelRatio;
const q = (v: number) => Math.round(v * dpr) / dpr;        // 设备像素量化，治 125% 抖动
addEventListener('pointermove', (e) => {                   // passive：只存值，零计算零读布局
  if (e.pointerType === 'touch') return;
  const c = e.getCoalescedEvents?.() ?? [e], last = c[c.length - 1];   // Safari 无此 API
  px = last.clientX; py = last.clientY; moved = true; idle = performance.now() + 500;
  raf ||= requestAnimationFrame(tick);                     // 休眠态才唤醒
}, { passive: true });
function tick() {
  raf = 0; if (document.hidden || shell.dataset.mode === 'training') return settleAll();  // 硬闸
  if (moved && (moved = false)) {                          // ① 读一次：批量
    shell.style.setProperty('--motion-px', `${px}px`);     // 只写 1 个容器，不写 :root
    shell.style.setProperty('--motion-py', `${py}px`);
  }
  for (const h of hosts) {                                 // ② 算：纯数学，不碰 DOM
    h.tx = clamp((px - h.cx) * h.k, -h.max, h.max);        // 归一化后乘 k 再 clamp：tilt ±3°、magnet ±1.5px
    h.ty = clamp((py - h.cy) * h.k, -h.max, h.max);
  }
  for (const h of hosts)                                   // ③ 写：只写 transform
    h.el.style.transform = `translate3d(${q(h.tx)}px,${q(h.ty)}px,0)`;
  if (px !== lx || py !== ly || performance.now() < idle)
    lx = px, ly = py, raf = requestAnimationFrame(tick);    // 指针停下即自动休眠
}
```

三条纪律（照抄即成立）：
- **读一次**：`rect` 不进循环，`ResizeObserver` 缓存；滚动中只按 `scrollY` 增量平移缓存 rect，`scrollend` 后重测一次。严禁「先写 style 再 `getBoundingClientRect()`」——那是一次强制同步布局。
- **写序**：读（指针/缓存 rect）→ 算（纯 JS）→ 写（transform），写后本帧不再读任何布局属性；所有 `translate3d` 过 `q()`，1px 描边放**未变换的子节点**上。
- **只写 transform/opacity 的成立条件**：目标已有独立合成层（`will-change` 期间自动成立），且不写 `background-*`/`filter`（→ 重绘）、不写 `top/left/width`（→ 重排）。本模块两者皆无。

## 4 六效果要点表

| 效果 | 关键 API / 写法 | 不重排的关键 | 浏览器差异（必踩） |
|---|---|---|---|
| 悬停浮现名称 | `pointerenter` → `data-hover="1"`；CSS `opacity+translateY(2px)` 120ms | 名称绝对定位不占流，不推移兄弟 | 触屏笔会伪造 `mouseenter`；以 `pointerType==='mouse'` 过滤 |
| 下拉开合 | enter 开；leave `setTimeout(1000)`；回区 `clearTimeout`；`Escape`/`focusout` 立即关 | `grid-template-rows: 0fr→1fr`（§8.4），不用 `height` 动画；关闭走卸载而非 `opacity:0` | 关闭期父级需 `pointer-events: none`，否则菜单内鼠标被下层卡抢走 hover |
| 光标聚光灯 | 预绘 `radial-gradient` 层 + `translate3d(var(--motion-px), var(--motion-py))`，200ms 缓动 | 渐变参数永不变 → 栅格化一次，之后纯合成 | Safari `will-change`+大 `border-radius` 退化成逐帧重绘；reduced-motion 全关 |
| 滚动渐显 | `IO({threshold:.15, rootMargin:'0px 0px -10%'})` → `data-reveal="in"`，命中即 `unobserve` | 只改 `opacity`+`translateY(16px)`；`will-change` 480ms 后由定时器移除 | iOS 快速滚动下 IO 滞后一帧；用阈值小值 + 提前量兜 |
| 卡片微倾 | 循环内 `rotateX/rotateY ≤3°`；`perspective: 800px` **写在父容器** | 倾斜不改尺寸→无重排；`perspective` 挂父级省每卡矩阵重算 | Win 125%/150% 分数 DPR 的 1px 抖动 → `q()` 量化 |
| 按钮磁吸 | 循环内 `translate3d(≤1.5px)`，离开 240ms 回中（`transition` 只挂归位） | 位移远小于 44px 触控目标，不改 hit-test | 磁吸把按钮推出指针下方 → `pointerleave`/`enter` 抖动；用外扩 8px 的 `::after` 命中框兜住 |

## 5 能量预算

| 效果 | 每帧写次 | 元素数 × 属性 | 主线程估算 | 唤醒源 |
|---|---|---|---|---|
| 悬停名称 | 0 | 1 × (opacity+transform)，仅事件瞬间 | ~0.05ms/次 | CSS transition |
| 下拉开合 | 0 | 1 容器 × 1 属性 | ~0.1ms/次 | 计时器 |
| 光标聚光灯 | 2 | 1 容器 × 2 变量 + 1 层 × transform | ~0.10ms | 指针循环 |
| 滚动渐显 | 0 | 1 × (opacity+translateY)，480ms 内 | ~0.02ms/帧/元素 | IO 回调 |
| 卡片微倾 | ≤6 | 6 × transform | ~0.08ms | 指针循环 |
| 按钮磁吸 | ≤2 | 2 × transform | ~0.02ms | 指针循环 |
| **合计（满载）** | **≤10** | **≤10 元素 × 1–2 属性** | **≤0.5ms（8× 余量）** | — |

硬上限（`hosts.ts` 中 `if (hosts.size >= 24) throw`，超限**拒绝注册**而非排队）：同屏活动 host **24**（微倾 ≤6、磁吸 ≤2、聚光灯 1、光标层 1，余为渐显过渡）；并发 `will-change: transform` **≤6**——一张 400×160 卡在 DPR2 是 1600×640×4B ≈ 4.1MB，24 张≈98MB 会触发合成器降级，6 张≈25MB 是安全线；rAF 循环**同时只准 1 个**（单例，重复 create 抛错）。

`will-change` 纪律：只在 `pointerenter` 加、指针离开或静止 240ms 后**必须移除**（`el.style.willChange = ''`）；`visibilitychange→hidden` 与切到 training 时全量清空；绝不写进静态 CSS，绝不与 `content-visibility:auto` 同元素。

`content-visibility` 纪律：只加在首屏以下分区包皮（`section.below-fold { content-visibility:auto; contain-intrinsic-size:auto 480px }`），**不加在 host 及其两级祖先上**——被跳过的子树没有合成层，rect 是估算值、un-skip 当帧会闪；host 自身用 `contain: layout paint` 把重算锁在卡内。

## 6 降级判定表

自上而下命中即停（`domain/motion/policy.ts` 表驱动单测）；`<=4` 比 §8.5 的「≤2」更严——§8.5 管 CSS 环境动画（主线程零占用），本表管 per-frame JS 写，4 核机合成器余量不够 6 个 layer：

| 条件 | 关掉 | 保留 | 检测 |
|---|---|---|---|
| `data-mode="training"` | **六项 + 光标** | 无（T1–T9） | route layout 写 `documentElement.dataset.mode` |
| `visibilitychange`→hidden | 循环 `settleAll()` 停表；`will-change` 清空 | 无 | `document.hidden` |
| `prefers-reduced-motion: reduce` | 聚光灯、磁吸、微倾、渐显位移 | 颜色/opacity 的 120ms、光标 | `matchMedia('(prefers-reduced-motion: reduce)')` |
| `(pointer: coarse)` 或 `!hover:hover` | 微倾、磁吸、聚光灯、自定义光标 | 渐显、下拉（改点击触发） | `matchMedia('(hover: hover) and (pointer: fine)')` |
| `connection.saveData` | 同 coarse 一行（省电优先） | 同上 | `navigator.connection?.saveData === true` |
| `hardwareConcurrency <= 4` | 聚光灯 + 微倾（两项 per-frame） | 磁吸、渐显、名称、下拉 | `navigator.hardwareConcurrency ?? 8` |
| `frame-stats` P95 > 4ms 连续 60 帧 | 先微倾，仍超则聚光灯（一次性降级不回弹） | 其余 | `performance.now()` 差值，QA flag |

## 7 三条断言

```ts
// apps/web/e2e/motion.spec.ts
test('下拉：移出后 1000ms 仍在，1200ms 已消失', async ({ page }) => {
  await page.clock.install();                       // 假时钟：毫秒级确定，CI 不 flaky
  await page.goto('/app/today');
  const t = page.getByRole('button', { name: '训练' });
  await t.hover(); await expect(page.getByRole('menu')).toBeVisible();
  await page.mouse.move(900, 600);                  // 移出
  await page.clock.fastForward(990);
  await expect(page.getByRole('menu')).toBeVisible();            // 990ms 仍在
  await expect(t).toHaveAttribute('aria-expanded', 'true');
  await page.clock.fastForward(210);                // 累计 1200ms
  await expect(page.getByRole('menu')).toBeHidden();             // 1200ms 已没
  await expect(t).toHaveAttribute('aria-expanded', 'false');
});
```

```ts
test('训练路由：0 动效、0 shell、变量未写入', async ({ page }) => {
  await page.goto('/train/baseline');
  const css = await page.evaluate(() => { const s = getComputedStyle(document.querySelector('.stimulus')!);
    return [s.animationName, s.transitionDuration, s.willChange, s.filter]; });
  expect(css).toEqual(['none', '0s', 'auto', 'none']);
  expect(await page.locator('[data-motion]').count()).toBe(0);
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--motion-px'))).toBe('');
});
```

```ts
test('4× CPU 节流扫过 12 卡：P95 ≤ 20.8ms、0 长帧、0 布局偏移', async ({ page, context }) => {
  await (await context.newCDPSession(page)).send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await page.goto('/app/today');
  const measuring = page.evaluate(async () => {
    const gaps: number[] = []; let shifts = 0, longTasks = 0;
    new PerformanceObserver(l => (shifts += l.getEntries().length)).observe({ type: 'layout-shift' });
    new PerformanceObserver(l => (longTasks += l.getEntries().length)).observe({ type: 'longtask' });
    let last = performance.now();
    await new Promise<void>(res => {
      const step = () => { const t = performance.now(); gaps.push(t - last); last = t;
        gaps.length < 180 ? requestAnimationFrame(step) : res(); };
      requestAnimationFrame(step); });
    return { gaps, shifts, longTasks };
  });
  for (let i = 0; i < 12; i++) await page.mouse.move(120 + i * 90, 400, { steps: 4 });
  const r = await measuring;
  const p95 = r.gaps.sort((a, b) => a - b)[Math.floor(r.gaps.length * 0.95)];
  expect(p95).toBeLessThan(20.8);                   // 60Hz 的 1.25 帧
  expect(r.gaps.filter(g => g > 50)).toHaveLength(0);
  expect(r.shifts).toBe(0);                         // 倾斜/磁吸没引起任何重排
  expect(r.longTasks).toBe(0);
});
```

掉帧定位（不进 CI，仅 QA 构建）：`PerformanceObserver({type:'long-animation-frame'})` 的 `blockingDuration` + `performance.measure('motion-tick')` 包住 `tick()`，>4ms 记一次 `perf_frame_budget_exceeded`。

## 8 五个风险与规避

| # | 风险 | 真实表现 | 规避写法 |
|---|---|---|---|
| 1 | **Safari 光标热区偏移** | `cursor: url(svg) 2 2, auto` 箭头尖与热区差 1–2px；>32px 位图光标被 Chrome/Windows 忽略；页面缩放时百分比偏移 | **矢量 32×32 SVG**（无 DPR 概念），hotspot 取尖端 `2 2`；`CSS.supports('cursor','url(a.svg) 2 2, auto')` 为假则回退默认光标；不采用 `cursor:none`+JS 跟随层 |
| 2 | **Windows 125%/150% 1px 抖动** | 分数 DPR 下 `translate3d` 亚像素值逐帧被取整，1px 描边与文字边缘抖 | 所有 transform 过 `q(v)=round(v*dpr)/dpr`；1px 线放未变换子节点；DPR 变更在 `matchMedia('(resolution: 1dppx)')` 回调里重读 dpr 并重测 rect，**不放进帧循环** |
| 3 | **触屏笔记本幽灵 hover** | 触摸屏机型 `hover:hover` 仍为真，手指点过留下 hover 态，卡片永远歪着 | `pointerType==='touch'` 直接忽略；`pointercancel`/`pointerleave`/`blur` 都走 `settleAll()`；`resize` 后 200ms 重判媒体查询（二合一外接屏切换） |
| 4 | **`:root` 写 CSS 变量引发全树样式失效** | 2000 节点页面上写 `:root` 每帧触发大范围 recalc，实测 1–2ms，吃掉半个预算 | 变量只写 `.motion-shell`（只包交互层）；`@property --motion-px { syntax:'<length>'; inherits:false }` 把影响面锁在读它的 ≤24 host；正文区永不 `var(--motion-px)` |
| 5 | **Safari `overflow:hidden`+`border-radius`+transform** | 带圆角阴影的卡做 per-frame transform，Safari 退化成每帧重绘（连阴影），中端 MacBook 掉到 40fps | 变换层与视觉层分离：外层 `.motion-host` 只做 `translate3d`（无圆角无 shadow），内层 `.card-visual` 承载 `border-radius/box-shadow/backdrop-filter` 且**不参与变换**；单测断言 `will-change` 只出现在 `.motion-host` |
