"""给需要压字的出血图预烧 scrim，并核算压字对比度。
对比度口径：WCAG 相对亮度，文字用 #F2ECDE（CREAM）。
"""
import os, numpy as np
from PIL import Image

UI = "docs/design/v6/art/ui"
CREAM = (242, 236, 222)

def rel_lum(rgb):
    c = np.asarray(rgb, np.float32) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2])

def contrast(a, b):
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def bottom_ramp(h, start, amax, p=1.35, color=(18, 17, 20)):
    t = np.linspace(0, 1, h)[:, None]
    a = np.clip((t - start) / max(1e-6, 1 - start), 0, 1) ** p * amax
    return np.repeat(a, 3, 1)  # (h,3)

def top_ramp(h, end, amax, color=(18, 17, 20)):
    t = np.linspace(0, 1, h)[:, None]
    a = np.clip((end - t) / max(1e-6, end), 0, 1) ** 1.0 * amax
    return np.repeat(a, 3, 1)

def apply(img, alpha_rows, color):
    a = alpha_rows[:, None, :] if alpha_rows.ndim == 2 else alpha_rows
    arr = np.asarray(img, np.float32)
    out = arr * (1 - a) + np.array(color, np.float32)[None, None, :] * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

def report(img, bands, x0, x1):
    arr = np.asarray(img, np.float32)
    for name, y0, y1 in bands:
        reg = arr[y0:y1, x0:x1]
        # 取最不利的 95 分位亮度（亮处压字最危险）
        lum = 0.2126*reg[:,:,0] + 0.7152*reg[:,:,1] + 0.0722*reg[:,:,2]
        p95 = np.percentile(lum, 95)
        dark = np.clip(p95, 0, 255)
        solid = np.array([dark, dark, dark])       # 保守：整块按第 95 亮处理
        c = contrast(CREAM, solid)
        flag = "OK " if c >= 4.5 else "FAIL"
        print(f"  {flag} {name:12} y{y0}-{y1}  p95亮度 {p95:5.1f}  对比 {c:5.2f}")

JOBS = [
  # art, 底图, 下压起点, 下压上限, 上压终点, 上压上限
  ("ART-01", 0.00, 0.88, 0.62, 0.62),   # 首屏：上下都压，中段留给画面
  ("ART-04", 0.34, 0.76, 0.30, 0.80),   # 今天左栏
  ("ART-13", 0.34, 0.66, 0.30, 0.58),   # 移动
  ("ART-15", 0.00, 0.72, 0.00, 0.00),   # 分享卡：整张压暗
]

for aid, bs, bmax, tend, tmax in JOBS:
    p = os.path.join(UI, aid + ".jpg")
    im = Image.open(p).convert("RGB"); W, H = im.size
    al = bottom_ramp(H, bs, bmax)
    if tmax > 0:
        al = np.maximum(al, top_ramp(H, tend, tmax))
    out = apply(im, al, (18, 17, 20))
    outc = out.crop((0, 0, W, H))
    raw = out.copy(); raw.save(p, quality=78, optimize=True, progressive=True)
    print(f"{aid} {W}x{H} {os.path.getsize(p)//1024}KB")

# 核算今天左栏：560×1024 上的文字区（导出图 840×1536，按比例 1.5x）
im = Image.open(os.path.join(UI, "ART-04.jpg")).convert("RGB").resize((560, 1024), Image.LANCZOS)
print("\n今天左栏压字对比：")
report(im, [("品牌行", 40, 90), ("脑力余额", 580, 610), ("236px 数字", 610, 800),
            ("说明两行", 810, 890)], 40, 500)
