# -*- coding: utf-8 -*-
"""
copy_scan.py — 抽取 v16/out 12 屏全部可见文字，做文案体检。
输出: docs/design/v17/reviews/_copy_scan.json  (UTF-8)
控制台只打印 ASCII。
"""
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

_HERE = os.path.abspath(__file__)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))))
OUT = os.path.join(ROOT, "docs", "design", "v16", "out")
DST = os.path.join(ROOT, "docs", "design", "v17", "reviews", "_copy_scan.json")

FILES = [
    "00-cover.html", "01-landing.html", "02-today.html", "03-trend.html",
    "04-evidence.html", "05-ai.html", "07-mobile.html", "08-switch.html",
    "11-train.html", "12-flanker.html", "13-nback.html", "14-settle.html",
]

JS = r"""
() => {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  let n;
  while ((n = walker.nextNode())) {
    const t = n.nodeValue;
    if (!t || !t.trim()) continue;
    const el = n.parentElement;
    if (!el) continue;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (el.closest('script,style,noscript,svg')) continue;
    out.push({
      text: t.replace(/\s+/g, ' ').trim(),
      tag: el.tagName.toLowerCase(),
      cls: (el.className && el.className.toString().slice(0, 60)) || '',
      fs: st.fontSize,
      top: Math.round(r.top + window.scrollY),
      left: Math.round(r.left)
    });
  }
  return out;
}
"""

CJK = re.compile(r'[\u4e00-\u9fff]')
NUM = re.compile(r'\d+(?:\.\d+)?')

# ---------- B. AI 文风特征 ----------
PATTERNS = [
    ("P01 不是在X而是在Y", r'不是[^。！]{1,14}而是'),
    ("P02 不只是/不仅是/不止是", r'不只[是于]|不仅[是]?|不止是'),
    ("P03 让每一个/每个人", r'让每[一个位个]|每一个'),
    ("P04 每一次/每一格/每一天", r'每一次|每一格|每一天|每一屏'),
    ("P05 重新定义/重新发明", r'重新定义|重新发明|重新想象'),
    ("P06 前所未有/从未有过", r'前所未有|从未有过|史无前例'),
    ("P07 赋能/闭环/底层/心智/颗粒度", r'赋能|闭环|底层|心智|颗粒度'),
    ("P08 沉浸式/无缝/一站式/为你而生", r'沉浸式|无缝|一站式|为你而生'),
    ("P09 在……的路上/把……还给", r'的路上|还给'),
    ("P10 三段同构连排(，…，…，)", r'[^，。；]{2,8}，[^，。；]{2,8}，[^，。；]{2,8}。'),
    ("P11 破折号或冒号总结句", r'——|^[^：]{1,12}：'),
    ("P12 转折连接词开头(而/但/其实)", r'(?:^|[。；])(?:而|但|其实|然而)'),
]

# 用户点名的可疑句
SUSPECT = ["雾在退。", "三步，四分钟。", "哪些敢说，哪些不说。", "只解释，不算数。",
           "按今天的处方来。", "今天只做一件。", "在慢慢抬，但只抬了一格。", "算变化。"]

TERMS = ["余额", "分数", "指数", "读数", "记录", "测量"]

SEP = re.compile(r'[。！？；]')


def raw_lines(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        return f.read().split('\n')


def find_line(lines, s):
    """在源文件里定位文本首次出现的行号(1-based)。"""
    key = s.strip()
    if len(key) < 2:
        return None
    for i, ln in enumerate(lines, 1):
        if key in ln:
            return i
    # 退化: 取前 8 字
    key2 = key[:8]
    for i, ln in enumerate(lines, 1):
        if key2 in ln:
            return i
    return None


def main():
    screens = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 1000})
        for fn in FILES:
            path = os.path.join(OUT, fn)
            pg.goto("file:///" + path.replace('\\', '/'))
            pg.wait_for_timeout(350)
            nodes = pg.evaluate(JS)
            lines = raw_lines(path)
            for nd in nodes:
                nd["line"] = find_line(lines, nd["text"])
            screens.append({"file": fn, "nodes": nodes})
            print("scanned %s -> %d text nodes" % (fn, len(nodes)))
        b.close()

    # ---- 统计 ----
    report = {"screens": [], "corpus": ""}
    corpus_parts = []
    for sc in screens:
        texts = [n["text"] for n in sc["nodes"]]
        blob = "".join(texts)
        corpus_parts.append(blob)
        chars = len(re.sub(r'\s', '', blob))
        cjk = len(CJK.findall(blob))
        # 句子: 按 。！？； 切
        sents = [s.strip() for s in SEP.split(blob) if s.strip()]
        slens = [len(re.sub(r'\s', '', s)) for s in sents]
        report["screens"].append({
            "file": sc["file"],
            "nodes": sc["nodes"],
            "chars": chars,
            "cjk": cjk,
            "n_sent": len(sents),
            "max_sent": max(slens) if slens else 0,
            "max_sent_text": sents[slens.index(max(slens))] if slens else "",
            "sents": sents,
            "excl": blob.count('！') + blob.count('!'),
            "ques": blob.count('？') + blob.count('?'),
        })
    corpus = "".join(corpus_parts)
    report["corpus"] = corpus

    # 12 条特征命中
    pats = []
    for name, rx in PATTERNS:
        r = re.compile(rx)
        per = []
        for s in report["screens"]:
            hits = r.findall("".join(n["text"] for n in s["nodes"]))
            per.append(len(hits))
        pats.append({"name": name, "rx": rx, "total": sum(per), "per": per})
    report["patterns"] = pats

    # 可疑句
    sus = []
    for s0 in SUSPECT:
        hit = []
        for s in report["screens"]:
            for n in s["nodes"]:
                if s0 in n["text"]:
                    hit.append({"file": s["file"], "line": n["line"], "text": n["text"]})
        sus.append({"sent": s0, "hits": hit})
    report["suspect"] = sus

    # 术语
    terms = []
    for t in TERMS:
        per = []
        for s in report["screens"]:
            blob = "".join(n["text"] for n in s["nodes"])
            per.append(blob.count(t))
        terms.append({"term": t, "total": sum(per), "per": per})
    report["terms"] = terms

    # 数字与上下文
    nums = []
    for s in report["screens"]:
        for n in s["nodes"]:
            for m in NUM.finditer(n["text"]):
                a = max(0, m.start() - 14)
                nums.append({"file": s["file"], "line": n["line"], "val": m.group(0),
                             "ctx": n["text"][a:m.end() + 14]})
    report["nums"] = nums

    # 4.4 阈值出现
    report["thr44"] = [{"file": x, "cnt": 0} for x in FILES]
    for i, s in enumerate(report["screens"]):
        blob = "".join(n["text"] for n in s["nodes"])
        report["thr44"][i]["cnt"] = blob.count("4.4")

    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("WROTE %s" % DST)
    print("SCREENS %d CHARS %d" % (len(report["screens"]), len(corpus)))


if __name__ == "__main__":
    main()
