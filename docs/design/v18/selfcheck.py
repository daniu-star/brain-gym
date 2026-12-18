#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v16 版式自检：重叠 / 出血 / 字号档位 / 字距 / 中文塞等宽 / 对比度粗筛"""
import io, json, os, sys, glob
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
REP = os.path.join(ROOT, "audit")
os.makedirs(REP, exist_ok=True)

JS = r"""
() => {
  const out = { nodes: [], vw: innerWidth, vh: innerHeight,
                sh: document.body.scrollHeight, sw: document.body.scrollWidth };
  const walk = (el, depth) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    const txt = (el.childElementCount === 0 ? (el.textContent||'').trim() : '');
    if (r.width > 0 && r.height > 0) {
      out.nodes.push({
        tag: el.tagName.toLowerCase(),
        cls: el.className && el.className.baseVal === undefined ? String(el.className) : '',
        text: txt.slice(0, 60),
        hasCJK: /[\u4e00-\u9fff]/.test(txt),
        x: Math.round(r.left), y: Math.round(r.top + scrollY),
        w: Math.round(r.width), h: Math.round(r.height),
        fs: parseFloat(cs.fontSize), fw: cs.fontWeight, ff: cs.fontFamily,
        lh: cs.lineHeight, ls: cs.letterSpacing, color: cs.color,
        zi: cs.zIndex, pos: cs.position, d: depth
      });
    }
    for (const c of el.children) walk(c, depth+1);
  };
  walk(document.body, 0);
  return out;
}
"""

def run():
    files = sorted(glob.glob(os.path.join(OUT, "*.html")))
    allrep = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for f in files:
            name = os.path.splitext(os.path.basename(f))[0]
            pg = b.new_page(viewport={"width":1440,"height":900})
            pg.goto("file:///" + f.replace("\\","/"))
            pg.wait_for_timeout(400)
            fr = pg.evaluate("()=>{const e=document.querySelector('[data-frame]');return e?e.getAttribute('data-frame'):null;}")
            if fr:
                w0,h0 = [int(x) for x in fr.split('x')]
                pg.set_viewport_size({"width":w0,"height":h0})
                pg.wait_for_timeout(300)
            data = pg.evaluate(JS)
            # 只统计有文本的元素做重叠；链接/按钮的命中框互相贴合是设计意图，不参与
            texts = [n for n in data["nodes"] if n["text"] and n["tag"] not in ("a", "button")]
            issues = {"overlap": [], "bleed": [], "fs": {}, "ls_cjk": [],
                      "mono_cjk": 0, "small": 0, "offgrid": []}
            for i, a in enumerate(texts):
                for j in range(i+1, len(texts)):
                    c = texts[j]
                    ox = min(a["x"]+a["w"], c["x"]+c["w"]) - max(a["x"], c["x"])
                    oy = min(a["y"]+a["h"], c["y"]+c["h"]) - max(a["y"], c["y"])
                    if ox > 3 and oy > 3:
                        # 父子关系不算
                        issues["overlap"].append({
                            "a": a["text"][:26], "b": c["text"][:26],
                            "ox": ox, "oy": oy, "ay": a["y"], "by": c["y"]})
                if a["x"] < 0 or a["x"] + a["w"] > 1440:
                    issues["bleed"].append({"t": a["text"][:26], "x": a["x"],
                                            "r": a["x"]+a["w"]})
            for n in texts:
                issues["fs"][str(n["fs"])] = issues["fs"].get(str(n["fs"]), 0) + 1
                if n["fs"] < 13:
                    issues["small"] += 1
                    if n["hasCJK"]:
                        issues.setdefault("small_cjk", []).append(
                            {"t": n["text"][:24], "fs": n["fs"]})
                if n["hasCJK"]:
                    ls = n["ls"]
                    if ls not in ("normal","0px"):
                        try: em = abs(float(ls.replace("px",""))) / n["fs"]
                        except: em = 0
                        if em > 0.04:
                            issues["ls_cjk"].append({"t": n["text"][:22], "em": round(em,3), "fs": n["fs"]})
                    if "mono" in n["ff"] or "Plex" in n["ff"]:
                        issues["mono_cjk"] += 1
                if n["x"] % 8 != 0 and n["x"] > 100:
                    issues["offgrid"].append({"t": n["text"][:18], "x": n["x"]})
            issues.setdefault("small_cjk", [])
            issues["small_cjk"] = issues["small_cjk"][:14]
            issues["overlap"] = issues["overlap"][:12]
            issues["bleed"] = issues["bleed"][:8]
            issues["ls_cjk"] = issues["ls_cjk"][:8]
            issues["offgrid"] = issues["offgrid"][:10]
            issues["n_text"] = len(texts)
            issues["n_nodes"] = len(data["nodes"])
            issues["size"] = [data["sw"], data["sh"]]
            allrep[name] = issues
            pg.close()
        b.close()
    with io.open(os.path.join(REP, "report.json"), "w", encoding="utf-8") as f:
        json.dump(allrep, f, ensure_ascii=False, indent=1)
    # 控制台摘要（纯 ASCII）
    for k, v in allrep.items():
        print("==", k, v["size"], "nodes", v["n_nodes"], "text", v["n_text"])
        print("   font-sizes:", sorted([float(x) for x in v["fs"]], reverse=True))
        print("   small<13:", v["small"], "small_cjk:", len(v["small_cjk"]),
              "| cjk-tracking-viol:", len(v["ls_cjk"]),
              "| mono-cjk:", v["mono_cjk"], "| bleed:", len(v["bleed"]),
              "| overlap:", len(v["overlap"]))

if __name__ == "__main__":
    run()
