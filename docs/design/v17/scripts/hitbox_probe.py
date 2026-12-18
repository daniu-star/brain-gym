# -*- coding: utf-8 -*-
"""倾斜卡片 / 磁吸按钮：命中框是否跟着视觉走 → 会不会改变点击目标。

判定方法：对同一块区域做逐像素命中采样（elementFromPoint），
比较「动效开启」与「动效关闭」两次采样里"点下去命中的元素"是否相同。
不同 = 用户瞄准的和点中的不是一个东西。

用法: python docs/design/v17/scripts/hitbox_probe.py
"""
import json

from playwright.sync_api import sync_playwright

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#F6F2E9;font:16px/1.7 sans-serif}
.grid{display:grid;grid-template-columns:repeat(3,384px);gap:24px;width:1200px;margin:80px auto}
.card{height:220px;background:#FCFAF4;border:1px solid rgba(31,29,24,.14);border-radius:16px;padding:20px}
.card.t{transform-style:preserve-3d;will-change:transform}
.btn{display:inline-block;height:52px;padding:0 30px;line-height:52px;background:#171512;color:#FCFAF4;
  border:0;border-radius:8px;font-size:16px}
</style></head><body>
<div class="grid">
  <div class="card t" data-i="0"><b>卡片 A</b></div>
  <div class="card t" data-i="1"><b>卡片 B</b></div>
  <div class="card t" data-i="2"><b>卡片 C</b></div>
</div>
<div style="margin:60px auto;width:1200px"><button class="btn" id="m">开始测量</button></div>
</body></html>"""

# 采样：返回每个采样点命中的元素标识
SAMPLE = r"""
(pts) => pts.map(([x,y]) => {
  const el = document.elementFromPoint(x, y);
  if (!el) return '-';
  const c = el.closest('.card'); if (c) return 'card' + c.dataset.i;
  if (el.closest('#m')) return 'btn';
  return 'body';
})
"""

TILT = r"""
() => {
  const el = document.querySelector('.card[data-i="0"]');
  el.classList.add('tilting');
  el.style.transform = 'perspective(1100px) rotateX(1.2deg) rotateY(2.4deg) translateZ(0) scale(1.012)';
}
"""

MAGNET = r"""
() => {
  const el = document.getElementById('m');
  el.style.transform = 'translate3d(5px,5px,0)';
}
"""

# 修复写法：只移动视觉层（内层 span），命中框（button 自身）不动
MAGNET_FIX = r"""
() => {
  const el = document.getElementById('m');
  const v = el.querySelector('.mv');
  v.style.transform = 'translate3d(5px,5px,0)';
}
"""


def main():
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.set_content(PAGE)
        pg.wait_for_timeout(300)

        # ---- 倾斜：沿卡片 A 右边界 ±12px 采样，看命中的是谁 ----
        box = pg.evaluate("""()=>{const r=document.querySelector('.card[data-i="0"]').getBoundingClientRect();
            return {l:r.left,r:r.right,t:r.top,b:r.bottom};}""")
        pts = [[box["r"] + dx, box["t"] + 110] for dx in range(-12, 13, 2)]
        before = pg.evaluate(SAMPLE, pts)
        pg.evaluate(TILT)
        pg.wait_for_timeout(420)          # 等 .4s 过渡落定（真实交互里是持续跟随）
        after = pg.evaluate(SAMPLE, pts)
        tilt_flips = sum(1 for a, c in zip(before, after) if a != c)
        # 视觉框位移：transform 后的包围盒
        box2 = pg.evaluate("""()=>{const r=document.querySelector('.card[data-i="0"]').getBoundingClientRect();
            return {l:r.left,r:r.right};}""")
        out["tilt"] = {
            "samples": len(pts),
            "hit_target_changed": tilt_flips,
            "edge_shift_left_px": round(box2["l"] - box["l"], 2),
            "edge_shift_right_px": round(box2["r"] - box["r"], 2),
            "detail": list(zip([round(x - box["r"], 1) for x, _ in pts], before, after)),
        }

        # ---- 磁吸：按钮被移开 5px 后，原视觉位置还命中不命中按钮 ----
        bb = pg.evaluate("""()=>{const r=document.getElementById('m').getBoundingClientRect();
            return {l:r.left,r:r.right,t:r.top,b:r.bottom};}""")
        epts = [[bb["l"] + 2, bb["t"] + 26], [bb["r"] - 2, bb["t"] + 26],
                [bb["l"] + 26, bb["b"] - 2], [bb["l"] + 26, bb["t"] + 2]]
        b_before = pg.evaluate(SAMPLE, epts)
        pg.evaluate(MAGNET)
        pg.wait_for_timeout(300)
        b_after = pg.evaluate(SAMPLE, epts)
        out["magnet"] = {
            "samples": len(epts),
            "hit_target_changed": sum(1 for a, c in zip(b_before, b_after) if a != c),
            "before": b_before, "after": b_after,
            "displacement_px": 5,
        }

        # ---- 修复写法：磁吸只动内层视觉层，复测同一组采样点 ----
        pg.evaluate("""()=>{const el=document.getElementById('m');
          el.innerHTML='<span class="mv" style="display:inline-block;pointer-events:none">开始测量</span>';
          el.style.transform='none';}""")
        pg.wait_for_timeout(120)
        f_before = pg.evaluate(SAMPLE, epts)
        pg.evaluate(MAGNET_FIX)
        pg.wait_for_timeout(250)
        f_after = pg.evaluate(SAMPLE, epts)
        out["magnet_inner_layer_fix"] = {
            "samples": len(epts),
            "hit_target_changed": sum(1 for a, c in zip(f_before, f_after) if a != c),
            "before": f_before, "after": f_after,
        }
        b.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    with open("docs/design/v17/scripts/hitbox_probe.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()