"""三版风格确认稿的底图生成。A=原样 / B=编辑部黑白高调 / C=夜光暗调。"""
import base64, io, pathlib
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = pathlib.Path("D:/健脑")
SRC = ROOT / "docs/design/v6/art-sd/ui"
OUT = ROOT / "docs/design/pdf/assets"
OUT.mkdir(parents=True, exist_ok=True)


def load(name, size):
    im = Image.open(SRC / name).convert("RGB")
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return im


def a_variant(im):
    return im


def b_variant(im):
    """编辑部：近单色、高调、对比略降，纸感提亮。"""
    g = im.convert("L")
    g = ImageEnhance.Contrast(g).enhance(0.88)
    arr = np.asarray(g).astype(np.float32)
    arr = 255.0 - (255.0 - arr) * 0.78          # 抬亮，压暗部权重
    arr = np.clip(arr + 10, 0, 255)
    g = Image.fromarray(arr.astype(np.uint8))
    # 轻微暖纸调（极低饱和）
    warm = Image.new("RGB", g.size, (246, 242, 233))
    return Image.blend(Image.merge("RGB", (g, g, g)), warm, 0.10)


def c_variant(im):
    """夜光：压暗 + 青影暖光 + 更强晕影。"""
    arr = np.asarray(im).astype(np.float32) / 255.0
    arr = np.power(arr, 1.55) * 0.62
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.30, h * 0.26
    d = np.sqrt(((xx - cx) / w) ** 2 + ((yy - cy) / h) ** 2)
    light = np.clip(1 - d * 1.45, 0, 1) ** 1.7
    # 暖橙光 + 雾青影
    tag = np.array([1.0, 0.62, 0.34], dtype=np.float32)
    tint = np.array([0.20, 0.32, 0.30], dtype=np.float32)
    arr = arr + light[..., None] * tag * 0.42
    arr = arr * (1 - light[..., None] * 0.10) + light[..., None] * tint * 0.10
    vig = np.clip(1 - (d * 1.15) ** 2.2, 0, 1)
    arr = arr * (0.34 + 0.66 * vig[..., None])
    arr = np.clip(arr, 0, 1)
    im2 = Image.fromarray((arr * 255).astype(np.uint8))
    return im2.filter(ImageFilter.GaussianBlur(0.4))


def b64(im, q=86):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
    return base64.b64encode(buf.getvalue()).decode(), len(buf.getvalue())


def main():
    report = {}
    # A / B / C 落地底图 1440×1024
    for tag, fn in (("a", a_variant), ("b", b_variant), ("c", c_variant)):
        im = load("ART-01.jpg", (1440, 1024))
        v = fn(im)
        data, size = b64(v, 84)
        (OUT / f"{tag}1.b64").write_text(data)
        report[f"{tag}1"] = size
    # 今天页左栏 560×1024（源 ART-04 840×1536，等比缩到 560×1024）
    for tag, fn in (("a", a_variant), ("b", b_variant), ("c", c_variant)):
        im = load("ART-04.jpg", (560, 1024))
        v = fn(im)
        data, size = b64(v, 84)
        (OUT / f"{tag}2.b64").write_text(data)
        report[f"{tag}2"] = size
    # B 版编辑部小图块 360×240（从 ART-01 中心裁）
    im = load("ART-01.jpg", (1440, 1024)).crop((520, 320, 1240, 800)).resize((360, 240), Image.LANCZOS)
    data, size = b64(b_variant(im), 88)
    (OUT / "b3.b64").write_text(data)
    report["b3"] = size

    for k, v in report.items():
        print(f"{k}: {v // 1024}KB")


if __name__ == "__main__":
    main()
