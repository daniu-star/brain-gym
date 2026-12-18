# 回神 v18 · 交互设计意见（第七轮 · 光标与六个效果）

## 一、光标

结论：系统箭头 + 指向角标这条路对，但当前只落在 7 个对象上（实测 `.cropable` 7、`a[href]+button` 55），且 8 个 `.crop` 里 4 个嵌在 `.magnet-inner` 内、匹配不到 `.cropable > .crop`，`background-image:none`（实测）——半个 DOM 是死节点。形态不用换，是没落地。

口径提醒：`test_motion.py:62` 查的是 `borderTopWidth`（实测 0px），角标用的是 `background-image`，这条实测是空过的；下拉同样只断言 class（`test_motion.py:25-30`）。「已实测通过」需按此折价。

定稿形态：12px 单角弧，不是四角断线（四角断线读作裁切框，弧角读作可捏起的纸角，推断）。

| 元素 | 形态 | 尺寸 | 过渡 | 触发 |
|---|---|---|---|---|
| 纸面卡片 | 右下 1/4 弧 | 12px 弧长 / 1.2px 描边 / inset -6px | 140ms cubic-bezier(.2,.8,.2,1) | hover、focus-visible |
| 暗场舞台 | 同弧，朱砂 #A84518 | 12px / 虚影 .78 | 同 | 同；深场 #15130F 上墨线不可见 |
| 账本行 | 左缘 2px 竖条 | 行高 52 | 120ms | hover |
| 下拉触发器 | 不画角标，caret 转 180° | 8px | 200ms | open |
| 不可点区 | cursor:default，角标 opacity 0 | — | 0ms | 硬关 |

## 二、六个效果逐条裁决

1. 名称牌｜打折｜锚右侧 `r.right+12` 对（motion.js:51），但实测离开 340ms 才消失（120ms 定时 + 60ms delay + 180ms 过渡，base.css:390），且 4/10 交互元素无 name。改：delay 0、140ms、timer 90ms（合计 230ms）。失效：`pointerType!=='mouse'` 不绑。移动端替代：长按 400ms 出，松手 1.2s 收。
2. 下拉｜撤掉｜实测静止 `opacity:1 / visible / block`，全站无 `.dropdown.open` 规则（openRule:0），200ms 只切 class；面板 196×194 恒浮 (828,148)，`elementFromPoint` 命中自身，挡内容、4 个链接常驻 tab 序。改：`opacity:0;visibility:hidden;translateY(-4px) scale(.98)`，开 180ms cubic-bezier(.2,.8,.2,1)，关 200ms 后 hidden。移动端替代：bottom sheet，260ms。
3. 聚光灯｜撤掉｜4 个采样点全 `on:true`（含空白 (40,860)），transform 只有 x 位移、y 恒 0，锁在整屏高容器上；`.dim` 外圈 `rgba(208,196,178,.78)` multiply（base.css:439）把外圈压暗 11–14%，中心留 480px 亮洞——这是暗角不是照物。失效：closest 命中 `.leaf/.page/.panel` 即算失败。移动端替代：不实现。
4. 滚动渐显｜打折到重做｜实测 60ms 与 1s 时 4 个元素 `opacity:0`，3s 才到 .986，首屏 2.6s 空白；根因 `en is not defined`（motion.js:138，console 实测报错）。改：14→10px、.62→.44s cubic-bezier(.16,1,.3,1)、兜底 2.6→1.2s、删 138 行死代码。失效条件：`body{overflow:hidden}`（base.css:79）下不产生滚动。移动端替代：同套。
5. 倾斜｜成立但硬｜2.4° 对；`.is-tilting` 切 `.12s linear`（实测 0.12s，base.css:375）无加减速；`.tilt-inner` 实测 `transition:0s` 跳变。改：.18s cubic-bezier(.22,.61,.36,1)、回正 .55s cubic-bezier(.2,.9,.25,1)、inner 补同曲线。移动端替代：FINE 已挡（motion.js:156），直接取消。
6. 磁吸｜撤掉｜transform 写 `.magnet-inner`（motion.js:203），过渡却声明在 `.magnet`（base.css:377）→ 实测 0.38s / 0s，位移硬切，弹性曲线从未生效。改：过渡挂 inner，R 72→64、MAXD 5→4。移动端替代：按下 scale(.985) 120ms。

## 三、「更圆滑」的数值化含义

- 圆角：--r1 12→10、--r2 20→16、--r3 40→28（base.css:59）。16 是甜点，20 起像气泡、40 像 AI 卡。
- 缓动：只留两条——入场 cubic-bezier(.16,1,.3,1)、回位 cubic-bezier(.2,.9,.25,1)；删掉全部 linear（base.css:375、378）。
- 时长：微交互 140–180ms、面板 200–240ms、场景 380–560ms，超过 560 一律砍。
- 位移：translateY 上限 10px（现 14px，base.css:369）。
- 透明度：只做 0 与 1 两端，不留中间值常驻；`.dim` 外圈 .78→.42。
- 还硬的三处：`translateY(14px)`、`.12s linear`、`.is-tilting` 靠切 class 改时长（切 class 本身即硬切）。

## 四、三件必须保留 / 三件建议撤掉

保留：① 系统箭头与 `:focus-visible` 双轨（base.css:408）；② 名称牌锚对象、不跟光标（motion.js:51）；③ 位移只写视觉层、命中框不动（motion.js:203）。
撤掉：① 聚光灯；② `.dropdown` 常驻浮层；③ 磁吸。
