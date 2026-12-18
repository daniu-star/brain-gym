# -*- coding: utf-8 -*-
"""C4：用 seedream 5.5 生成新增页面需要的 4 张底图（同一束晨光、同一间房）。"""
import base64, io, json, re, pathlib, urllib.request, concurrent.futures as cf

ROOT = pathlib.Path(r"D:\健脑")
KEY = None
for line in (pathlib.Path.home() / ".dsh" / ".credentials.yaml").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\s*ZHINAO_API_KEY:\s*['\"]?([^'\"\s]+)", line)
    if m:
        KEY = m.group(1)
        break
assert KEY, "no key"
print("key len", len(KEY))

API = "https://api.360.cn/v1/images/generations"
MODEL = "bytedance/doubao-seedream-5.5"

STYLE = ("photograph, shot on 35mm at f/5.6, natural window light from upper left, "
         "early morning 06:12, warm 4300K, muted desaturated palette of warm sand and "
         "deep foggy teal, soft film grain visible in shadows, no people or only hands, "
         "no text, no logos, no neon, no purple, no blue-glow, quiet and slightly imperfect, "
         "photorealistic, cinematic restraint")

JOBS = [
    ("c4-settle",  "close up of a glass of hot water on a wooden windowsill, steam just "
                   "beginning to dissipate, backlit by cold morning window, dust in the air", 16/10),
    ("c4-trend",   "four small potted plants in a row along a windowsill, each grown a little "
                   "taller than the last, morning sun raking across, long soft shadows", 16/10),
    ("c4-evidence","sunlight passing through a faceted drinking glass onto a worn wooden desk, "
                   "bright caustic patterns scattered on the wood, shallow depth of field", 16/10),
    ("c4-share",   "a blank cream paper card and a fountain pen lying on a linen desk mat, "
                   "low raking morning light, long shadow of the pen across the card", 4/5),
]

def one(job):
    name, prompt, ratio = job
    body = json.dumps({
        "model": MODEL,
        "prompt": f"{prompt}. {STYLE}",
        "size": "1536x1024" if ratio > 1 else "1024x1280",
        "response_format": "url",
    }).encode()
    for attempt in range(3):
        try:
            req = urllib.request.Request(API, data=body, headers={
                "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                js = json.loads(r.read().decode())
            url = js["data"][0]["url"]
            with urllib.request.urlopen(url, timeout=120) as r:
                raw = r.read()
            out = ROOT / "docs/design/pdf/assets" / f"{name}-raw.jpg"
            out.write_bytes(raw)
            return name, len(raw) // 1024, out.stat().st_size > 0
        except Exception as e:
            if attempt == 2:
                return name, str(e)[:90], False
    return name, "fail", False

with cf.ThreadPoolExecutor(max_workers=4) as ex:
    for name, info, ok in ex.map(one, JOBS):
        print(f"{name}: {info} {'OK' if ok else 'FAIL'}")
