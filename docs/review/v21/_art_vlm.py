# -*- coding: utf-8 -*-
"""Art-direction VLM pass for v21 art review. ASCII prints only."""
import io
import json
import os
import sys
import time

sys.path.insert(0, "docs/design/v20")
from vlm import ask

QA = r"C:/tmp/v20/qa/"
OUT = os.path.join("docs", "review", "v21", "_art_vlm")
os.makedirs(OUT, exist_ok=True)

SCREENS = ["00-cover", "01-landing", "02-today", "03-trend", "05-ai",
           "08-switch", "11-train", "12-flanker", "13-nback", "14-settle",
           "07-mobile"]

PROMPT = (
    "你是美术总监，只看画面不评产品，按原尺寸判断。请只回答三件事，每件一两句、必须具体："
    "(1) 这张图的光从哪个方向来（左上/右上/正上/正面/左下/右下/没有明确光源），"
    "光源亮部落在画面哪个位置（给大致百分比坐标），暗部在哪；画面里是否同时存在互相矛盾的两个光源。"
    "(2) 有没有一眼就看出是模板/AI 生成的视觉特征——居中对称、处处均匀的间距、无意义的装饰圆/装饰线、"
    "渐变滥用、emoji 图标、等宽卡片阵列、素材与文案无关；点名它具体在哪。"
    "(3) 字体笔画是否被条纹/扫描线/颗粒切碎或压毛，是否有 8x8 块效应、色带（banding）、"
    "哪块区域显得糊或放大失真；给出位置。不要输出 JSON，不要夸奖。"
)

def one(name):
    dst = os.path.join(OUT, name + ".txt")
    if os.path.exists(dst) and os.path.getsize(dst) > 40:
        print("%-12s cached" % name)
        return
    src = QA + name + ".png"
    last = ""
    for attempt in range(3):
        try:
            t0 = time.time()
            txt = ask(src, PROMPT, "google/gemini-3.5-flash")
            io.open(dst, "w", encoding="utf-8").write(txt)
            print("%-12s ok %ds %dchars" % (name, int(time.time() - t0), len(txt)))
            return
        except Exception as e:
            last = str(e)[:120]
            print("%-12s retry%d %s" % (name, attempt, last))
            time.sleep(5)
    print("%-12s FAIL %s" % (name, last))

if __name__ == "__main__":
    want = sys.argv[1:] or SCREENS
    for n in want:
        one(n)
    print("done")
