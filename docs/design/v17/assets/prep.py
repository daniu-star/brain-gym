# -*- coding: utf-8 -*-
"""Resnap v17 asset preprocessor.

Reproducible: rebuild every delivered plate / blur / texture from the pool.

    python prep.py                 # everything
    python prep.py hero glass      # only these roles (fast path)
    python prep.py tex             # only procedural textures
    python prep.py report          # only print the byte budget

Naming contract (fixed, do not change):
    plate/plate-<role>-<n>.jpg   + .webp      role in hero|glass|band|card|texture
    blur/blur-<role>-<n>.jpg                  same role+n as its plate
    tex/tex-paper.png tex-grain.png tex-glass.png tex-ink.png

Sources are downloaded by download.sh (fixed picsum ids, Unsplash License).
Raw pool lives in cand/<id>.jpg at 1400x900.

Transform policy -- deliberately conservative. The review complaint is "AI feel",
so the pipeline must NOT add saturation, must NOT sharpen, must NOT smooth:
  * convert to sRGB (embedded ICC honoured, otherwise assume sRGB)
  * cover-crop to the role aspect at a per-asset anchor (keeps the composition)
  * one gentle S-curve (contrast 1.06 about mid-grey) + 0.3 LSB triangular
    dither, so the curve cannot band the sky/fog areas
  * LANCZOS resample to the role's long edge
  * JPEG 4:2:0 (photos are low-frequency enough; saves ~8% with no visible cost)
  * quality searched downward until the file fits its cap

ASCII-only stdout: the Windows console is GBK and mangles Chinese.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageCms, ImageFilter

Image.MAX_IMAGE_PIXELS = None

HERE = os.path.dirname(os.path.abspath(__file__))
CAND = os.path.join(HERE, "cand")
PLATE = os.path.join(HERE, "plate")
BLUR = os.path.join(HERE, "blur")
TEX = os.path.join(HERE, "tex")

HARD_PLATE_CAP = 400 * 1024      # contract: a single plate must never exceed this
TOTAL_BUDGET = 3 * 1024 * 1024   # contract: whole delivery

# ---------------------------------------------------------------------------
# SELECTION -- the only place an asset enters the delivery.
#   aspect actually delivered per role: hero 16:9 / glass 3:2 / band 8:3 /
#   card 1:1 / texture 3:2.   anchor = crop anchor in 0..1 of the source.
# ---------------------------------------------------------------------------
# card is a thumbnail (max ~400px CSS = 800 @2x), texture is a panel block:
# 1200 / 1600 give 1.5-2x headroom. Anything larger is bytes the page cannot
# show -- documented as a deliberate exception to the 2400 rule.
ROLE_EDGE = {"hero": 2400, "glass": 2400, "band": 2400,
             "card": 1200, "texture": 1600}
ASPECT = {"hero": 16 / 9, "glass": 3 / 2, "band": 8 / 3,
          "card": 1.0, "texture": 3 / 2}
# per-role byte targets (jpg, webp). Hard cap sits above these so the search
# has somewhere to land; the soft target is what keeps the 3MB total viable.
ROLE_CAP = {
    "hero":    (175 * 1024, 40 * 1024),
    "glass":   (165 * 1024, 32 * 1024),
    "band":    (135 * 1024, 34 * 1024),
    "card":    (115 * 1024, 26 * 1024),
    "texture": (285 * 1024, 60 * 1024),
}
# webp is the *responsive variant*, so it is emitted at the largest size the
# page can actually display -- not at the plate edge. Emitting webp at 2400 was
# what blew the budget: a detail-heavy 2400px photo encodes 300-700KB in webp,
# sometimes larger than its own JPEG.
WEBP_EDGE = {"hero": 1500, "glass": 1200, "band": 1400,
             "card": 800, "texture": 800}

SELECTION = [
    # -- hero: full-bleed first screen. Needs a nameable subject AND a
    #    readable light source, plus negative space for the headline.
    dict(id=113, role="hero", n=1, anchor=(0.50, 0.46), q=82, ss=1,
         note="cup rim + backlit steam, upper 2/3 empty, cold blue-grey"),
    dict(id=1060, role="hero", n=2, anchor=(0.50, 0.55), q=82, ss=1,
         note="pour-over: glass dripper, paper filter, thin water stream"),

    # -- glass: bed behind a frosted card. Flat, low-detail, mid-to-light so
    #    the baked blur reads as haze rather than as a photograph.
    dict(id=172, role="glass", n=1, anchor=(0.50, 0.52), q=82, ss=2,
         note="foggy boardwalk, grey-blue, 90% flat pixels"),
    dict(id=160, role="glass", n=2, anchor=(0.50, 0.50), q=82, ss=2,
         note="shallow-dof desk macro, bokeh field, 94% flat pixels"),
    dict(id=177, role="glass", n=3, anchor=(0.50, 0.55), q=82, ss=2,
         note="hiker silhouette in a V of dark rock, backlit mist valley"),
    # -- band: full-width strip behind a section title. Wants one clear
    #    light direction and a calm half for type.
    dict(id=181, role="band", n=1, anchor=(0.50, 0.50), q=82, ss=2,
         note="dark structure framing a bright gap, strong backlight"),
    dict(id=192, role="band", n=2, anchor=(0.50, 0.50), q=82, ss=2,
         note="b&w architecture, silhouetted people, window grid"),
    dict(id=173, role="band", n=3, anchor=(0.50, 0.52), q=82, ss=2,
         note="figure running in haze, warm sky, city skyline band, huge void"),

    # -- card: small square thumbnail with one identifiable subject.
    dict(id=119, role="card", n=1, anchor=(0.50, 0.50), q=82, ss=2,
         note="b&w desk still life: books, bottle, calendar, notebook"),
    dict(id=1074, role="card", n=2, anchor=(0.50, 0.48), q=82, ss=2,
         note="lion portrait, centre-symmetric, dark blurred ground"),
    dict(id=1062, role="card", n=3, anchor=(0.50, 0.45), q=82, ss=2,
         note="pug wrapped in a blanket, face framed by fabric, warm grey"),

    # -- texture: material block for a plate/panel background (not tiled;
    #    the seamlessly tiled set is tex/*.png).
    dict(id=143, role="texture", n=1, anchor=(0.50, 0.50), q=82, ss=2,
         note="weathered wood floor flat-lay with scattered leaves"),
]

# roles that also emit a baked blur, and the blur long edge
BLUR_ROLES = ("glass", "hero", "band")
BLUR_EDGE = 720
BLUR_Q = 80


# ---------------------------------------------------------------------------
# io helpers
# ---------------------------------------------------------------------------
def load_srgb(path):
    """Open, honour an embedded ICC profile, return an RGB Image in sRGB."""
    im = Image.open(path)
    im.load()
    icc = im.info.get("icc_profile")
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            dst = ImageCms.createProfile("sRGB")
            im = ImageCms.profileToProfile(im, src, dst, outputMode="RGB",
                                           renderingIntent=1)
        except Exception:
            im = im.convert("RGB")
    else:
        im = im.convert("RGB")
    return im


def cover_crop(im, aspect, anchor=(0.5, 0.5)):
    """Crop to `aspect` around the given anchor. No distortion."""
    w, h = im.size
    if w / h > aspect:                       # too wide -> trim sides
        nw = int(round(h * aspect))
        x = max(0, min(w - nw, int(round((w - nw) * anchor[0]))))
        box = (x, 0, x + nw, h)
    else:                                    # too tall -> trim top/bottom
        nh = int(round(w / aspect))
        y = max(0, min(h - nh, int(round((h - nh) * anchor[1]))))
        box = (0, y, w, y + nh)
    return im.crop(box)


def tone(arr, contrast=1.06):
    """Gentle S-curve about mid-grey + 0.3 LSB triangular dither."""
    x = np.clip(arr, 0.0, 1.0)
    y = np.clip(0.5 + (x - 0.5) * contrast, 0.0, 1.0)
    dither = np.random.triangular(-1.0, 0.0, 1.0, size=y.shape).astype(np.float32)
    return np.clip(y + dither * (0.3 / 255.0), 0.0, 1.0)


def encode_jpg_fit(im, out_jpg, start_q=82, cap=HARD_PLATE_CAP,
                   floor_q=30, ss=2):
    """Encode JPEG, walking quality down until it fits `cap`.

    Quality drops; the pixel dimensions never do. Downscaling to hit a byte
    target is how the previous build silently shipped 916x916 "2400px" plates.
    If even floor_q does not fit, the file is written at floor_q and a WARN is
    printed -- a soft plate beats a wrong-sized one.
    """
    q = start_q
    while True:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=q, optimize=True, progressive=True,
                subsampling=ss)
        if buf.tell() <= cap or q <= floor_q:
            break
        q -= 3
    data = buf.getvalue()
    with io.open(out_jpg, "wb") as fh:
        fh.write(data)
    return dict(jpg_bytes=len(data), q=q, over=len(data) > cap,
                w=im.width, h=im.height)


def save_webp_fit(im, out_webp, cap, edge, start_q=76, floor_q=30):
    """Encode the responsive webp variant at `edge`, walking quality down."""
    if max(im.size) > edge:
        sc = edge / float(max(im.size))
        im = im.resize((max(1, int(round(im.width * sc))),
                        max(1, int(round(im.height * sc)))), Image.LANCZOS)
    q = start_q
    while True:
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= cap or q <= floor_q:
            break
        q -= 4
    with io.open(out_webp, "wb") as fh:
        fh.write(buf.getvalue())
    return len(buf.getvalue()), q, im.size


# ---------------------------------------------------------------------------
# plate + blur
# ---------------------------------------------------------------------------
def build_plate(spec):
    src = os.path.join(CAND, "%s.jpg" % spec["id"])
    if not os.path.exists(src):
        print("MISS %s (run download.sh)" % src)
        return None
    im = load_srgb(src)
    role = spec["role"]
    edge = ROLE_EDGE[role]
    aspect = ASPECT[role]
    if aspect >= 1.0:
        tw, th = edge, max(1, int(round(edge / aspect)))
    else:
        tw, th = edge, int(round(edge / aspect))

    im = cover_crop(im, tw / th, spec["anchor"])
    im = im.resize((tw, th), Image.LANCZOS)

    arr = np.asarray(im, dtype=np.float32) / 255.0
    arr = tone(arr, spec.get("contrast", 1.06))
    out = Image.fromarray((arr * 255.0 + 0.5).astype(np.uint8), "RGB")

    name = "plate-%s-%d" % (role, spec["n"])
    jpg_cap, webp_cap = ROLE_CAP[role]
    info = encode_jpg_fit(out, os.path.join(PLATE, name + ".jpg"),
                          start_q=spec.get("q", 82),
                          cap=min(jpg_cap, HARD_PLATE_CAP),
                          ss=spec.get("ss", 2))
    wb, wq, wsz = save_webp_fit(out, os.path.join(PLATE, name + ".webp"),
                                webp_cap, WEBP_EDGE[role])
    info["webp_bytes"] = wb
    info["webp_q"] = wq
    info["webp_size"] = list(wsz)
    if info.get("over") or wb > webp_cap:
        print("WARN %s over target (jpg %d/%d webp %d/%d)"
              % (name, info["jpg_bytes"], jpg_cap, wb, webp_cap))

    if role in BLUR_ROLES:
        info["blur_bytes"] = build_blur(out, "blur-%s-%d" % (role, spec["n"]))
    else:
        info["blur_bytes"] = 0

    print("plate %-17s %4dx%-4d jpg=%6.1fKB q=%2d ss=%d | webp=%5.1fKB q=%2d | blur=%5.1fKB"
          % (name, info["w"], info["h"], info["jpg_bytes"] / 1024.0, info["q"],
             spec.get("ss", 2), wb / 1024.0, wq, info["blur_bytes"] / 1024.0))
    info.update(name=name, role=role, src_id=spec["id"], note=spec["note"])
    return info


def build_blur(plate_im, name):
    """1/16 down -> GaussianBlur(18) -> up to 720 long edge -> +6 luma, q80.

    Exported pages drop `backdrop-filter`, so the frosted card carries a
    pre-baked bed instead of a live filter. Down-sampling to 1/16 first means
    radius 18 acts on a 150x94 image -- that is what makes it read as haze
    rather than as a blurred photograph.
    """
    w, h = plate_im.size
    small = plate_im.resize((max(2, w // 16), max(2, h // 16)), Image.LANCZOS)
    small = small.filter(ImageFilter.GaussianBlur(radius=18))
    scale = BLUR_EDGE / float(max(small.size))
    big = small.resize((max(1, int(round(small.width * scale))),
                        max(1, int(round(small.height * scale)))), Image.BICUBIC)
    arr = np.asarray(big, dtype=np.float32) + 6.0
    big = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    buf = io.BytesIO()
    big.save(buf, "JPEG", quality=BLUR_Q, optimize=True, progressive=True,
             subsampling=2)
    with io.open(os.path.join(BLUR, name + ".jpg"), "wb") as fh:
        fh.write(buf.getvalue())
    return len(buf.getvalue())


# ---------------------------------------------------------------------------
# procedural seamless textures
#
# All noise is built in the frequency domain on the full DFT circle, so the
# result is exactly periodic: the tile wraps with no seam *by construction*,
# not by feathering the edges.
#
# All four ship as 8-bit greyscale (L). That is deliberate:
#   (a) a luminance map is what a texture overlay actually needs -- the page
#       tints it to paper / ink / cinnabar with CSS, so one file serves the
#       whole palette instead of baking one colour in;
#   (b) RGB tripled the byte cost and made the 40KB/file cap unreachable for
#       a 512x512 organic texture.
# ---------------------------------------------------------------------------
RNG = np.random.default_rng(20261210)


def fnoise(n, beta, aniso=(1.0, 1.0), seed=0):
    """Tileable 1/f^beta noise."""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * aniso[0]
    rr = np.sqrt(fx * fx + fy * fy)
    rr[0, 0] = 1.0
    F = F * (rr ** (-beta / 2.0))
    F[0, 0] = 0.0
    o = np.real(np.fft.ifft2(F))
    return ((o - o.mean()) / (o.std() + 1e-9)).astype(np.float32)


def lpnoise(n, cut, seed=0):
    """Tileable gaussian-low-passed white noise (periodic, so blur has no edge)."""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    rr = np.sqrt(fx * fx + fy * fy)
    F = F * np.exp(-(rr ** 2) / (2 * cut ** 2))
    F[0, 0] = 0.0
    o = np.real(np.fft.ifft2(F))
    return ((o - o.mean()) / (o.std() + 1e-9)).astype(np.float32)


def quantize_tone(a, levels, lo=None, hi=None):
    """Quantise in tone steps *inside the used range*.

    Cheap PNG trick: 512x512 of continuous grain cannot compress under 40KB,
    but the same field quantised to ~28 tone steps becomes long runs of equal
    bytes and the Sub filter eats it. Steps stay ~1.5 grey levels wide, far
    below what a 0.35-opacity overlay can show, so nothing visible is lost.
    """
    if lo is None:
        lo = float(np.percentile(a, 0.3))
    if hi is None:
        hi = float(np.percentile(a, 99.7))
    t = np.clip((a - lo) / max(1e-6, hi - lo), 0, 1)
    t = np.round(t * (levels - 1)) / (levels - 1)
    return t * (hi - lo) + lo


def make_tex_paper(n=512):
    """Paper fibre: fine directional fibre + slow pulp mottle + tooth."""
    fib = fnoise(n, 2.0, aniso=(10.0, 1.0), seed=7) * 0.35   # stretched fibre
    mot = fnoise(n, 5.5, seed=11) * 1.30                     # pulp cloud
    f = fib + mot
    f = f / f.std() * 2.2 + 226.0
    a = quantize_tone(np.clip(f, 0, 255), 10)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")


def make_tex_grain(n=256):
    """Bipolar film grain: mean 128, sigma ~6, NOT per-pixel white noise.

    A true white-noise field costs ~65KB at 256x256 and cannot fit the cap;
    low-passing it to a ~2px grain keeps mean/sigma exactly on spec while
    letting deflate work, and reads as film grain rather than digital hash.
    """
    a = lpnoise(n, 0.30, seed=3) * 6.0 + 128.0
    a = np.clip(a, 0, 255)
    a = a - a.mean() + 128.0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")


def make_tex_glass(n=512):
    """Fog / breath on glass: heavy low-pass haze + a few soft droplets."""
    haze = fnoise(n, 4.0, aniso=(1.0, 1.5), seed=21)
    f = haze * 3.2 + 236.0
    drops = fnoise(n, 4.6, seed=23)
    thr = np.percentile(drops, 96.0)
    blob = np.clip((drops - thr) / (drops.max() - thr + 1e-6), 0, 1)
    blob = np.asarray(Image.fromarray((blob * 255).astype(np.uint8), "L")
                      .filter(ImageFilter.GaussianBlur(2.5)), dtype=np.float32) / 255.0
    a = quantize_tone(np.clip(f - blob * 26.0, 0, 255), 32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")


def make_tex_ink(n=256):
    """Ink bleed edge: a thresholded fBm contour broken up by finer noise.

    8-bit 'darkness' map -- multiply it over paper (or tint it cinnabar) and
    the edge reads as ink wicking into fibre instead of a stamped outline.
    """
    field = (fnoise(n, 1.5, seed=31) * 0.80
             + fnoise(n, 3.0, seed=32) * 0.60
             + fnoise(n, 1.1, seed=33) * 0.30)
    band = np.exp(-((field - 0.40) ** 2) / (2 * 0.16 ** 2))
    speck = fnoise(n, 0.9, seed=34) * 0.12
    a = 255.0 - np.clip(band + speck, 0, 1) * 205.0
    a = quantize_tone(np.clip(a, 0, 255), 16)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")


TEXTURES = [
    ("tex-paper.png", make_tex_paper, 512, 40960),
    ("tex-grain.png", make_tex_grain, 256, 40960),
    ("tex-glass.png", make_tex_glass, 512, 40960),
    ("tex-ink.png",   make_tex_ink,   256, 40960),
]


def seam_error(im):
    """Wrap-edge difference vs interior-neighbour difference.

    `ref` is how different two *adjacent interior* columns/rows already are.
    A tile is seamless when its edge difference is not larger than that --
    for a grain texture no absolute value under 3 is physically possible.
    """
    a = np.asarray(im.convert("L"), dtype=np.float32)
    lr = float(np.abs(a[:, 0] - a[:, -1]).mean())
    tb = float(np.abs(a[0, :] - a[-1, :]).mean())
    lr_ref = float(np.abs(a[:, 0] - a[:, 1]).mean())
    tb_ref = float(np.abs(a[0, :] - a[1, :]).mean())
    return lr, tb, lr_ref, tb_ref


def build_textures():
    os.makedirs(TEX, exist_ok=True)
    rows = []
    for name, fn, n, cap in TEXTURES:
        im = fn(n)
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True, compress_level=9)
        data = buf.getvalue()
        if len(data) > cap:
            print("WARN %s over cap (%d > %d)" % (name, len(data), cap))
        with io.open(os.path.join(TEX, name), "wb") as fh:
            fh.write(data)

        chk = Image.open(os.path.join(TEX, name))
        chk.load()
        arr = np.asarray(chk.convert("L"), dtype=np.float32)
        lr, tb, lr_ref, tb_ref = seam_error(chk)
        rows.append(dict(
            file=name, w=chk.width, h=chk.height, mode=chk.mode,
            bytes=len(data),
            mean=round(float(arr.mean()), 2),
            sigma=round(float(arr.std()), 2),
            seam_lr=round(lr, 3), seam_tb=round(tb, 3),
            seam_lr_ref=round(lr_ref, 3), seam_tb_ref=round(tb_ref, 3),
            seamless=bool(lr <= max(3.0, lr_ref * 1.15) and
                          tb <= max(3.0, tb_ref * 1.15)),
        ))
        print("tex %-14s %3dx%-3d %-4s %5.1fKB mean=%6.2f sigma=%5.2f "
              "seam=%.2f/%.2f (interior %.2f/%.2f)"
              % (name, chk.width, chk.height, chk.mode, len(data) / 1024.0,
                 arr.mean(), arr.std(), lr, tb, lr_ref, tb_ref))
    with io.open(os.path.join(HERE, "tex-report.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(rows, ensure_ascii=False, indent=1))
    return rows


# ---------------------------------------------------------------------------
# budget
# ---------------------------------------------------------------------------
def budget():
    groups = {}
    total = 0
    for sub in ("plate", "blur", "tex", "video"):
        d = os.path.join(HERE, sub)
        n = 0
        if os.path.isdir(d):
            for f in os.listdir(d):
                p = os.path.join(d, f)
                if os.path.isfile(p):
                    n += os.path.getsize(p)
        groups[sub] = n
        total += n
    for k, v in groups.items():
        print("  %-7s %8.1f KB" % (k, v / 1024.0))
    print("  TOTAL   %8.1f KB  (budget %d KB)  %s"
          % (total / 1024.0, TOTAL_BUDGET // 1024,
             "OK" if total <= TOTAL_BUDGET else "OVER"))
    return total


# ---------------------------------------------------------------------------
def main(argv):
    for d in (PLATE, BLUR, TEX):
        os.makedirs(d, exist_ok=True)

    want = [a.lower() for a in argv[1:]]
    if want == ["report"]:
        budget()
        return 0

    roles = ("hero", "glass", "band", "card", "texture")
    do_tex = (not want) or any(w in ("tex", "texture") for w in want)
    do_plate = (not want) or any(w in roles for w in want)

    results = []
    if do_plate:
        for spec in SELECTION:
            if want and spec["role"] not in want:
                continue
            info = build_plate(spec)
            if info:
                results.append(info)
        with io.open(os.path.join(HERE, "plate-report.json"), "w",
                     encoding="utf-8") as fh:
            fh.write(json.dumps(results, ensure_ascii=False, indent=1))

    if do_tex:
        build_textures()

    print("")
    budget()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
