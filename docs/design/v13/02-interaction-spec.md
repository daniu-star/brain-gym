# v13 · 六交互效果施工规格

> **适用**：`(app)` / `(marketing)` / `(share)` 三组路由；`(train)` 与 `[data-mode="training"]` 下六效果全部不生效（沿 §8.2 `motion.training.* = 0ms`）。
> **基线**：暗场照片 + 磨砂玻璃。底 `#0C0B0E`、字 `#F2ECDE`、霞橙 `#FF8F5A`、青 `#7FD4C6`、青柠 `#D6F25F`（每屏 ≤1 处）。
> **复用**：时长与曲线只从 `tokens.css` 第 95–110 行取（`--duration-*` / `--easing-*`），本节不新增时长档位，只新增 `--fx-*` 变量层。
> **裁决**：§8.6 禁止「鼠标跟随光斑」；v13 仅对 §3 聚光灯、§6 磁吸开例外，范围与上限写进各节「禁止」行，超出即打回。
> **单位**：带量纲的数值一律带单位（px / ms / deg / % / fps / vh / 帧）；`z-index`、归一化坐标、不透明度比例、计数属无量纲，按 CSS 语义书写。

## 0 · 六条通用前提

1. 只动 `transform` / `opacity` / `filter` / `background-color`；六效果叠加后单帧绘制 ≤4ms（P95，§13.3）。
2. **HTML 默认可见**：隐藏态只由 JS 追加的 `.fx-on` 触发。脚本失败、禁 JS、爬虫取到的都是完整内容。
3. 三道门控逐个效果写死：`(hover:hover) and (pointer:fine)` / `(pointer:coarse)` / `(prefers-reduced-motion:reduce)`。门控不到即不绑监听器，不是绑了再判断。
4. 层序锁死：照片 0 · 光 1 · 雾 2 · 聚光灯 3 · 玻璃 10 · 内容 20 · 标签 30 · 菜单 60。六效果不得越层。
5. 同屏预算：聚光灯 1 + 磁吸 ≤2 + 倾斜 ≤1 + 标签 1 + 菜单 1；滚动渐显不计入。超预算按 §7 序列裁低序项。
6. 全屏指针驱动效果共用 1 个 `rAF` 与 1 个指针缓存（写 `--mx` / `--my`），禁止每个效果各挂一个监听器。

## 1 · 悬停反馈 HoverLabel —— 光标进入可交互结构才浮现名称

| 阶段 | 触发条件 | 延迟 | 时长 | 位移 | 不透明度 | 曲线 |
|---|---|---|---|---|---|---|
| 待显 | `pointerenter` 命中 `[data-hover-label]` | 120ms | — | 0px | 0% | — |
| 进场 | 停留满 120ms | 0ms | 160ms | `+4px → 0px` | `0% → 100%` | `--easing-out` |
| 驻留 | 光标仍在结构内 | — | — | 0px | 100% | — |
| 退场 | `pointerleave` | 80ms | 120ms | `0px → −2px` | `100% → 0%` | `--easing-in` |
| 抢占 | 240ms 内命中第 2 个结构 | 0ms | 0ms | 0px | 旧标签立即 0% | — |

| 项 | 规格 |
|---|---|
| 标签体 | 13px/500、行高 1.2、最大宽 200px、内边距 4px 8px、圆角 6px、实色底 `rgb(12 11 14 / 92%)`、1px 描边 `rgb(242 236 222 / 12%)`、投影 `0 4px 12px rgb(0 0 0 / 40%)` |
| 不用玻璃 | 13px 文字进 `backdrop-filter` 面板违反 K4（玻璃内文 <16px 禁止），标签一律实色，不占全站 6 处玻璃额度 |
| 定位 | 锚被指结构 box 中心，默认上方 8px；上方余量 <40px 翻下方；左右贴边保留 12px |
| 与聚光灯的先后 | **光先到**（0ms 跟随）、**标签后到**（120ms）；退场相反，标签 80ms 后先走、光 240ms 最后走；标签 z=30 恒在光斑 z=3 之上，且光斑 mask 抠除标签 rect |
| 允许 | 图标按钮（工具栏、图表工具条、底部 Tab）、图表数据点、只露图标的历史行 |
| 禁止 | 有文字的主 CTA、正文链接、表单控件、嵌套可交互结构的内层、同屏 ≥4 个可悬停图标、训练页 |
| 键盘 | `:focus-visible` 立即显示（延迟 0ms、位移 0px）；标签文案与 `aria-describedby` 同源；必须移除 `title`，避免原生 tooltip 双显 |
| 降级 | `reduced-motion`：延迟与位移归零，仅 120ms 不透明度；`pointer:coarse`：不绑 hover，图标按钮改常显 12px 文字或仅靠 `aria-label`（命中区仍 44×44）；无 JS：不浮现，`aria-label` 兜底 |
| 失败模式 | ① 光标横扫列表 → 120ms 停留门槛 + 240ms 内只允许 1 个标签；② 出视口 → 翻转后仍溢出则贴边 12px；③ 同元素有菜单/浮层 → 菜单打开瞬间标签 0ms 隐藏；④ 标签压住被说明对象 → 翻到右侧 12px |

## 2 · 下拉菜单 Menu —— 悬停展开、移开停 1 秒再收

| 阶段 | 触发条件 | 延迟 | 时长 | 位移 | 不透明度 | 曲线 |
|---|---|---|---|---|---|---|
| 展开 | trigger `pointerenter` | 80ms | 240ms | 面板 `−4px → 0px` | `0% → 100%` | `--easing-out` |
| 保持 | 光标在 trigger 或面板内 | — | — | 0px | 100% | — |
| 计时 | `pointerleave` 离开两者 | **1000ms** | — | 0px | 100% | — |
| 取消 | 1s 内移回 trigger / 面板 | — | 0ms | 回到 0px | 保持 100% | 不重播进场 |
| 收起 | 计时满 1000ms 且未移回 | 0ms | 160ms | `0px → −2px` | `100% → 0%` | `--easing-in` |

| 项 | 规格 |
|---|---|
| 方向 | 向下优先（`bottom-start`）；下方空间 < 面板高 +12px 则翻上；水平随 trigger 左沿对齐，右侧余量 <12px 翻右对齐；子菜单向右，不足翻左 |
| 面板 | 宽 `min(280px, 100vw − 24px)`、最大高 `min(420px, 60vh)`、内边距 8px、圆角 18px、项高 44px、项字号 16px（玻璃 K4 下限）、玻璃三件套齐全（`blur(12px)` + 1px 描边 + 顶边高光） |
| 遮罩 | 桌面 **0 遮罩**（遮罩会截断 hover 路径，1s 期内也不可点）；`pointer:coarse` 用 48% 遮罩 `rgb(12 11 14 / 48%)`，从 trigger 下沿起画，不盖 trigger 与面板，点遮罩=关闭 |
| 箭头 | 8px 方块 `rotate(45deg)` 指向 trigger 中心、缺口 8px、随面板同步 240ms；箭头不是唯一可发现性，trigger 恒带 6px chevron + `aria-expanded` |
| 允许 | 导航二级、筛选器、行内操作菜单、模型选择入口 |
| 禁止 | 主 CTA 下拉、训练页、危险操作菜单用 hover 展开（必须点击展开）、面板内再开面板 |
| 键盘 | Enter/Space 打开并聚焦第 1 项；`↓`/`↑` 移动、Home/End 首尾、`→` 进子菜单、`←` 回父级、Tab 关闭、Esc 关闭且焦点回 trigger；typeahead 500ms 窗口；`role="menu"` + `menuitem` + `aria-haspopup` + `aria-expanded` + `aria-controls` |
| 降级 | `reduced-motion`：打开 0ms 直接显示（无位移无淡入），1000ms 关闭延迟保留（那是行为不是动效）；`coarse`：取消 hover 展开，仅 tap 打开、点外部关闭，1s 延迟不生效，面板最高 50vh；无 JS：用原生 `<details>` 折叠列表 |
| 失败模式 | ① 触屏派发幽灵 `pointerenter` → 先 `matchMedia('(hover:hover) and (pointer:fine)')` 通过才绑 hover；② 计时器泄漏 → 全局只保留 1 个 `timerId`，`pointerdown` 外部、Esc、路由变化全部 `clearTimeout`；③ 菜单栏快速横移 → 400ms 内切兄弟菜单只换内容、不重播动画；④ 边缘裁切 → flip + 贴边 12px；⑤ 滚动错位 → 面板挂 trigger 容器内 `position:absolute`，禁 `fixed`；⑥ `focusout` 到 trigger 外 → 立即关闭，不等 1s |

## 3 · 光标聚光灯 Spotlight —— 跟随光标的一束光，突出当前对象

| 阶段 | 触发条件 | 延迟 | 时长 | 参数 |
|---|---|---|---|---|
| 追踪 | `pointermove`（rAF 节流） | 0ms | 连续 | 每帧向目标靠近 18%，60fps ≈ 90ms 时间常数 |
| 锚定 | 光标进入 `[data-spot]` | 0ms | 120ms | 中心 = `lerp(光标, 元素 box 中心, 30%)` |
| 淡入 | 首次进入文档 | 0ms | 240ms | 不透明度 `0% → 18%` |
| 淡出 | `pointerleave` / 焦点进浮层 | 0ms | 240ms | `18% → 0%` 并 `cancelAnimationFrame` |

| 项 | 规格 |
|---|---|
| 半径 | 默认 220px；被照元素对角 ≥480px 时 280px（两档写死，不做连续插值） |
| 软边 | 硬核 18%（0–18% 满不透明度）、软边 82%，`radial-gradient(circle, …)` 从 18% 处开始衰减到 100% 归零 |
| 上限 | 最大不透明度 18%、颜色 `#FF8F5A`、`pointer-events:none`、`z-index:3`、`isolation:isolate` |
| 混合 | **用 `mix-blend-mode:screen`**。不用 `overlay`（在 `#0C0B0E` 上把光压成灰）、不用 `plus-lighter`（Safari 17 前不支持，降级会闪断） |
| 不盖文字 | 层序 3 < 内容 20，文字永远画在光上面；光斑层 `pointer-events:none`，不参与命中测试 |
| 不降对比度 | 三点闸门：① 上限 18% 下，`#F2ECDE` 对合成底仍 13.6:1（原 16.6:1，均 ≥4.5:1）；② `mask-image` 用静态 SVG 把玻璃面与文字块 rect 抠成禁光区（只在 `ResizeObserver` 与断点变化时重算，不每帧）；③ CI 与真机取 P95 合成色复算，正文 ≥4.5:1、大字 ≥3:1 |
| 允许 | `(app)` 的深色照片区、卡片群、图表可悬停点、落地页主视觉区 |
| 禁止 | 玻璃面内部（暗场玻璃 + 光斑会把文字对比压到 4.5:1 以下，v2 §4.6 已实测 25% 光池时只有 2.30:1）、正文段、AI 流式文本区、训练页、亮纸场、分享卡静态渲染 |
| 键盘 | 无指针 → 关闭跟随，`:focus-visible` 元素改静态光圈（1px 描边 + 底色 +4%）；不模拟光标、不做键盘方向键移光 |
| 降级 | `reduced-motion`：关跟随与淡入，改焦点元素静态光圈（信息保留、位移取消，同 §8.5）；`pointer:coarse`：不渲染该层（无光标），省一次合成 |
| 失败模式 | ① 中端机叠加 `backdrop-filter` 掉帧 → 真机 P95 >4ms 即整页置 `data-fx="off"` 并移除该层；② 后台标签 → `visibilitychange` 停 rAF；③ 抠除后光斑缺角 → mask 边缘加 8px SVG 羽化，不留硬边；④ DPR 变化 → 只用 CSS px 传参，不传 device px；⑤ Safari 混合层与玻璃同栈 → 光斑层强制 `isolation:isolate` |

## 4 · 滚动渐显 Reveal —— 元素进入视口时渐显

| 阶段 | 触发条件 | 时长 | 位移 | 不透明度 | 曲线 |
|---|---|---|---|---|---|
| 触发 | `IntersectionObserver` 可见比 15%，底部 `rootMargin -12%` | 1 帧 | — | — | 下一帧再播，避开滚动同帧掉帧 |
| 进场 | 触发后 1 帧 | 480ms | `16px → 0px` | `0% → 100%` | `--easing-spring` |
| 错峰 | 同组第 n 项 | `+40ms × n` | 同上 | 同上 | n ≤ 8；第 9 项起 0ms 同帧 |
| 收尾 | 播完即 `unobserve` | — | — | 100% | 只播一次，前进/后退都不重播 |

- **参数**：位移 16px、错峰 40ms（`--motion-budget-stagger-step`）、上限 8 项（`--motion-budget-stagger-max`）、阈值 15%、`rootMargin` 底部 `-12%`。
- **允许**：`(app)` 卡片、`(marketing)` 段落块、列表行、折叠区内容。
- **禁止**：训练页、表格行、玻璃面板本体（会重算 blur）、`position:sticky` 元素、首屏 fold 内元素（已看见再播=假加载）。
- **键盘**：焦点进入未播元素时立即跳到 100%，禁止出现「看得见焦点框但看不见内容」。
- **降级**：`reduced-motion` → 位移 0px、时长 120ms 纯不透明度、无错峰；`coarse` → 保留（与指针无关）；无 JS → 不隐藏（见 §0 第 2 条）。
- **失败模式**：① JS 失败导致永久不可见 → 初始隐藏只由 `.fx-on` 造成，HTML 默认可见；② 图片无高度 → 必须 `aspect-ratio` 占位，禁止用渐显掩盖 CLS；③ 无 IO → 全部直接显示；④ iOS 地址栏伸缩抖动 → 底部 `-12%` + 触发后延 1 帧；⑤ 打印/导出 → `@media print` 强制 100%；⑥ 与 `content-visibility:auto` 冲突 → 二选一，选 IO。

## 5 · 倾斜卡片 Tilt —— 随鼠标微倾

| 阶段 | 触发条件 | 时长 | 角度 | 曲线 |
|---|---|---|---|---|
| 跟随 | `pointermove` 在卡内 | 120ms | 每轴 ≤2.5deg | `--easing-out` |
| 合成上限 | 双轴同时到边 | — | 向量模 ≤3.5deg（硬上限 4deg） | 超限按向量缩放，不逐轴硬裁 |
| 回中 | `pointerleave` | 480ms | `0deg` | `--easing-spring`，过冲 ≤2% |
| 焦点 | `:focus-visible` | 160ms | 锁 `0deg` | 改画 2px 外环 |

- **参数**：`rotateX = −(py − 0.5) × 5deg`、`rotateY = (px − 0.5) × 5deg`，两者各 clamp 到 ±2.5deg，再按向量模 clamp 3.5deg；`perspective: 900px`；`transform-style: preserve-3d` 只开一层。
- **允许**：仅 `(app)` 的**展示型卡片**——TaskCard、内容库卡、状态卡外框（不含数值块）、笔记卡。
- **数据卡判断：不允许。** 5 维区间条、Sparkline、任何含 mono 数字与刻度线的卡一律 `0deg`。理由两条：倾斜会把基线与刻度推成亚像素位移，读数误差不可接受（A1 测量优先）；「数据不说话只陈列」的立场不允许数据自己晃（A3）。
- **禁止**：主 CTA、玻璃面板（`backdrop-filter` + 3D 变换会重算模糊，中端机掉帧，且与玻璃跟随高光争同一偏移量）、表格行、<32px 图标、卡内 `position:fixed|sticky` 子元素、训练页。
- **键盘**：不做键盘倾斜；焦点只给 2px 外环，几何零变化。
- **降级**：`reduced-motion` → `0deg`，保留 hover 底色 +6% 与 1px 描边提亮（信息不丢、装饰去掉）；`coarse` → 关闭倾斜，改 `:active` 的 `scale(0.995)` + 80ms，不用陀螺仪（权限、耗电、与「测量仪器」定位冲突）；`hardwareConcurrency ≤4` 或 `deviceMemory ≤4` → 关闭。
- **失败模式**：① 与 §7.5 破格静态旋转叠加 → 破格 `rotate(≤0.4deg)` 放外层 wrapper、tilt 放内层，外层静内层动，角度不累加；② 卡内 fixed/sticky 失效 → 直接在规范层禁止；③ 快速进出抖动 → 用可打断的 CSS `transition`，不用 JS 缓动队列；④ 卡片有 1px 描边时边缘缝隙 → 内层 `scale(1.001)` 补齐 0.001 倍；⑤ 与磁吸同元素 → 见 §7，Tilt 胜。

## 6 · 磁吸按钮 Magnet —— 靠近时轻微吸附

| 阶段 | 触发条件 | 时长 | 位移 | 曲线 |
|---|---|---|---|---|
| 吸附 | 光标到按钮 box 距离 `d < 56px` | 120ms | `4px × sqrt(1 − d/56px)` | `--easing-out` |
| 归零 | `d ≥ 56px`，或光标进入按钮 box | 80ms | `→ 0px` | `--easing-out` |
| 回弹 | 离开半径 | 480ms | `→ 0px` | `--easing-spring`，过冲 ≤2% |
| 按下 | `pointerdown` | 80ms | 强制 `0px` | `--easing-out` |

- **参数**：吸附半径 56px（<40px 感知不到，>72px 会抢光标）；最大位移 4px；曲线采样——`d=56px→0px`、`d=28px→2.8px`、`d=8px→3.7px`；方向朝按钮 box 中心。
- **只对哪些元素**：每屏 ≤2 个——① 主 CTA（全屏唯一 primary）② 底部 Tab 当前项。
- **不影响热区与无障碍（硬做法）**：位移只作用于内部视觉层 `.magnet-visual`，`<button>` 外壳 box 完全不参与 `transform`，因此 `getBoundingClientRect()`、命中测试、焦点框、`aria-*` 全部不变；焦点外环画在外壳上，不随位移抖。位移被容器 `overflow` 裁时改为向外侧单项吸附，禁止把视觉推出视口。
- **禁止**：危险/删除按钮（不可逆操作不得被吸过去）、文字链接、表单控件、菜单项、<44px 目标、训练页。
- **键盘**：键盘路径零位移（无指针即无吸附），`:focus-visible` 2px 外环；Tab 顺序与触发顺序不受影响。
- **降级**：`reduced-motion` → 位移 `0px`，保留 hover 底色 +6% 与 80ms 按压；`coarse` → 关闭吸附，保留 `:active` 的 `translateY(1px)`（§8.4）；无 JS → 纯 CSS hover/active，功能不缺。
- **失败模式**：① 与 §8.4「按钮 hover 无位移」冲突 → 裁决为吸附只发生在**靠近阶段**（光标未进 box），进 box 后 80ms 归零，两段不重叠；② 快速掠过多按钮 → 每帧只允许 1 个最近目标，其余立即归零；③ 按下瞬间仍在移动造成 mistap → `pointerdown` 立即归零（80ms）；④ 与聚光灯同元素 → 光斑中心取外壳 box 中心，不取位移后的视觉中心。

## 7 · 冲突矩阵

**唯一优先级（高 → 低，高序不让位）**：
**① 菜单 Menu ② 滚动渐显 Reveal ③ 倾斜卡 Tilt ④ 磁吸按钮 Magnet ⑤ 光标聚光灯 Spotlight ⑥ 悬停标签 HoverLabel**

判定两步，对所有 15 组通用：**第 1 步** 两者争同一 CSS 属性、同一几何基准或同一 z 层 → 高序胜、低序让位；**第 2 步** 争不同属性 → 共存，但几何基准由高序定义。标「共存」的 4 组没有让位，只有基准归属。

| 组合 | 结果 | 落地约束 |
|---|---|---|
| 标签 × 菜单 | 菜单胜 | 菜单打开瞬间标签 0ms 隐藏；关闭后光标仍在结构上则重走 120ms |
| 标签 × 聚光灯 | 聚光灯胜（共存） | 光斑 mask 抠除标签 rect；标签 z=30 不进混合层 |
| 标签 × 渐显 | 渐显胜 | 入场未完成不派发标签；结束后 0ms 起算 120ms |
| 标签 × 倾斜 | 倾斜胜 | 倾斜卡内不挂浮现标签，改 12px 常显 micro 标签 |
| 标签 × 磁吸 | 磁吸胜（共存） | 标签锚按钮外壳 box，不跟随 4px 视觉位移 |
| 菜单 × 聚光灯 | 菜单胜 | 打开 → 光斑 240ms 淡出 0%；关闭后 240ms 恢复 |
| 菜单 × 渐显 | 菜单胜 | 打开菜单时同屏 reveal 直接跳到终态（0ms） |
| 菜单 × 倾斜 | 菜单胜 | 触发菜单的卡片锁 0deg 并保持 hover 态直到关闭 |
| 菜单 × 磁吸 | 菜单胜 | 菜单展开 → 磁吸 80ms 归零 |
| 聚光灯 × 渐显 | 渐显胜 | 入场 480ms 内光斑 0%，结束后 240ms 淡入 |
| 倾斜 × 渐显 | 渐显胜 | 入场期间 0deg，结束 +120ms 恢复 |
| 磁吸 × 渐显 | 渐显胜 | 入场结束前位移恒 0px |
| 倾斜 × 磁吸 | 倾斜胜 | 同元素禁共存（tilt 目标不得同时是 magnet 目标）；异元素各自独立 |
| 倾斜 × 聚光灯 | 倾斜胜（共存） | 光斑不画在卡面，只画卡外 12px 外圈辉光 |
| 磁吸 × 聚光灯 | 磁吸胜（共存） | 光斑中心取外壳 box 中心，不取位移后视觉中心 |

**主 CTA 三效同时命中（真实可达组合，Tilt 不参与）**：`t=0` 光标距 CTA 48px → 磁吸 1.5px、光斑中心向 CTA box 中心收 30%、标签不出现（CTA 有文字）。`t=120ms` 光标进 box → 磁吸 80ms 归零、hover 底色 +6%、光斑完成锚定。`t=360ms` 光标离开 → 磁吸 480ms spring 回 0px、光斑 240ms 淡出。若该 CTA 被误配成倾斜卡 → 按序 Tilt 胜：卡片保持 0deg，磁吸与光斑照常。

## 8 · 六效果 token 表（可直接抄进 `tokens.css`）

```css
:root {
  /* 1 悬停标签 */
  --fx-label-in-delay: 120ms; --fx-label-in-dur: 160ms; --fx-label-in-dy: 4px;
  --fx-label-out-delay: 80ms; --fx-label-out-dur: 120ms; --fx-label-out-dy: -2px; --fx-label-z: 30; --fx-label-fs: 13px; --fx-label-win: 240ms;
  /* 2 下拉菜单 */
  --fx-menu-open-delay: 80ms; --fx-menu-in-dur: 240ms; --fx-menu-in-dy: 4px;
  --fx-menu-close-delay: 1000ms; --fx-menu-out-dur: 160ms; --fx-menu-out-dy: -2px; --fx-menu-w: 280px; --fx-menu-h: 420px; --fx-menu-h-vh: 60vh;
  --fx-menu-item-h: 44px; --fx-menu-item-fs: 16px; --fx-menu-edge: 12px; --fx-menu-arrow: 8px; --fx-menu-scrim: 48%;
  /* 3 聚光灯 */
  --fx-spot-r: 220px; --fx-spot-r-lg: 280px; --fx-spot-core: 18%; --fx-spot-soft: 82%;
  --fx-spot-alpha: 18%; --fx-spot-lerp: 18%; --fx-spot-dur: 240ms; --fx-spot-weight: 30%; --fx-spot-z: 3; --fx-spot-rgb: 255 143 90; --fx-spot-feather: 8px;
  /* 4 滚动渐显 */
  --fx-reveal-dy: 16px; --fx-reveal-dur: 480ms; --fx-reveal-stagger: 40ms; --fx-reveal-stagger-max: 8; --fx-reveal-ratio: 15%; --fx-reveal-margin: -12%;
  /* 5 倾斜卡 / 6 磁吸按钮 */
  --fx-tilt-axis: 2.5deg; --fx-tilt-sum: 3.5deg; --fx-tilt-persp: 900px;
  --fx-tilt-in-dur: 120ms; --fx-tilt-out-dur: 480ms; --fx-magnet-r: 56px; --fx-magnet-max: 4px; --fx-magnet-in-dur: 120ms; --fx-magnet-out-dur: 480ms;
}

@media (prefers-reduced-motion: reduce) {
  :root {
    --fx-label-in-delay: 0ms; --fx-label-in-dur: 120ms; --fx-label-in-dy: 0px; --fx-label-out-delay: 0ms; --fx-label-out-dy: 0px; --fx-label-win: 0ms;
    --fx-menu-in-dur: 0ms; --fx-menu-in-dy: 0px; --fx-menu-out-dur: 0ms; --fx-spot-alpha: 0%; --fx-spot-lerp: 0%;
    --fx-reveal-dy: 0px; --fx-reveal-dur: 120ms; --fx-reveal-stagger: 0ms; --fx-reveal-stagger-max: 1;
    --fx-tilt-axis: 0deg; --fx-tilt-sum: 0deg; --fx-magnet-max: 0px;
  }
}

@media (hover: none), (pointer: coarse) {
  :root { --fx-spot-alpha: 0%; --fx-magnet-max: 0px; --fx-tilt-axis: 0deg;
          --fx-menu-open-delay: 0ms; --fx-menu-close-delay: 0ms; --fx-label-in-delay: 0ms; }
}

[data-fx="off"] { --fx-spot-alpha: 0%; --fx-magnet-max: 0px; --fx-tilt-axis: 0deg; }
```

**接入检查**：六效果用到的动效时长只有五档 80/120/160/240/480ms，必须分别等于 `--duration-press` / `--duration-fast` / `--duration-base` / `--duration-move` / `--duration-reveal`，不许出现第 6 档；`--fx-menu-close-delay: 1000ms` 是 hover 意图计时器（行为参数，不是动效时长），不参与档位校验；`--fx-spot-alpha` 超过 18% 或 `--fx-magnet-max` 超过 6px 由 stylelint 报错（写进 `declaration-property-value-disallowed-list`）。
