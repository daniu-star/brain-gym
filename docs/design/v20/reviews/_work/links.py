# -*- coding: utf-8 -*-
import io, os, re, glob, collections

ROOT = r"D:/健脑/docs/design/v18/out"
files = sorted(glob.glob(os.path.join(ROOT, "*.html")))
names = [os.path.basename(f) for f in files]

# inbound links: count references to each screen by filename or by route alias
alias = {
    "00-cover.html": ["00-cover.html"],
    "01-landing.html": ["01-landing.html", "#/landing"],
    "02-today.html": ["02-today.html", "#/today"],
    "03-trend.html": ["03-trend.html", "#/trend"],
    "04-evidence.html": ["04-evidence.html", "#/evidence"],
    "05-ai.html": ["05-ai.html", "#/ai"],
    "07-mobile.html": ["07-mobile.html", "#/mobile"],
    "08-switch.html": ["08-switch.html", "#/switch"],
    "11-train.html": ["11-train.html", "#/train"],
    "12-flanker.html": ["12-flanker.html", "#/flanker"],
    "13-nback.html": ["13-nback.html", "#/nback"],
    "14-settle.html": ["14-settle.html", "#/settle", "#/result"],
    "15-effects.html": ["15-effects.html", "#/effects"],
}
docs = {n: io.open(os.path.join(ROOT, n), encoding="utf-8").read() for n in names}
print("screen            outlinks  inbound  inbound_from")
for n in names:
    hrefs = re.findall(r'href="([^"]+)"', docs[n])
    real = [h for h in hrefs if h not in ("#",)]
    inb = 0
    srcs = []
    for m in names:
        if m == n:
            continue
        for a in alias[n]:
            if a in docs[m]:
                inb += 1
                srcs.append(m)
                break
    print("%-18s %8d %8d  %s" % (n, len(real), inb, ",".join(srcs)))

# JS script bodies
print("\n--- script bodies ---")
for n in names:
    m = re.search(r"(?is)<script>(.*?)</script>", docs[n])
    body = (m.group(1).strip() if m else "")
    print("%-18s scriptlen=%d" % (n, len(body)))
    if n == "12-flanker.html":
        print(body[:800])