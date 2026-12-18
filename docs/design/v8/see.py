import base64, io, json, sys, urllib.request
from PIL import Image
KEY = None
for line in open(r"C:\Users\13067\.dsh\.credentials.yaml", encoding="utf-8"):
    if "ZHINAO_API_KEY" in line:
        KEY = line.split(":", 1)[1].strip().strip("'\"")
URL = "https://api.360.cn/v1/chat/completions"

def prep(path, maxw=1400, q=86):
    im = Image.open(path).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()

def ask(path, prompt, model="google/gemini-3-pro-preview"):
    body = {"model": model, "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": prep(path)}}]}], "temperature": 0.3}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=180).read())
        return r["choices"][0]["message"]["content"]
    except Exception as e:
        return f"ERR {model}: {e}"

if __name__ == "__main__":
    path, prompt = sys.argv[1], sys.argv[2]
    m = sys.argv[3] if len(sys.argv) > 3 else "google/gemini-3-pro-preview"
    print(ask(path, prompt, m))
