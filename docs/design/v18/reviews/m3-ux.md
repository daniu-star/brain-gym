# 回神 Resnap · v18 六效果 UX 意见

一句话：六个效果里只有下拉服务用户任务，其余五个服务设计者；「更圆滑」靠时长与缓动（开 0→190ms、620→320ms），不靠加效果；可达地板未破，破的是悬停信息。

## 1 六个效果的服务对象

- 名称牌：服务设计者，打折。不回答「今天的数是多少」「现在该做什么」，只加副标题；02-today 9 个元素带 data-name，扫过即弹（src/motion.js:46）。改为焦点触发，延迟 180ms（motion-spec.json:68）。
- 下拉：服务用户，保留。四个入口是「接下来做什么」的出口（src/pages/02-today.html:241-251）。常驻可见与 200ms 收要改（见 3）。
- 聚光灯：服务设计者，撤掉。不携带任务信息，又把远场线性压暗 30%、ΔL* 12.5（base.css:437-439 的 α.78）。替代是焦点态。
- 滚动渐显：服务设计者，打折。默认隐藏违反内容优先（base.css:369，见 5）。
- 倾斜：服务设计者，打折。只留装饰卡；处方卡（src/pages/02-today.html:266）撤，它紧挨「今天的数」。
- 磁吸：服务设计者，撤掉。5px 位移不回答任务；全站 16 处、01-landing 8 处，spec 上限 1 处（motion-spec.json:242），光标扫过多处拉扯（推断）。

## 2 悬停依赖的可达性风险

- 触屏：名称牌信息全丢。只挂 pointerenter（src/motion.js:46），不判 hover 能力，点按闪 120ms 读不完；下拉只挂 pointerenter/leave（:77-78），无 click 切换，触摸下无法稳定控制开合。替代：名称进可见副文本或 aria-label；菜单改 click 切换加 aria-expanded；长按 420ms 显示、1.6s 自隐（motion-spec.json:89-90）。
- 键盘：名称牌与聚光灯 0 个 focus 分支（:45-60、:104），焦点用户零反馈；下拉靠 focus 开（:79），Tab 进面板立刻 blur 转 200ms 关（:75），焦点留在将关的面板里。替代：focusin 定位名称牌与灯光；.dropdown 用 focus-within 保开；关闭前 restoreFocus（motion-spec.json:120-123）。
- 无鼠标：pointerenter 无可等价事件，data-name 不进可访问名，读屏只念「更多」，丢掉「设置与导出」。替代：aria-label 常驻；全站 0 个 aria-expanded（实测）。

## 3 0.2 秒与 0.5 秒

- 手抖出界：200ms 够。生理性手抖 8-12Hz 即周期 83-125ms，200ms 盖住 2 个周期，回摆即 pointerenter 取消计时（src/motion.js:72）；实测 120ms 仍开、320ms 已关（audit/motion.json）。缺的是 12px 接缝与 60ms 迟滞（motion-spec.json:104、116），边界会闪。
- 快速扫过：慢不在关，在开。v18 开 0ms（:72），擦过「更多」即弹；spec 要求 190ms（motion-spec.json:95）。500ms 关闭是 2.5 倍，多挂 0.3s，太慢。
- 推荐：开 190ms、关 200ms（0.2 秒成立）、12px 接缝加 60ms 迟滞；朝面板移动取消计时。
- 陷阱：关闭态必须 visibility:hidden。当前 .dropdown 无关闭态样式（src/pages/02-today.html:201-212 无 opacity/visibility/display），0 条 .open 规则，四个链接永久可聚焦（base.css:518）；测试只看 class（test_motion.py:30），所以「通过」。只设 opacity:0 仍可聚焦。修法：关闭态 visibility:hidden;opacity:0;pointer-events:none，打开态复位。

## 4 聚光灯的安全边界

- 压暗上限：按 spec 预算 ΔL* 2.8，α ≤.035、硬上限 .05（motion-spec.json:134-135）；米色当量 α ≤.18（ΔL* 2.9）。当前 α.62-.78 实测 ΔL* 9.9-12.5，超 3.5-4.5 倍；4.5:1 文本掉到 4.17，破 AA。
- 光池下限：净空 ≥ 半径加 32px，绝对 ≥240px。当前 480×46%=220.8px（base.css:437-438）；600px 宽处方卡（src/pages/02-today.html:115）需 ≥332px，两侧 80px 被压暗（推断）。
- 关闭阈值：目标区文本原对比 <7.0:1 即关（ink-3 实测 7.22:1）；spec 的 4.5 门槛偏松（motion-spec.json:163）；触屏关（src/motion.js:88 只判 RM/MEASURE）；测量屏已关。

## 5 滚动的内容优先

- 判违反。三证：隐藏无 js-motion 门控（base.css:369 无前缀；0 条 html.js-motion 规则，src/motion.js:215 的类无人用）→ JS 失败即永久空白（0 个 noscript）；兜底 2600ms 即最多空白 2.6s（:149-151）；audit/motion.json 首屏 reveal_first op=0。另 :138 的 en 越出 forEach 作用域（strict 抛 ReferenceError），高元素分支永不执行。
- 推荐：阈值 .05、rootMargin 底 0；时长 320ms；位移 10px；兜底 1200ms；首屏不隐藏（motion-spec.json:185-189）。

## 6 发布前必须关掉的 6 个开关

1. 聚光灯（src/motion.js:88、base.css:429）。
2. 磁吸（:181、base.css:377），01-landing 8 处。
3. 处方卡倾斜（src/pages/02-today.html:266）；装饰卡限 1.8°（motion-spec.json:197）。
4. 名称牌 hover-only（:46）。
5. 下拉常驻展开（src/pages/02-today.html:201-212 无关闭态）。
6. [data-reveal] 无门控隐藏（base.css:369）与 2.6s 兜底。
