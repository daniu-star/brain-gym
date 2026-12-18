"""落地页底图：顶部 1024 换成 seedream ART-01 压字安全版，其余沿用 v4 的暗场底。"""
import numpy as np, os
from PIL import Image
D=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V4=os.path.join(D,"v4"); UI=os.path.join(D,"v6","art-sd","ui")
base=Image.open(os.path.join(V4,"bg-landing-1440x2716.jpg")).convert("RGB")
hero=Image.open(os.path.join(UI,"ART-01.jpg")).convert("RGB").resize((1440,1024),Image.LANCZOS)
b=np.asarray(base,np.float32); h=np.asarray(hero,np.float32)
# 竖向交叉淡入：0–880 纯 ART-01，880–1080 渐变到旧底（避免硬缝）
H=b.shape[0]; al=np.zeros((H,1,1),np.float32)
al[:880]=1.0
for y in range(880,1080):
    al[y]=((1080-y)/200.0)**1.4
ph=np.zeros_like(b); ph[:1024]=h
mix=b*(1-al)+ph*al
img=Image.fromarray(np.clip(mix,0,255).astype(np.uint8))
p=os.path.join(UI,"landing-art.jpg"); img.save(p,quality=86,optimize=True,progressive=True)
print("landing-art.jpg", os.path.getsize(p)//1024,"KB")
