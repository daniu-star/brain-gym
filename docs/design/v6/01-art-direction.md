# 回神 Resnap · v6 生成式图像美术方向书

> 对象：16 张图，全部由模型生成，**不使用图库**。一批拍完，不补拍、不换风格。
> 拍摄设定：同一个早上 06:12，同一间有窗的房，同一束窗光。每张图都是这个早上的一次快门，尺度不同，光不变。
> 服从 `DESIGN-SYSTEM-v2.md` §4 色板（纸 #F6F2E9 / 夜 #121114 / 墨 #171512 / 朱砂 #B0491D / 霞橙 #FF8F5A 只作光 / 雾青 #2E7A6F / 苔绿 #3F6550 只表示恢复）与 §5 光位（左上 35°）、§19.3 六成噪点、§20 像素预算。

## 1. 三条锚句

1. **拍的是时刻，不是意境**：一张图必须能被说出"几点、在哪、光从哪个窗进来"。说不出的，废。
2. **光只有一个来处**：左上 35° 的窗光，零补光、零轮廓光、零反光板。出现第二处亮源，废。
3. **舒服不等于好看**：每张必须留一处不完美——水渍、灰尘、0.8° 倾斜、出画裁切。干净到像渲染的，废。

## 2. 统一调色 / 光位

| 项 | 锁定值 | 验收口径 |
|---|---|---|
| 光源 | 唯一窗光，方向左上 35°（画面 x18% / y6%） | 数第二亮源，有即废 |
| 色温 | 4300K ±150K，16 张同值，不做冷暖对撞 | 灰度化后中灰偏暖 |
| 对比 | 夜压版 mean .28–.40 / p05 .08–.14 / p95 .72–.88；纸上版 mean .44–.58 / p05 .16–.24 / p95 .80–.92 | Pillow 直方图三数 |
| 饱和 | 全图 mean sat **0.10–0.22**，单像素 ≤0.55（仅光晕可越） | 现 `assets/v6/t1.jpg` sat .465、`t2` .387 是失败样本 |
| 色相 | 只允许暖橙 H15–40 + 雾青 H165–185；第三色相面积 ≤6% | H 直方图统计 |
| 颗粒 | 图内 35mm 胶片颗粒，**阴影里看得见**；页面再叠 6%（§19.3） | 拉普拉斯方差下限，不是均匀噪点 |
| 景深口径 | 21:9→24mm f/5.6；4:3·1:1→50mm f/2.8–5.6；2:3→50mm f/2.8 或 100mm f/8–11；9:16→35mm f/2.8–5.6 | 禁 f≤1.8；虚化 ≤2 档且 edges 保留 |
| 输出 | 长边 ≥2400（通栏）/ ≥1600（其余），JPEG q92 | 无水印、无字 |
| 后期 | 只做裁切 + 6% 噪点 + scrim；duotone 降级为"统一薄层"，因饱和度已在图内到位 | 二次重染色会把色带放大 |

**图内禁用**：青柠色、朱砂实色块、饱和绿；霞橙只作光；苔绿不得用于"成功/做得好"的语境。

## 3. 三类图像分工

| 类 | 张数 | 占比 | 解决什么情绪 | 落点 | 失败长相 |
|---|---|---|---|---|---|
| 写实摄影 | 9 | 56% | "这是真的今天"的信任；给玻璃提供高频细节（§19 玻璃的唯一物理前提） | 首屏大图、今天页、分享卡、抽屉 | 图库感：居中、完美、无出画 |
| 抽象光形 | 4 | 25% | 呼吸与「雾会散」的动态，提供渐变但不指认物体 | 通栏、结算卡、模块卡 | 烟雾壁纸：糊、无结构、发紫 |
| 微距材质 | 3 | 19% | 触感与自然感，小尺寸不失真 | 118×184 缩略、1:1 徽章 | 塑料感、假颗粒、像 3D |

## 4. 生成清单

| id | 用途（页 / 位置） | 比例·尺寸 | 主体与构图 | 光线与景深 | 英文提示词（可直接喂） | 负向词 |
|---|---|---|---|---|---|---|
| V6-01 | 01 落地页首屏通栏 | 21:9 · 2400×1030 | 窗外树冠被雾吃掉一半，主体右 60%，左 38% 平雾 | 左上 35° 窗光；24mm f/5.6；夜压 | Treetops seen through a misted apartment window at 6:12 am. Wet foreground leaves sharp, distant branches dissolved by fog. One window light from upper-left 35°, 4300K, no fill. 24mm f/5.6 so fog layers separate. Paper-grey and fog-teal, saturation 12%. 35mm grain in shadows. Subject right 60%, left 38% flat pale fog. no text, no letters, no watermark. | text, logo, watermark, purple/magenta glow, second light source, HDR halo, oversharpened, centred symmetry, cartoon, 3D render |
| V6-02 | 06 证据页顶部通栏 | 21:9 · 2400×1030 | 抽象：窗上水汽里一条暖光带，无物件 | 单一后逆光；50mm f/4，1/4s；纸上 | Abstract: one warm band of 6 am light behind drifting condensation on a window, no objects, no figures. Long exposure 1/4 s so the mist smears slowly. 50mm f/4, soft edges, no circular highlights. Amber and fog-teal only, saturation 10%, heavy film grain, one backlit haze from upper-left 35°, 4300K. Left half empty for type. no text, no letters, no watermark. | text, logo, watermark, objects, silhouettes, purple, neon, bokeh balls, banding, plastic sheen |
| V6-03 | 02 今天页左栏 560×1024 | 9:16 · 1080×1920 | 桌面 / 玻璃杯 / 窗框切左上角，主体右下 | 左上 35°；35mm f/2.8；夜压 | Small morning room in vertical: pale wood desk edge, clear glass of water, folded paper, old window frame cutting the top-left corner. Only that window light, upper-left 35°, 4300K, long soft shadow. 35mm f/2.8, focus on the glass rim, room behind keeps edges. Warm grey and fog-teal, saturation 14%, 35mm grain. Composition pushed right, upper-left third flat. no text, no letters, no watermark. | text, watermark, faces, extra fingers, purple cast, clipped HDR, CGI interior, symmetrical staging |
| V6-04 | 02 今天页卡 1（118×184） | 2:3 · 800×1200 | 微距：纸纤维 + 一道折痕 | 掠射光；100mm f/8；纸上 | Macro: unbleached paper surface, cellulose fibres, one shallow crease catching light, a speck of dust. Raking light from upper-left 35°, 4300K, no reflector. 100mm macro f/8, only the crease in focus, far edge falling off. Paper beige to warm grey, saturation 12%, fine grain. Fibres run out of frame diagonally. no text, no letters, no watermark. | text, watermark, plastic texture, fake grain, digital noise, oversharpened, pure white |
| V6-05 | 02 今天页卡 2 | 2:3 | 本子边缘 + 一支斜放的笔与长影 | 左上 35°；50mm f/2.8 | Close shot: closed notebook edge on a wooden desk, one pen lying diagonal, its long soft shadow. Single window light, upper-left 35°, 4300K; the shadow is the only dark shape. 50mm f/2.8, notebook edge sharp, desk soft but not mush. Warm brown-grey with fog-teal in shadow, saturation 15%, grain. Cropped at the frame edge, not centred. no text, no letters, no watermark. | text, watermark, deformed hand, purple, harsh flash, HDR, tabletop stock photo |
| V6-06 | 02 今天页卡 3 | 2:3 | 抽象：墙上一道倾斜光带 | 左上 35°；35mm f/4，1/60s | Abstract: one shaft of morning light crossing bare plaster, slightly tilted, wall texture visible inside the beam. Source off-frame upper-left 35°, 4300K, no second light. 35mm f/4, 1/60 s, beam edge crisp, interior breathing. Warm amber on warm grey, saturation 14%, strong grain. Diagonal framing, one corner left empty. no text, no letters, no watermark. | text, watermark, circus lens flare, purple, neon, second light, gradient banding |
| V6-07 | 02 今天页卡 4 | 2:3 | 逆光叶脉，叶从右边出画 | 后逆光；100mm f/5.6 | Macro: a single leaf vein held against the light, translucent teal tissue, fine hairs on the edge. Backlit by window light from upper-left 35°, 4300K, nothing else lit. 100mm macro f/5.6, one vein sharp, falloff within 8mm. Moss-teal only, saturation 16%, grain in the darks. Leaf enters from the right and is cut by the frame. no text, no letters, no watermark. | text, watermark, neon green, plastic leaf, wire, cartoon, oversaturated |
| V6-08 | 01 落地页 demo 单图 840×630 | 4:3 · 1600×1200 | 一只手把杯子放桌上，不露脸 | 左上 35°；50mm f/2.0 | A hand setting a clear glass on a pale wooden table, sleeve edge only, no face. Window light upper-left 35°, 4300K, single source, one catchlight on the rim. 50mm f/2.0, glass and fingertips in focus, table falling soft. Warm neutral, saturation 12%, grain, slight motion blur in the hand. Cropped at the wrist. no text, no letters, no watermark. | text, watermark, face, extra fingers, manicured AI hand, purple, softbox gloss |
| V6-09 | 04 结算页主卡图 | 4:3 | 抽象：水汽开始散开的口子 | 后逆光；50mm f/2.8；纸上 | Abstract: condensation on glass starting to clear, a soft transparent patch opening in the mist, warm 6 am light behind it from upper-left 35°, 4300K. No objects. 50mm f/2.8, clearing edge defined, mist beyond smooth. Amber to fog-teal, saturation 12%, deep grain, one faint caustic. Clearing low-right, upper-left corner flat. no text, no letters, no watermark. | text, watermark, objects, purple, neon, bokeh balls, smoke machine, banding |
| V6-10 | 05 趋势页主图 | 4:3 | 窗台四盆植物俯拍，叶重叠 | 左上 35°；50mm f/4 | Four small potted plants on a window sill, shot from just above, leaves overlapping. Cool-soft morning light from upper-left 35°, 4300K, glass behind misted. 50mm f/4, front leaves sharp, sill falls off gently. Fog-teal and dry moss, saturation 15%, grain. Leaf rows run diagonal, one leaf cut by frame. no text, no letters, no watermark. | text, watermark, hydroponic neon, plastic pots, purple, oversharpened, symmetry |
| V6-11 | 06 证据页 1:1 方图 | 1:1 · 1400×1400 | 玻璃杯在纸上投硬影，影内焦散更亮 | 左上 35°；50mm f/5.6 | Square: a clear glass casting a hard-edged shadow on cartridge paper, the caustic inside the shadow brighter than the paper. One morning light from upper-left 35°, 4300K, nothing else. 50mm f/5.6, glass edge and shadow edge both sharp. Paper beige to ink, saturation 8%, fine grain, dust specks. Glass right of centre, shadow running left. no text, no letters, no watermark. | text, watermark, purple, harsh flash, HDR halo, fake caustic, 3D render |
| V6-12 | 08 移动页模块卡 | 1:1 | 抽象：窗帘漏进的一块不规则光，非圆斑 | 左上 35°；85mm f/2.8 | Square abstract: one irregular patch of warm morning light on a matte wall, edge feathered by a curtain, no round bokeh, no lens balls. Single source upper-left 35°, 4300K. 85mm f/2.8, faint plaster texture inside the patch, edges soft over 30mm. Amber on warm grey, saturation 12%, heavy grain. Patch off-centre right, corners empty. no text, no letters, no watermark. | text, watermark, bokeh balls, purple, neon, lens flare, 3D render |
| V6-13 | 09 分享卡 368×640 | 9:16 | 窗外雾 + 一根枯枝压下半，上 34% 空 | 后逆光；35mm f/5.6；夜压 | Vertical from inside a window at 6:15: misted glass, one bare branch crossing the lower third, far shapes dissolved. Backlit window light upper-left 35°, 4300K, no fill. 35mm f/5.6, branch sharp, fog in layers. Fog-teal and pale paper, saturation 12%, grain. Upper third nearly empty pale grey for type. no text, no letters, no watermark. | text, watermark, moody purple, fog machine, bokeh, HDR, stock-photo melancholy |
| V6-14 | 07 AI 抽屉 520×900 底图 | 9:16 | 晨光里窗框斜影打在墙上，左边缘留暗 | 单一离框光；35mm f/4；夜压 | Vertical interior wall at dawn: the shadow of a window frame falling diagonal across plaster, one corner deep, dust in the beam. Single light off-frame upper-left 35°, 4300K, shadows held open. 35mm f/4, plaster texture sharp, corners near-black. Ink-black to warm amber, saturation 10%, strong grain. Shadow lines to lower-right, left edge dark and quiet. no text, no letters, no watermark. | text, watermark, purple, neon, high-contrast HDR, crushed vignette, 3D render |
| V6-15 | 徽章 / 空态块 | 1:1 | 微距：纸上水滴当透镜 | 后逆光；100mm f/11 | Macro square: one water droplet on unbleached paper, the droplet acting as a lens showing the fibre beneath, backlit. Window light upper-left 35°, 4300K, no second source. 100mm macro f/11, droplet and fibre both sharp. Paper beige, faint amber refraction, saturation 12%, very fine grain, one hair on the paper. Droplet low-right, off-centre. no text, no letters, no watermark. | text, watermark, plastic water, CGI, purple, oversharpened, fake macro blur |
| V6-16 | P12 设置页抽屉底 / 规范页样图 | 3:4 · 1500×2000 | 逆光亚麻窗帘边，折线从左上到右下 | 单一后逆光；85mm f/4 | Vertical 3:4: the edge of a linen curtain backlit by morning sun, weave visible, half the frame in soft shadow. Source upper-left 35°, 4300K, single. 85mm f/4, weave sharp at the fold, curtain falling soft into the room. Paper beige and warm grey, saturation 10%, grain. Fold runs top-left to bottom-right, lower-left dark and empty. no text, no letters, no watermark. | text, watermark, purple, polyester sheen, HDR, symmetry, stock curtain photo |

## 5. 文字安全区规则

| # | 规则 | 数字门槛 |
|---|---|---|
| R1 | 主体一律偏右：主体重心横坐标落在 62–78% | 左 38% 为低对比区：亮度方差 ≤0.05、局部对比 ≤1.6:1 |
| R2 | 文字只压暗，不压亮（或亮字只压暗底） | 文字块 p95 ≤0.44（暗场）/ ≥0.62（亮场），块内方差 ≤0.05 |
| R3 | 亮度焦点与文字焦点不同轴 | 最亮点 p99 落在 y 28–55%；文字块在 y >62% 或 <22% |
| R4 | 21:9 通栏：字压左 38%，底部 20% 交给 scrim | 主体不得进左 38% 与底 20% |
| R5 | 2:3 缩略（118×184）：只压底部 30% | 上 70% 必须有一个 118px 下仍可辨认的形状，否则缩略成色块 |
| R6 | 9:16 分享卡：上 34% 空、下 26% 深，主体占中间 40% | 上区 p95 ≤0.60，下区 p05 ≤0.14 |
| R7 | 1:1 徽章块默认零文字；必须加字只压四角 12% 边距 | 只压暗角，不压主体 |
| R8 | 交付附一张安全区截图：把文字块框在图上量 mean / p05 / p95 | 三数达标才算交付；不达标改图，不改字色 |

## 6. 如何避免 AI 味

1. **构图不居中**：主体重心不许落在 48–52%；提示词固定写 `off-centre, cropped at frame edge`。
2. **禁奶油散景**：提示词删掉 `bokeh`；全图 ≥3 个圆形光斑即弃，虚化必须仍见边缘。
3. **光源唯一且可数**：提示词固定 `single window light, no fill light, no rim light`；出图先找第二亮源，有就弃。
4. **色相锁两族 + 饱和上限**：出图跑 H 直方图，非暖橙/雾青面积 >6% 即弃——`t1` sat .465 这类就是 AI 味来源。
5. **颗粒在光里**：提示词写 `35mm film grain, grain visible in shadows`；靠页面 6% 噪点救不回"平"，颗粒必须是画面的一部分。
6. **每张点一处"手滑"**：水渍、指纹、灰尘、0.8° 倾斜、出画裁切——在提示词里点名这一处，不交给随机。
7. **禁通用美学词**：删掉 `minimalist / dreamy / ethereal / aesthetic / moody`，只留时间、天气、器材、色温这些可验证参数；形容词只会被翻译成图库模板。
8. **人只露手不露脸**：一项画面最多一只手，保留真实关节与指甲边缘；出现"AI 手"直接弃。
9. **第一关不是好看**：能不能说出"几点拍的"。说不出，光位不成立，再美也弃。

## 7. 验收三问（30 秒）

1. **光**：3 秒内指得出光从哪来，且只有一处？指不出或数出两处——弃。
2. **压字**：缩到 20%（288px 宽），把文字块框上去，还安静吗？有高频穿过或硬边切字——弃。
3. **骨**：转灰度，构图还立得住？焦点唯一且不居中——留；靠颜色撑着的，弃。

**硬门槛（任一项不过不进清单）**：mean sat 0.10–0.22 / p95 ≤0.88 / 0 文字 / 0 第二光源 / 长边尺寸达标。
三问全过但说不出拍摄时间的，仍打回——那是图库，不是我们的早上六点。
