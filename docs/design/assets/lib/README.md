# 回神 Resnap · 视觉素材库 `assets/lib/`

> 品牌情绪：**雾会散**。清醒、克制、有呼吸感——不鸡血、不科技蓝、不医疗白。
> 这批素材解决的不是「背景图不够」，而是「页面太空、没有质感层次」。
> 打开 [`CONTACT-SHEET.html`](./CONTACT-SHEET.html) 双击即可按网格快速筛图（无外部依赖）。

## 1. 目录与规模

| 目录 | 文件数 | 体积 | 定位 |
|---|---|---|---|
| `photo/` | 39 | 24.35 MB | 真实照片：氛围层 |
| `illustration/` | 17 | 0.01 MB | 线性插画：结构与点缀 |
| `texture/` | 8 | 10.99 MB | 可平铺纹理：触感层 |
| `gradient/` | 8 | 4.07 MB | 网格渐变：空气与过渡 |
| **合计** | **72** | **39.41 MB** | |

精确清单见 [`manifest.json`](./manifest.json)（数组，一条对应一个文件；**条目数与文件数严格一致，无孤儿文件**）。

## 2. 素材怎么叠（重要）

页面视觉是**四层叠加**的，不是「一张大图铺满」。建议 z-index 由下到上：

| 层 | 用什么 | 典型做法 | 不透明度/混合 |
|---|---|---|---|
| L0 底 | `photo/` 或 `gradient/` | 全幅一张：雾林、窗光、网格渐变 | 照片 100%，其上必叠 scrim |
| L1 空气 | `gradient/` | 在照片上再叠一层 mesh 渐变，统一色温 | `opacity: .35–.6`，`mix-blend-mode: soft-light` |
| L2 触感 | `texture/` | 纸纹 / 颗粒 / 磨砂，给整页一层「颗粒感」 | `opacity: .06–.18`，`background-repeat: repeat` |
| L3 结构 | `illustration/` | 雾带、光柱、窗、云、枝影做出层次与界面骨架 | `color: var(--ink)`，currentColor 直接换色 |
| L4 内容 | — | 文字、按钮、卡片（**永远由 HTML/CSS 渲染，绝不进图片**） | — |

规则：
- **同屏最多 1 张照片**。要第二种质感，用渐变 + 噪点叠加，不要拼贴。
- 照片上压文字必须加 scrim，正文对比度实测 ≥ 4.5:1；不达标就加深 scrim，不要改字号。
- 纹理层是「加法」，`opacity` 超过 0.2 就会显脏；颗粒类只做 L2，不要当底图。
- 渐变默认 `background-size: cover`；`gradient/mesh-*.png` 是 2400×1600，足够 2× 屏的 1200×800 首屏。

## 3. 许可证

| 许可证 | 数量 | 义务 |
|---|---|---|
| CC0 / 公共领域 | 47 | 可商用、免署名 |
| Pexels License | 19 | 可商用、免署名 |
| CC BY | 6 | 可商用，**必须署名** |

细则：
1. **CC0 / 公共领域**（含本项目自生成的纹理、渐变、插画）：可商用、可改、**无需署名**。本项目仍记录作者以示尊重。
2. **Pexels License**：可商用、可改、无需署名；不可转售原图、不可暗示 Pexels 背书。
3. **CC BY 2.0 / 3.0 / 4.0**：可商用、可改，**必须署名**。页脚或「关于」里写一句即可，格式：
   `Photo by <作者> · <许可证> · via Wikimedia Commons`（`manifest.json` 的 `author` / `source_page` / `license` 三个字段就是这句话的全部素材）。
4. **本库刻意不收 CC BY-SA（相同方式共享）**：它会要求整个衍生页面按同一协议发布，与产品版权冲突。若以后要补，务必先确认能否接受该义务。
5. 素材**只用于 Web 端界面**；如需印刷、二次分发或做商品，需按各自许可证重新评估。

## 4. 禁止用法（与品牌基调直接冲突）

- ❌ 紫色 / 靛蓝 / 洋红主导的图；蓝紫渐变球；赛博霓虹；3D 玻璃球。
- ❌ 儿童卡通、冥想灵修风（莲花、曼陀罗、合十手）、企业图库式假笑团队照、正脸大笑人像。
- ❌ 明确医疗/科技蓝白配色（医院、仪器、DNA 双螺旋、发光大脑）。
- ❌ 图片里出现可读文字、招牌广告、品牌 logo（本批已逐张避开；若替换请自行核对）。
- ❌ 多图拼贴、整屏铺高饱和图（`sat > 0.45` 的图只做小尺寸点缀，见 `manifest` 里的建议用途）。
- ❌ 把照片当「插图」承载信息；插图一律用 `illustration/` 的矢量文件。

## 5. 技术规格

- **photo/**：宽 1600–2400 px（长边 2400 封顶），progressive JPEG，q88，单张 140 KB – 1.5 MB。命名 `主题-内容[-编号].jpg`。
- **illustration/**：SVG，`viewBox="0 0 64 64"`，`fill="none"`，`stroke="currentColor"`，`stroke-width="1.75"`（落在 1.5–2 的品牌区间）。
  - 改色：外层 `style="color:#B0491D"` 即整体换色；内联进 HTML 后可直接用 CSS 变量。
  - 两色效果用同色 `opacity` 层级实现，不引入第二个硬编码颜色，保证任何底色下都能改。
- **texture/**：1400×1400（grain 类 1024×1024），**FFT 周期噪声生成，四边严格无缝**，可直接 `background-repeat: repeat`。
- **gradient/**：2400×1600 PNG，多点高斯混合 + 有序抖动，无可见色带；色相只含暖橙 / 雾青 / 纸白 / 夜底。

## 6. 可复现

`photo/` 为外部素材（来源见 `manifest.json`）；`illustration/`、`texture/`、`gradient/` 均为**本项目本地生成**，不依赖任何第三方授权：

- 插画：`make_illustrations.py`——17 个手写路径的线性插画，构建时自校验（XML 合法、无硬编码色值、stroke 宽度在区间内）。
- 纹理：`make_textures.py`——`torus_noise()` 在 FFT 域生成周期场保证无缝，`fbm()` 叠多尺度，`seam_score()` 校验接缝。
- 渐变：`make_gradients.py`——`mesh()` 多点高斯叠加；用 6-bit 量化 + Bayer 有序抖动把单张体积压到 0.16–0.78 MB。

## 7. 维护

`manifest.json` 每条字段：

`file`（相对 `lib/` 的路径）· `type`（photo/illustration/texture/gradient）· `w` `h`（像素）· `bytes` · `source_page`（来源页，本地生成的写生成方式）· `author` · `license` · `suggested_use`（hero-bg / section-bg / card-photo / share-card / texture-overlay / grain-overlay / page-bg / reference-only …）· `mood`（一句中文情绪描述）

新增素材时：放进对应目录 → 补一条 manifest → 跑一次 `CONTACT-SHEET.html` 的生成脚本 → 确认「条目数 == 文件数」。`CONTACT-SHEET.html` 与本文的数字均由 manifest 汇总生成，不要手改。
