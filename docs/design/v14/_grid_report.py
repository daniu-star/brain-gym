# -*- coding: utf-8 -*-
"""网格与纵向节奏：逐屏列出 left/top 唯一值、8px 命中率、相邻间距。"""
import re, os, json, collections
ROOT = r"D:\健脑\docs\design\html-v10"
FILES = ["11-games","12-flanker","13-nback","14-switch-result","15-explain","16-coach","17-refuse",
         "01-landing","02-today","03-settlement","04-trend","05-evidence","06-ai","07-mobile","08-share"]
L = re.compile(r"left\s*:\s*(-?[0-9.]+)px")
T = re.compile(r"top\s*:\s*(-?[0-9.]+)px")
R = re.compile(r"right\s*:\s*(-?[0-9.]+)px")

def on(v, m):
    return abs(v - round(v/m)*m) < 0.01

out = {}
for f in FILES:
    p = os.path.join(ROOT, f + ".html")
    if not os.path.exists(p): continue
    s = open(p, encoding="utf-8", errors="replace").read()
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S)
    lefts = sorted({float(x) for x in L.findall(s)})
    tops  = sorted({float(x) for x in T.findall(s)})
    # 排除 0 与全幅 1440（画布基准，不算网格决策）
    lf = [v for v in lefts if v not in (0.0, 1440.0)]
    tp = [v for v in tops if v not in (0.0, 900.0)]
    h8 = [v for v in lf if on(v,8)]; h4 = [v for v in lf if on(v,4)]
    t8 = [v for v in tp if on(v,8)]; t4 = [v for v in tp if on(v,4)]
    gaps = [round(tp[i+1]-tp[i],1) for i in range(len(tp)-1)]
    out[f] = {
        "lefts": lf, "tops": tp,
        "left_n": len(lf), "left_8": len(h8), "left_4": len(h4),
        "left_8_pct": round(len(h8)/len(lf)*100,1) if lf else 0,
        "left_4_pct": round(len(h4)/len(lf)*100,1) if lf else 0,
        "top_n": len(tp), "top_8": len(t8), "top_4": len(t4),
        "top_8_pct": round(len(t8)/len(tp)*100,1) if tp else 0,
        "top_4_pct": round(len(t4)/len(tp)*100,1) if tp else 0,
        "vgaps": gaps,
        "vgap_unique": len(set(gaps)),
        "off8_left": [v for v in lf if not on(v,8)][:12],
        "off8_top": [v for v in tp if not on(v,8)][:12],
    }
json.dump(out, open(r"D:\健脑\docs\design\v14\_grid_stats.json","w",encoding="utf-8"),
          ensure_ascii=False, indent=1)
for f,v in out.items():
    print(f"{f:18s} left {v['left_8_pct']:5.1f}%(8) {v['left_4_pct']:5.1f}%(4) of {v['left_n']:2d} | "
          f"top {v['top_8_pct']:5.1f}%(8) {v['top_4_pct']:5.1f}%(4) of {v['top_n']:2d} | "
          f"vgaps {v['vgaps']} uniq={v['vgap_unique']}")
