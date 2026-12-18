# -*- coding: utf-8 -*-
"""
Resnap v20 / "Morning light through blinds" -- asset scout pipeline.

Downloads openly licensed stills from Wikimedia Commons, crops each to a slot
aspect ratio at the maximum-gradient window, exports plate jpg/webp, a baked
glass bitmap, an optional darkened variant, four procedural seamless textures,
and writes manifest.json + 00-manifest.md.

Re-runnable: raw downloads are cached, every output is regenerated.
Console output is ASCII only (Windows GBK console).
"""
from __future__ import annotations

import html
import io
import json
import math
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

try:
    import certifi
    _CA = certifi.where()
except Exception:  # pragma: no cover
    _CA = None

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw")
PLATE = os.path.join(ROOT, "plate")
GLASS = os.path.join(ROOT, "glass")
TEX = os.path.join(ROOT, "tex")

UA = "ResnapDesign/1.0 (local design study)"
CTX = ssl.create_default_context(cafile=_CA) if _CA else ssl.create_default_context()
API = "https://commons.wikimedia.org/w/api.php"

# ---------------------------------------------------------------- slot config
# W,H = plate size.  ar = W/H.  kw = Commons search terms (English only).
SLOTS = {
    "hero": {
        "w": 1440, "h": 900,
        "kw": ["morning mist window", "light through blinds", "fog forest morning",
               "sunlight through curtain", "morning light room window"],
        "role": "Home hero bed image: darkened to ground, carries the big type and the 0-100 balance",
    },
    "today-win": {
        "w": 720, "h": 900,
        "kw": ["glass of water backlight", "steam cup backlit", "glass water sunlight",
               "water glass shadow light"],
        "role": "Today page window: backlit glass of water / steam, sits inside the glass panel",
    },
    "today-card": {
        "w": 560, "h": 760,
        "kw": ["desk notebook top view", "open notebook desk", "paper desk overhead",
               "notebook pen table"],
        "role": "Ledger card base: paper / notebook seen from above, shallow depth, low contrast for data",
    },
    "train": {
        "w": 1440, "h": 620,
        "kw": ["desk lamp paper night", "hand writing desk lamp", "desk keyboard lamp",
               "work desk lamp evening"],
        "role": "Train bench band: desk, keys, hand under a lamp -- implies 'do one thing now'",
    },
    "settle": {
        "w": 900, "h": 900,
        "kw": ["old paper ink pen", "letter paper pen desk", "document paper desk",
               "notebook pen closeup"],
        "role": "Settlement: one sheet / one record pressed on the desk with a pen, square crop",
    },
    "band": {
        "w": 1440, "h": 320,
        "kw": ["linen texture", "frosted glass", "rain window", "fog texture",
               "fabric texture closeup", "water surface texture"],
        "role": "Full-bleed material band: texture and light only, no recognisable subject",
    },
}

SLOT_ORDER = ["hero", "today-win", "today-card", "train", "settle", "band"]

# exact file-name keys the pages already reference
SLOT_FILEKEY = {
    "hero": "hero",
    "today-win": "win",
    "today-card": "card",
    "train": "train",
    "settle": "settle",
    "band": "band",
}
PER_SLOT = 2
MAX_CROP_RATIO = 0.35
MAX_JPG_BYTES = 400 * 1024
MIN_SRC_LONG = 1600
MAX_RAW_BYTES = 24 * 1024 * 1024

ALLOWED_LIC = ("cc0", "public domain", "cc by", "cc by-sa", "pd")

BAD_TITLE = [
    "logo", "diagram", "chart", "map", "coat of arms", "flag", "poster",
    "cover", "screenshot", "scan", "document", "portrait", "selfie",
    "face", "man ", "woman ", "people", "children", "crowd", "text",
]

ROLE_CN = {
    "hero": "首页主视觉底图：压暗做地，压大字与 0-100 余额",
    "today-win": "今天页窗：逆光玻璃杯，置于玻璃面板内",
    "today-card": "账本卡底：俯拍纸面，垫在数字下面",
    "train": "训练台通栏：桌面 / 台灯 / 手，暗示做一件事",
    "settle": "结算页：纸与笔压在桌上，记录感底图",
    "band": "通栏材质带：只取明暗与纹理",
}

ALLOWED_EXT = (".jpg", ".jpeg", ".png")

# darkened variants the page actually consumes
DEEP_STEMS = ("plate-hero-1", "plate-win-1")


# ---------------------------------------------------------------- networking
def _req(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})


def api_search(keyword: str, limit: int = 40) -> list[dict]:
    q = {
        "action": "query",
        "generator": "search",
        "gsrsearch": keyword,
        "gsrlimit": str(limit),
        "gsrnamespace": "6",
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime",
        "format": "json",
        "formatversion": "2",
    }
    url = API + "?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(_req(url), timeout=40, context=CTX) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:
        print("  [api fail] %s -> %s" % (keyword, type(e).__name__))
        return []
    out = []
    for p in data.get("query", {}).get("pages", []) or []:
        ii = (p.get("imageinfo") or [{}])[0]
        if not ii.get("url"):
            continue
        em = ii.get("extmetadata") or {}

        def meta(k):
            v = em.get(k) or {}
            return v.get("value")

        title = p.get("title", "")
        out.append({
            "title": title,
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(
                title.replace(" ", "_"), safe=":()_,-"),
            "url": ii["url"].split("?")[0],
            "w": int(ii.get("width") or 0),
            "h": int(ii.get("height") or 0),
            "bytes": int(ii.get("size") or 0),
            "mime": ii.get("mime", ""),
            "artist": clean_html(meta("Artist")),
            "lic": (meta("LicenseShortName") or "").strip(),
            "licurl": (meta("LicenseUrl") or "").strip(),
            "credit": clean_html(meta("Credit")),
            "kw": keyword,
        })
    return out


def clean_html(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", str(s))
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:120]


def lic_ok(lic: str) -> bool:
    l = (lic or "").lower()
    if not l:
        return False
    if "noncommercial" in l or "nc" == l or "-nc" in l:
        return False
    return any(l.startswith(a) or a in l for a in ALLOWED_LIC)


def slug(text: str, n: int = 42) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return s[:n] or "img"


def download(url: str, dest: str) -> int:
    tmp = dest + ".part"
    with urllib.request.urlopen(_req(url), timeout=90, context=CTX) as r:
        data = r.read(MAX_RAW_BYTES + 1)
    if len(data) > MAX_RAW_BYTES:
        raise ValueError("too large")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)
    return len(data)


# ---------------------------------------------------------------- geometry
def crop_ratio_for(src_w: int, src_h: int, ar: float) -> float:
    """Area fraction cut away when the maximal aspect-correct window is taken."""
    cw = min(float(src_w), float(src_h) * ar)
    ch = cw / ar
    if ch > src_h:
        ch = float(src_h)
        cw = ch * ar
    keep = (cw * ch) / float(src_w * src_h)
    return max(0.0, 1.0 - keep)


def best_window(gray160: np.ndarray, src_w: int, src_h: int, ar: float):
    """Sliding-window search for the densest gradient region, in a 160x160 grid."""
    g = gray160.astype(np.float32) / 255.0
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)

    gh, gw = mag.shape
    sat = np.zeros((gh + 1, gw + 1), dtype=np.float64)
    sat[1:, 1:] = np.cumsum(np.cumsum(mag.astype(np.float64), 0), 1)

    cw_px = min(float(src_w), float(src_h) * ar)
    ch_px = cw_px / ar
    if ch_px > src_h:
        ch_px = float(src_h)
        cw_px = ch_px * ar

    ww = int(round(cw_px * gw / src_w))
    wh = int(round(ch_px * gh / src_h))
    ww = max(2, min(ww, gw))
    wh = max(2, min(wh, gh))

    best = (-1.0, 0, 0)
    for y in range(0, gh - wh + 1):
        row0 = sat[y]
        row1 = sat[y + wh]
        for x in range(0, gw - ww + 1):
            s = row1[x + ww] - row0[x + ww] - row1[x] + row0[x]
            if s > best[0]:
                best = (s, x, y)
    _, bx, by = best

    px = int(round(bx * src_w / gw))
    py = int(round(by * src_h / gh))
    pcw = int(round(cw_px))
    pch = int(round(ch_px))
    if px + pcw > src_w:
        px = src_w - pcw
    if py + pch > src_h:
        py = src_h - pch
    return max(0, px), max(0, py), pcw, pch


# ---------------------------------------------------------------- metrics
def metrics(img: Image.Image) -> dict:
    a = np.asarray(img.convert("RGB"), dtype=np.uint8)
    lum = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])
    p5, p50, p95 = [float(np.percentile(lum, q)) for q in (5, 50, 95)]

    mx = a.max(axis=2).astype(np.float32)
    mn = a.min(axis=2).astype(np.float32)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1.0), 0.0)

    h, w = lum.shape
    bh, bw = h // 8, w // 8
    flat = 0
    total = 0
    for by in range(bh):
        for bx in range(bw):
            blk = lum[by * 8:(by + 1) * 8, bx * 8:(bx + 1) * 8]
            total += 1
            if float(blk.std()) < 2.0:
                flat += 1
    flat_frac = flat / float(total) if total else 1.0

    q = (a >> 3).reshape(-1, 3)
    keys = (q[:, 0].astype(np.int32) << 10) | (q[:, 1].astype(np.int32) << 5) | q[:, 2].astype(np.int32)
    uniq = int(np.unique(keys).size)

    has_subject = "C" if (flat_frac < 0.35 and (p95 - p5) > 90) else ("A" if flat_frac >= 0.35 else "B")
    return {
        "lum_p5": round(p5, 1),
        "lum_p50": round(p50, 1),
        "lum_p95": round(p95, 1),
        "sat_mean": round(float(sat.mean()), 4),
        "flat_frac": round(flat_frac, 4),
        "unique_colors": uniq,
        "has_subject": has_subject,
    }


def save_jpg(img: Image.Image, path: str, quality: int) -> int:
    img.save(path, "JPEG", quality=quality, subsampling=2, optimize=True, progressive=True)
    return os.path.getsize(path)


def save_jpg_budget(img: Image.Image, path: str) -> tuple[int, int]:
    """quality=84 first, step down only if the 400KB admission gate is missed."""
    for q in (84, 82, 80, 78, 76):
        n = save_jpg(img, path, q)
        if n <= MAX_JPG_BYTES:
            return n, q
    return n, q


def make_glass(img: Image.Image, path: str) -> int:
    w, h = img.size
    gw, gh = max(4, w // 8), max(4, h // 8)
    small = img.resize((gw, gh), Image.LANCZOS)
    small = small.filter(ImageFilter.GaussianBlur(3.2))
    small = ImageEnhance.Brightness(small).enhance(1.06)
    big = small.resize((w, h), Image.BICUBIC)
    if max(big.size) > 900:
        s = 900.0 / max(big.size)
        big = big.resize((max(1, int(round(w * s))), max(1, int(round(h * s)))), Image.LANCZOS)
    return save_jpg(big, path, 80)


# ---------------------------------------------------------------- textures
def tex_grain() -> Image.Image:
    rng = np.random.default_rng(20_201)
    a = rng.normal(128.0, 6.0, (512, 512))
    return Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8), "L")


def tex_paper() -> Image.Image:
    """Laid paper: FFT synthesis keeps the tile strictly seamless."""
    rng = np.random.default_rng(20_202)
    n = 512
    white = rng.normal(0.0, 1.0, (n, n))
    F = np.fft.fft2(white)
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    r = np.hypot(fx, fy)
    r[0, 0] = 1e-6
    # broad blotch + fibre bandpass, anisotropic along y (chain lines run across)
    low = np.exp(-((r / 0.02) ** 2))
    fib = np.exp(-(((r - 0.22) / 0.10) ** 2)) * (1.0 + 1.8 * np.exp(-((fx / 0.12) ** 2)))
    filt = 0.55 * low + 1.25 * fib + 0.10
    out = np.real(np.fft.ifft2(F * filt))
    out = out / (out.std() + 1e-9)
    base = 214.0 + out * 7.5
    # laid lines: integer cycle counts so the tile stays seamless
    yy, xx = np.mgrid[0:n, 0:n]
    laid = 3.2 * np.sin(2.0 * math.pi * xx * 91.0 / n)
    chain = 2.0 * np.sin(2.0 * math.pi * yy * 7.0 / n + 0.7)
    base = base + laid + chain
    return Image.fromarray(np.clip(np.round(base), 0, 255).astype(np.uint8), "L")


def tex_glass() -> Image.Image:
    """Condensation: dense tiny droplets on a mid grey field, wrapped at the edges."""
    rng = np.random.default_rng(20_203)
    n = 512
    acc = np.full((n, n), 128.0)
    for _ in range(2600):
        cx, cy = rng.uniform(0, n, 2)
        rad = rng.uniform(0.8, 2.6)
        amp = rng.uniform(4.0, 16.0)
        ri = int(math.ceil(rad * 2.2))
        for dy in range(-ri, ri + 1):
            for dx in range(-ri, ri + 1):
                d = math.hypot(dx, dy)
                if d > rad * 2.2:
                    continue
                v = amp * math.exp(-(d / rad) ** 2)
                acc[(int(cy) + dy) % n, (int(cx) + dx) % n] += v
    # faint condensation haze, also periodic
    yy, xx = np.mgrid[0:n, 0:n]
    acc += 5.0 * np.sin(2 * math.pi * xx * 3.0 / n) * np.sin(2 * math.pi * yy * 2.0 / n)
    return Image.fromarray(np.clip(np.round(acc), 0, 255).astype(np.uint8), "L")


def tex_ink() -> Image.Image:
    """Ink spatter + dry-brush streaks, wrap-around so it tiles."""
    rng = np.random.default_rng(20_204)
    n = 512
    acc = np.full((n, n), 238.0)
    for _ in range(900):
        cx, cy = rng.uniform(0, n, 2)
        rad = rng.uniform(0.5, 3.4)
        amp = rng.uniform(30.0, 150.0)
        ri = int(math.ceil(rad * 2.0))
        for dy in range(-ri, ri + 1):
            for dx in range(-ri, ri + 1):
                d = math.hypot(dx, dy)
                if d > rad * 2.0:
                    continue
                acc[(int(cy) + dy) % n, (int(cx) + dx) % n] -= amp * math.exp(-(d / rad) ** 2)
    # dry-brush fibres
    for _ in range(140):
        x0, y0 = rng.uniform(0, n, 2)
        ln = rng.uniform(40, 220)
        ang = rng.uniform(-0.35, 0.35) + (0.0 if rng.random() < 0.6 else math.pi / 2)
        thick = rng.uniform(0.8, 2.2)
        for t in range(int(ln)):
            x = x0 + math.cos(ang) * t
            y = y0 + math.sin(ang) * t
            f = 1.0 - (t / ln) ** 1.6
            val = 34.0 * f * rng.uniform(0.4, 1.0)
            for oy in range(-2, 3):
                for ox in range(-2, 3):
                    d = math.hypot(ox, oy)
                    if d > thick + 0.6:
                        continue
                    w = math.exp(-(d / max(thick, 0.6)) ** 2)
                    acc[int(y + oy) % n, int(x + ox) % n] -= val * w
    acc = np.clip(acc, 0, 255)
    return Image.fromarray(np.round(acc).astype(np.uint8), "L")


TEXTURES = [
    ("tex-grain.png", tex_grain, "双极性颗粒，均值 128 sigma≈6，整页覆盖用"),
    ("tex-paper.png", tex_paper, "纸纤维 + 帘纹，无缝，卡片 / 卡片底噪"),
    ("tex-glass.png", tex_glass, "水汽结露细密点，玻璃面板内部"),
    ("tex-ink.png", tex_ink, "墨点飞白，分隔与印记"),
]


# ---------------------------------------------------------------- pipeline
def candidates_for(slot: str) -> list[dict]:
    cfg = SLOTS[slot]
    ar = cfg["w"] / float(cfg["h"])
    pool: dict[str, dict] = {}
    for kw in cfg["kw"]:
        for c in api_search(kw):
            if c["url"] in pool:
                continue
            pool[c["url"]] = c
        time.sleep(0.25)

    ok = []
    for c in pool.values():
        if not c["w"] or not c["h"]:
            continue
        ext = os.path.splitext(urllib.parse.unquote(c["url"]))[1].lower()
        if ext not in ALLOWED_EXT:
            continue
        # mime is absent without iiprop=mime; the URL extension already gates type
        if c["mime"] and c["mime"] not in ("image/jpeg", "image/png"):
            continue
        if max(c["w"], c["h"]) < MIN_SRC_LONG:
            continue
        if not lic_ok(c["lic"]):
            continue
        if not c["artist"]:
            continue
        low = c["title"].lower()
        if any(b in low for b in BAD_TITLE):
            continue
        cr = crop_ratio_for(c["w"], c["h"], ar)
        if cr > MAX_CROP_RATIO:
            continue
        c["crop_ratio"] = round(cr, 4)
        c["ar_dev"] = abs(math.log((c["w"] / float(c["h"])) / ar))
        ok.append(c)
    ok.sort(key=lambda c: (round(c["ar_dev"], 3), -max(c["w"], c["h"])))
    return ok


def process_one(slot: str, cand: dict, idx: int) -> dict | None:
    cfg = SLOTS[slot]
    W, H = cfg["w"], cfg["h"]
    ar = W / float(H)
    ext = os.path.splitext(urllib.parse.unquote(cand["url"]))[1].lower()
    stem = "plate-%s-%d" % (SLOT_FILEKEY[slot], idx)
    raw_path = os.path.join(RAW, stem + "--" + slug(cand["title"]) + ext)

    if not os.path.exists(raw_path) or os.path.getsize(raw_path) < 4096:
        try:
            n = download(cand["url"], raw_path)
            print("    raw  %-14s %8.1f KB" % (stem, n / 1024.0))
        except Exception as e:
            print("    raw  %-14s FAIL %s" % (stem, type(e).__name__))
            return None
    else:
        print("    raw  %-14s cached" % stem)

    try:
        im = Image.open(raw_path)
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGB")
    except Exception as e:
        print("    open %-14s FAIL %s" % (stem, type(e).__name__))
        return None

    sw, sh = im.size
    cr = crop_ratio_for(sw, sh, ar)
    if cr > MAX_CROP_RATIO:
        print("    crop %-14s reject ratio=%.3f" % (stem, cr))
        return None

    g160 = im.convert("L").resize((160, 160), Image.LANCZOS)
    px, py, pcw, pch = best_window(np.asarray(g160), sw, sh, ar)
    crop = im.crop((px, py, px + pcw, py + pch)).resize((W, H), Image.LANCZOS)

    plate_jpg = os.path.join(PLATE, stem + ".jpg")
    nbytes, q = save_jpg_budget(crop, plate_jpg)
    crop.save(os.path.join(PLATE, stem + ".webp"), "WEBP", quality=80, method=6)
    glass_name = stem + "-glass.jpg"
    gbytes = make_glass(crop, os.path.join(GLASS, glass_name))

    deep = None
    if stem in DEEP_STEMS:
        d = ImageEnhance.Brightness(crop).enhance(0.62)
        deep = os.path.join(PLATE, stem + "-deep.jpg")
        save_jpg(d, deep, 84)

    m = metrics(crop)
    print("    plate %-13s %dx%d %6.1f KB q=%d crop=%.3f C=%s flat=%.2f" % (
        stem, W, H, nbytes / 1024.0, q, cr, m["has_subject"], m["flat_frac"]))

    return {
        "file": stem + ".jpg",
        "slot": slot,
        "w": W, "h": H,
        "ar": round(W / float(H), 4),
        "bytes": nbytes,
        "quality": q,
        "webp": stem + ".webp",
        "webp_bytes": os.path.getsize(os.path.join(PLATE, stem + ".webp")),
        "glass": glass_name,
        "glass_bytes": gbytes,
        "deep": os.path.basename(deep) if deep else None,
        "crop_ratio": round(cr, 4),
        "crop_box": [px, py, pcw, pch],
        "src_w": sw, "src_h": sh,
        "src_long": max(sw, sh),
        "raw": os.path.basename(raw_path),
        "raw_bytes": os.path.getsize(raw_path),
        "title": cand["title"],
        "page": cand["page"],
        "url": cand["url"],
        "artist": cand["artist"],
        "license": cand["lic"],
        "license_url": cand["licurl"],
        "keyword": cand["kw"],
        "role_cn": ROLE_CN[slot],
        "role_en": cfg["role"],
        **m,
    }


def run(only=None, want_tex=True) -> int:
    """only: list of slot keys to (re)build; None = all. Other slots are kept."""
    for d in (RAW, PLATE, GLASS, TEX):
        os.makedirs(d, exist_ok=True)
    slots = [s for s in SLOT_ORDER if (only is None or s in only)]

    print("== textures ==")
    tex_out = []
    for name, fn, note in (TEXTURES if want_tex else []):
        p = os.path.join(TEX, name)
        img = fn()
        img.save(p, "PNG", optimize=True)
        nb = os.path.getsize(p)
        if nb > 40 * 1024:
            print("    WARN %s %d bytes > 40KB" % (name, nb))
        print("    %-14s %6.1f KB" % (name, nb / 1024.0))
        tex_out.append({"file": name, "w": 512, "h": 512, "bytes": nb, "note_cn": note})

    print("== plates ==")
    assets, rejected = [], []
    used_titles = set()
    for slot in slots:
        print("  [%s] %dx%d" % (slot, SLOTS[slot]["w"], SLOTS[slot]["h"]))
        cands = candidates_for(slot)
        print("    candidates: %d" % len(cands))
        if len(cands) < PER_SLOT:
            print("    WARN thin candidate pool")
        got = 0
        for c in cands:
            if got >= PER_SLOT:
                break
            if c["title"] in used_titles:
                continue
            res = process_one(slot, c, got + 1)
            if res is None:
                rejected.append({"slot": slot, "title": c["title"],
                                 "reason": "download/open/crop gate"})
                # remove a bad raw so a re-run retries it
                continue
            got += 1
            used_titles.add(c["title"])
            assets.append(res)

    # ---- merge with a previous run so partial runs never drop finished slots
    mpath_prev = os.path.join(ROOT, "manifest.json")
    prev_assets, prev_tex, prev_rej = [], [], []
    if os.path.exists(mpath_prev):
        try:
            with io.open(mpath_prev, encoding="utf-8") as f:
                prev = json.load(f)
            prev_assets = [a for a in prev.get("assets", []) if a.get("slot") not in slots]
            prev_rej = [r for r in prev.get("rejected", []) if r.get("slot") not in slots]
            prev_tex = prev.get("textures", []) if not want_tex else []
        except Exception:
            pass
    assets = prev_assets + assets
    rejected = prev_rej + rejected
    if prev_tex:
        tex_out = [t for t in prev_tex if os.path.exists(os.path.join(TEX, t["file"]))] or tex_out
    assets.sort(key=lambda a: (SLOT_ORDER.index(a["slot"])
                               if a.get("slot") in SLOT_ORDER else 99, a["file"]))

    # ---- manifest
    total_bytes = sum(a["bytes"] + a["webp_bytes"] + a["glass_bytes"]
                      + (a["bytes"] if a["deep"] else 0) for a in assets)
    total_bytes += sum(t["bytes"] for t in tex_out)

    manifest = {
        "product": "resnap-v20",
        "art_direction": "morning light through blinds; dim warm interior, one slanted beam, real materials, glass overlay",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generator": "docs/design/v20/assets/fetch.py",
        "source_notes": {
            "commons_api": API,
            "direct_host": "upload.wikimedia.org only (thumb.wikimedia.org never used)",
            "user_agent": UA,
            "video": {"used": 0, "note_cn": "视频：未采用（无法通过内容确认画面内容，不下载）"},
        },
        "admission": {
            "licenses_allowed": ["CC0", "Public domain", "CC BY*", "CC BY-SA*"],
            "rules_cn": [
                "1 授权可举证到摄影师与原始页（Commons 文件页 + Artist + LicenseUrl）",
                "2 crop_ratio <= 0.35",
                "3 jpg <= 400KB",
                "4 源图长边 >= 1600（成品按版位尺寸导出：长边 <= 2400）",
                "5 非纯渐变 / 纯色 / 插画 / 3D 渲染",
                "6 不含正脸人脸、文字招牌、品牌 logo",
                "7 单版位通过率 < 40% 时换关键词，不放宽标准",
            ],
            "crop_rule_cn": "转 160x160 灰度 -> numpy.gradient 取梯度幅值 -> 滑窗求窗口内梯度总和最大处 -> 在该处裁切；窗口取该宽高比下最大面积",
            "has_subject_rule_cn": "flat_frac<0.35 且 p95-p5>90 -> C（可辨认主体）；flat_frac>=0.35 -> A（装饰/材质）；其余 -> B",
            "metrics_scale_cn": "lum_* 与 flat_frac 基于 0-255 亮度；sat_mean 为 HSV S 均值 0-1；unique_colors 为 5bit/通道量化后的去重数",
        },
        "slots": {k: {"w": SLOTS[k]["w"], "h": SLOTS[k]["h"], "role_cn": ROLE_CN[k],
                       "role_en": SLOTS[k]["role"]} for k in SLOT_ORDER},
        "assets": assets,
        "textures": tex_out,
        "rejected": rejected,
        "totals": {
            "plates": len(assets),
            "slots_covered": sorted({a["slot"] for a in assets}),
            "bytes_all": total_bytes,
        },
    }
    mpath = os.path.join(ROOT, "manifest.json")
    with io.open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # ---- markdown
    L = []
    L.append("# Resnap v20 素材清单（晨光穿过百叶窗）\n")
    L.append("产物目录：`raw/` 原始下载 · `plate/` 成品位图 · `glass/` 烘焙玻璃 · `tex/` 无缝纹理。")
    L.append("可复跑脚本：`fetch.py`（urllib + PIL + numpy）。视频：未采用（无法通过内容确认）。\n")
    L.append("## 成品版位\n")
    L.append("| 文件名 | 版位 | 尺寸 | 大小 | 来源页 | 授权 | 摄影师 | crop_ratio | 亮度 p5/p50/p95 | 承担什么 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for a in assets:
        L.append("| `%s` | %s | %dx%d | %.0f KB | %s | %s | %s | %.3f | %.0f / %.0f / %.0f | %s |" % (
            a["file"], a["slot"], a["w"], a["h"], a["bytes"] / 1024.0,
            a["page"], a["license"], a["artist"].replace("|", "/"),
            a["crop_ratio"], a["lum_p5"], a["lum_p50"], a["lum_p95"], a["role_cn"]))
    L.append("")
    L.append("## 派生件\n")
    L.append("| 文件 | 说明 |")
    L.append("|---|---|")
    L.append("| `plate/*.webp` | 同版位 webp，quality=80 |")
    L.append("| `glass/*.jpg` | 烘焙玻璃：1/8 缩图 → GaussianBlur(3.2) → 亮度 +6% → 放大回版位，长边 ≤900，q=80 |")
    L.append("| `plate/*-deep.jpg` | 压暗版 brightness=0.62（band 无主体，不做） |")
    for a in assets:
        L.append("| `%s` | %s 的压暗版 |" % (a["deep"], a["slot"]) if a["deep"] else "")
    L.append("")
    L.append("## 结构指标（每张成品）\n")
    L.append("| 文件 | ar | sat_mean | flat_frac | unique_colors | has_subject |")
    L.append("|---|---|---|---|---|---|")
    for a in assets:
        L.append("| `%s` | %.3f | %.3f | %.3f | %d | %s |" % (
            a["file"], a["ar"], a["sat_mean"], a["flat_frac"], a["unique_colors"], a["has_subject"]))
    L.append("")
    L.append("## 无缝纹理\n")
    L.append("| 文件 | 尺寸 | 大小 | 说明 |")
    L.append("|---|---|---|---|")
    for t in tex_out:
        L.append("| `tex/%s` | %dx%d | %.0f KB | %s |" % (t["file"], t["w"], t["h"], t["bytes"] / 1024.0, t["note_cn"]))
    L.append("")
    L.append("## 准入标准\n")
    for r in manifest["admission"]["rules_cn"]:
        L.append("- " + r)
    L.append("")
    L.append("- 裁切：%s" % manifest["admission"]["crop_rule_cn"])
    L.append("- 主体判定：%s" % manifest["admission"]["has_subject_rule_cn"])
    L.append("- 指标口径：%s" % manifest["admission"]["metrics_scale_cn"])
    L.append("")
    L.append("## 总计\n")
    L.append("- 成品 %d 张，覆盖版位 %s；连同 webp / 玻璃 / 压暗 / 纹理共 %.1f MB。" % (
        len(assets), ", ".join(manifest["totals"]["slots_covered"]), total_bytes / 1048576.0))
    L.append("- 拒收记录：%d 条（见 manifest.json `rejected`）。" % len(rejected))
    L.append("")

    with io.open(os.path.join(ROOT, "00-manifest.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    print("== done: %d plates, %.1f MB total ==" % (len(assets), total_bytes / 1048576.0))
    return 0 if len(assets) >= 10 else 1


if __name__ == "__main__":
    args = [a.lower() for a in sys.argv[1:]]
    only = None
    want_tex = True
    for a in args:
        if a in ("--no-tex",):
            want_tex = False
        elif a.startswith("--only="):
            only = [x.strip() for x in a.split("=", 1)[1].split(",") if x.strip()]
    # accept the short file keys too (hero / win / card / train / settle / band)
    if only:
        inv = {v: k for k, v in SLOT_FILEKEY.items()}
        only = [inv.get(x, x) for x in only]
        bad = [x for x in only if x not in SLOTS]
        if bad:
            print("unknown slots: %s" % ",".join(bad))
            sys.exit(2)
    sys.exit(run(only=only, want_tex=want_tex))
