---
name: screens-qa
description: 检查回神 Resnap 的页面是否与设计稿一致、版式有没有压字/裁切。用户说「看看这屏对不对」「有没有压字」「跑一下视觉门禁」时使用。
---

# screens-qa

## 判断顺序（先严格后宽松，别倒过来）

1. **视觉门禁**：`python tools/gates/visual.py all`
   - 看 `底图差` 和 `排版差` **两个数**，不要只看总和。
   - `底图差 > 3.5` → 底图拿错或没加载，先查 `apps/web/assets/bg/<屏>.webp` 是不是从 Ardot 帧导出的。
   - `排版差 > 1.5` → 字的位置/字号/颜色不对，去 `layout.js` 比对坐标。
2. **版式门禁**：`python tools/gates/layout.py "http://127.0.0.1:8011/index.html?refstate=1#/<route>"`
   - 只认完整 URL；传 `all` 或 `#/today` 会直接报 `Cannot navigate to invalid URL`。
   - `CLIP` 才是真裁切；`OVERFLOW` 多是 CJK 字形超出 1em 行盒，属正常。

## 常见的假警报（不要修）

- 大数字（`57`、`K`、`4`）纵向 OVERFLOW：CJK 字形高度不受行高约束，`57` 215×184 落在 215×141 的盒里是正常的。
- `[OUTSIDE] '跳到主要内容' -9999,0`：skip-link 的常规隐藏方式。
- 训练屏没有光标层、没有动效：**这是设计**，不是 bug（`data-mode="training"` 会主动关掉所有效果）。

## 出问题时的定位套路

```bash
python tools/shot.py "http://127.0.0.1:8011/index.html?refstate=1#/today" C:/tmp/x.png
```

拿到截图后，与 `apps/web/assets/ref/02-today.png` 拼在一起看；**本模型没有图像输入**，
所以要用 `docs/design/v20/vlm.py` 的 `ask(path, prompt, 'google/gemini-3.5-flash')`，
或者直接用像素统计（`PIL` + `numpy` 算差值 >45 的墨迹带）——后者往往更快更准。

## 不要做的事

- 不要为了「过门禁」去放宽阈值。阈值是验收标准，不是障碍。
- 不要手改 `layout.js`（它是 `gen_layout.py` 生成的）；改设计稿 → 重新生成。手改会漏 `}`、拼出 `}}`，整页白屏。
