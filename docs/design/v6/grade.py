"""统一调色：色相锁两族 + 饱和封顶 + 分区染色 + 胶片颗粒。
把 16 张来自模型的原图压成"同一个早上、同一台相机"。
用法: python docs/design/v6/grade.py
"""
import json, os
from PIL import Image
import numpy as np

SRC = "docs/design/v6/art"; DST = "docs/design/v6/art/grade"
os.makedirs(DST, exist_ok=True)

PAPER = np.array([246, 242, 233], np.float32)   # 高光偏纸
INK   = np.array([ 23,  21,  18], np.float32)   # 暗部偏墨
AMBER = np.array([255, 143,  90], np.float32)   # 光偏霞橙
TEAL  = np.array([ 46, 122, 111], np.float32)   # 冷侧偏雾青

def grade(path, out, sat_cap=0.22, grain=0.055, seed=7):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.float32) / 255.0
    lum = (0.2126*a[:,:,0] + 0.7152*a[:,:,1] + 0.0722*a[:,:,2])[..., None]
    # 1) 饱和封顶：超出的按比例往亮度靠
    mx = a.max(2, keepdims=True); mn = a.min(2, keepdims=True)
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    k = np.where(s > sat_cap, sat_cap / np.maximum(s, 1e-6), 1.0)
    a = lum + (a - lum) * k
    # 2) 分区染色：亮部往纸/霞橙，暗部往墨/雾青（很薄，系数 0.10）
    t = np.clip(lum, 0, 1)
    warm = (t ** 1.6) * 0.10
    cool = ((1 - t) ** 1.6) * 0.08
    a = a * (1 - warm - cool) + PAPER[None, None, :] / 255.0 * warm + INK[None, None, :] / 255.0 * cool
    # 3) 极薄暖调（4300K 感）
    a[..., 0] *= 1.012; a[..., 2] *= 0.988
    # 4) 胶片颗粒：阴影里更明显
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, a.shape[:2]).astype(np.float32)
    n = np.stack([n, rng.normal(0,1,a.shape[:2]), rng.normal(0,1,a.shape[:2])], -1)
    w = grain * (1.35 - 0.9 * t[..., 0])
    a = a + n * w[..., None]
    a = np.clip(a, 0, 1)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(out, quality=90, optimize=True, progressive=True)
    return out

man = json.load(open(os.path.join(SRC, "manifest.json"), encoding="utf-8"))
out = []
for x in man:
    if x.get("error"): continue
    src = os.path.join(SRC, x["file"]); dst = os.path.join(DST, x["file"])
    grade(src, dst, seed=hash(x["id"]) % 1000)
    o = dict(x); o["graded"] = True
    out.append(o)
    print(f"{x['id']} graded -> {os.path.getsize(dst)//1024}KB")
json.dump(out, open(os.path.join(DST, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"done {len(out)}")
