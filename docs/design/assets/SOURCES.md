# 素材来源清单（回神 Resnap · 首屏与分享卡视觉资产）

> 收集时间：2026-12-04 ｜ 全部 12 张取自 **Pexels**，统一适用 **Pexels License**：可免费用于商业项目、无需署名、可修改。本项目仍标注作者以示尊重。
> 全部为**真实照片**（非插画 / 3D 渲染 / 海报），无任何画面内文字。文件均已校验：前 4 字节 `FF D8 FF`（JPEG）、像素宽 ≥1600、体积 150KB–900KB。每张的来源页与作者名均已回到 Pexels 照片页核对一致。

| 文件名 | 作者 | 来源链接 | 许可证 | 用途建议 | 体积 |
|---|---|---|---|---|---|
| `raw/fog-forest-dawn-01.jpg`<br>2400×1600 | Jean-Daniel Francoeur | https://www.pexels.com/photo/misty-forest-scene-with-pine-trees-in-haze-31737036/ | Pexels License | 首屏主视觉底层。上半屏近乎纯白雾面（顶部亮度 0.98），标题压在 0–38% 高度区时对比度最稳 | 398,649 B |
| `raw/fog-forest-ridge-01.jpg`<br>2400×1600 | Zülfü Demir | https://www.pexels.com/photo/foggy-forest-in-rize-turkiye-s-misty-mountains-38828096/ | Pexels License | 首屏备选 / 第二屏过渡。饱和度 0.10，接近无彩，适合做「雾会散」擦除动效的底层 | 303,487 B |
| `raw/fog-lake-dawn-01.jpg`<br>2400×1564 | Serhii Barkanov | https://www.pexels.com/photo/misty-morning-sunrise-over-tranquil-lake-37443540/ | Pexels License | 首屏或「呼吸」段落全幅背景。湖面留白多，适合居中放一句短文案 | 271,975 B |
| `raw/fog-forest-vertical-01.jpg`<br>2400×3600 | Musa Tuğrul Karataş | https://www.pexels.com/photo/trees-covered-in-foggy-14845824/ | Pexels License | 分享卡竖版底图（2:3 原生，裁 3:4 / 9:16 均有余量）。顶部大片白雾（0.77）可承载分享卡标题 | 524,108 B |
| `raw/light-shaft-window-01.jpg`<br>1800×2400 | Yusuf ÇALIK | https://www.pexels.com/photo/sunlight-streaming-through-warehouse-window-30142157/ | Pexels License | 「开灯」过场：室内窗光柱斜切空厂房地面，用作由暗转亮的转场帧 | 596,972 B |
| `raw/light-shaft-rays-01.jpg`<br>2400×1600 | hejpetrpepa Pepa | https://www.pexels.com/photo/sunlight-breaking-through-forest-trees-40992667/ | Pexels License | 「开灯」过场备选。林间放射状光柱，饱和度仅 0.12，可直接当灰度光柱 mask 素材 | 374,903 B |
| `raw/light-shaft-glow-01.jpg`<br>2400×3606 | Plato Terentev | https://www.pexels.com/photo/golden-sunrise-with-floating-dust-particles-38239969/ | Pexels License | 「雾会散」暖光层：低太阳眩光与浮尘粒，screen 模式下叠加出暖橙颗粒 | 367,011 B |
| `raw/water-ripple-glitter-01.jpg`<br>2400×1600 | Sóc Năng Động | https://www.pexels.com/photo/rippled-water-surface-with-sunlight-reflections-37154092/ | Pexels License | 动效占位与分享卡背景。低饱和银灰涟漪 + 细碎高光（饱和度 0.11），可做慢速位移 / 缩放循环 | 521,529 B |
| `raw/glass-caustics-01.jpg`<br>1800×1196 | wal_ 172619 | https://www.pexels.com/photo/rippling-water-surface-with-sunlight-patterns-36120669/ | Pexels License | 玻璃材质测试图。真实水面焦散光网（连续亮多边形网格），用于校准 caustics 着色器 | 629,516 B |
| `raw/glass-caustics-02.jpg`<br>2400×1350 | Diana ✨ | https://www.pexels.com/photo/glistening-clear-water-9866870/ | Pexels License | 玻璃 / 水光测试备选。青绿水面上清晰的亮黄绿焦散网，与 01 对照测色温差异 | 633,488 B |
| `raw/bokeh-warm-teal-01.jpg`<br>2400×1600 | Rob N | https://www.pexels.com/photo/abstract-bokeh-lights-in-golden-and-blue-hues-35960986/ | Pexels License | 渐变光网参考。暖橙 + 青紫双色虚焦光斑，可反推首屏背景的双色径向渐变 | 410,533 B |
| `raw/dew-leaf-01.jpg`<br>2400×1600 | Jess Loiterton | https://www.pexels.com/photo/a-close-up-shot-of-water-droplets-on-a-leaf-6390453/ | Pexels License | 自然感点睛。叶脉上的清透水珠，用在「清空后」完成态小图或分享卡角落，展示尺寸 ≤120px | 470,647 B |

**合计 12 张 / 5,502,818 B ≈ 5.25 MB**

---

## 使用规则（设计侧必须遵守）

1. **图片只做背景与氛围层，不承载任何文字。** 文字一律由 HTML / CSS 渲染在图片之上；图片内不得出现可读文案（本批素材已逐张确认无画面文字）。
2. **必须叠 scrim 渐变保证文字对比度 ≥ 4.5:1。** 建议做法：在照片上覆盖 `linear-gradient(180deg, rgba(6,10,14,.55) 0%, rgba(6,10,14,.25) 38%, rgba(6,10,14,.72) 100%)`，或与品牌雾青底色（`#0B1418`）做 55%–75% 的乘法叠加；上线前用对比度工具实测正文（非标题大字）最坏情况下的比值，不达 4.5:1 就加深 scrim 而不是改字号。
3. **同屏最多 1 张照片。** 不做多图拼贴；需要第二种质感时用渐变、噪点或模糊光斑等纯 CSS / Canvas 图层叠加，避免视觉噪杂。
4. 选图偏好已按「低饱和 + 大面积留白 + 冷调」量化过：首屏四张雾图饱和度 0.10–0.26，顶部亮度 0.74–0.98，适合压深色标题。玻璃与 bokeh 类饱和度偏高（0.39–0.48），仅作材质参考，不建议整屏铺。
5. 所有素材仅用于 Web 端的首屏 / 过场 / 分享卡；如需印刷或二次分发，仍受 Pexels License 保护。保留本文件与 `manifest.json` 作为来源凭证。
