#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Gemini-4-Neon 顾问：版面设计师 / 文案设计师。
用法:
  python docs/design/v8/g4.py --role layout  --img a.png [--img b.png] --brief "..." [--out x.md]
  python docs/design/v8/g4.py --role copy    --brief "..." [--out x.md]
"""
import argparse, base64, io, json, os, re, sys, urllib.request
from PIL import Image

MODEL = "google/gemini-4-neon"
EP = "https://api.360.cn/v1/chat/completions"


def key():
    p = os.path.expanduser(r"C:\Users\13067\.dsh\.credentials.yaml")
    for line in open(p, encoding="utf-8"):
        m = re.search(r"ZHINAO_API_KEY:\s*(\S+)", line)
        if m:
            return m.group(1).strip().strip('"\'')
    raise SystemExit("no ZHINAO_API_KEY")


ROLES = {
    "layout": (
        "你是「回神 Resnap」的**版面设计总监**。产品是给年轻上班族的健脑工具：每天 3–4 分钟，"
        "测一次脑力状态、给一份今日处方、记下它有没有用。视觉语言：暗场照片、奶白文字、"
        "朱砂/霞橙唯一强调色、青柠只做记号、Noto Serif SC 大标题、IBM Plex Mono 数字。\n"
        "本轮任务：对给定的设计稿截图做**版面优化**。要求：\n"
        "1. 只谈版面、层级、栅格、留白、字号比例、对齐、视觉动线，不谈文案内容。\n"
        "2. 每条意见必须给出**可执行参数**：元素名 + 现在的位置/尺寸 + 建议的位置/尺寸（用 1440×1024 画布坐标）。\n"
        "3. 最多 7 条，按影响从大到小排序；每条一行「问题｜改法」。\n"
        "4. 末尾给一句「这一屏还缺的唯一一样东西」。\n"
        "禁止客套、禁止泛泛而谈（如「增加层次感」）。"
    ),
    "copy": (
        "你是「回神 Resnap」的**文案总监**。产品：给年轻上班族的健脑工具，"
        "卖点是「每天 3–4 分钟，测今天的脑力状态、给今日处方、并告诉你它有没有用」；"
        "硬性原则：不承诺变聪明、不承诺提升 IQ、不做医疗宣称、不制造焦虑、不用感叹号堆砌。\n"
        "语气：克制、具体、有一点点自嘲；像一个人跟另一个加班的人说话。\n"
        "本轮任务：重写给定位置的文案。要求：\n"
        "1. 每条给「位置 / 原文 / 新文案 / 为什么」四段式，最多 12 条。\n"
        "2. 中文单行 ≤ 14 字，副标 ≤ 22 字；不要书卷腔、不要广告腔、不要 AI 味（禁止「赋能/焕新/进阶/之旅/掌控」）。\n"
        "3. 数字必须落在具体对象上（如「比上周低 4 分」），不要空泛的「提升」「优化」。\n"
        "4. 末尾给 3 个主标题备选（每个 ≤ 8 字）。\n"
    ),
}


def b64(path, maxw=1500, q=86):
    im = Image.open(path).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q, optimize=True)
    return base64.b64encode(b.getvalue()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", required=True, choices=list(ROLES))
    ap.add_argument("--img", action="append", default=[])
    ap.add_argument("--brief", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    content = [{"type": "text", "text": a.brief or "请评审。"}]
    for p in a.img:
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64(p)}})

    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": ROLES[a.role]},
            {"role": "user", "content": content},
        ],
        "temperature": 0.7,
    }
    req = urllib.request.Request(
        EP,
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"},
    )
    try:
        d = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode()[:400])
        raise SystemExit(1)
    msg = d["choices"][0]["message"]
    c = msg.get("content")
    if isinstance(c, list):
        c = "".join(x.get("text", "") for x in c if isinstance(x, dict))
    if not c:
        print("[raw]", json.dumps(d, ensure_ascii=False)[:900])
        raise SystemExit(1)
    txt = c
    print(txt)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
        print(f"\n[saved] {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
