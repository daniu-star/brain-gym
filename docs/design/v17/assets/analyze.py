# -*- coding: utf-8 -*-
"""Objective metrics for the Resnap v17 asset pool.

ASCII-only stdout (Windows console is GBK). Files written with io.open utf-8.

Metrics, all computed with PIL + numpy, no eyeballing:
  lum_p5/p50/p95   perceptual luminance percentiles (0-255, Rec.709 on sRGB)
  sat_mean         HSV saturation mean (0-1)
  noise_sigma      textbook high-pass: std(gray - GaussianBlur(gray, r=2))
                   -> mixes real sensor grain WITH edge detail.
  flat_noise_sigma same high-pass, but only on pixels where the local gradient
                   is low (flat sky / wall / bokeh). This is the honest
                   "does this file carry real sensor noise" number.
  colors_unique    count of distinct RGB triples.
  dark_frac        fraction of pixels with lum < 45  (room for white type)
  edge_density     fraction of pixels with |Sobel| > 24 (composition busyness)
  colorfulness     Hasler-Sussstrunk C  (AI/oversaturated tell)
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = None
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cand")


def lum_of(im):
    a = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def sat_of(im):
    hsv = np.asarray(im.convert("HSV"), dtype=np.float32) / 255.0
    return hsv[..., 1]


def sobel(g):
    """Cheap gradient magnitude, x and y via np.diff on a padded array."""
    gp = np.pad(g, 1, mode="edge")
    gx = (gp[1:-1, 2:] - gp[1:-1, :-2]) * 0.5
    gy = (gp[2:, 1:-1] - gp[:-2, 1:-1]) * 0.5
    return np.hypot(gx, gy)


def colorfulness(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    rg = r - g
    yb = 0.5 * (r + g) - b
    return float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))


def metrics(path):
    im = Image.open(path)
    im.load()
    w, h = im.size
    rgb = im.convert("RGB")
    g = lum_of(rgb)
    g8 = Image.fromarray((g * 255).astype(np.uint8), mode="L")

    # --- high-pass noise ------------------------------------------------
    blur = g8.filter(ImageFilter.GaussianBlur(2))
    hp = (g * 255.0) - np.asarray(blur, dtype=np.float32)
    noise_sigma = float(hp.std())

    # flat-only noise: ignore pixels sitting on an edge
    grad = sobel(g * 255.0)
    flat = grad < 3.0
    if flat.sum() > 5000:
        flat_noise = float(hp[flat].std())
    else:
        flat_noise = float("nan")
    flat_frac = float(flat.mean())

    # --- tone / colour --------------------------------------------------
    p5, p50, p95 = (float(np.percentile(g, q) * 255.0) for q in (5, 50, 95))
    sat = float(sat_of(rgb).mean())
    arr = np.asarray(rgb, dtype=np.float32)
    packed = (arr[..., 0].astype(np.uint32) << 16) | \
             (arr[..., 1].astype(np.uint32) << 8) | \
             (arr[..., 2].astype(np.uint32))
    colors = int(np.unique(packed).size)
    edge_density = float((grad > 24).mean())
    dark_frac = float((g < 0.18).mean())

    return dict(
        file=os.path.basename(path),
        id=os.path.splitext(os.path.basename(path))[0],
        w=w, h=h,
        aspect=round(w / h, 4),
        bytes=os.path.getsize(path),
        lum_p5=round(p5, 1), lum_p50=round(p50, 1), lum_p95=round(p95, 1),
        lum_span=round(p95 - p5, 1),
        sat_mean=round(sat, 4),
        noise_sigma=round(noise_sigma, 3),
        flat_noise_sigma=round(flat_noise, 3) if flat_noise == flat_noise else None,
        flat_frac=round(flat_frac, 3),
        colors_unique=colors,
        edge_density=round(edge_density, 4),
        dark_frac=round(dark_frac, 4),
        colorfulness=round(colorfulness(arr / 255.0), 3),
    )


def grade(m):
    """A = real optical noise (usable as material/texture base).
       B = flat + low saturation (only good as a gradient / darkened bed).
       C = needs visual confirmation for a nameable subject (assigned later)."""
    n = m["flat_noise_sigma"]
    if n is None:
        n = m["noise_sigma"]
    flat = m["flat_frac"] > 0.35
    if n >= 1.0:
        return "A"
    if flat and m["sat_mean"] < 0.30:
        return "B"
    return "C"


def main():
    files = sorted(
        (os.path.join(SRC, f) for f in os.listdir(SRC) if f.lower().endswith(".jpg")),
        key=lambda p: int(os.path.splitext(os.path.basename(p))[0]),
    )
    rows = []
    for p in files:
        try:
            m = metrics(p)
            m["grade"] = grade(m)
            rows.append(m)
            print("ok %-5s %s" % (m["id"], m["grade"]))
        except Exception as exc:  # noqa: BLE001
            print("ERR %s %s" % (os.path.basename(p), exc))

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "metrics.json")
    with io.open(out, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(rows, ensure_ascii=False, indent=1))

    # compact CSV for quick scanning
    cols = ["id", "w", "h", "aspect", "bytes", "lum_p5", "lum_p50", "lum_p95",
            "sat_mean", "noise_sigma", "flat_noise_sigma", "flat_frac",
            "colors_unique", "edge_density", "dark_frac", "colorfulness", "grade"]
    with io.open(out.replace(".json", ".csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(cols) + "\n")
        for m in rows:
            fh.write(",".join("" if m[c] is None else str(m[c]) for c in cols) + "\n")

    tally = {}
    for m in rows:
        tally[m["grade"]] = tally.get(m["grade"], 0) + 1
    print("rows=%d tally=%s" % (len(rows), tally))


if __name__ == "__main__":
    sys.exit(main())
