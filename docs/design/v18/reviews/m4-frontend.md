# 前端工程意见 · 动效层与 RT 精度（v18）

范围 `src/motion.js` 220 行 + `src/base.css:366-520` 圆滑化追加段。实测 Chromium / 1440×900 / Playwright。

## 1 逐效果的运行时代价表

| 效果 | 实测·估算 | 阶段 | will-change | reduced-motion |
|---|---|---|---|---|
| `.crop` 角标 | 0，纯 CSS | composite | 否 | 彻底 `base.css:507` |
| `.nameplate` | 0.0110 ms/次（`offsetWidth` 强制同步布局，不读为 0.0005 ms，22 倍） | layout+paint | 否 | 不彻底，`base.css:397` 未覆盖，实测仍 0.18s+0.06s |
| 下拉 | 常驻 0，每菜单 1 个 document keydown | 无 | 否 | 无动画 |
| `.spotlight` | 脚本 0.0037 s/60 帧，RecalcStyle 60 次 | composite | 建议 transform | 不彻底，`motion.js:88` 只拦节点创建，pointerover 仍跑 |
| `.dim` multiply | 5.18 Mpx/帧，DPR2 20.7 Mpx | paint+composite，需 backdrop 读回 | 否，勿加，层常驻显存 | 不彻底 |
| `[data-reveal]` | 608 ms 到 opacity 1，75 ms 仅 0.29 | paint+composite | 否 | 彻底 `base.css:398` |
| `.tilt` | 脚本 0.08 ms/move，box-shadow 每帧 paint | composite+paint | 是，但加在错层 | 不彻底，`base.css:374` 常驻 |
| `.magnet` | 0.007 ms/帧，3 项，每项 gBCR | composite | 是，加在 anchor 而 transform 在 `.magnet-inner` | 彻底 `motion.js:181` |

## 2 RT 污染风险

改变「刺激出现→可辨认」时间：

- `[data-reveal]` 实测 is-in 后 75 ms opacity 0.29、150 ms 0.55、608 ms 才 1.0，再叠加 `data-delay` 与 2.6 s 兜底（`motion.js:149`）。必须置零。
- `.nameplate` 实测 224 ms 到 opacity 1，0.06 s delay 加 0.18 s 过渡。必须置零。

让命中框移动：

- `.tilt` 真实鼠标下矩形 left 225.2→229.0、top 304.5→311.0，最大 6.5 px，直接违反 `motion.js:4` 不移动命中框。必须置零。
- `.magnet` anchor 固定 1227,16 不变，仅 `.magnet-inner` 移 5 px，命中框合格。

按键瞬间视觉位移：`.magnet` 5 px、`.tilt` 6.5 px、`.spotlight` 在 pointerover 时对每个子元素重设 transform。

`body[data-measure]` 下必须置零：

1. `.tilt` `.magnet` `.spotlight` `.nameplate`，已有门 `motion.js:38/88/156/181`
2. 缺门三处：`initCursor` `:24`、`initDropdowns` `:64`、`initReveal` `:124`。实测 12-flanker 注入 `[data-reveal]` 后 opacity 仍 0、位移 14 px、无 is-in
3. CSS 侧 `[data-reveal]` 必须限定在 `html.js-motion` 下；实测禁 JS 后 4 个元素全 opacity 0（`base.css:369`）
4. `background-attachment:fixed`（`base.css:464`），实测滚动帧 p95 21.2 ms

## 3 三个实现级隐患

1. `motion.js:138` 的 `en` 越出 `entries.forEach` 作用域，抛 `ReferenceError: en is not defined`，01-landing 实测 3 次。首个回调抛出后该批余下条目不再调度 is-in，只剩 2.6 s 兜底。修法：把该 if 移进 forEach 体内。
2. `.nameplate` 用 `position:fixed` 而坐标只算一次（`motion.js:50-54`）。滚动 260 px 后宿主 top −244、牌面仍 18，实测偏移 264.3 px。修法：scroll 与 resize 重算，或 scroll 即收。
3. `.dim` 用 multiply 叠暖褐 `rgb(208,196,178)`。远场实测合成 rgb(210.6,198.3,178.1)、ΔL* −15.08、`--ink3` 对比度 5.17 降到 3.44（`base.css:426` 自述 ΔL* 2.80 与 4.81，与 CSS 的 .62/.78 alpha 不符）；body 深青 #4E645A 处合成 rgb(63.6,76.9,62.8)，R−B 由 −12 转 +0.8，色相偏暖。修法：改 normal 叠加低 alpha 暗色，或删。
4. `translate3d` 与 CSS zoom：`motion.js:100` 用 `getBoundingClientRect − innerWidth/2`，zoom 1.25 与 1.5 下 tx 从 697.5 变 1051.9、1406.3（innerWidth 不动），光斑脱离目标。DPR 不改 CSS px，但 `.crop` 的 1 px 线在 DPR2 变 2 设备像素（`base.css:494`）。修法：走 offsetLeft 链或做 zoom 换算，细线写 0.5px。

## 4 性能预算与验收数

- 每屏同时入场元素 ≤6。实测 02-today 6 个 `[data-reveal]` 同批 in
- 单次 transition ≤400 ms，任务屏 0 ms。现 620 ms 超 `base.css:371`
- rAF 内只写 transform 与 opacity，禁 gBCR、getComputedStyle、offsetWidth。`motion.js:190` 每帧每项 gBCR
- 常驻 will-change ≤2。实测 01-landing 4、11-train 6
- `.dim` 面积 ≤1 视口且 DPR2 下 ≤4 Mpx。现 5.18 Mpx
- 滚动帧 p95 ≤16.7 ms。实测 21.2 已超

## 5 发布前必须跑的三条命令

```
cd docs/design/v18 && python build.py
grep -n 'en\.boundingClientRect' src/motion.js
python test_motion.py && python -c "import json;d=json.load(open('audit/motion.json'));assert d['reduced_motion']['spot'] is False and d['magnet']['hit_box_unchanged'] is True"
```

第一条重建 out/。第二条必须无输出，是 BUG-1 的回归门。第三条断言 reduced-motion 下无 spotlight 节点、磁吸命中框不变。
