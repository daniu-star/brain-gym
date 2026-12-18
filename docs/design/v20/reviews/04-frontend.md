# 04 前端技术评审 · 回神 Resnap v18 六个动效 + v20 晨光方向

评审对象：`docs/design/v18/src/{motion.js,base.css,v18.css,extra.css}`、`docs/design/v18/out/*.html`（13 屏）、对照实装 `docs/web/{motion.css,motion.js}`。
测量环境：Windows / Python 3.14 / playwright chromium 148 / 1440×900。两条基准线：headed 走 Intel Arc D3D11（120Hz，帧预算 8.33ms）；headless 走 SwiftShader 软件光栅（60Hz，帧预算 16.67ms），后者代表低端本、远程桌面、无独显虚拟机。

## 0 结论

六个效果全部在 `body[data-measure]` 三屏（08-switch / 12-flanker / 13-nback，`motion.js:11`）被 `MEASURE` 熔断，这一层隔离是对的。问题不在隔离，在三处账：昂贵效果没有预算（倾斜卡片每帧 1.655ms，4× 降频 7.733ms）、玻璃贴类 0 次却写了 41 条 `backdrop-filter`、`prefers-reduced-motion` 只盖住 4 类元素而漏了悬停显名与下拉菜单。v20 方向可行，光带与玻璃都必须走烘焙位图，不能走实时滤镜。

## 1 六效果的实现代价

口径：`fx2.py` 用 CDP `Performance` 指标按帧取样，`task` = 主线程每帧 TaskDuration，`paint = task - script - style - layout`；1× 与 4× CPU 降速（4× 近似中端本）。90 帧合成 pointermove 序列，空闲基线 p95 8.6ms、task 0.196ms/帧。下拉菜单是 300ms 单次交互，记一次性尖峰而非每帧值。

| 效果 | 实现位置 | 技术路径 | 每帧开销 @1× / @4× | 触发阶段 | 可上屏 | RM 降级 | RT 冲突 |
|---|---|---|---|---|---|---|---|
| 悬停显名 | `motion.js:41-79` | 事件驱动，无 rAF；每次 enter 2× `getBoundingClientRect`+`offsetWidth` | task 1.595ms / 5.276ms，其中 paint 0.82 | layout 读 → paint 固定层 | 非测量屏（01/02/03/04/05/11） | 缺（`base.css:399-403` 未含 `.nameplate`） | 低 |
| 下拉菜单（收回 0.2s） | `motion.js:82-105`，收回 `motion.js:94` `setTimeout(…,200)` | CSS 过渡 + 一次计时器 | 一次性 22.463ms（4× 90.445），含 31 次 recalc | style → paint | 现 13 屏 **0 处上线**（`.has-menu`/`.menu` 计数 0） | 缺（CSS 过渡未覆盖） | 低-中（22ms 单帧尖峰） |
| 光标聚光灯 | `motion.js:106-142`，`base.css:431-449` 200vw×200vh `multiply` | rAF 写 `translate3d`，`getComputedStyle` 92 次 | task 0.896ms / 3.801ms | composite（multiply 需回读背景） | 非测量屏（02/03/04/05/11） | 有：`display:none`（`base.css:402`） | 中 |
| 滚动渐显 | `motion.js:143-171`，IO threshold `[0.18,0.3]` `motion.js:159` | IntersectionObserver + 1200ms 兜底 `motion.js:167` | task 1.415ms / 4.581ms，9 次 GBCR/滚动帧 | paint | 全站非测量屏（每屏 `data-reveal` 6–12 个） | 有（`base.css:400`） | 低 |
| 倾斜卡片（1.8°） | `motion.js:173-196`，`MAX=1.8` `motion.js:176`；过渡 `.42s` `base.css:373` | rAF 写 transform + 整串 boxShadow，2× GBCR/事件 | task 1.655ms / 7.733ms（script 0.545 style 0.453） | composite + 阴影重绘 0.655 | 11-train 3 个卡片 | 有（`base.css:401` 只关过渡，指针仍每帧写 transform） | 高 |
| 磁吸按钮 | `motion.js:198-233`，`R=72 MAXD=5` `motion.js:200` | 文档级 pointermove → 单次 rAF，作用在 `.magnet-inner` | task 0.803ms / 4.978ms；**首帧冷启 52.2–79.8ms** | composite | 01/02/11 各 1 | 有（`base.css:401`） | 低 |

两条账要单独记：倾斜卡片是唯一每帧超过 1.5ms 的效果，且它与测量屏同属一条流程（11-train 之后就是 12-flanker），一旦有人把 `.tilt` 复制到测量屏，1.655ms/帧会直接叠在 RT 上。磁吸的 52.2ms 只在首次悬停出现（`misc.py` 重跑 5 次，稳态 p95 0.3ms、max 17.1–18.5ms），属着色器/纹理冷启动，用一次不可见的预热 pass 可消掉。

## 2 命中框实证

`hit.py` 用 2px 网格 `elementFromPoint` 逐点比对 rest / transformed 两态，元素取 11-train 的 `.tilt.card`（465.7×508.4 @ 225.2,304.5）与 01-landing 的 `.magnet`（93.05×44）。

- 倾斜：面积 224844px² → 224652px²，**保留 99.91%**；只在原框内（丢）1.38%、只在变换后框内（多）1.30%；边缘平均位移 5.11px，包围盒 465.7→455.01×499。结论：transform 参与命中框计算，1.8° 不会把可点区域搬出去，但四角各有约 5px 的抖动带，靠近边缘 5px 内的高密度控件会变成「看着在、点不到」。
- 磁吸：`translate3d(5px,5px)` 只作用在 `.magnet-inner`（`base.css:378-380`），外层 rect 位移 **dx=0.0 dy=0.0**，可见内容 1296px² 与可点面积 1296px² 完全一致，**漏点 0%**。这是「只动视觉层、命中框不动」的正解，且该按钮有 20px 内边距，内容不会越界。

解法固定为两条：磁吸继续只动 inner（已做，别把位移挪到 `.magnet` 本身）；倾斜补一条 `padding:≥6px` 或给内容层加 `pointer-events:none`，把 5.11px 边缘抖动吃掉。

## 3 三种玻璃实现

`glass.py` / `final.py`：400×250 卡 4 张（约 46% 视口），3 张实时 `blur(20px) saturate(1.2)`、1 张烘焙位图，分静态 / 背景层移动 / 卡片自身移动三态。

- CSS `backdrop-filter`：headed 有独显时三态全 8.3–8.5ms（p95），DPR2 也不掉帧，说明本机 GPU 把模糊放在合成器上；headless 软件路径立刻暴露——背景层移动 p95 **27.6ms**（DPR1）/ **29.9ms**（DPR2），卡片自身移动 p95 **32.5ms**、max 67.6ms，等于 30fps 上下。同一组烘焙卡：p95 17.4–17.8ms、max ≤19.8ms，开销归零。DPR2 相对 DPR1 只多 2.3ms，成本主要随「移动中的过滤面积」而不是像素密度涨。
- 烘焙位图的参数：1/k 下采样 → `GaussianBlur(σ=CSS模糊px/k)` → LANCZOS 放大。以全分辨率 `Blur(10)`（即 CSS `blur(20px)`）为参照，`docs/design/v18/assets/plate/plate-glass-2.jpg` 上 k=4 的 MAE = **0.225/255**、p99 = 1.0、±2 内 99.97%；k=2 为 0.225、k=8 为 0.384、k=12 为 0.606。仓库自带的 `assets/blur/blur-glass-2.jpg` 与 σ=10 参照的 MAE 0.406，说明既有烘焙资产本身已达标。推荐 **k=4**（1280 宽的卡烘焙成 320 宽）。
- 导出保真：同一版面截图 vs `page.pdf()`（pymupdf 2× 栅格），条纹背景上的卡片内部像素标准差——截图里实时卡 **16.14**（已糊）/ 烘焙卡 **10.46**；PDF 里实时卡 **55.20**（条纹回来了，模糊丢失），烘焙卡 **10.46 一分不差**；卡外条纹 102.12→78.96。即 `backdrop-filter` 在 print/PDF 与 Ardot 序列化路径上会丢，烘焙位图不会。`base.css:336` 的 `.glass-baked` 正是为此留的口子。

推荐：**烘焙位图为主**（所有大面、页面级面板、导出件），`backdrop-filter` 只保留给 ≤2 张、合计 ≤20% 视口、且运行时有 GPU 证据（例如首帧 p95 未越过 12ms）的小卡。v18 产物里 `backdrop-filter` 共 41 条（每屏 3 条，源自 `base.css:311-312` 及其同族规则），而 `.glass` 类 13 屏 0 次出现，属于写了没用、用了没测。

## 4 滚动性能预算

`fx.py` / `fx2.py`：同屏 4 个与 44 个 `[data-reveal]` 对比。

- IntersectionObserver：每滚动帧 9 次 `getBoundingClientRect`、task 1.415ms（4× 4.581ms）、p95 9.3ms、max 16.9ms，全程不掉帧。
- rAF 版逐帧轮询：4 元素 240 次 GBCR（4/帧）、44 元素 **2640 次**（44/帧）；1× 尚可，4× 降速 p95 17.3ms、max **56.2ms**，实测掉帧、layout 0.524ms/帧。线性轮询的代价随元素数线性涨，IO 不涨。
- stagger：现网只有 02-today 给了 `data-delay`，序列 0/70/140/190/240/120（`motion.js:156` 用 `setTimeout(…,d)`），即 50–70ms 一档、总窗 240ms，配 `base.css:370` 的 `.32s` 过渡，观感是「一波 5 个、0.24s 内走完」。
- 结论数：每屏同时入场 **≤6**（现网 6–12 个 `data-reveal`，02-today 的 12 个里 6 个带 delay，其余靠 IO 分批，可接受）；stagger 50–70ms；`will-change` 只在 pointerenter 挂、pointerleave 后 5s 摘，且同屏 ≤3 个持有者——`.tilt` 现在是常驻 `will-change:transform`（`base.css:374`），11-train 3 张卡等于 3 个常驻层；主线程验收线 **≤4.2ms/帧@60Hz**（=25% 预算；120Hz 折半 2.1ms），实测空闲 0.196ms，余量充足。

## 5 光标方案

grep 报数：v18 = **1** 条（`base.css:420` `a[href]{cursor:pointer}`）；`docs/web` = **9** 条（`motion.css` 4 条：`:15`/`:16`/`:18`/`:137`，其中 `:15` 是 `cursor:none !important`；`index.html` 5 条 `cursor:pointer`）。
三个候选的实测（`part3.py`，1440×900，120 帧合成 pointermove，headed 120Hz）：

- SVG 角标（v18 现状 `base.css:483-511`）：无 rAF，只写一个 `translate3d`，p50 **8.2ms**、p95 9.6ms，等于基线。
- CSS 变量跟随（dot + ring 两级惯性）：p50 **7.9ms**、p95 9.5ms、max 11.2ms，最省。
- canvas 拖尾：全屏 1440×900 每帧 `clearRect` + 18 段 arc，p50 **22.9ms**（≈44fps）、p95 25.5ms、126/120 帧超 16.7ms 预算，直接否。

三条约束的满足方式：不遮挡——所有光标层 `pointer-events:none`（`elementFromPoint(500,300)` 命中 `DIV#`，即光标层本身不可命中，`motion.css:20/21` 同款做法已成立）；不制造第二焦点——不替换系统光标（`cursor:none` 只允许出现在 `[data-cursor="on"]` 的展示屏，测量屏与键盘导航屏保持 `cursor:auto`，且自定义层不加 `tabindex`、不参与焦点序，实测可聚焦元素恒为 3 个）；不污染 RT——只在 `MEASURE` 之外装载，`motion.js:25` 已是这个闸门，`docs/web/motion.css:15` 的全局替换是反向案例，必须删。
降级：`(hover:none),(pointer:coarse)` 时整段不装（`FINE`，`motion.js:10`；真机 `maxTouchPoints>0` 时 `pointer:fine` 为 false）；`prefers-reduced-motion` 时只留 1px 角标、去惯性、去 ring 尺寸过渡。

## 6 无障碍复核

`a11y.py`（13 屏 × 1440×900，像素采样背景算对比度）+ 产物文本计数：

- 链接 `a` 50 / 按钮 `button` 8 / 真实 `[role=button]` 0 / `a` 缺 `href` 0；`aria-*` DOM 实测 **104**（源码静态 86），但 08-switch、12-flanker、13-nback 三屏 **aria 合计 0**（测量屏是全站最不该裸奔的地方）。
- `:focus` 选择器 8 条（`base.css` 6、`v18.css` 2），`focus-visible` 7 条；`outline:none` 1 条在 `base.css:413`，早于 `base.css:416` 的自定义焦点环，键盘用户在 `a/button/[tabindex]` 上先丢环。
- `prefers-reduced-motion` 块 4 个（`base.css:399/449/509`、`v18.css:178`），覆盖 reveal / tilt / magnet 过渡 / spotlight / 裁切角标 / 纹理，未覆盖 nameplate 与 dropdown。
- <44px 命中框 5 个：00-cover 1 个（30px）、07-mobile 4 个（30px）；13 屏合计 51 个可交互目标，其余 ≥44。
- 中文 <13px：**0** 个（全站中文最小 13px）；最低对比度 **2.23:1**（01-landing `span.it.sep`，13px，`rgba(251,247,239,.26)` 压 `#0F1214`），背景级最低 2.70:1（04-evidence 13px 标签）；<4.5:1 的条目集中在 13px 标签与分隔符。

## 7 v20「晨光穿过百叶窗」技术判定

`final.py` / `bands2.py` 实测（1440×900，真实 plate 打底 + `saturate(.5) brightness(.40) contrast(1.08)`，90 帧平移）：

- 光带的三条实现路径，headed 120Hz 全部 8.3ms（GPU 合成器吃得下），差异只在软件路径：`repeating-linear-gradient(18deg…)` + 静态 `mask-image` **16.7ms（60fps 满帧）**；同款去掉 mask **24.3ms**（mask 把绘制面积裁小，反而更便宜）；SVG `feGaussianBlur stdDeviation=22` 滤镜组 **24.5ms**；SVG 改几何动画（`x/width`）19.8ms、p95 33.2ms；烘焙 PNG 18.0ms、p95 25.6ms；把 `mask-image` 参数做动画 18.0ms、p95 21.7ms。结论：光带用 **CSS 渐变 + 静态 mask**，绝不入 rAF、绝不动画 mask 参数。
- 烘焙玻璃参数（同一 plate，pane 320×220）：σ=10 时 α=0.55→透光 **0.380**、α=0.68→**0.270**、α=0.78→0.186、α=0.92→0.068；σ=6/14/20 同 α 略高 3–6%。取 **σ=10 @1/4 下采样、α=0.62–0.68**，透光落在 0.27–0.31，命中 0.18–0.42；边缘锐利靠 1px 全分辨率描线在模糊之后画（pane 内 `edge_dL` 4.97、内部梯度 0.41，边界是硬边）。
- 暗场 15px 正文：烘焙版 plate 亮度分位 p05/p50/p95 = 0.012/0.064/0.326，`#F2ECE0` 对比度 **17.5 / 16.1 / 6.52**，低于 4.5:1 的面积占 0.7%；把正文压到 `rgba(246,242,233,.88)` 时 5.45:1，再低就要 ≥0.9 或改落 pane 底座（α≥0.86，透光 0.118）。
- 工程决策（5 条）：（一）光带 CSS 渐变 + 静态 mask，烘焙进底图，禁 SVG 滤镜与 mask 动画。（二）玻璃面板用烘焙 PNG（k=4、σ=10、α=0.62–0.68、1px 硬边），导出件只走 `.glass-baked`。（三）15px 正文 `#F2ECE0` α≥0.9，压光带处改落 pane 底座，13px 标签禁用 α<0.4。（四）测量屏沿用 `data-measure` 熔断，并把 `docs/web/motion.css:15` 的全局 `cursor:none` 收回展示屏。（五）预算：软路径每屏 ≤1 个全屏合成层 + ≤2 张实时玻璃，主线程 ≤4.2ms/帧@60Hz，首次交互前预热磁吸与倾斜。

## 附：可复跑

```bash
cd D:/健脑/docs/design/v20/_fe20
python fx.py && python fx2.py     # 六效果：rAF 打点 + CDP 逐帧 task/script/style/layout
python hit.py                     # 命中框：2px 网格 elementFromPoint 两态比对 -> res/hit.json
python glass.py                   # 玻璃：DPR1/2 x headed/headless x 3 态；MAE；PDF 保真 -> res/glass.json
python part3.py                   # 光标 3 方案 + 光带 3 实现（含污染风险，看 bands2 为准）
python bands2.py                  # 光带纯净复测（每方案独立浏览器）-> res/bands2.json
python final.py                   # 光带成本归因 + 烘焙透光表 + 暗场对比度 -> res/final.json
python a11y.py                    # 13 屏 aria/焦点/命中框/中文<13px/对比度 -> res/a11y.json
```

玻璃 MAE 的参照实现：`ref = ImageFilter.GaussianBlur(10)`（CSS `blur(20px)` ⇒ σ=10），候选 `im.resize(w/k, LANCZOS) → GaussianBlur(10/k) → resize(w, LANCZOS)`。
