#!/usr/bin/env python3
"""训练帧：扁平绝对定位（无嵌套满幅容器），避免导入器把 stage 帧铺满并盖住文字。"""
import pathlib

W, H = 1440, 900
PAPER = "#F2ECDE"; INK = "#171512"; INK2 = "#6F6A5F"; INK3 = "#7A7468"; LINE = "#DFD8C8"; LINE2 = "#E8E2D4"
MONO = '"IBM Plex Mono",monospace'
SANS = '"Noto Sans SC",sans-serif'

cells = []
gx, gy, step = 592, 292, 114   # 88 格 + 26 间距
for r in range(3):
    for c in range(3):
        on = r == 1 and c == 1
        cells.append(f'<div style="position:absolute;left:{gx + c*step}px;top:{gy + r*step}px;'
                     f'width:88px;height:88px;background:{LINE2};opacity:.55"></div>')
cells.append(f'<div style="position:absolute;left:{gx + step + 36}px;top:{gy + step + 36}px;'
             f'width:16px;height:16px;background:{INK}"></div>')

dots = "".join(f'<div style="position:absolute;left:{gx + c*step + step/2}px;top:{gy + r*step + step/2}px;'
               f'width:2px;height:2px;background:{INK};opacity:.18"></div>'
               for r in range(3) for c in range(3))

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<style>html,body{{margin:0;height:{H}px;overflow:hidden;background:{PAPER}}}</style></head>
<body>
<div style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;background:{PAPER}"></div>

<div style="position:absolute;left:34px;top:22px;font-family:{MONO};font-size:11px;letter-spacing:1.5px;color:{INK2};text-transform:uppercase">SPATIAL N-BACK · 空间位置</div>
<div style="position:absolute;left:660px;top:14px;font-family:{SANS};font-size:20px;letter-spacing:1.5px;color:{INK2}">N =</div>
<div style="position:absolute;left:706px;top:8px;font-family:{MONO};font-size:26px;font-weight:500;color:{INK}">2</div>
<div style="position:absolute;right:34px;top:22px;font-family:{MONO};font-size:11px;letter-spacing:1.6px;color:{INK2};text-transform:uppercase">质量 A</div>
<div style="position:absolute;right:104px;top:26px;width:6px;height:6px;border-radius:3px;background:{INK}"></div>
<div style="position:absolute;right:118px;top:26px;width:6px;height:6px;border-radius:3px;background:{INK};opacity:.3"></div>
<div style="position:absolute;right:132px;top:26px;width:6px;height:6px;border-radius:3px;background:{INK};opacity:.3"></div>

<div style="position:absolute;left:0;top:64px;width:{W}px;height:1px;background:{LINE}"></div>
<div style="position:absolute;left:0;top:64px;width:331px;height:1px;background:{INK}"></div>

{''.join(cells)}
{dots}

<div style="position:absolute;left:34px;bottom:60px;font-family:{SANS};font-size:12px;line-height:1.9;color:{INK3}">
  <b style="color:{INK};font-weight:600">规则</b>　当前位置与 2 步前相同就按空格<br>
  不同就不按　·　按错与控制一样，都会被记录</div>
<div style="position:absolute;right:34px;bottom:60px;text-align:right;font-family:{MONO};font-size:11px;letter-spacing:.6px;color:{INK3}">
  07 / 30<br><span style="font-family:{SANS};font-size:10.5px;letter-spacing:.4px;color:#9A9384;margin-top:6px;display:block">ESC 退出 · 本次不计</span></div>
</body></html>"""

p = pathlib.Path("v15-train-flat.html"); p.write_text(html, encoding="utf-8")
print(p.name, p.stat().st_size)
