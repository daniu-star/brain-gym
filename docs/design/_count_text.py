# -*- coding: utf-8 -*-
"""Extract visible text runs (处) and CJK+ASCII char counts from each prototype HTML."""
import re, sys, os, io

FILES = [
    "01-landing.html", "02-today.html", "04-settlement.html",
    "05-trend.html", "08-mobile-share.html", "10-spec-board.html",
]
BASE = os.path.dirname(os.path.abspath(__file__)) + "/html"


def strip_comments(s):
    return re.sub(r"<!--.*?-->", "", s, flags=re.S)


def get_body(s):
    m = re.search(r"<body[^>]*>(.*)</body>", s, flags=re.S | re.I)
    return m.group(1) if m else s


def get_style(s):
    return "".join(re.findall(r"<style[^>]*>(.*?)</style>", s, flags=re.S | re.I))


def visible_runs(body):
    """Return list of text runs, in DOM order, with tag context."""
    body = re.sub(r"<svg.*?</svg>", "<svg/>", body, flags=re.S)  # svg <text> kept separately
    runs = []
    # split into tags and text
    for seg in re.split(r"(<[^>]+>)", body):
        if not seg:
            continue
        if seg.startswith("<"):
            continue
        t = seg.strip()
        if not t:
            continue
        runs.append(t)
    return runs


def svg_texts(body):
    out = []
    for svgsrc in re.findall(r"<svg.*?</svg>", body, flags=re.S):
        for t in re.findall(r"<text[^>]*>(.*?)</text>", svgsrc, flags=re.S):
            t = re.sub(r"<[^>]+>", "", t).strip()
            if t:
                out.append(t)
    return out


def count_chars(runs):
    total = 0
    cjk = 0
    for r in runs:
        for ch in r:
            if ch.isspace():
                continue
            total += 1
            if "\u4e00" <= ch <= "\u9fff":
                cjk += 1
    return total, cjk


for fn in FILES:
    p = os.path.join(BASE, fn)
    s = io.open(p, encoding="utf-8").read()
    body = strip_comments(get_body(s))
    runs = visible_runs(body)
    st = svg_texts(body)
    flat = [r.replace("\n", " ").strip() for r in runs]
    flat = [re.sub(r"\s+", " ", r) for r in flat if r]
    total, cjk = count_chars(flat + st)
    print("=" * 72)
    print("FILE", fn)
    print("  文字处数(HTML文本节点):", len(flat), " + SVG<text>:", len(st))
    print("  总字符数(不含空白):", total, " 其中汉字:", cjk)
    print("  样式表字节:", len(get_style(s)))
    # font sizes used
    css = get_style(s)
    sizes = sorted(set(int(x) for x in re.findall(r"font-size:\s*(\d+)px", css)))
    print("  CSS 字号集合:", sizes, " 级数:", len(sizes))
    radii = sorted(set(re.findall(r"border-radius:\s*([^;}]+)", css)))
    print("  圆角取值:", radii)
    print("  radial-gradient 数量:", css.count("radial-gradient") + body.count("radial-gradient"))
    print("  linear-gradient 数量:", css.count("linear-gradient") + body.count("linear-gradient"))
    print("  backdrop-filter 数量:", (css + body).count("backdrop-filter"))
    print("  box-shadow 数量:", (css + body).count("box-shadow"))
    print("  conic-gradient:", (css + body).count("conic-gradient"))
    print("  noise/噪点 关键词:", (css + body).lower().count("noise") + (css + body).count("噪点"))
    print("  letter-spacing 出现次数:", css.count("letter-spacing"))
    print("  --- 文本清单 ---")
    for i, r in enumerate(flat, 1):
        print("   %02d | %s" % (i, r))
    for i, r in enumerate(st, 1):
        print("   S%02d| %s" % (i, r))
