# -*- coding: utf-8 -*-
"""「headless 截图会不会丢 backdrop-filter」的可复跑判定。

做法：同一页面渲染两次（bf 开 / bf 关），各截一张 PNG，
在玻璃带内部取像素做差。若两张图完全相同 → 截图管线把玻璃当背景一起拍进去了（没丢）；
若带内像素几乎不变而带外不变 → 玻璃没被渲染（丢了）。
结论比"据说会丢"更可靠，可随时复跑同一脚本。

用法: python docs/design/v17/scripts/glass_export_fidelity.py
"""
import io
import json

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#111;margin:0}
.stage{position:relative;width:800px;height:300px;overflow:hidden;isolation:isolate}
.bgm{position:absolute;inset:0;background:
  repeating-linear-gradient(90deg,#000 0 6px,#fff 6px 12px),
  repeating-linear-gradient(0deg,#f00 0 10px,#00f 10px 20px)}
.strip{position:absolute;left:0;right:0;bottom:0;height:90px;color:#fff;
  background:rgba(255,255,255,.12);border-top:1px solid rgba(255,255,255,.5)}
.bf .strip{backdrop-filter:blur(26px) saturate(1.6);-webkit-backdrop-filter:blur(26px) saturate(1.6)}
</style></head><body>
<div class="stage" id="stage"><div class="bgm"></div><div class="strip"></div></div>
</body></html>"""


def shot(pg, on):
    pg.evaluate("on=>{document.getElementById('stage').className='stage'+(on?' bf':'')}", on)
    pg.wait_for_timeout(250)
    return Image.open(io.BytesIO(pg.screenshot(clip={"x": 0, "y": 0, "width": 800, "height": 300})))


def main():
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 400}, device_scale_factor=1)
        pg.set_content(PAGE)
        pg.wait_for_timeout(300)
        a = shot(pg, True)
        bb = shot(pg, False)
        b.close()

    A = np.asarray(a.convert("RGB")).astype(np.int16)
    B = np.asarray(bb.convert("RGB")).astype(np.int16)
    band = slice(210, 300)      # .strip 区域（bottom 90px）
    out_band = slice(0, 200)    # 带外对照
    band_diff = np.abs(A[band] - B[band]).mean()
    out_diff = np.abs(A[out_band] - B[out_band]).mean()
    # 带内高频能量：模糊过则方差骤降
    var_b = float(np.asarray(a.convert("L")).astype(np.float32)[band].var())
    var_n = float(np.asarray(bb.convert("L")).astype(np.float32)[band].var())

    out.update({
        "band_mean_abs_diff": round(float(band_diff), 2),
        "outside_mean_abs_diff": round(float(out_diff), 2),
        "band_variance_bf": round(var_b, 1),
        "band_variance_nobf": round(var_n, 1),
        "verdict": ("截图保留了玻璃（带内差 %.2f/255）" % band_diff) if band_diff > 6
                   else ("截图丢了玻璃（带内差 %.2f/255 ≈ 0）" % band_diff),
    })
    print(json.dumps(out, ensure_ascii=False, indent=1))
    with open("docs/design/v17/scripts/glass_export_fidelity.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()