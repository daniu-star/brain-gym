#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主 agent 自用的素材抓取：Commons 搜索 → 候选下载 → 记录，供人工/读图挑选。
用法：python fetch_lead.py search   # 只搜，打印候选表
      python fetch_lead.py get <id>  # 下载某候选
"""
import io, json, os, re, subprocess, sys, urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw")
UA = "ResnapDesign/1.0 (local design study; contact: local)"

SLOTS = {
    "hero":  (1440, 900), "win": (720, 900), "card": (560, 760),
    "train": (1440, 620), "settle": (900, 900), "band": (1440, 320),
}

QUERIES = {
    "hero":  ["morning light room interior shadow", "sunlight through window wall",
              "dark room window light", "curtain light shadow interior"],
    "win":   ["window rain glass bokeh", "window curtain morning light",
              "blinds shadow wall", "window light dust"],
    "card":  ["glass of water table light", "cup coffee dark table",
              "paper sheet desk light", "hand holding paper"],
    "train": ["desk lamp dark room", "workspace night lamp",
              "table wood surface light", "books desk low light"],
    "settle": ["paper texture close up", "notebook page light",
               "receipt paper macro", "folded paper shadow"],
    "band":  ["light band wall shadow abstract", "wooden floor light stripe",
              "fabric fold light", "wall texture diagonal light"],
}


def curl(url, out=None, timeout=45):
    cmd = ["curl", "-sL", "-m", str(timeout), "-H", "User-Agent: " + UA, url]
    if out:
        cmd = cmd[:1] + ["-o", out] + cmd[1:]
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout if not out else (r.returncode == 0 and os.path.exists(out))


def api(q, limit=12):
    url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search"
           "&gsrsearch=" + urllib.parse.quote(q) +
           "&gsrlimit=%d&gsrnamespace=6&prop=imageinfo&iiprop=url|size|extmetadata&format=json" % limit)
    raw = curl(url)
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return {}


def candidates():
    seen, out = set(), []
    for slot, qs in QUERIES.items():
        sw, sh = SLOTS[slot]
        want = sw / float(sh)
        for q in qs:
            d = api(q)
            pages = d.get("query", {}).get("pages", {})
            for _, v in pages.items():
                ii = (v.get("imageinfo") or [{}])[0]
                w, h = ii.get("width"), ii.get("height")
                u = ii.get("url") or ""
                if not (w and h and u) or w < 1500:
                    continue
                if not re.search(r"\.(jpg|jpeg|png)$", u, re.I):
                    continue
                ar = w / float(h)
                if ar < want * 0.55 or ar > want * 1.9:
                    continue
                if u in seen:
                    continue
                seen.add(u)
                lic = ""
                try:
                    lic = ii["extmetadata"]["LicenseShortName"]["value"]
                except Exception:
                    pass
                out.append(dict(slot=slot, q=q, title=v.get("title", "")[:90], w=w, h=h,
                                ar=round(ar, 2), url=u, lic=lic))
    return out


def main():
    os.makedirs(RAW, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        cs = candidates()
        io.open(os.path.join(ROOT, "_cand.json"), "w", encoding="utf-8").write(
            json.dumps(cs, ensure_ascii=False, indent=1))
        for s in SLOTS:
            row = [c for c in cs if c["slot"] == s]
            print("== %s (%d)" % (s, len(row)))
            for i, c in enumerate(row[:6]):
                print("  [%d] %sx%s ar%s %s | %s" % (i, c["w"], c["h"], c["ar"], c["lic"], c["title"]))
        return
    if len(sys.argv) > 2 and sys.argv[1] == "get":
        cs = json.loads(io.open(os.path.join(ROOT, "_cand.json"), encoding="utf-8").read())
        idx = int(sys.argv[2])
        c = cs[idx]
        name = "%s-%02d.jpg" % (c["slot"], idx)
        p = os.path.join(RAW, name)
        ok = curl(c["url"], p, timeout=90)
        print(name, "ok" if ok else "FAIL", os.path.getsize(p) if os.path.exists(p) else 0)


if __name__ == "__main__":
    main()
