# -*- coding: utf-8 -*-
"""Quantitative audit of html-v10 design sources. Read-only."""
import re, os, json, sys, collections
from html.parser import HTMLParser

ROOT = r"D:\健脑\docs\design\html-v10"
OUT = r"D:\健脑\docs\design\v14\_html_stats.json"

FILES = ["01-landing","02-today","03-settlement","04-trend","05-evidence",
         "06-ai","07-mobile","08-share","09-switch","10-assistant",
         "11-games","12-flanker","13-nback","14-switch-result",
         "15-explain","16-coach","17-refuse"]

TAG_RE = re.compile(r"<[^>]+>")
STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
SCRIPT_RE = re.compile(r"<script[^>]*>.*?</script>", re.S | re.I)
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;\"']+)")
HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})\b")
FONT_RE = re.compile(r"font-size\s*:\s*([0-9.]+)px")
RECT_RE = re.compile(r"left\s*:\s*(-?[0-9.]+)px\s*;\s*top\s*:\s*(-?[0-9.]+)px\s*;\s*width\s*:\s*([0-9.]+)px\s*;\s*height\s*:\s*([0-9.]+)px")

def hex2rgb(h):
    h = h.lstrip('#')
    if len(h) == 3: h = ''.join(c*2 for c in h)
    if len(h) == 8: h = h[:6]
    if len(h) == 4: h = ''.join(c*2 for c in h[:3])
    try: return tuple(int(h[i:i+2],16) for i in (0,2,4))
    except: return None

def hue_of(rgb):
    r,g,b = [x/255 for x in rgb]
    mx, mn = max(r,g,b), min(r,g,b)
    d = mx-mn
    if d < 1e-6: return None, 0.0
    if mx == r: h = 60*(((g-b)/d) % 6)
    elif mx == g: h = 60*((b-r)/d + 2)
    else: h = 60*((r-g)/d + 4)
    s = 0 if mx == 0 else d/mx
    return h, s

HUES = [("红 0-15/345-360",0,15),("橙 15-45",15,45),("黄 45-70",45,70),
        ("黄绿 70-95",70,95),("绿 95-160",95,160),("青 160-200",160,200),
        ("蓝 200-260",200,260),("紫 260-300",260,300),("品红 300-345",300,345)]

def hue_bucket(h):
    if h is None: return "无彩"
    for name,a,b in HUES:
        if a <= h < b: return name
    return "红 0-15/345-360" if h >= 345 else "其他"

class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = collections.Counter()
        self.inline_styles = []
        self.texts = []
        self._skip = 0
    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        d = dict(attrs)
        st = d.get("style")
        if st: self.inline_styles.append((tag, st))
        if tag in ("style","script"): self._skip += 1
    def handle_endtag(self, tag):
        if tag in ("style","script") and self._skip: self._skip -= 1
    def handle_data(self, data):
        if self._skip: return
        t = data.strip()
        if t: self.texts.append(t)

def analyze(path):
    raw = open(path, encoding="utf-8", errors="replace").read()
    styles = " ".join(STYLE_RE.findall(raw))
    body = SCRIPT_RE.sub(" ", raw)
    body_no_style = STYLE_RE.sub(" ", body)
    c = Collector(); c.feed(body_no_style)

    # ---- rect / grid ----
    rects = RECT_RE.findall(raw)
    lefts = [float(r[0]) for r in rects]; tops = [float(r[1]) for r in rects]
    ws = [float(r[2]) for r in rects]; hs = [float(r[3]) for r in rects]
    def align(vals, m):
        if not vals: return 0.0, 0, len(vals)
        ok = sum(1 for v in vals if abs(v/m - round(v/m)) < 1e-6 or abs((v % m)) < 1e-6 or abs((v % m) - m) < 1e-6)
        return ok/len(vals)*100, ok, len(vals)

    # ---- font sizes ----
    fs_all = [float(x) for x in FONT_RE.findall(styles)] + \
             [float(m) for _, st in c.inline_styles for m in FONT_RE.findall(st)]
    fs = collections.Counter(fs_all)

    # ---- colors ----
    colors = collections.Counter()
    for _, st in c.inline_styles:
        for h in HEX_RE.findall(st): colors[h.lower()] += 1
    for h in HEX_RE.findall(styles): colors[h.lower()] += 1
    rgb_colors = collections.Counter()
    for h, n in colors.items():
        rgb = hex2rgb(h)
        if rgb: rgb_colors[rgb] += n
    buckets = collections.Counter()
    sat_vals = []
    for (r,g,b), n in rgb_colors.items():
        h, s = hue_of((r,g,b))
        if s < 0.08 or max(r,g,b) > 245 and min(r,g,b) > 235:
            buckets["无彩/纸白"] += n
        else:
            buckets[hue_bucket(h)] += n
            sat_vals.append(s)

    # ---- text ----
    texts = c.texts
    full = "".join(texts)
    cjk = sum(1 for ch in full if '\u4e00' <= ch <= '\u9fff')
    latin = sum(1 for ch in full if ch.isascii() and ch.isalnum())
    digits = sum(1 for ch in full if ch.isdigit())
    # sentences
    sents = [s for s in re.split(r"[。！？；\n]", full) if s.strip()]
    lens = [len(s) for s in sents]

    # ---- spacing / radius ----
    spacing = collections.Counter(re.findall(r"(?:gap|padding|margin)[a-z-]*\s*:\s*([0-9.]+px)", raw))
    radius = collections.Counter(re.findall(r"border-radius\s*:\s*([^;\"']+)", raw))
    lines_hair = len(re.findall(r"height\s*:\s*1px|border-bottom\s*:\s*1px|border-top\s*:\s*1px", raw))

    return {
        "file": os.path.basename(path),
        "bytes": len(raw.encode("utf-8")),
        "tags": dict(c.tags),
        "elem_total": sum(c.tags.values()),
        "rect_count": len(rects),
        "grid8_left": align(lefts, 8), "grid4_left": align(lefts, 4),
        "grid8_top": align(tops, 8), "grid4_top": align(tops, 4),
        "grid8_w": align(ws, 8), "grid8_h": align(hs, 8),
        "unique_lefts": len(set(lefts)), "unique_tops": len(set(tops)),
        "font_sizes": dict(sorted(fs.items())),
        "font_size_levels": len(fs),
        "font_size_instances": sum(fs.values()),
        "color_hex_unique": len(colors),
        "color_instances": sum(colors.values()),
        "hue_buckets": dict(buckets),
        "hue_families_sat": len([k for k in buckets if k not in ("无彩/纸白",)]),
        "sat_mean": round(sum(sat_vals)/len(sat_vals), 3) if sat_vals else 0,
        "sat_max": round(max(sat_vals), 3) if sat_vals else 0,
        "text_runs": len(texts),
        "chars_total": len(full),
        "chars_cjk": cjk, "chars_latin": latin, "chars_digit": digits,
        "sentences": len(sents),
        "sent_mean_len": round(sum(lens)/len(lens), 1) if lens else 0,
        "sent_max_len": max(lens) if lens else 0,
        "spacing_values": dict(spacing.most_common(20)),
        "spacing_unique": len(spacing),
        "radius_unique": len(radius), "radius_values": dict(radius.most_common(12)),
        "hairlines_1px": lines_hair,
        "has_img": c.tags.get("img", 0),
        "has_svg": c.tags.get("svg", 0),
        "has_input": c.tags.get("input", 0) + c.tags.get("textarea", 0),
        "has_button": c.tags.get("button", 0),
        "has_photo_bg": len(re.findall(r"background-image\s*:\s*url\(", raw)),
        "has_gradient": len(re.findall(r"linear-gradient|radial-gradient", raw)),
        "has_glass": len(re.findall(r"backdrop-filter", raw)),
        "has_shadow": len(re.findall(r"box-shadow", raw)),
        "letter_spacing": len(re.findall(r"letter-spacing", raw)),
        "line_height": len(re.findall(r"line-height", raw)),
        "_texts": texts,
    }

res = {}
for f in FILES:
    p = os.path.join(ROOT, f + ".html")
    if os.path.exists(p):
        res[f] = analyze(p)

# cross-screen duplicate sentences (>=8 chars)
sent_map = collections.defaultdict(set)
for f, d in res.items():
    for s in re.split(r"[。！？；\n]", "".join(d["_texts"])):
        s = re.sub(r"\s+", "", s)
        if len(s) >= 8: sent_map[s].add(f)
dups = {s: sorted(v) for s, v in sent_map.items() if len(v) >= 2}

# all numbers in copy
nums = collections.Counter()
for f, d in res.items():
    for m in re.findall(r"\d+(?:\.\d+)?%?", "".join(d["_texts"])): nums[m] += 1

for f in res: res[f].pop("_texts", None)

json.dump({"screens": res, "dup_sentences": dups, "numbers": dict(nums.most_common(60))},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK", OUT, "screens:", list(res))
