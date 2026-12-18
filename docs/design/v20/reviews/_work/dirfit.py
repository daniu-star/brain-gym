#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dominant light direction: theta* = argmax |corr(L*, cos(t)x+sin(t)y)|, plus corner L* and rim lift.
Run: python D:/健脑/docs/design/v20/reviews/_work/dirfit.py
Prints ASCII only.
"""
import os, glob, numpy as np
from PIL import Image

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))


def L_of(p):
    rgb = np.asarray(Image.open(p).convert("RGB")).astype(np.float64) / 255.0
    rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = rgb @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


def dirfit(p, step=4):
    L = L_of(p)[::step, ::step]
    H, W = L.shape
    g = np.indices(L.shape)
    x = (g[1] - W / 2) / W
    y = (g[0] - H / 2) / H
    v = L.ravel() - L.mean()
    best = (0.0, 0)
    for a in range(0, 180, 5):
        t = np.deg2rad(a)
        proj = (np.cos(t) * x + np.sin(t) * y).ravel()
        proj = proj - proj.mean()
        c = abs(float(np.dot(proj, v) / (np.linalg.norm(proj) * np.linalg.norm(v) + 1e-9)))
        if c > best[0]:
            best = (c, a)
    return best


rows = []
for p in sorted(glob.glob(os.path.join(DES, "v18", "shots", "*.png"))):
    if os.path.basename(p).startswith("_"):
        continue
    rows.append(("v18/" + os.path.basename(p), p))
for p in sorted(glob.glob(os.path.join(WORK, "shots_v10", "*.png"))):
    rows.append(("v10/" + os.path.basename(p), p))
poc = os.path.join(WORK, "poc", "poc-18deg.png")
if os.path.exists(poc):
    rows.append(("POC", poc))

print("image,corr,angle_deg")
for tag, p in rows:
    c, a = dirfit(p)
    print("%s,%.2f,%d" % (tag, c, a))
