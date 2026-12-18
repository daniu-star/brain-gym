# -*- coding: utf-8 -*-
"""把 copy/v2-<page>.json 的改写结果落回 src/pages/<page>.html"""
import io, os, re, sys, json, html

PAGES = ["00-cover","01-landing","02-today","03-trend","04-evidence","05-ai",
         "07-mobile","08-switch","11-train","12-flanker","13-nback","14-settle"]
SRC = os.path.join("src","pages")
CP  = os.path.join("copy")

PROTECT = ["工作记忆","注意控制","加工速度","认知灵活","情景记忆","有据","待证","不说","不做","MDC","4.4","14.4"]
DIGITS = re.compile(r"\d+(?:\.\d+)?")

def safe(a, b):
    """只放行风格改动：数字不变、五维与证据档位不变、题名不被重命名、长度不失控。"""
    if set(DIGITS.findall(a)) != set(DIGITS.findall(b)):
        return False, "num"
    for w in PROTECT:
        if (w in a) != (w in b):
            return False, "protect:" + w
    if len(a) >= 8:
        if len(b) < len(a) * 0.45 or len(b) > len(a) * 1.45:
            return False, "len"
    if re.search(r"[？?！!]", b):
        return False, "punct"
    return True, ""

def norm(s):
    return re.sub(r"\s+", " ", s).strip()

def apply_page(page, dry=False):
    jp = os.path.join(CP, "v2-%s.json" % page)
    if not os.path.exists(jp):
        return None
    d = json.load(io.open(jp, encoding="utf-8"))
    src, out = d["src"], d["out"]
    hp = os.path.join(SRC, page + ".html")
    s = io.open(hp, encoding="utf-8").read()
    hit = miss = 0
    missed = []
    rej = []
    for a, b in zip(src, out):
        a, b = norm(a), norm(b)
        if not a or a == b:
            continue
        ok, why = safe(a, b)
        if not ok:
            rej.append("(%s) %s" % (why, a[:24]))
            continue
        done = False
        for cand in (a, html.escape(a, quote=False)):
            if cand in s:
                s = s.replace(cand, b, 1)
                hit += 1; done = True; break
        if not done:
            # 允许源串在 HTML 里被标签切开：按前 8 字定位并整体替换
            head = a[:8]
            if len(head) >= 6 and head in s:
                i = s.index(head); j = s.find("</", i)
                if j > i and (j - i) < 220:
                    s = s[:i] + b + s[j:] if "<" not in s[i:j] else s
                    hit += 1; done = True
        if not done:
            miss += 1; missed.append(a[:40])
    if not dry:
        io.open(hp, "w", encoding="utf-8", newline="\n").write(s)
    return hit, miss, missed, rej

if __name__ == "__main__":
    tot = 0
    for p in PAGES:
        r = apply_page(p)
        if r is None:
            print("%-12s (no v2)" % p); continue
        hit, miss, missed, rej = r
        tot += hit
        print("%-12s applied %3d  missed %2d" % (p, hit, miss))
        for m in missed[:4]:
            print("      MISS:", m)
        if rej:
            print("      rejected %d: %s" % (len(rej), "; ".join(rej[:3])))
    print("total applied", tot)
