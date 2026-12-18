"""C2 grade: gentle night field, one warm source, teal shadow, bloom, soft vignette, grain, corner DOF."""
import base64, io, os
import numpy as np
from PIL import Image, ImageFilter

SRC = "D:/健脑/docs/design/v6/art-sd"
OUT = "D:/健脑/docs/design/pdf/assets"
os.makedirs(OUT, exist_ok=True)

W, H = 1440, 1024


def fit(im, w, h):
    im = im.convert("RGB")
    r = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * r + 1), int(im.height * r + 1)), Image.LANCZOS)
    l = (im.width - w) // 2
    t = (im.height - h) // 2
    return im.crop((l, t, l + w, t + h))


def blur(a, r):
    return np.asarray(Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)).filter(
        ImageFilter.GaussianBlur(r)), np.float32) / 255.0


def grade(im, power=1.35, lift=0.055, warm=(1.00, 0.80, 0.62), cool=(0.34, 0.52, 0.60),
          bloom=0.26, vig_min=0.55, grain=0.010, dof=2.2, light=(0.16, 0.08, 0.72)):
    a = np.asarray(im, np.float32) / 255.0
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    t = np.clip(lum, 0, 1) ** power

    w = np.clip((t - 0.12) / 0.55, 0, 1)[..., None]
    warmc = np.array(warm, np.float32)
    coolc = np.array(cool, np.float32)
    tone = coolc * (1 - w) + warmc * w
    out = tone * (t[..., None] ** 0.92)

    # keep true blacks near #0E0D10 instead of crushing to 0
    out = out * 0.84 + np.array([0.055, 0.050, 0.062], np.float32) * lift

    # bloom from the brightest region
    bright = np.clip((t - 0.52) / 0.48, 0, 1)[..., None] * warmc
    out = out + blur(bright, 70) * bloom

    # one warm source, top-left
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy, rad = light[0] * W, light[1] * H, light[2] * W
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / rad
    src = np.exp(-(d ** 2) * 2.1)[..., None] * warmc
    out = out + src * 0.13

    # soft vignette (never a hard frame)
    vd = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = 1 - (1 - vig_min) * np.clip(vd, 0, 1) ** 1.5
    out = out * v[..., None]

    # corner depth-of-field
    m = np.clip((vd - 0.55) / 0.75, 0, 1)[..., None]
    out = out * (1 - m) + blur(out, dof) * m

    # fine film grain
    rng = np.random.default_rng(20261204)
    out = out + rng.normal(0, grain, (H, W, 1)).astype(np.float32)

    return np.clip(out, 0, 1)


def lum_report(name, arr):
    l = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    print(f"{name}: mean={l.mean():.3f} p05={np.percentile(l,5):.3f} "
          f"p50={np.percentile(l,50):.3f} p95={np.percentile(l,95):.3f}")


def save(name, arr):
    im = Image.fromarray(np.uint8(arr * 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88, optimize=True)
    raw = buf.getvalue()
    with open(f"{OUT}/{name}.jpg", "wb") as f:
        f.write(raw)
    with open(f"{OUT}/{name}.b64", "w") as f:
        f.write(base64.b64encode(raw).decode())
    print(f"{name}.jpg {len(raw)//1024}KB")


def main():
    land = fit(Image.open(f"{SRC}/V6-01.jpg"), W, H)
    a1 = grade(land, power=1.35, vig_min=0.56)
    lum_report("c2-landing", a1)
    save("c2-landing", a1)

    today = fit(Image.open(f"{SRC}/V6-09.jpg"), W, H)
    a2 = grade(today, power=1.22, vig_min=0.60, light=(0.22, 0.06, 0.80))
    lum_report("c2-today", a2)
    save("c2-today", a2)


if __name__ == "__main__":
    main()