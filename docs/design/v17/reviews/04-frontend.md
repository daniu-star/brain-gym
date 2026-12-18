# 04 · 前端总监评审

## 判定（一句话）

v16 的 12 屏是印刷品，不是界面：光标 0、悬停 0、焦点 0、关键帧 0、玻璃 0，六种交互只活在 `docs/web/motion.css` 里。先补状态层。

## A. 六个动效的代价表

口径 CPU×4、1440×900、DPR1、headless 软件光栅；绝对值是上界、比值可信，「折算原生」＝÷4。测量屏 08/11/12/13 全禁。

| 动效 | 实现技术 | 每帧开销（CPU×4 → 折算原生） | 触发阶段 | 可用屏 | reduced-motion 降级 | 测量冲突 |
|---|---|---|---|---|---|---|
| 悬停显名 | `pointerover` + 绝对定位浮层 | +0.05ms/次；`placeTag` 读 `offsetWidth` 强制一次布局 | P | 01 02 03 05 | 浮层常显、组内不再退隐 | 低 |
| 下拉菜单 | `pointerenter` + 500ms 定时器 | 0，仅 0.18s 开合过渡期 | C | 01 02 03 04 05 | 瞬时显隐，无滑出 | 低 |
| 光标聚光灯 | 全屏 radial-gradient + `elementFromPoint`（19.90µs/次） | +0.62ms/帧 → 0.16ms；样式重算 34.5ms/s | P | 00 01 | CSS 层直接 `display:none` | 高（全屏重绘改变刺激亮度对比） |
| 滚动渐显 | IntersectionObserver | +2.32ms/帧 → 0.58ms；布局 6.0ms/s | C+L | 01 02 03 05 | 直接 `opacity:1` | 中 |
| 倾斜卡片 | `pointermove` + `getBoundingClientRect` + 3D transform | +3.21ms/帧 → 0.80ms；最长帧 **100ms**、7 个长帧 | L+P+C | 01 03 05 | 不倾斜、不加 `perspective` | 中（命中框位移 4.0px） |
| 磁吸按钮 | `pointermove` + `translate3d` | ≈0，低于基线噪声 | C | 01 14 | 不位移 | 低（命中框位移 5px，可修至 0） |

倾斜与磁吸都搬走命中框。2.4°+`scale(1.012)` 作用于 384×220 卡片：左边界外移 4.0px、右边界 1.1px、13 个边界采样点 1 点由卡片改判为 body；磁吸 5px 位移 `<button>`，四角 4 点里 2 点由 `btn` 变 `body`（`['btn','btn','btn','btn']` → `['body','btn','btn','body']`）。5px 足以让贴边点击落空。

修法：只动视觉层，命中框不动。

```html
<button class="btn" data-magnet><span class="mv">开始测量</span></button>
<style>
  .btn { position: relative; }
  .btn .mv { display:inline-block; pointer-events:none;
             transition: transform .5s cubic-bezier(.16,1,.3,1); }
</style>
<script>
  btn.addEventListener('pointermove', e => {
    const r = btn.getBoundingClientRect();
    const dx = e.clientX - (r.left + r.width / 2);
    const dy = e.clientY - (r.top + r.height / 2);
    const u = Math.min(1, Math.hypot(dx, dy) / 64);
    const k = u * u * (3 - 2 * u) * 0.42;
    mv.style.transform = `translate3d(${dx * k}px,${dy * k}px,0)`;
  });
</script>
```

同组复测 **0/4 变化**；倾斜同理，`.card` 不设、其 `.plate` 设 transform。

## B. 三种玻璃实现

**① 实时 `backdrop-filter`**（现状 `motion.css:155-157`）

```css
.band-strip{
  background:linear-gradient(180deg,rgba(255,252,246,.10),rgba(255,252,246,.16));
  backdrop-filter:blur(26px) saturate(1.6);
  border-top:1px solid rgba(255,255,255,.42);
}
@supports not (backdrop-filter:blur(1px)){ .band-strip{background:rgba(24,23,28,.72)} }
```

性能 **+1.87ms/帧（DPR1）、+1.98ms/帧（DPR2）**，DPR2 出现 33.3ms 长帧。导出保真度 **0**：`motion.css:193` 在 print 下自行关闭，逐节点序列化导出取的是节点自身像素、bf 层自身近透明、底面在节点之外。降级靠 `@supports`。

**② 烘焙位图（推荐）**

```css
.band-strip{
  background:url(/assets/glass-strip.webp) center/100% 100%, rgba(24,23,28,.72);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.42), inset 0 -1px 0 rgba(0,0,0,.06);
}
```

PIL 参数（源 `docs/web/assets/fog-poster.jpg`，裁剪 `rect=(0.0,0.62,1.0,0.30)`）：**缩放比 1/8**、**模糊半径 26/8＝3.25px**（小图空间）、**亮度 +6%**、`contrast 0.92`、`saturation 1.08`、白纱 `.10→.16`、顶部 1px 高光 `alpha .42`。对全分辨率高斯 26px：**MAE 1.48/255、P99 4/255**；1200×96 的 **WebP 仅 1KB**（@2x 3KB）；烘焙 31.6ms。性能 **0**、保真 **100%**。降级：第二值即纯色底。

**③ 纯 CSS 假玻璃**

```css
.glass{
  background:linear-gradient(180deg,rgba(255,252,246,.14),rgba(255,252,246,.20)), rgba(24,23,28,.66);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.45), inset 0 -1px 0 rgba(0,0,0,.08), 0 18px 44px rgba(23,21,18,.14);
  border-top:1px solid rgba(255,255,255,.5);
}
```

性能 0、保真 100%，但无真实折射，只在暗底成立。

## C. 滚动性能预算

用 **IntersectionObserver，不要 rAF 监听 scroll**（`motion.js:150-155` 方向正确）。参数 `rootMargin:'0px 0px -8% 0px'`、`threshold:0.1`、入场 `translateY(12px)→0` + `opacity` 0.48s。**stagger 60ms、最多 4 档**——现为 40/80/120/160ms 且**只覆盖前 5 个子元素**（`motion.css:97-100`），第 6 个起无延迟，12 项网格会一次冲完。每屏同时入场 **≤6 个**。`will-change` 只在动画期存在：`motion.css:21`、`motion.css:107` 两处永久声明要删。验收：scene 8 在 CPU×4 下 **task ≤400ms/s（≈6.7ms/帧，折算原生 ≈1.7ms/帧，落在 4ms 预算内）、LoAF＝0、>16.7ms 帧 ≤8%**。复跑：

```bash
cd /d/健脑 && python docs/design/v17/scripts/bench_motion.py
```

## D. 光标

统计（`grep -c "cursor:"`）：`docs/design/v16` **0 条**（42 个 `<a>` 全是默认光标）；`docs/web` **9 条**——`index.html` 5（4 `pointer` + 1 `not-allowed`）、`motion.css` 4（含 `motion.css:15` 的 `cursor:none !important`）、`motion.js` 12 处引用。

方案：**内联 SVG，不用 canvas**（SVG 只改 `transform` 交合成器，canvas 要每帧重绘）。尺寸环 26px、点 4px、链接态 38px、拖拽态 34px 虚线。跟随一律 `translate3d`；**环可滞后、点必须 0 滞后**——现两者共用 `k = 1 - Math.exp(-dt/85)`（`motion.js:20-29`），稳态滞后＝v·τ，800px/s 时点落后 68px，精确点击失准，应给点单独 `k=1`。触摸靠 `@media (pointer:fine)` + `pointerType === 'mouse'` 双判定（已正确）。PRM 下 `motionOn = fine && !reduced`（已正确），但缺 `matchMedia().addEventListener('change')`。

风险：`cursor:none` 关掉的是**操作系统光标**，一并剥夺系统级放大、反色、高对比；`motion.js:259-266` 进训练路由只置 `data-motion=off`，**没停 `cursorLoop`、没移除 `data-cursor`，测量屏系统光标仍隐藏**。故「系统光标」开关必须默认开启，输入与选择区永留 I-beam，测量路由必须 `removeAttribute('data-cursor')`。

## E. 无障碍复核表

| 屏 | `<a>` | 命中<44px | `:focus` | aria | PRM | 中文<13px | 语义最低对比度 |
|---|---|---|---|---|---|---|---|
| 00-cover | 0 | 0 | 0 | 0 | 0 | 0 | 2.73 |
| 01-landing | 8 | 4 | 0 | 0 | 0 | 0 | 1.69 |
| 02-today | 5 | 4 | 0 | 0 | 0 | 0 | 1.69 |
| 03-trend | 4 | 4 | 0 | 0 | 0 | 0 | 1.39 |
| 04-evidence | 4 | 4 | 0 | 0 | 0 | 0 | 2.73 |
| 05-ai | 5 | 4 | 0 | 0 | 0 | 0 | 1.69 |
| 07-mobile | 3 | 0 | 0 | 0 | 0 | 5 | 2.73 |
| 08-switch | 0 | 0 | 0 | 0 | 0 | 0 | 1.69 |
| 11-train | 7 | 4 | 0 | 0 | 0 | 0 | 2.73 |
| 12-flanker | 0 | 0 | 0 | 0 | 0 | 0 | 1.69 |
| 13-nback | 0 | 0 | 0 | 0 | 0 | 0 | 1.69 |
| 14-settle | 6 | 4 | 0 | 0 | 0 | 0 | 2.73 |
| **合计** | **42** | **28** | **0** | **0** | **0** | **5** | **1.39** |

`<button>` 全站 0 个，Tab 能到、回车不触发。导航 `<a>` 实测 **26×22.1px**，28 个不达 44px 的全是它。最低对比度来源 `--ink-4` #9A9387 → 2.73、`--ink-5` #C4BCAC → 1.69，受害文本是 12px 的 `RESNAP`、`FLANKER · 24 TRIALS`、`N-BACK · 2 BACK`。复跑：

```bash
cd /d/健脑 && python docs/design/v17/scripts/audit_12screens.py
```

## F. 五条工程决策

**F1 测量屏整层不加载动效并恢复系统光标。** 依据 `motion.js:259-266` 只置 `data-motion=off`，`cursorLoop` 与 `cursor:none` 仍在。影响 08/11/12/13。验收：训练路由后 `document.body.dataset.cursor` 为空。

**F2 可交付代码 `backdrop-filter` 归零，改烘焙位图。** 依据 +1.87ms/帧且导出必丢。影响 01/02/14。验收：`grep -rn "backdrop-filter" docs/web/motion.css` 除 print 例外外无输出。

**F3 倾斜上限 2.4° 且只作用于非交互容器；磁吸下沉到内层 `pointer-events:none` 的 span。** 依据 2/4→0/4、位移 4.0px。影响 01/03/05/14。验收：`hitbox_probe.py` 的 `hit_target_changed == 0`。

**F4 入场统一 IO，stagger 60ms 封顶 4 档，`will-change` 只在动画期。** 依据现 stagger 只覆盖 `nth-child(2..5)`、两处永久声明。影响 01/02/03/05。验收：scene 8 的 LoAF＝0、>16.7ms 帧 ≤8%。

**F5 焦点与命中框契约：`:focus-visible` 可见环、可点 ≥44px、导航 26×22.1 提到 44×44。** 依据 12 屏 `:focus` 共 0 条、28 个目标 <44px。影响 12 屏。验收：`audit_12screens.py` 的 `focus` 非 0 且 `hit_lt_44 == 0`。

---

最危险的是**倾斜卡片**：唯一同时踩三条线——每帧 +3.21ms、出现过 100ms 长帧、把命中框整体搬走 4px 且文字每帧重新栅格化发虚，而它贴在 03/05 的信息密集卡片上。最划算的是**悬停显名**：一次性约 0.05ms 的 `getBoundingClientRect` 加一个绝对定位浮层，直接解决「密度高但没有呼吸」。玻璃推荐**烘焙位图**：它是导出管线里唯一 100% 保真的（实时 `backdrop-filter` 在 print 与逐节点导入里必丢），运行时 0 开销，1KB 换 1.48/255 的观感差。
