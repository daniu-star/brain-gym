"""Bake soft scrims under text zones so cream type clears 4.5:1, then report measured contrast."""
import base64, io, json
import numpy as np
from PIL import Image, ImageFilter

A = "D:/健脑/docs/design/pdf/assets"
CREAM = 0.80  # relative luminance of #EFE9DC

ZONES = {
    "c2-landing": [
        ("headline", (60, 230, 790, 480), 0.108),
        ("sub",      (76, 496, 760, 546), 0.082),
        ("meta",     (76, 566, 560, 600), 0.082),
        ("cta",      (76, 622, 400, 712), 0.100),
        ("facts",    (76, 846, 800, 906), 0.082),
        ("brand",    (60, 36, 330, 112), 0.095),
        ("panel",    (806, 120, 1384, 800), 0.092),
    ],
    "c2-today": [
        ("brand",    (70, 46, 400, 112), 0.095),
        ("state",    (60, 190, 660, 400), 0.108),
        ("sub",      (76, 410, 700, 456), 0.082),
        ("cta",      (76, 470, 420, 552), 0.100),
        ("meta",     (76, 566, 520, 600), 0.082),
        ("panel",    (740, 160, 1384, 780), 0.092),
        ("band",     (60, 806, 1360, 906), 0.086),
    ],
}


def lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def soft_mask(h, w, box, feather=90):
    x0, y0, x1, y1 = box
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = np.maximum(np.maximum(x0 - xx, xx - x1), 0)
    dy = np.maximum(np.maximum(y0 - yy, yy - y1), 0)
    d = np.sqrt(dx ** 2 + dy ** 2)
    return np.clip(1 - d / feather, 0, 1) ** 1.35


def main():
    report = {}
    for name, zones in ZONES.items():
        arr = np.asarray(Image.open(f"{A}/{name}.jpg").convert("RGB"), np.float32) / 255.0
        h, w, _ = arr.shape
        mult = np.ones((h, w), np.float32)

        for zname, box, target in zones:
            m = soft_mask(h, w, box)
            probe = lum(arr) * (1 - m) + lum(arr) * m  # base
            # binary search the darkening factor for this zone
            lo, hi = 0.0, 0.94
            for _ in range(24):
                k = (lo + hi) / 2
                cand = mult * (1 - m * k)
                p95 = np.percentile((lum(arr) * cand)[box[1]:box[3], box[0]:box[2]], 95)
                if p95 > target:
                    lo = k
                else:
                    hi = k
            mult = mult * (1 - m * hi)
            zl = (lum(arr) * mult)[box[1]:box[3], box[0]:box[2]]
            p95 = float(np.percentile(zl, 95))
            ratio = (CREAM + 0.05) / (p95 + 0.05)
            report.setdefault(name, []).append({
                "zone": zname, "p95": round(p95, 4), "contrast": round(ratio, 2),
                "k": round(float(hi), 3), "ok": ratio >= 4.5,
            })

        out = np.clip(arr * mult[..., None], 0, 1)
        im = Image.fromarray(np.uint8(out * 255)).filter(ImageFilter.GaussianBlur(0))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88, optimize=True)
        raw = buf.getvalue()
        open(f"{A}/{name}.jpg", "wb").write(raw)
        open(f"{A}/{name}.b64", "w").write(base64.b64encode(raw).decode())
        print(name, len(raw) // 1024, "KB")

    for name, rows in report.items():
        print(name)
        for r in rows:
            print("   ", r)


if __name__ == "__main__":
    main()