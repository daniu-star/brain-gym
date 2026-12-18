# Figma 交付状态（最后更新：2026-12-05 00:10）

## 文件
- 文件：https://www.figma.com/design/EdodVZutus0Y5RbZzvHDFh/Untitled
- 直达画板：https://www.figma.com/design/EdodVZutus0Y5RbZzvHDFh/Untitled?node-id=7-14
- 顶层 frame：`回神 Resnap · 原型 v1（8 屏 · 可编辑）`，位置 (0,0)，实测 **6180×2705**，底色 `#0C0B0E`

## 已确认可用的写入通道（浏览器 Web 版 + CDP）
**唯一稳定通道：向画布投递文件（合成 DragEvent）。**
```js
const f = new File([bytes], 'x.svg', { type: 'image/svg+xml' });
const dt = new DataTransfer(); dt.items.add(f);
const t = document.elementFromPoint(cx, cy);
['dragenter','dragover','drop'].forEach(ev =>
  t.dispatchEvent(new DragEvent(ev, { bubbles:true, cancelable:true, clientX:cx, clientY:cy, dataTransfer:dt })));
```
- 认 `<svg>`（含渐变/圆角/文字），导入后是**可编辑图层**（Frame / Group / VECTOR / TEXT / 渐变），文案层名保留 `copy/*` 约定。
- 大文件可 `gzip` 后 base64 传输，页内 `DecompressionStream('gzip')` 还原（deck.svg 44KB → 6.2KB base64），实测可行。
- 投完图后用右侧属性栏 inp 改 `X-position` / `Y-position` / `Color`：用原生 value setter + `input`/`change`/`Enter` 事件可提交。

## 已证实不可用（勿重试）
| 通道 | 结果 |
|---|---|
| 剪贴板 `Ctrl+V` 粘 SVG | 偶发成功（`letter-spacing` 必须带 `px`），之后长期失效 |
| `File → Place image…` | `File format not recognized or failed to convert` |
| chrome-devtools `upload_file` | `Access denied: ... not within any of the configured workspace roots` |
| Figma 远程 MCP `mcp.figma.com` | 必须 OAuth，`figd_` token 只对 REST 有效 |
| REST `GET /v1/files`、`/v1/images` | 间歇 429 `Rate limit exceeded` |
| 页内 `fetch` 外网/本机 | CSP 拦截 |

## 已知缺口
1. **照片尚未进入画布**：SVG 里的 `<image>` 会被导入器剥离；照片需另投（可把 JPEG 以同样 DragEvent 投成 Image 图层，再按 `docs/design/v6/02-placement.md` 的坐标摆放）。
2. 画布右侧 (7000,0) 还留一张 `s01 1` 单屏 frame（等 deck 校验用，可删）。
3. 本会话无法看图（模型不接受图像输入），所有验收只能白盒：尺寸、文字层、导出 PNG 的亮度统计。

## 素材与参数
- 8 屏源文件：`screens/*.svg`（1440×1024，占位文案）
- 拼图版：`deck.svg`（6180×3228，8 屏按 4+3+1 排布）
- 照片：`docs/design/v6/art-sd/ui/ART-01..16.jpg`；落位表 `docs/design/v6/02-placement.md`
- 桌面版插件备用：`manifest.json` + `code.js`（13 屏 / 365 图层），桌面 Figma `Plugins → Development → Import` 后 `Ctrl+Alt+P` 即可一次生成。
