#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 VLM 直接审设计稿（DeepSeek 官方多模态端点，read-image 插件同源）。
用法：
  python vlm_audit.py 02-today                 # 单屏
  python vlm_audit.py --all                    # 全十二屏
输出：audit/vlm/<screen>.json + audit/vlm/_summary.json
"""
import base64, io, json, os, re, sys, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
SHOT = os.path.join(ROOT, "shots")
OUT = os.path.join(ROOT, "audit", "vlm")
CRED = os.path.join(os.path.expanduser("~"), ".dsh", ".credentials.yaml")
MODEL = "deepseek-flash"
ENDPOINT = "https://api.deepseek.com/chat/completions"

SYS = """你是一位极度苛刻的平面设计总监，正在审一份中文产品的十二屏设计稿。
你的任务不是夸奖，是**找出问题**。规则：
1. 每条判断必须指向画面上的**具体位置**（如「右侧 660px 影像窗的下三分之一」）与**具体现象**（如「图与纸的交界是一条 1px 直线」）。
2. 禁止空话（"不够自然""缺少层次"）除非紧跟一条可核对的证据。
3. 判分 0-10，7 分以上必须给出反例说明为什么不是更高。
4. 你看到的是一张截图，不要臆测交互与代码。
严格输出 JSON，不要输出任何其它文字。"""

USER_TMPL = """这是「%s」这一屏。请按下列 JSON 结构审它，每项的 evidence 至少 3 条，每条 25-60 字，必须含位置+现象。

{
 "screen": "%s",
 "first_eye": {"what": "第一眼落在什么，一个名词", "why": "为什么（对比/大小/色彩/位置）"},
 "scores": {
   "mechanical": 0-10,
   "ai_taste": 0-10,
   "layering": 0-10,
   "breath": 0-10,
   "natural": 0-10,
   "richness": 0-10,
   "beauty": 0-10
 },
 "evidence": {
   "mechanical": ["..."],
   "ai_taste": ["..."],
   "layering": ["..."],
   "breath": ["..."],
   "natural": ["..."],
   "richness": ["..."]
 },
 "dead_zones": [{"where": "位置", "why": "为什么这里读起来是空的或平的"}],
 "top3_fixes": [{"problem": "一句话", "fix": "一句话，必须可执行"}],
 "one_line": "一句话总评（不超过 40 字）"
}"""

def key():
    txt = io.open(CRED, encoding="utf-8", errors="replace").read()
    m = re.search(r"DEEPSEEK_API_KEY:\s*(\S+)", txt)
    if not m:
        raise SystemExit("no DEEPSEEK_API_KEY")
    return m.group(1).strip()

def b64(path, maxw=1100):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > maxw:
        h = int(im.height * maxw / im.width)
        im = im.resize((maxw, h), Image.LANCZOS)
    # 超长页只取前 2.2 屏高度，避免单图过大
    cap = int(im.width * 2.2)
    if im.height > cap:
        im = im.crop((0, 0, im.width, cap))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return base64.b64encode(buf.getvalue()).decode(), im.size

def ask(screen, api_key, retries=2):
    path = os.path.join(SHOT, screen + ".png")
    data, size = b64(path)
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYS},
            {"role": "user", "content": [
                {"type": "text", "text": USER_TMPL % (screen, screen)},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + data}},
            ]},
        ],
        "temperature": 0.3,
        "max_tokens": 7000,
        "response_format": {"type": "json_object"},
    }
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=raw, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + api_key,
    })
    last = None
    for i in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                js = json.loads(r.read().decode("utf-8"))
            txt = js["choices"][0]["message"]["content"]
            raw_txt = txt
            if "```" in txt:
                txt = re.sub(r"^[\s\S]*?```(?:json)?", "", txt)
                txt = re.sub(r"```[\s\S]*$", "", txt)
            a, b = txt.find("{"), txt.rfind("}")
            if a >= 0 and b > a:
                txt = txt[a:b + 1]
            try:
                obj = json.loads(txt)
            except Exception:
                obj = {"screen": screen, "_raw": raw_txt}
            obj["_img"] = list(size)
            obj["_usage"] = js.get("usage", {})
            return obj
        except Exception as e:
            last = e
            time.sleep(2 + i * 3)
    return {"screen": screen, "_error": repr(last), "_img": list(size)}

def main():
    os.makedirs(OUT, exist_ok=True)
    k = key()
    args = sys.argv[1:]
    screens = args if args and args[0] != "--all" else sorted(
        f[:-4] for f in os.listdir(SHOT) if f.endswith(".png") and not f.startswith("_"))
    res = {}
    for s in screens:
        t0 = time.time()
        obj = ask(s, k)
        res[s] = obj
        io.open(os.path.join(OUT, s + ".json"), "w", encoding="utf-8").write(
            json.dumps(obj, ensure_ascii=False, indent=1))
        st = "ERR " + obj.get("_error", "")[:60] if "_error" in obj else \
             "scores=" + str(obj.get("scores")) + " | " + str(obj.get("one_line"))[:40]
        print("%-13s %5.1fs %s" % (s, time.time() - t0, st), flush=True)
    io.open(os.path.join(OUT, "_summary.json"), "w", encoding="utf-8").write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print("saved", OUT)

if __name__ == "__main__":
    main()
