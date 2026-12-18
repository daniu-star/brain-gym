"""用 seedream 5.5 重出 16 张图。
网关事实（已实测）：
  - microsoft/mai-image-2.6 用不了（网关强注 response_format，MAI 不接受，报 11137）
  - bytedance/doubao-seedream-5.5 可用；b64_json 字段返回的是元数据 JSON 串，不是图，
    真正的图在 data[0].url（volces TOS 签名链）
  - size 只认少数组合：1152x1536 -> 2368x1776(4:3) / 2048x2048 -> 2496x1664(3:2) / 其余 -> 3136x1344(21:9)
    所以统一请求 4:3（高度最大 1776），裁切交给 export.py
"""
import json, os, time, urllib.request as u
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

KEY = None
for line in open(os.path.expanduser("C:/Users/13067/.dsh/.credentials.yaml"), encoding="utf-8"):
    if "ZHINAO_API_KEY" in line and ":" in line:
        KEY = line.split(":", 1)[1].strip().strip('"').strip("'")
URL = "https://api.360.cn/v1/images/generations"
MODEL = "bytedance/doubao-seedream-5.5"
OUT = "docs/design/v6/art-sd"; os.makedirs(OUT, exist_ok=True)

jobs = json.load(open("docs/design/v6/jobs.json", encoding="utf-8"))
print(f"jobs: {len(jobs)}")

def one(j):
    out = os.path.join(OUT, j["id"] + ".jpg")
    if os.path.exists(out) and os.path.getsize(out) > 40000:
        return j["id"], "cached", Image.open(out).size
    body = json.dumps({"model": MODEL, "prompt": j["prompt"], "size": "1152x1536", "n": 1}).encode()
    last = None
    for attempt in range(3):
        try:
            req = u.Request(URL, data=body, headers={"Authorization": "Bearer " + KEY,
                                                     "Content-Type": "application/json"})
            d = json.loads(u.urlopen(req, timeout=240).read().decode())
            url = d["data"][0]["url"]
            raw = u.urlopen(url, timeout=180).read()
            tmp = os.path.join(OUT, j["id"] + ".png")
            open(tmp, "wb").write(raw)
            im = Image.open(tmp).convert("RGB")
            im.save(out, quality=92, optimize=True, progressive=True)
            os.remove(tmp)
            return j["id"], f"{len(raw)//1024}KB", im.size
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(3 + attempt * 5)
    return j["id"], "FAIL " + str(last), None

t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as ex:
    res = list(ex.map(one, jobs))
for r in res:
    print(" ", r)
print(f"elapsed {time.time()-t0:.0f}s")
ok = [r for r in res if r[2]]
json.dump([{"id": r[0], "size": list(r[2]) if r[2] else None} for r in res],
          open(os.path.join(OUT, "sizes.json"), "w"), ensure_ascii=False, indent=2)
print(f"ok {len(ok)}/{len(res)}")
