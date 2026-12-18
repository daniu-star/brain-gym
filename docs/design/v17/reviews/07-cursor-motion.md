# 07 · 光标与动效专家方案

评审对象 `out/*.html` 12 屏、`src/base.css:367-430` 动效段、`src/motion.js` 204 行、`docs/web/motion.js` 先例 ｜ [实测] Playwright 1440×900 DPR1 + PIL 像素取样 + 4000 点贝塞尔采样 ｜ [源码] 文件:行号 ｜ 参数源 `src/motion-spec.json`

现行实证缺陷（交付时快照）：`base.css:394` 与 `base.css:430` 各有一条 `.spotlight`，后者覆盖前者，两者都是单层 `mix-blend-mode:soft-light`，且 `motion.js:91` 每帧写 `--sx/--sy`；`motion.js:140` 倾斜内层补偿为 `-nx*MAX*1.4`（方向反且过量）；`base.css:367` 的 reveal 仍是 14px/620ms。光标已由 `base.css:467` 的 `.cropable > .crop` 落地为本方案推荐的角标，`motion.js:24` 的 `initCursor` 为空函数，与 A.2 判定一致。

## 判定（一句话）

光标不装精灵只留痕迹，六个效果全部先过「意图门槛」再上像素，其中五个在任务屏与低对比区必须整段关闭。

全局硬约束贯穿全文：任何动效只写 `transform` / `opacity`，命中框位移恒为 0px（`motion-spec.json.hitBoxMoveAllowed = 0`）。

## A. 光标：三种方案 + 推荐 + 8 条形态表

产品给了三条硬边：这是测量记录、调性安静、不像游戏。三种哲学分别回答「光标该不该被替换」。

### A.1 三方案对照

| 维度 | 方案一 指向痕迹 trace | 方案二 朱砂墨点 + 弹性跟随 | 方案三 细环内显名称 |
|---|---|---|---|
| 设计哲学 | 不动光标，只给被指物加注 | 光标本身是笔尖，纸上有墨 | 光标是取景器，环内是标签 |
| 形态 | 四段转角短线（各 6px 长、2px 粗）围成 14px 开口框；`border` 拼 L 形，`border-radius:0` | 实心圆点 3px `#B0491D` + 空心环 20px / 1px 描边 / alpha 0.34 | 环 38px / 1.5px 描边 / alpha 0.42 + 环心下方 13px 名称 |
| 尺寸 | 14×14px（0.29° 视角） | 点 3px（0.062°）+ 环 20px（0.41°） | 环 38px（0.78°）+ 名称 13px |
| 热点位置 | 系统箭头尖端，未改变 | 圆心，且把系统热点整体搬走 | 环心 |
| 跟随方式 | 不跟随：直接 `:hover` 加类，靠 CSS `transform` | rAF + `k = 1 - exp(-dt/85ms)` 指数插值 | 环零延迟，名称层 rAF 120ms 插值 |
| 延迟 | 0ms | 85ms（60Hz 等效系数 0.178） | 0ms / 120ms |
| 隐藏原生箭头 | 否（`hideNativeArrow = 0`） | 是（`cursor:none`） | 是（`cursor:none`） |
| 变形规则 | 只变角标长度 6→10px、alpha 0.5→1，不改尺寸 | 可点区环 20→34px、alpha 0.34→0.62 | 环 38→52px，环内换名称 |
| reduced-motion | 保留边框，`transition:none` | 整层不挂载 | 整层不挂载 |
| 触屏 | 不注入任何 DOM | 不注入 | 不注入 |
| 可访问性风险 | 低：系统箭头在位，缩放与高对比模式均正常 | 高：全站 `cursor:none` 现存 0 处却已注入自绘层，等于双光标；85ms 在 800px/s 下落后 68px、1600px/s 下落后 136px，会点空 | 高：环径 38px 触到 132px 刺激边缘（刺激半宽 66px，环半径 19px）；名称与 hoverName 语义重复；键盘用户无对应物 |
| 帧开销 | 0 次每帧样式写入 | 2 次 `translate3d` / 帧 | 3 次 / 帧 + 文本重排风险 |

### A.2 推荐

推荐方案一。理由是可测量：它把「光标」从被渲染的物件降级为一段边框，角标四段共 48px² 描边面积，20px 环 1px 描边为 62.8px²，前者是后者的 0.76 倍且不含实心区；不产生第二焦点、不夺取系统箭头、不引入 rAF 常驻循环，与「测量记录」的取证口气一致；方案二的弹性跟随在快移时位移滞后，方案三的环会盖住任务刺激，两者都会把「看指标」变成「看光标」。

### A.3 光标形态表（8 条）

| # | 对象 | 光标形态 | 尺寸 | 过渡时长 | 触发条件 | 降级 |
|---|---|---|---|---|---|---|
| 1 | 正文段落 `p` / `.lede` | 系统 `text` I-beam，不加任何装饰 | — | 0ms | `contenteditable=false` 且为文本节点 | 一致 |
| 2 | 可点按钮 `.btn` / `.key` | 角标 6→10px、alpha 0.5→1，系统 `pointer` | 14→18px | 进 120ms / 出 90ms | 命中框内且意图停留 ≥120ms | 静态角标 |
| 3 | 玻璃卡 `.glass` | 角标 4 段全亮 + 卡内 `--cinnabar-wash` 0.10 底 | 14px | 进 140ms / 出 110ms | 进入卡矩形，`backdrop-filter` 已烘焙 | 静态边框 |
| 4 | 任务舞台 `.arena` | 强制系统默认箭头，显式 `cursor:default` | — | 0ms | `body[data-measure]` | 一致 |
| 5 | 账本行 `.ledger-row` | 角标下沉 1px + 行底 `--paper-lo` | 14px | 进 100ms / 出 80ms | 行矩形内 | 静态 |
| 6 | 下拉触发器 `[data-menu]` | 角标 + 右侧 6px `▾` 旋转 0→180° | 14px | 进 120ms（`▾` 同 150ms） | 指针在触发器内 | `▾` 直接 180° |
| 7 | 不可点区域（留白 / `.rule`） | 无角标，仅系统 `default` | — | 0ms | 不在任何 `[data-hit]` 内 | 一致 |
| 8 | 拖拽 / 滚动区 | 系统 `grab` / `grabbing`，角标关闭 | — | 0ms | `[data-drag]` 内，按下切 `grabbing` | 一致 |

## B. 六个效果参数表

### B.0 六效果总表（必答字段一次覆盖）

| 效果 | 触发条件 | 进入 | 退出 | 缓动（数字） | 幅度 | stagger | 最大并发 | 测量冲突 |
|---|---|---|---|---|---|---|---|---|
| 悬停显名 | 指针停 ≥180ms 且名称非重复 | 140ms | 90ms | 进 `(.16,1,.3,1)` 出 `(.4,0,.2,1)` | 位移 3px→0 / 0→2px，opacity 0→1 | 无 | 1 | 中 |
| 下拉菜单 | 停 190ms 或 focusin | 150ms | 96ms | 开 `(.16,1,.3,1)` 关 `(.4,0,1,1)` | `translateY` 8px→0 / 0→−4px | 无 | 1 | 中 |
| 聚光灯 | 进入对象 ≥120ms，离开外扩 24px | 320ms | 240ms | `(.22,1,.36,1)` | 压暗 α0→0.035，暖光 α0→0.05 | 无 | 1 池 2 层 | 高 |
| 滚动渐显 | `threshold:0.05`，视口相交 | 420ms | 不播 | `(.16,1,.3,1)` | 位移 10px→0，opacity 0→1 | 45ms×6 上限 225ms | 6 个/屏 | 中 |
| 倾斜卡片 | 停 ≥120ms 且非正文卡 | 90ms 跟手 | 260ms 回正 | 跟 `linear` 回 `(.22,1,.36,1)` | 旋转 ±1.8°，阴影 10→20px / 28→50px | 无 | 1 | 高 |
| 磁吸按钮 | 矩形最近距 d ≤64px | 90ms | 340ms | 拉 `linear` 回 `(.34,1.16,.64,1)` | 位移 0→4px，smoothstep | 无 | 1 | 高 |

所有效果的 reduced-motion 降级见 E 节；失效条件见 B.1–B.6 各自的「失效条件」行。

### B.1 悬停反馈（悬停才显名）

| 参数 | 取值 | 依据 |
|---|---|---|
| 位置策略 | 锚定物件（`position:object-anchored`），不跟随光标 | 跟随光标会与聚光灯、磁吸三重位移叠加；牌会盖住正在读的正文 |
| 锚点偏移 | 右侧 `x = rect.right + 12`、`y = rect.top + 2`；越界翻到左侧，再不行放上方 | 实测 `.nav a` 26×22，牌高 28，下方会压住下一行 |
| 与物件间隙 | 8px | 牌底距物件顶 8px，不与焦点环 `outline-offset:3px` 相撞 |
| 出现延迟 | 180ms（10.8 帧 @60Hz） | 短于 120ms 会在大面积扫过时连闪；长于 250ms 像卡住 |
| 消失延迟 | 110ms | 足够跨过 4px 间隙的抖动，又不至于滞留 |
| 进入 / 退出时长 | 140ms / 90ms，位移 3px→0 / 0→2px | 牌是信息，退出要快于进入 |
| 缓动 | 进 `cubic-bezier(.16,1,.3,1)`（0% 过冲，t90=0.329）；出 `cubic-bezier(.4,0,.2,1)` | 实测过冲 0，不会让文字抖 |
| 最大并发 | 1 | 同时两块牌等于没有牌 |
| 失效条件 | 名称与对象可见文本重复度 >60%；对象文本未被截断；`data-measure`；触屏长按已触发 | 实测 02-today 全部 8 处 `data-name` 都与可见文本重复（如 `今天 · 余额与处方` 与导航「今天」） |
| 触屏替代 | 长按 420ms 出牌，1600ms 自动隐，点击空白立即隐 | 与系统长按菜单冲突面最小 |
| reduced-motion | 延迟 0、过渡 0，直接显隐 | 见 E |
| 测量冲突 | 中（任务屏必须关） | 牌的闪现落在 200–800ms RT 窗口内 |

### B.2 下拉菜单（移走后 0.5s 消失）

| 参数 | 取值 | 依据 |
|---|---|---|
| 打开意图延迟 | 190ms | 低于 120ms 扫过即弹；190ms 约 11.4 帧，覆盖 800px/s 扫过 152px |
| 滑出方向与距离 | 从触发器下方 8px 处 `translateY(-8px) → 0`（自上滑入），保持 `top = 100% + 8px` | 下滑读作「垂下来」，上滑读作「收起」 |
| 打开时长 / 缓动 | 150ms / `cubic-bezier(.16,1,.3,1)`（0 过冲） | 150ms 内走完 8px，峰值速度 50px/s，不糊 |
| 关闭保持 | 500ms（老板原话） | 判定见下 |
| 关闭时长 / 缓动 | 96ms / `cubic-bezier(.4,0,1,1)`，`translateY(0 → -4px)` 同时 `opacity 1 → 0` | 96ms 短于感知残留阈值 |
| 0.5s 判定 | 保留 500ms，但必须配 safe triangle；单靠 500ms 会误关 | 光标从触发器顶边到面板顶边最远 120px，慢速 200px/s 需 600ms，超过 500ms |
| 缝合带 `seam` | 12px，触发器与面板之间的空隙算作面板内 | 覆盖 8px `panelGap` 与 4px 手感误差 |
| 面板尺寸 | 宽 240–320px，圆角 8px，背景 `rgba(252,250,244,.96)`，`backdrop-filter:blur(22px)`，阴影 alpha 0.16 | 与 `.glass` 同族但更实，判定「可点」 |
| 最大打开数 | 1 | 多面板互兑 |
| 失效条件 | `data-measure`；屏宽 <1024px 转全屏抽屉；`prefers-reduced-motion` 只留 0ms 开合；面板内无可点项时永不打开 | 三条任一命中即不挂载 safe triangle 与计时器 |
| 键盘可达性 | `role="menu"` + `aria-expanded`；`focusin` 直接开（延迟 0）；`↓/↑` 循环、`Home/End`、`Esc` 关闭并回焦触发器、`Tab` 出面板即关 | 与指针路径解耦，键盘用户不吃 190ms |

**safe triangle 算法**（离开触发器时启用，指针在三角形内则不启动关闭计时器）：

```
离开触发器的瞬间记 P = 指针坐标，R = 面板矩形（已外扩 12px 缝合带）
两条切线：从 P 到 R 的左上角与右上角
三角形 = P + 两个切点，仅在「坐标落在 R 上方」时成立
每次 pointermove：用三次叉积同号判定点是否在三角形内
  在三角形内 -> 清除 closeHoldTimer
  不在       -> 启动 setTimeout(close, 500)
重新进入触发器或面板 -> 清除计时器，不重置 openDelay（避免二次弹）
半张角上限 45°、高度上限 120px；超出则退化为「指针在 R 上方 120px 带内即保留」
```

### B.3 光标聚光灯

| 参数 | 取值 | 依据 |
|---|---|---|
| 中心模式 | 锚定被指对象（`object`），不是纯光标 | 光标式光池在全屏暗场里会变成手电筒 |
| 光池半径 | 360px（直径 720px，13.0° 视角） | 132px 刺激、240px 键都在池内 |
| 中心亮起量 | 暖光 `#FF8F5A`（≈2400K）以 `normal` alpha 0.05 叠在中心 0–26% stop：纸 (246,242,233) → (246,237,226)，蓝通道 −7（偏暖 3%），L* −1.41 | 纸本身 L* 95.57，纯白也只有 +4.43 的物理上限，所以「提亮」不可行；暖光只能做色偏，不能做增亮 |
| 周围压暗量 | `#171512` alpha 0.035（上限 0.05），multiply | 实测纸 95.57 → 92.78 L*，ΔL* −2.80，纸/纱比 1.075 |
| 边缘羽化 | 120px（26% → 62% → 100% 三段：alpha 0 → 0.018 → 0.035） | 硬边会读作遮罩，不是光 |
| 色温偏移 | 2400K，hex `#FF8F5A` | 与朱砂 `#B0491D` 同族但更暖一档，不与主色抢 |
| 跟随延迟 | 120ms，`k = 1 - exp(-dt/120ms)` | 光池移动过快会像探照灯扫射；120ms 是「跟着又不像跟随」 |
| 低对比关闭阈值 | 池内正文对比 <4.5:1 即整层关；实测可用档 alpha 0.035 时 `--ink-3` 4.81、朱砂 4.58；alpha 0.05 时朱砂 4.46 破线 | 4.58 是余量下限，0.05 是硬上限 |
| 性能实现 | 两层 2048×2048 `position:fixed`，`radial-gradient(circle 360px at 1024px 1024px, ...)` 只写一次，之后仅 `transform:translate3d()`；禁 `closest-side`、禁每帧改 `mask-image`、禁 canvas | 实测 `spot-gradient`（每帧改渐变）比 `spot-transform` 主线程多 15.9ms/s、style 多 20.6ms/s；`motion.js:117` 现为每帧写 `--sx/--sy` |
| 进入 / 退出 | 320ms / 240ms，交叉淡化 `opacity` | 光不该「啪」地出现 |
| 触发条件 | 指针进入 `[data-spot]` 对象且停留 ≥120ms；离开对象外扩 24px 后退出 | 外扩 24px 让池边不随抖动闪 |
| 最大并发 | 1 个池、2 个图层 | 两池叠加会互相抵消压暗量 |
| 失效条件 | `data-measure`；池内存在 `--ink-4` 及以上浅灰文本；池内含 `<canvas>`/`<video>`；`opacity` 动画未完成时不响应新目标 | `--ink-4` 对暗底仅 2.54:1，压暗后更差 |
| 测量冲突 | 高 | 见 D |

### B.4 滚动渐显

| 参数 | 取值 | 依据 |
|---|---|---|
| 入场位移 | 10px（单轴 Y） | 14px 会读作「掉下来」，10px 在 900px 视口里是 1.1% |
| 透明度起点 | 0 | — |
| 时长 / 缓动 | 420ms / `cubic-bezier(.16,1,.3,1)`（0 过冲） | 与 B.1 同一族，全局只有一个入场曲线 |
| stagger | 45ms，最多 6 个；总增量上限 225ms | 7 个错峰 ×40ms 加 480ms 时长已是 760ms，总长超过 700ms 就读作「等动画」 |
| 触发阈值 | `rootMargin:"0px"`，`threshold:0.05` | 05-ux 实测负 rootMargin 把 top=850 的元素永久压在 `opacity:0`；触发提前量交给位移本身，不交给视口切割 |
| 只播一次 | 是，`unobserve` | 回滚重播是廉价感来源 |
| 每屏最大元素数 | 6 | 超过 6 个的屏改为整块渐显，不再逐块 |
| 内容优先冲突 | 默认内容可见，动画靠 `[data-reveal].is-armed` 才隐藏；`<html>` 无 JS 时不加类；2600ms 兜底强制可见 | 05-ux 实测 `index.html:8` 无条件加 `fx-armed`，JS 一失败内容永久空白 |
| 首屏 | 不播动画，直接终态 | 首屏是唯一必须立刻可读的屏 |
| 失效条件 | `data-measure`；元素已进入视口时挂载（首屏直达）；`prefers-reduced-motion`；2600ms 兜底到期 | 避免「进站才淡入一半」的迟到动画 |
| 测量冲突 | 中 | 任务屏禁用 |

### B.5 倾斜卡片

| 参数 | 取值 | 依据 |
|---|---|---|
| 最大角度 | 1.8°（双向 ±1.8°） | 「小才高级」的量化上限；2.4° 硬顶；628px 宽卡边缘 z 位移 9.9px |
| 含正文的卡 | 0°（不倾斜） | 05-ux 实测文字边缘锐度 Laplacian 8.997 → 5.383（−40.2%），根因是透视重采样 |
| 透视距离 | `perspective(1400px)` | 卡宽 628px 时透视比 2.2:1，畸变可忽略 |
| 映射公式 | `nx = clamp((x-cx)/(w/2), -1, 1)`；死区 6% 后 `nx2 = sign(nx) * max(0, (abs(nx)-0.06)/0.94)`；`rotateY = nx2 * 1.8`，`rotateX = -ny2 * 1.8` | 死区让卡片中心 6% 区域不响应，避免抖 |
| 跟随方式 | 线性映射 + 90ms 跟手（`transition:transform .09s linear`） | 低于 60ms 显粘滞，高于 150ms 显滞后 |
| 回正时长 / 缓动 | 260ms / `cubic-bezier(.22,1,.36,1)`（0 过冲） | 回弹过冲会让人以为没对准 |
| 是否倾斜文字 | 否：内层 `[data-tilt-inner]` 反向补偿 1.0×（净 0°），文字只在平面内跟随平移 | 补偿系数 1.4 会让内层比外层更歪（`motion.js:172` 现为负号 ×1.4，方向反且过量） |
| 阴影随倾斜 | `y: 10 → 20px`、`blur: 28 → 50px`、`alpha: 0.09 → 0.075`，随 `ny` 线性 | 光从上方来，抬头时影子变长变淡 |
| 启用门槛 | 指针停留 ≥120ms 才启用；触屏与键盘焦点下不启用 | 扫过即歪 = 页面在呼吸，不是卡在回应 |
| 失效条件 | `data-measure`；卡内含正文占比 >30%；卡内含 `<input>`/`<select>`；卡宽 >900px 或 <180px；`prefers-reduced-motion` | 面积决定畸变量，过大或过小都读不出响应 |
| 测量冲突 | 高（任务屏与含数值的卡禁用） | — |

### B.6 磁吸按钮

| 参数 | 取值 | 依据 |
|---|---|---|
| 磁吸半径 | 64px（上限 72px），按矩形最近点距离 `d` 计算，不用中心距 | 05-ux 实测中心距算法下 274×56 按钮边缘 d=95 永不触发，仅 47% 面积会吸 |
| 最大位移 | 4px | 240px 宽键的 1.7%；大于 6px 会读出「按钮在跑」 |
| 映射函数 | `t = clamp((R - d)/R, 0, 1)`；`s = t*t*(3-2*t)`；`offset = s * 4 * (单位向量)` | smoothstep 两端导数为 0，进出无台阶；采样 d=0→4.00、16→3.38、24→2.74、32→2.00、48→0.62、64→0 |
| 拉扯 / 回位 | 90ms `linear` / 340ms `cubic-bezier(.34,1.16,.64,1)`（过冲 +0.7%） | 过冲 1.56 那版是 +9.8%，会「甩」；1.16 是 +0.7% 的可读弹性 |
| 滞回 | 8px：进入用 64px、离开用 72px | 边界抖动一次就够难看 |
| 命中框 | 不动，位移只写内层 `.magnet-inner`；外框 `transform` 恒为 `none` | 实测 `magnet_inner_layer_fix` 命中目标变更 0 次；旧实现变更 2 次 |
| 多目标同时靠近 | 互斥：只吸 1 个；取 `d` 最小者，次近者需再近 8px 才换主，否则锁定当前 | 两个按钮各吸 4px 会让间距塌陷 |
| 每屏上限 | 1 个磁吸对象 | 磁吸是重音，不是标点 |
| 失效条件 | `data-measure`；触屏与键盘焦点；`prefers-reduced-motion`；对象与视口边缘距离 <24px | 贴边对象一动就出界 |
| 测量冲突 | 高 | 位移改变 Fitts 目标距离 |

## C. motion-spec.json

`src/motion-spec.json` 已落盘，十个顶层键全部为数值，无空值。`build.py` 与 `selfcheck.py` 不读该文件，它是人读的参数源，代码里的数值须逐项与之对齐。

| 键组 | 关键数值 |
|---|---|
| `meta` | `hitBoxMoveAllowed:0`、`questionMarkAllowed:0`、`pxToMm:0.216` |
| `reducedMotion` | `cursor:"trace-static"`、`hoverName:"instant"`、`spotlight:"none"`、`reveal:"none"`、`tilt:"none"`、`magnet:"none"`、`progressBarMs:260`、`listenChangeEvent:1` |
| `cursor` | `mode:"trace"`、`size:2`、`dot:"#B0491D"`、`ring:0`、`lagMs:0`、`traceCornerLenPx:6`、`traceCornerAlpha:0.5`、`intentGateMs:120`、`enterMs:120`/`exitMs:90`、`hideNativeArrow:0` |
| `hoverName` | `position:"object-anchored"`、`offsetX:12`、`gapToObjectPx:8`、`appearDelayMs:180`、`disappearDelayMs:110`、`plateHeightPx:28`、`touchLongPressMs:420` |
| `dropdown` | `openDelayMs:190`、`openAnimMs:150`、`closeHoldMs:500`、`closeAnimMs:96`、`translateFromPx:8`、`seamPx:12`、`safeTriangleHalfAngleDeg:45`、`panelMinWidthPx:240` |
| `spotlight` | `poolRadiusPx:360`、`coreStopPct:26`、`midStopPct:62`、`featherPx:120`、`dimAlpha:0.035`、`warmAlpha:0.05`、`warmColorTempK:2400`、`followLagMs:120`、`layerSizePx:2048`、`perFrameGradientRewrite:0` |
| `reveal` | `offsetYPx:10`、`durationMs:420`、`staggerMs:45`、`maxPerScreen:6`、`thresholdMin:0.05`、`rootMarginBottomPct:0`、`firstScreenAnimate:0`、`fallbackForceVisibleMs:2600` |
| `tilt` | `maxDeg:1.8`、`hardCapDeg:2.4`、`perspective:1400`、`followMs:90`、`returnMs:260`、`deadZoneNorm:0.06`、`innerCounterRotate:1` |
| `magnet` | `radius:64`、`maxDisplacePx:4`、`hysteresisPx:8`、`pullMs:90`、`releaseMs:340`、`hitBoxMovePx:0`、`exclusive:1` |
| `measurementSafe` | `gateAttribute:"data-measure"`、`gateVerified:1`、`rtPenaltyVerdict:"poison"` |

## D. 测量屏的禁用清单

三屏换挡 / Flanker / n-back 的 RT 是产品核心数据，裁决按「动效是否在刺激出现后 800ms 内制造新的视觉起始」判定。`08-switch.html:81`、`12-flanker.html:78`、`13-nback.html:95` 已带 `data-measure`，实测 `measure:true`、`motionEls:0`，门控已生效。

| 效果 | 裁决 | 依据 |
|---|---|---|
| 光标自绘层 / 指痕 | 全禁，显式 `cursor:default` | 痕迹是逐对象几何，会让指针路径诱导眼跳；受试者会拿它当次级目标 |
| 悬停显名 | 全禁 | 名称是文字起始，落在 200–800ms RT 窗口内 |
| 下拉菜单 | 全禁（任务屏无折叠菜单） | 展开位移 8px 是显著运动 |
| 光标聚光灯 | 全禁 | 光池边缘是 120px 羽化的连续亮度变化，等于给视野加了一个移动的亮度梯度 |
| 滚动渐显 | 全禁 | 任务屏不滚动；任何 opacity 变化都在制造起始 |
| 倾斜卡片 | 全禁 | 透视重采样伤文字锐度（实测 −40.2%） |
| 磁吸按钮 | 全禁 | 4px 位移改变 Fitts 距离，直接污染 RT |
| 进度条宽度 | 保留，`260ms` / `cubic-bezier(.16,1,.3,1)`，只改 `width` 或 `scaleX` | 反馈型而非起始型，不与刺激竞争同一通道 |
| 按键按压 | 保留，`background` 变化 + `translateY(1px)` / `90ms` | 按键是响应，时序上在 RT 之后 |
| 结果配色 | 保留，纯色彩切换无过渡 | 需要立即读出对错 |

**光标变形是否污染 RT**：是。前注意捕获在 150ms 内完成（约 9 帧），而换挡 / Flanker / n-back 的 RT 中位区间与之重叠，任何按对象改形态的光标都会在「该看刺激」的时刻多出一个外周事件；因此任务屏光标恒为系统默认，且必须在 CSS 里显式声明 `cursor:default`，不依赖「不注入」这种隐式保证。

## E. reduced-motion 全量降级表

`motion-spec.json.reducedMotion` 与下表一一对应；JS 侧 `matchMedia('(prefers-reduced-motion: reduce)')` 在挂载前判一次，并监听 `change` 重新判。

| 效果 | 降级 | 实现要点 |
|---|---|---|
| 光标痕迹 | `trace-static`：保留 1px 静态角标，不加缩放 | `transition:none`，不注入 rAF |
| 悬停显名 | `instant`：延迟 0、过渡 0，直接显隐 | 信息不能因偏好而丢失 |
| 下拉菜单 | `instant` 开合，`500ms` 保持不变 | 保持时长不是动效，是意图缓冲 |
| 光标聚光灯 | `none`：整层不挂载 DOM | 不是淡化，是不存在 |
| 滚动渐显 | `none`：内容直接终态，不挂 IntersectionObserver | 偏好下永远不加 `.is-armed` |
| 倾斜卡片 | `none`：角度 0，`transition:none` | 连 1.8° 也不给 |
| 磁吸按钮 | `none`：位移 0，外框与内层都不写 transform | 不留 1px 残吸 |
| 进度条 | 保留，`260ms` 不变 | 反映真实进度，属信息 |
| 按键按压 | 保留 `background`，去掉 `translateY` | 位移是可选装饰 |
| 监听 `change` | `1`：运行中切换偏好即时生效 | 反向恢复时重新挂载 |

***

**收尾**：推荐方案一「指向痕迹」——它把光标还给系统箭头，只给被指对象加一圈 14px 朱砂角标，零跟随延迟、零每帧写入，安静且可测量。六个效果里最可能「一看就是 AI 做的」的是**光标聚光灯**：全屏 `mix-blend-mode` 光池是近两年人机协作落地页的通用套路，而实测现行实现整屏被均匀压暗、中心并不亮、朱砂在 r≥200px 就跌破 4.5:1，既不是照明也不承载信息，只证明「页面在动」——这是 AI 生成界面的典型签名。次席是倾斜卡片，透视加反向过补偿的内层，是 3D hover 模板的标准配方。
