# -*- coding: utf-8 -*-
"""VLM 视觉接口：把设计稿截图发给多模态模型，让它做「看得见」的审查。

用途：我自己没有图像输入，靠这个脚本当眼睛。
牌子是 360 网关（OpenAI 兼容），key 从 .credentials.yaml 里正则取。
输出写 audit/vlm-<page>.json，避免重复花钱。
"""
import base64
import io
import json
import os
import re
import sys
import time
import urllib.request

from PIL import Image

CRED = r"C:\Users\13067\.dsh\.credentials.yaml"
EP = "https://api.360.cn/v1/chat/completions"
MODELS = ["google/gemini-3.5-flash", "google/gemini-3-pro-preview"]
ROOT = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(ROOT, "shots")
OUT = os.path.join(ROOT, "audit", "vlm")
os.makedirs(OUT, exist_ok=True)


def key():
    for line in open(CRED, encoding="utf-8"):
        m = re.search(r"ZHINAO_API_KEY:\s*(\S+)", line)
        if m:
            return m.group(1).strip().strip("\"'")
    raise SystemExit("no ZHINAO_API_KEY")


KEY = key()


def prep(path, maxw=1280, q=86):
    im = Image.open(path).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, max(1, int(im.height * maxw / float(im.width)))), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


PROMPT = """你是资深的中文 UI 视觉审查员。这是一张产品界面设计稿（宽度 %d px，按原尺寸看）。
只报告你**确实看到**的问题，不要夸奖、不要建议风格、不要泛泛而谈。逐项检查：

A. 文字相互叠加：任意两处文字像素重叠、一行压到另一行、标签压住数字或压住正文
B. 文字被切：被容器裁掉一部分、被图片或色块盖住、贴着边缘被截断
C. 文字变形：被拉伸/挤扁/旋转/斜切/扭曲导致难读
D. 字看得清吗：字号过小、与背景对比不足、发虚、糊
E. 排版拥挤：行距、字距、段距失衡；两个元素挤在一起
F. 中英混排：基线错位、字号不匹配

输出严格 JSON（不要 markdown 代码块）：
{"issues":[{"kind":"A|B|C|D|E|F","where":"具体位置，写清哪个文字/区域，尽量给坐标或"左侧大数字下方"这类定位","what":"你看到的现象","why":"为什么算问题","level":"P0|P1|P2"}]}
如果没有问题就输出 {"issues":[]}。最多 12 条，按严重程度排序。"""


def ask(path, prompt, model):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": prep(path)}},
        ]}],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        EP, data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=240).read()
    r = json.loads(raw)
    return r["choices"][0]["message"]["content"]


def parse(txt):
    txt = txt.strip()
    txt = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.M).strip()
    i, j = txt.find("{"), txt.rfind("}")
    if i < 0:
        return None
    try:
        return json.loads(txt[i:j + 1])
    except Exception:
        return None


def run(name, w):
    dst = os.path.join(OUT, name + ".json")
    if os.path.exists(dst):
        d = json.load(open(dst, encoding="utf-8"))
        print("%-12s cached %d" % (name, len(d.get("issues", []))))
        return d
    src = os.path.join(SHOTS, name + ".png")
    prompt = PROMPT % w
    last = None
    for model in MODELS:
        for attempt in range(2):
            try:
                txt = ask(src, prompt, model)
                d = parse(txt)
                if d is None:
                    last = "unparsable: " + txt[:160]
                    continue
                d["_model"] = model
                json.dump(d, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print("%-12s %s -> %d issues" % (name, model, len(d.get("issues", []))))
                return d
            except Exception as e:
                last = "%s: %s" % (model, e)
                time.sleep(3)
    print("%-12s FAIL %s" % (name, last))
    return {"issues": [], "_error": last}


PAGES = [
    ("00-cover", 1440), ("01-landing", 1440), ("02-today", 1440), ("03-trend", 1440),
    ("04-evidence", 1440), ("05-ai", 1440), ("07-mobile", 390), ("08-switch", 1440),
    ("11-train", 1440), ("12-flanker", 1440), ("13-nback", 1440), ("14-settle", 1440),
]

if __name__ == "__main__":
    want = sys.argv[1:] or [p for p, _ in PAGES]
    res = {}
    for n, w in PAGES:
        if n in want:
            res[n] = run(n, w)
    total = sum(len(v.get("issues", [])) for v in res.values())
    print("TOTAL issues %d" % total)
