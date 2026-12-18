# -*- coding: utf-8 -*-
"""把 seedream 原图调成 C2 的夜色（与 c2-landing / c2-today 同曝光基准）。"""
import base64, io, pathlib
import numpy as np
from PIL import Image, ImageFilter

D = pathlib.Path(__file__).parent
AS = D / "assets"

def decode(path):
    return Image.open(io.BytesIO(base64.b64decode(path.read_text().strip()))).convert("RGB")

def lum(im):
    a = np.asarray(im, np.float32) / 255.0
    return float((0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]).mean())

tgt = lum(decode(AS / "c2-landing.b64"))
print("c2-landing mean", round(tgt, 3))

def tone(im, exp=1.30, bloom=0.18, vig_min=0.60, seed=11):
    a = np.asarray(im, np.float32) / 255.0
    l = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    t = np.clip(l, 0, 1) ** exp
    warm = np.array([1.00, 0.80, 0.62]); cool = np.array([0.34, 0.52, 0.60])
    mix = t[..., None] * warm + (1 - t)[..., None] * cool
    out = mix * (t[..., None] ** 0.92) * 0.84 + np.array([0.055, 0.050, 0.062])
    hi = np.clip((t - 0.52) / 0.48, 0, 1)
    hb = Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(70))
    out = out + (np.asarray(hb, np.float32) / 255.0)[..., None] * bloom
    H, W = out.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d2 = ((xx - W * 0.12) / (W * 0.55)) ** 2 + ((yy - H * 0.10) / (H * 0.55)) ** 2
    out = out + np.exp(-d2 * 2.1)[..., None] * 0.13
    nx = (xx / W - 0.5) * 2; ny = (yy / H - 0.5) * 2
    vi = np.clip((nx * nx + ny * ny) / 2, 0, 1)
    out = out * (1 - (1 - vig_min) * vi ** 1.5)[..., None]
    rng = np.random.default_rng(seed)
    out = out + rng.normal(0, 0.010, l.shape)[..., None]
    return np.clip(out, 0, 1)

def build(name, out_size, exp=1.30, q=66, extra=1.0):
    raw = Image.open(AS / f"{name}-raw.jpg").convert("RGB")
    # 居中裁到目标比例
    tw, th = out_size
    tr = tw / th
    w, h = raw.size
    if w / h > tr:
        nw = int(h * tr); raw = raw.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    else:
        nh = int(w / tr); raw = raw.crop((0, (h - nh) // 2, w, (h + nh) // 2))
    raw = raw.resize(out_size, Image.LANCZOS)
    arr = tone(raw, exp=exp)
    m = float(arr.mean())
    arr = np.clip(arr * ((tgt / m) ** 0.9) * extra, 0, 1)
    # 对比拉伸：seedream 原图本身低反差，拉回 c2 的高光基准（p95≈0.33）
    mu = float(arr.mean())
    arr = np.clip((arr - mu) * 1.55 + mu, 0, 1)
    arr = np.clip(arr * ((tgt / float(arr.mean())) ** 0.55), 0, 1)
    im = Image.fromarray((arr * 255).astype(np.uint8))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=q, optimize=True)
    b = buf.getvalue()
    (AS / f"{name}.b64").write_text(base64.b64encode(b).decode())
    im.save(AS / f"{name}.jpg", quality=q)
    print(f"{name}: {len(b)//1024} KB  mean {arr.mean():.3f}  size {im.size}")

build("c4-settle",   (1440, 1024), exp=1.26, q=66)
build("c4-trend",    (1440, 1024), exp=1.24, q=66)
build("c4-evidence", (1440, 1024), exp=1.22, q=66)
build("c4-share",    (420, 700),   exp=1.24, q=68)
