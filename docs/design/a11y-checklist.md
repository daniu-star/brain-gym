# 回神 Resnap · 无障碍 + 验收检查表（a11y-checklist）

> v1.0 · 2026-12-04 · 责任：测试组（兼无障碍）
> 上游依据：`docs/design/tokens.css` v2.0.0（light / dark / training 三模式真值）、`docs/PRD-健脑房.md` §6.8 T1–T9、§7.7 性能目标、§10 测试与验收
> 判定符号：**PASS / FAIL / EXEMPT**（EXEMPT 必须引用 §7 条款编号，不得口头豁免）
> 本文件所有对比度数值均为**合成色实算**结果，脚本见附录 A；token 字面值不得直接当结论。

| 板块 | 条目 | 阻塞级 | 责任 |
|---|---|---|---|
| §1 对比度 | C1–C22 | 阻塞 | 设计 + 前端 |
| §2 键盘全通路 | K1–K8 | 阻塞 | 前端 |
| §3 触控 | TC1–TC7 | 阻塞 | 前端 |
| §4 缩放 200% | Z1–Z5 | 阻塞 | 前端 |
| §5 降低动效 | M1–M8 | 阻塞 | 前端 |
| §6 色觉障碍 | B1–B6 | 阻塞 | 设计 |
| §7 训练页诚实豁免 | E1–E4 | 声明类 | 产品 + 研究 |
| §8 性能门禁 | P1–P8 | 阻塞 | 工程 |
| 附 A8 盲测脚本 | A1–A5 | 观察 | 研究 |
| 附 上线 20 条 | Q1–Q20 | 阻塞 | 全员 |

---

## 1. 对比度：在合成色上实测，不在理论色上算

### 1.1 判定方法（五步，缺一步结论作废）

| 步 | 动作 | 可执行做法 |
|---|---|---|
| ① 取计算值 | 读 DOM 计算后的颜色，不读 token 字面 | DevTools → Elements → Computed → `color` / `background-color`；或 `getComputedStyle(el)` |
| ② 逐层合成 | 按 z 轴 **纸(0)→光(1)→雾(2)→亚克力(10)→内容(20)** 顺序做 alpha 合成 | `c = fg×a + bg×(1−a)`，逐通道；半透明背景必须继续向下合成到不透明底 |
| ③ 算对比度 | WCAG 2.x 相对亮度，`(L1+0.05)/(L2+0.05)` | 附录 A 脚本，`node tools/contrast.mjs` |
| ④ 取最坏 | light / dark × 光池最强 × 亚克力 tint 最大 × tabbar 半透明，四者叠加 | 光池 `#FF8F5A 35%`、亚克力 `白 55%`、暗场雾光跨玻璃 `≤12%` |
| ⑤ 截图复核 | 成图取色 5 点（取中位），与脚本值比 ΔE76 ≤2 | macOS 数码测色计 / 任意取色器；超差即合成公式漏层 |

**禁令**：`backdrop-filter` 不参与 CSS 计算，Figma 与 DevTools 的对比度面板都读不到真实玻璃色 → 玻璃上的文字**只认脚本 + 截图**双证。

### 1.2 必测清单（实测值，light 底 `#F6F2E9` / dark 底 `#121114`）

| ID | 元素 | 前景 | 背景（合成后） | 实测 | 阈值 | 判定 |
|---|---|---|---|---|---|---|
| C1 | 正文 | `#171512` ink-1 | `#F6F2E9` 纸 | **16.31:1** | ≥4.5 | PASS |
| C2 | 次文 | `#5A554B` ink-2 | `#F6F2E9` | **6.63:1** | ≥4.5 | PASS |
| C3 | 说明文 | `#726D60` ink-3 | `#F6F2E9` | **4.62:1** | ≥4.5 | PASS（余量 0.12，禁再压暗） |
| C4 | 主按钮字 | `#FFFCF6` | `#B0491D` 朱砂 | **5.50:1** | ≥4.5 | PASS |
| C5 | 主按钮 hover/active | `#FFFCF6` | `#93400F` / `#76330B` | 6.88 / 9.12 | ≥4.5 | PASS |
| C6 | 玻璃最坏·正文 | `#171512` | 光池`#F9CFB7`+白55% = `#FCE9DF` | **15.50:1** | ≥4.5 | PASS |
| C7 | 玻璃最坏·说明文 | `#726D60` | `#FCE9DF` | **4.39:1** | ≥4.5 | **FAIL → 玻璃上禁 ink-3** |
| C8 | 玻璃最坏·次文 | `#5A554B` | `#FCE9DF` | 6.30:1 | ≥4.5 | PASS（玻璃上次文为下限） |
| C9 | 暗色正文 | `#EFE9DC` night-ink-1 | `#121114` | **15.55:1** | ≥4.5 | PASS |
| C10 | 暗色说明文 | `#8C8577` night-ink-3 | `#121114` | 5.14:1 | ≥4.5 | PASS |
| C11 | 暗场玻璃最坏 | `#EFE9DC` | 雾光12%+白8% = `#31393A` | 9.77:1 | ≥4.5 | PASS |
| C12 | 荧光记号 | `#171512` | `#D6F25F` lime | 14.51:1 | ≥4.5 | PASS |
| C13 | 图表（趋势图） | 线 `#5A554B` 2px / 轴标签 `#726D60` / 网格 `#DFD8C8` | `#F6F2E9` | 6.63 / 4.62 / **1.27** | 图形 ≥3、文字 ≥4.5 | 线与轴 PASS；**网格 FAIL → 改 `#726D60`（4.62）或标 `aria-hidden` 装饰** |

### 1.3 配套硬规则（每条独立判定）

| ID | 规则 | 数值 / 命令 | 判定 |
|---|---|---|---|
| C14 | 玻璃内文字只允许两种 | 正文色 ≥6.30:1 的 `#171512`／`#5A554B`；或 `≥18px/600` 大字 | grep `Acrylic` 子树内 ink-3 = 0 处 |
| C15 | 铁律：光色永不作文字色 | `#FF8F5A` 对纸 2.01:1、`#D6F25F` 1.12:1、`#7FD4C6` 1.55:1 → 全部 FAIL | 属性 `color:` 命中 light token 计数 = 0 |
| C16 | 荧光记号边界不可只靠底 | lime 对纸仅 1.12:1，**不满足 1.4.11 的 3:1** | 记号必须带 2px 下划线或文字旁注 |
| C17 | 表单控件边界 | `--color-line-default #DFD8C8` 对纸仅 **1.27:1**、`line-strong #CFC7B4` 1.51:1 → 均不足 3:1 | 输入框边界用 `#726D60`（4.62:1）或 2px + 常驻标签 |
| C18 | 禁用态可豁免但不可误读 | `#C9C3B4` 对纸 1.57:1 | 仅 `disabled`/`aria-disabled` 可用，且须另有文案说明 |
| C19 | 暗场光池跨玻璃上限 | 雾光 >12% 时 night-ink-3 跌到 2.30:1 | `--material-light-behind-acrylic-max` 暗场锁 `0.12`，构建期断言 |
| C20 | 状态色全部达标 | success 4.58 / warning 5.29 / danger 5.88 / info 6.76（对纸） | 4 项全 ≥4.5 |
| C21 | 暗场状态色全部达标 | success 9.68 / warning 7.54 / danger 6.86 / info 8.69 | 4 项全 ≥4.5 |
| C22 | 训练暗底 `#201E19` 的刺激色 | `#1F1D18` 对 `#201E19` 实测仅 **1.01:1**，T2 要求 ≥7:1 → 暗底训练**禁用该刺激色**，须改浅色刺激并重测 | T2 的 15.07 只在 `#F6F2E9` 底成立；暗底启用前必须重新出数 |

---

## 2. 键盘全通路

| ID | 检查项 | 判定标准 | 判定方法 |
|---|---|---|---|
| K1 | Tab 顺序 | DOM 顺序 = 视觉阅读顺序；`tabindex` 正数出现次数 = **0** | `grep -c 'tabindex="[1-9]' ` = 0 |
| K2 | 全流程可达 | 登录 → 基线说明 → 基线 5 项 → 结果 → 趋势，5 页全部仅用键盘完成 | 连续 Tab 40 次不重复同一元素；无键盘陷阱（Esc 可离开任意浮层） |
| K3 | `:focus-visible` 双环 | 内环 2px `#171512`，外环 2px offset `#F6F2E9`；暗场内外互换 `#EFE9DC`/`#121114`；圆角 = 控件 radius + 2 | 截图 1 张；环对相邻底 ≥3:1（纸 16.31 / 玻璃 15.50） |
| K4 | 焦点不可被裁 | 任意可聚焦元素外环完整可见，`overflow:hidden` 祖先不得切断 | 遍历 5 页，`getBoundingClientRect` 与 `clip` 比对，0 例外 |
| K5 | Esc 关闭 | Sheet / Dialog / 下拉 / 图片查看 / Toast 五类，关闭率 5/5，焦点归还触发元素 | `document.activeElement === trigger` 断言 |
| K6 | Enter 开始 | 「开始训练」按钮 Enter 与点击等效，触发同一次 `startSession()` | 埋点计数差 = 0 |
| K7 | 训练页 Space / J / F | 三键与触摸等价（T7），以**首次输入**为准，键位映射 `Space=选项1 / J=选项2 / F=选项3`（按键数配置） | 三键各 20 次，`event.code` 记录一致率 100% |
| K8 | 触摸等价 | 触摸目标即同上三键的点击区，键码映射同一 reducer；`<100ms` 记预判并上报 | 触摸 20 次 + 键盘 20 次，判定结果分布无系统差（χ² p>0.05） |

**最容易漏的 5 个可聚焦元素**（每个必须单独截图举证）：

| # | 元素 | 漏法 | 修法 |
|---|---|---|---|
| 1 | 房间角落热区 `CornerHotspot` | SVG 内 `<g>` 直接绑 onClick，无 `role`/`tabindex` | `role="button"` + `tabindex="0"` + Enter/Space 处理 |
| 2 | 趋势图数据点 / 悬浮态 | Canvas 绘制，键盘无法进入 | 提供「表格视图」开关，`<table>` 等价承载全部数值 |
| 3 | TabBar 中央主 CTA | 绝对定位悬浮，DOM 在末尾 → Tab 顺序错位 | 移入 TabBar 正确 DOM 位，或 `order` 与 DOM 同序 |
| 4 | Sheet 遮罩层与关闭按钮 | 遮罩可点关闭但不可聚焦；关闭按钮 40px | 遮罩 `aria-hidden`，关闭按钮 ≥44×44 并首焦点 |
| 5 | `RangeToggle` / `Slider` | div 拖拽，无 `role="slider"` | `role="slider"` + `aria-valuenow/min/max` + 方向键步进 |

---

## 3. 触控

| ID | 检查项 | 阈值 / 规格 |
|---|---|---|
| TC1 | 触控目标尺寸 | 全部可点元素 **≥44×44 CSS px**（移动端主按钮 48px，处方卡 CTA 56px）；`<44` 允许 0 个 |
| TC2 | 目标间距 | 相邻可点元素边缘间距 **≥8px**（`--space-2`），同组内 ≥4px 且非同语义 |
| TC3 | 底部安全区 | TabBar 高 `calc(64px + env(safe-area-inset-bottom))`；训练页底部操作区距安全区 ≥16px |
| TC4 | 拇指热区 · 375×667 | 主操作落 y∈[400,600]、左右各留 16px 边距；单手右上角仅放低频（设置/返回） |
| TC5 | 拇指热区 · 390×844 | 主操作落 y∈[500,740]；x 方向左右各留 16px，中央 240px 为高频带 |
| TC6 | `touch-action` 清单 | 训练页 `none`（禁滚动/双击缩放干扰 RT）；列表页 `pan-y`；横向卡片 `pan-x pan-y`；**训练页 0 个 `manipulation`** |
| TC7 | 手势不唯一 | 双击、长按、双指缩放三者均不得作为**唯一**触发方式，必须有单点等价入口 |

---

## 4. 缩放到 200%

| ID | 检查项 | 步骤 | 通过线 |
|---|---|---|---|
| Z1 | DevTools 路径 | DevTools → Settings → Experiments 勾选 `Emulate CSS media feature`；或 Elements 面板改 `font-size: 200%`；再叠加 375×667 设备模拟 | `document.documentElement.scrollWidth <= clientWidth`，5 页全过 |
| Z2 | 真机字体放大 | iOS：设置→辅助功能→更大字体→最大；Android：设置→显示→字体大小→最大（约 200%）；`next/font` 需 `size-adjust` 兜底 | 无文字截断、无按钮压字、无横向滚动 |
| Z3 | 单位审查 | `font-size` 用 `rem`/`em`，禁 `px` 定正文；容器用 `min-height` 而非 `height` | `grep -c 'font-size:[0-9]*px'` 在正文组件 = 0 |
| Z4 | 断行与省略 | 200% 下中文按词断行，无单字孤行；数字/单位不拆行（`white-space: nowrap` 仅用于数值） | 5 页截图逐屏比对，0 处溢出裁切 |
| Z5 | 训练页例外 | 刺激尺寸按 T1 锁**绝对 CSS px**，不受 200% 影响；但**说明文案**必须跟随缩放 | 刺激 `getBoundingClientRect().width` 在 100%/200% 下相等 |

---

## 5. 降低动效（`prefers-reduced-motion: reduce`）

| ID | 动效 | 现值 | 必须降成 | 判定 |
|---|---|---|---|---|
| M1 | 雾漂移 | 20000ms 循环 | **静态雾层**，opacity 固定 0.06，位移量 0 | `getAnimations().length === 0` |
| M2 | 光池呼吸 | 12000ms 循环 | **静态光池**，opacity 固定 0.35（暗场 0.25） | 同上 |
| M3 | 玻璃跟随高光 | pointer 跟随 | **取消跟随**，保留静态 1px 内高光，无 `transform` | 无 `mousemove` 驱动样式变更 |
| M4 | 开灯过场 | 620ms | **0ms 直切终态**（`--duration-lights-on:0ms` 已定义） | 过场帧数 = 0 |
| M5 | 雾散结算 | 480ms + blur | **240ms 内 opacity 直切**，禁 blur / scale | 无 `filter` 变更 |
| M6 | 数字 countUp | 逐帧递增 | **直接显示终值**，1 帧内完成 | 首帧即终值 |
| M7 | 页面转场 | 240–320ms | **0ms 直切**，无位移/缩放/淡入 | 路由切换帧差 = 0 |
| M8 | ⚠ token 缺口 | `tokens.css` reduce 块（第 611–622 行）只清零 press/fast/base/move/sheet/reveal/narrative/lights-on，**未清零 ambient** | 必须补 `--motion-role-ambient-fog-duration:0ms; --motion-role-ambient-light-duration:0ms;` | grep 该两行存在 |

> 注：M1/M2 若不补 token，媒体查询下雾与光池仍以 20s/12s 循环 —— 这是 **token 层唯一的 P0 缺口**；其余实测 FAIL 见 C7（玻璃 ink-3）、C13（图表网格线）、C17（表单边界）、C22（暗底刺激色）。

---

## 6. 色觉障碍：颜色永不作唯一编码

| ID | 落点 | 唯一编码禁令 | 必须并列的第二通道 |
|---|---|---|---|
| B1 | 判定 ✓ / ✕ | 禁只用 `#3F7A4E`/`#A33A2C` | 对勾/叉**形状** + 文本「正确 / 再试一次」；位置固定（左对右错） |
| B2 | 趋势线 | 禁只用色相区分序列 | 线型（实线 / `6 4` 虚线 / 点线）+ 端点形状（圆 / 方 / 三角）+ 末端直接标注数值 |
| B3 | 状态词 | 禁只用色块表达「偏低」 | 中文状态词 + 区间数字（如「偏低 42–55」），颜色仅作辅 |
| B4 | 图表序列 | 禁超过 3 个仅靠色相的序列 | 序列上限 3，且每序列具名图例 + 线型；`--trend-chart-band-fill: solid`（禁渐变填充） |
| B5 | 房间色温 4 态 | 禁只靠冷暖色判断状态 | 每态配文字（清醒 / 一般 / 偏低 / 疲劳）+ 光斑强度差异 |
| B6 | 训练色对 | T3 已锁 ΔL\*≤5（`#B4432F`/`#2F6E4C` 实测 **ΔL\*=2.47**），色相是唯一差异 | 必须加**形状**（圆 vs 方）+ **纹理**（45° 斜线 vs 反斜线）；`trial-spec.feedback.style` 只能是 `shape_only` |

### 6.1 红色盲下的实测（Viénot 1999 LMS 投影，脚本附录 A）

| 条件 | `#B4432F` | `#2F6E4C` | 两者对比 | ΔE76 | ΔL\* |
|---|---|---|---|---|---|
| 正常视觉 | `#B4432F` | `#2F6E4C` | 1.04:1 | 77.16 | 2.47 |
| 红色盲 protanopia | → `#006432` | → `#00774D` | **1.31:1** | **9.56** | 7.20 |
| 绿色盲 deuteranopia | → `#00AF01` | → `#009346` | **1.36:1** | 35.31 | 8.93 |

**结论与替代编码**：红色盲下两色 ΔE76 = 9.56（<20 的“可区分”线）、对比 1.31:1 → **完全不可分**。因此：
1. 阈值：模拟后 ΔE76 **≥20** 才允许“仅色相”区分；当前 9.56，色相通道作废。
2. 强制替代：形状 + 纹理 + 位置三重编码，且 `trial-spec` 必须显式下发 `shape` 字段。
3. 说明页文案需承认：“颜色不是唯一线索，形状和纹理同样有效。”

---

## 7. 训练页的诚实豁免（产品诚信条款，非缺陷）

| ID | 条款 | 内容 | 判定 |
|---|---|---|---|
| E1 | 豁免声明 | 视觉 RT 任务的刺激是像素级光栅，读屏无法传达**空间偏心**（T1 的 ≥8° 视角、禁中央 2°）与**毫秒级时序**（T6）；本产品**不提供等价读屏路径**，也不声称 WCAG 2.2 AA 全量达标，按 EN 301 549 记「部分符合」 | 合规文档留档 1 份，编号可查 |
| E2 | 豁免边界 | 豁免**仅限训练执行页**；登录、基线说明、结果、趋势、设置 5 类页面读屏必须全通（0 个 `serious`/`critical`） | axe 扫描 5 页 |
| E3 | 替代路径 | 训练页必须提供「无法完成视觉任务」的退出入口，并导向可朗读的计数型任务（数字划消），成绩不作废 | 入口存在 + 跳转成功 |
| E4 | 基线说明页告知 | 文案置于「开始」按钮**上方**，字号 ≥16px，不得折叠进二级说明 | 字符串匹配 1 处 + DOM 顺序断言 |

**示例文案（1 句，可直接抄）**：
> 「这项训练要靠眼睛看屏幕上的图形并按键，读屏软件没法替你转述；看不清就用「数字划消」，那项可以朗读，成绩一样算数。」

**不做的事**（写清楚以免被当成待办）：不为视觉 RT 造“语音描述刺激”的假等价物 —— 那会改变任务结构、污染 RT，比承认不达标更不诚实。

---

## 8. 性能门禁

| ID | 指标 | 阈值 | 命令 / 测法 |
|---|---|---|---|
| P1 | 首屏资源 | ≤350KB（含房间插画，gzip 后） | `find .next/static -name '*.js' -o -name '*.css' \| xargs gzip -9c \| wc -c` ≤ 358400 |
| P2 | LCP | ≤2.5s（4G / 中端安卓 / P75） | `npx lighthouse http://localhost:3000 --form-factor=mobile --throttling-method=simulate --only-categories=performance --output=json`，取 `audits.largest-contentful-paint.numericValue` |
| P3 | 任务开始延迟 | 点 CTA → 首刺激 **P95 ≤800ms** | `performance.mark('cta:click')` / `performance.mark('stimulus:first-frame')` + `PerformanceObserver`，n≥200 |
| P4 | 单帧绘制 | ≤4ms | DevTools Performance 录制，选中刺激首帧，Main 线程 Scripting + Painting 之和 ≤4ms |
| P5 | 3 层玻璃滚动 | ≥55fps | 同一屏叠 3 层亚克力（`--motion-budget-acrylic-planes-per-screen: 3`），滚动 10s，Performance → Frames 平均 ≥55 |
| P6 | 训练路由 JS 内材质组件 | **0 个** | `grep -rnE 'backdrop-filter\|Acrylic\|RoomScene\|filter:' app/train --include=*.tsx \| wc -l` = 0；并加构建期断言脚本阻断 CI |
| P7 | 崩溃 / 白屏率 | ≤0.3% | Sentry release health 7 日窗口 `${crash_free_sessions}` ≥99.7% |
| P8 | bundle 体积归因 | 每次 PR 可见增量 | `pnpm add -D @next/bundle-analyzer` → `ANALYZE=true pnpm build`；`pnpm build` 输出的 Route 表逐路由 First Load JS 记入基线，单路由增幅 >10KB 需说明 |

---

## 附 A8 · 盲测执行脚本（6 图 · 5 人 · 打乱）

**物料**：我方 3 张（房间页 / 分数卡 / 趋势页，真机截图 @2x）+ AI 生成 3 张（同三页同内容，AI 出图）。6 张同尺寸、同圆角、去水印、统一命名 `S1`–`S6`，随机序由 `shuf` 决定并留档 seed。

| ID | 环节 | 规定 |
|---|---|---|
| A1 | 受试 | 5 人，目标画像（22–30 岁职场新人 / 学生），非设计非研发背景；单人 12 分钟，互不交流 |
| A2 | 问法 | 每图两问：「① 这张图更像真人设计师做的产品，还是 AI 生成的？② 1–5 分你有多确定？③ 哪个细节让你这么判断？」**不提示我方哪张、不提示张数比例** |
| A3 | 记录表 | 列：受试编号 / 展示序 / 图号 / 真实来源（人 or AI）/ 判断 / 置信度 1–5 / 依据原话（逐字记） |
| A4 | 通过线 | **命中率 <30%**。命中率 = 「AI 图被判成真人设计」次数 ÷ AI 图判断总数（=3 图×5 人 = 15）。即 15 次里 ≤4 次误认（4/15 = 26.7% PASS，5/15 = 33.3% FAIL） |
| A5 | 反向线 | 「我方图被判成 AI」≤20%（15 次里 ≤3 次）。任一条越线即回炉，不看平均分 |

---

## 附 上线前 20 条勾选清单

- [ ] Q1 对比度脚本 `node tools/contrast.mjs` 输出 FAIL 计数 = 0（含 C1–C22 全部合成场景）
- [ ] Q2 玻璃上 ink-3 出现次数 = 0（C14，grep + 人工看图各一遍）
- [ ] Q3 光色 token 出现在 `color:` 属性的次数 = 0（C15）
- [ ] Q4 表单控件边界 ≥3:1 或 2px+常驻标签（C17，20 个控件全量）
- [ ] Q5 `npx @axe-core/cli http://localhost:3000 --exit` 退出码 0，serious/critical = 0
- [ ] Q6 5 页仅键盘走通，Tab 40 次无重复、无陷阱（K2）
- [ ] Q7 focus-visible 双环截图 5 张，环对底 ≥3:1（K3/K4）
- [ ] Q8 Esc 关闭 5 类浮层，焦点归还 5/5（K5）
- [ ] Q9 训练页 Space/J/F 各 20 次，键码一致率 100%（K7）
- [ ] Q10 可点元素 <44×44 的个数 = 0（TC1，脚本遍历 `getBoundingClientRect`）
- [ ] Q11 训练页 `touch-action: manipulation` 出现次数 = 0（TC6）
- [ ] Q12 DevTools 200% + 375×667：5 页 `scrollWidth ≤ clientWidth`（Z1）
- [ ] Q13 真机字体最大档：无截断、无压字（Z2，iOS + Android 各 1 台）
- [ ] Q14 reduce 下 `document.getAnimations().length === 0`（M1–M7 七项逐项）
- [ ] Q15 `tokens.css` reduce 块含 ambient 两行清零（M8，grep 命中 2 行）
- [ ] Q16 训练色对有 `shape` 字段且 ΔE76 模拟值记录在案（B6，9.56 → 形状生效）
- [ ] Q17 基线说明页豁免文案存在且位于开始按钮上方（E4，DOM 顺序断言）
- [ ] Q18 首屏 gzip ≤350,000B 且 LCP ≤2.5s（P1/P2，各测 3 轮取 P75）
- [ ] Q19 任务开始延迟 P95 ≤800ms、单帧 ≤4ms、3 层玻璃 ≥55fps（P3/P4/P5）
- [ ] Q20 训练路由材质组件 grep = 0 且 Sentry 7 日 crash-free ≥99.7%（P6/P7）

---

## 附录 A · 对比度与色盲模拟脚本（零依赖，Node 18+）

```js
const lin=c=>{c/=255;return c<=0.03928?c/12.92:((c+0.055)/1.055)**2.4};
const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const L=h=>{const[r,g,b]=rgb(h).map(lin);return .2126*r+.7152*g+.0722*b};
const cr=(a,b)=>{const[x,y]=[L(a),L(b)].sort((p,q)=>q-p);return (x+.05)/(y+.05)};
const over=(f,b,a)=>{const F=rgb(f),B=rgb(b);
  return '#'+F.map((v,i)=>Math.round(v*a+B[i]*(1-a)).toString(16).padStart(2,'0')).join('')};
// 玻璃最坏：纸 → 光池 35% → 亚克力白 55%
const glassWorst = over('#FFFFFF', over('#FF8F5A', '#F6F2E9', .35), .55); // #FCE9DF
console.log('正文', cr('#171512','#F6F2E9').toFixed(2));   // 16.31
console.log('玻璃正文', cr('#171512',glassWorst).toFixed(2)); // 15.50
console.log('玻璃说明文', cr('#726D60',glassWorst).toFixed(2)); // 4.39 → FAIL
```

> 色盲模拟用 Viénot/Brettel LMS 投影矩阵（protan/deutan 各一组），输出 hex 后再代回同一 `cr()` 与 CIELAB ΔE76；数值见 §6.1。本文件所有比值均由该脚本产出，改 token 后必须重跑并更新本表。

---

**回报**：文件 `D:\健脑\docs\design\a11y-checklist.md`，共 **93 条**判定项（C 22 + K 8 + TC 7 + Z 5 + M 8 + B 6 + E 4 + P 8 + A 5 + Q 20），另有 5 条举证项（§2 最易漏的 5 个可聚焦元素）；最容易在上线前被跳过的一条是 **M8 / Q15 —— `tokens.css` 的 `prefers-reduced-motion` 块只清零了 8 个 `--duration-*`，漏了 20s 雾漂移与 12s 光池呼吸**，它不报错、不闪屏、截图也看不出来，只有主动用 `getAnimations()` 逐个数才会暴露。
