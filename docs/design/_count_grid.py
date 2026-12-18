# -*- coding: utf-8 -*-
"""Quantify spacing grid, line-height coverage, radius/shadow/color inventory."""
import re, os, io, collections

FILES = ["01-landing.html", "02-today.html", "04-settlement.html",
         "05-trend.html", "08-mobile-share.html", "10-spec-board.html"]
BASE = os.path.dirname(os.path.abspath(__file__)) + "/html"
out = []


def P(*a):
    out.append(" ".join(str(x) for x in a))


for fn in FILES:
    s = io.open(os.path.join(BASE, fn), encoding="utf-8").read()
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", s, flags=re.S))
    body = re.search(r"<body[^>]*>(.*)</body>", s, flags=re.S).group(1)
    P("=" * 70)
    P("FILE", fn)

    # --- spacing numbers ---
    nums = []
    for m in re.finditer(r"(?:padding|margin|gap|top|bottom|left|right)\s*:\s*([^;{}]+);", css):
        for v in re.findall(r"(-?\d+)px", m.group(1)):
            n = abs(int(v))
            if n:
                nums.append(n)
    for m in re.finditer(r"(?:padding|margin|gap)[^:]*:\s*([^;\"']+)", body):
        for v in re.findall(r"(-?\d+)px", m.group(1)):
            n = abs(int(v))
            if n:
                nums.append(n)
    c = collections.Counter(nums)
    P("  间距数值(去重升序):", sorted(c))
    P("  间距总出现次数:", len(nums), " 不同取值:", len(c))
    mod4 = sum(1 for n in nums if n % 4 == 0)
    mod8 = sum(1 for n in nums if n % 8 == 0)
    P("  能被4整除: %d/%d = %.1f%%   能被8整除: %d/%d = %.1f%%" %
      (mod4, len(nums), 100.0 * mod4 / len(nums), mod8, len(nums), 100.0 * mod8 / len(nums)))
    off = collections.Counter(n for n in nums if n % 4)
    P("  非4倍数取值分布:", dict(sorted(off.items())))

    # --- line-height coverage ---
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    text_rules = [(sel.strip(), d) for sel, d in rules
                  if "font-size" in d and "letter-spacing" not in d.replace("letter-spacing", "X", 0)]
    with_fs = [(sel, d) for sel, d in rules if re.search(r"font-size\s*:", d)]
    with_lh = [(sel, d) for sel, d in with_fs if re.search(r"line-height\s*:", d)]
    P("  声明 font-size 的规则:", len(with_fs), " 其中同时声明 line-height:", len(with_lh))
    P("  缺 line-height 的选择器:", [sel for sel, d in with_fs if not re.search(r"line-height\s*:", d)])
    lh_vals = sorted(set(re.findall(r"line-height\s*:\s*([^;}]+)", css)))
    P("  line-height 取值:", lh_vals)

    # --- radius / shadow / colors ---
    P("  border-radius 用到的数值:", sorted(set(re.findall(r"border-radius:\s*([^;}]+)", css))))
    shadows = re.findall(r"box-shadow:\s*([^;}]+)", css)
    P("  box-shadow 层数:", len(shadows))
    for sh in sorted(set(shadows)):
        P("     -", sh)
    hexes = collections.Counter(x.lower() for x in re.findall(r"#[0-9A-Fa-f]{6}", css + body))
    rgba = collections.Counter(re.findall(r"rgba\([^)]*\)", css + body))
    P("  十六进制色 数:", len(hexes), dict(hexes))
    P("  rgba 色 数:", len(rgba))
    P("  不同颜色总数:", len(hexes) + len(rgba))

    # --- element count ---
    P("  -- 结构统计 --")
    P("  卡片类元素(含 class card/hcard/ecard/pcard/shot/mod/glass...):", len(re.findall(r'class="[^"]*(?:card|hcard|ecard|pcard|shot|mod|glass|pmod|chartbox|inp|gbox|insight|recover|next)[^"]*"', body)))
    P("  pill/胶囊(999px) 使用者数量:", css.count("border-radius:999px") + css.count("border-radius: 999px"))
    P("  em-dash/间隔号 '·' 出现:", (css + body).count("·"))
    P("  括号/引号中文感叹号:", sum((css + body).count(c) for c in "！？"))

P("")
P("DONE")
io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_grid_out.txt"),
        "w", encoding="utf-8").write("\n".join(out))
print("written")
