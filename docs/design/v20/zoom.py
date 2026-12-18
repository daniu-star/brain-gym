# -*- coding: utf-8 -*-
"""放大镜：把某屏的一块区域裁出来（放大 2 倍）再送 VLM，问一个精准问题。

用法： python zoom.py 13-nback rail "40,80,170,820" "这块竖排的汉字（一二三）朝向对不对，有没有倒着或侧倒"
"""
import io
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import vlm  # noqa: E402

OUT = os.path.join(ROOT, "audit", "zoom")
os.makedirs(OUT, exist_ok=True)


def crop(page, box, scale=2):
    src = os.path.join(ROOT, "shots", page + ".png")
    im = Image.open(src).convert("RGB")
    x0, y0, x1, y1 = [int(v) for v in box.split(",")]
    r = im.crop((max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1)))
    if scale != 1:
        r = r.resize((r.width * scale, r.height * scale), Image.LANCZOS)
    p = os.path.join(OUT, "%s-%s.png" % (page, box.replace(",", "-")))
    r.save(p)
    return p


def main():
    page, name, box = sys.argv[1], sys.argv[2], sys.argv[3]
    q = sys.argv[4] if len(sys.argv) > 4 else "这块区域有什么排版问题，逐条说清楚"
    p = crop(page, box)
    prompt = u"""这是从一张中文界面设计稿上裁下来、放大 2 倍的一块区域。请只根据你看到的像素回答，不要推测整体设计。
问题：%s

回答要求：先给一句结论（有问题/没问题），再把看到的具体现象逐条列出（哪几个字、什么位置、什么现象）。
如果看到文字被遮挡、被切、重叠、上下颠倒、侧倒、拉伸变形、字号过小或发虚，明确指出。""" % q
    txt = vlm.ask(p, prompt, vlm.MODELS[0])
    dst = os.path.join(OUT, "%s-%s.json" % (page, name))
    json.dump({"page": page, "box": box, "q": q, "a": txt},
              io.open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("->", dst)


if __name__ == "__main__":
    main()
