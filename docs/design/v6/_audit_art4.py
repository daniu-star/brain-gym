# -*- coding: utf-8 -*-
"""Pass 4: WHICH photo set is actually shipped inside html-v6, and how the
photos are coupled to the interface (filter / transform / animation / layer)."""
import os, re, json, base64, hashlib, glob
from collections import Counter

H = "docs/design/html-v6"
ROOT = "docs/design/v6"

# index every delivered jpg by hash (both trees) + by (dims, lum)
from PIL import Image
import io
def L(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]
import numpy as np

idx = {}
for tree in ("art/ui", "art-sd/ui"):
    for p in glob.glob(os.path.join(ROOT, tree, "ART-*.jpg")):
        b = open(p, "rb").read()
        idx[hashlib.sha256(b).hexdigest()] = (tree, os.path.basename(p), len(b))
        a = np.asarray(Image.open(io.BytesIO(b)).convert("RGB"), np.float32)/255.
        idx[("dimlum", a.shape[1], a.shape[0], round(float(L(a).mean()),3))] = (tree, os.path.basename(p))

print("== A. base64 photos embedded in each screen ==")
tot_all = 0
for p in sorted(glob.glob(os.path.join(H, "*.html"))):
    src = open(p, encoding="utf-8").read()
    b64 = re.findall(r'data:image/(?:jpeg|jpg|png|webp);base64,([A-Za-z0-9+/=\s]{200,})', src)
    tot = 0; hits = []
    for s in b64:
        try:
            b = base64.b64decode(re.sub(r"\s", "", s))
        except Exception:
            continue
        tot += len(b); h = hashlib.sha256(b).hexdigest()
        if h in idx:
            hits.append(idx[h])
        else:
            try:
                a = np.asarray(Image.open(io.BytesIO(b)).convert("RGB"), np.float32)/255.
                k = ("dimlum", a.shape[1], a.shape[0], round(float(L(a).mean()),3))
                hits.append(idx.get(k, ("UNKNOWN", f"{a.shape[1]}x{a.shape[0]}", len(b))))
            except Exception:
                hits.append(("UNDECODABLE", "", len(b)))
    tot_all += tot
    if hits:
        print(f"{os.path.basename(p):34} {len(hits)} img  {tot/1024:7.1f}KB")
        for t, n, sz in hits:
            print(f"      {t:9} {n:14} {sz/1024:7.1f}KB")
print(f"total embedded image bytes {tot_all/1024:.1f}KB")

print("\n== B. how the photo is coupled: filter / transform / animation / z ==")
KEYS = ["backdrop-filter", "filter:", "duotone", "grayscale", "blend-mode",
        "mix-blend", "mask-image", "object-position", "transform:", "animation",
        "@keyframes", "parallax", "scale(", "noise", "grain"]
for p in sorted(glob.glob(os.path.join(H, "*.html"))):
    src = open(p, encoding="utf-8").read()
    c = Counter()
    for k in KEYS:
        n = src.count(k)
        if n: c[k] = n
    print(f"{os.path.basename(p):34} " + "  ".join(f"{k}×{v}" for k, v in c.items()))
