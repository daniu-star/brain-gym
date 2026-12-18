"""压字安全区自动收敛：给定每张图的文字区，二分搜索最小的压暗系数，
使所有文字区在最亮 5% 处仍满足 WCAG 对比度 ≥4.6（文字 #F2ECDE）。
"""
import os, json
import numpy as np
from PIL import Image

SRC="docs/design/v6/art-sd/grade"; UI="docs/design/v6/art-sd/ui"
CREAM=(242,236,222)

def rl(c):
    c=np.asarray(c,np.float32)/255
    c=np.where(c<=0.03928,c/12.92,((c+0.055)/1.055)**2.4)
    return float(0.2126*c[0]+0.7152*c[1]+0.0722*c[2])
def contrast(a,b):
    la,lb=rl(a),rl(b); hi,lo=max(la,lb),min(la,lb); return (hi+.05)/(lo+.05)

def crop_to(im,W,H,fx,fy):
    tr=W/H; sr=im.width/im.height
    if sr>tr:
        nw=int(round(im.height*tr)); x=int(round((im.width-nw)*fx)); return im.crop((x,0,x+nw,im.height))
    nh=int(round(im.width/tr)); y=int(round((im.height-nh)*fy)); return im.crop((0,y,im.width,y+nh))

def alpha_map(H,W,zones,k,base=0.10):
    yy,xx=np.mgrid[0:H,0:W]
    t=np.linspace(0,1,H)[:,None]
    al=np.full((H,W),base,np.float32)
    al=np.maximum(al,(np.clip((t-0.16)/0.84,0,1)**1.15*0.72))
    al=np.maximum(al,(np.clip((0.40-t)/0.40,0,1)*1.0))
    for (y0,y1,x0,x1) in zones:
        cy=(y0+y1)/2; cx=(x0+x1)/2
        ry=max((y1-y0)*1.15,70); rx=max((x1-x0)*0.72,110)
        d=np.sqrt(((xx-cx)/rx)**2+((yy-cy)/ry)**2)
        al=np.maximum(al,0.88*np.clip(1-d,0,1)**0.45)
    return np.clip(al*k,0,1)

def measure(arr,zones):
    worst=9.9
    for (y0,y1,x0,x1) in zones:
        reg=arr[y0:y1,x0:x1]
        lum=0.2126*reg[:,:,0]+0.7152*reg[:,:,1]+0.0722*reg[:,:,2]
        p95=float(np.percentile(lum,95))
        worst=min(worst,contrast(CREAM,(p95,)*3))
    return worst

# art: 目标 W,H, fx, fy, 原预算, 文字区（目标坐标系）
SPEC={
 "ART-01":(1440,1024,0.50,0.46,200,[(470,700,70,760),(700,790,70,700),(30,90,60,420)]),
 "ART-04":(840,1536,0.55,0.58,180,[(610,800,40,500),(810,890,40,500),(580,610,40,500),(40,90,40,500)]),
 "ART-13":(780,960,0.50,0.54,72,[(60,120,24,330),(620,760,24,330),(770,830,24,330)]),
 "ART-15":(736,1280,0.50,0.46,96,[(400,640,40,500),(640,780,40,500),(80,140,40,380)]),
}
report={}
BASE_OF={"ART-01":0.10,"ART-04":0.12,"ART-13":0.12,"ART-15":0.45}
for art,(W,H,fx,fy,budget,zones) in SPEC.items():
    BASE=BASE_OF[art]
    im=Image.open(os.path.join(SRC,art+".jpg")).convert("RGB")
    im=crop_to(im,W,H,fx,fy).resize((W,H),Image.LANCZOS)
    arr0=np.asarray(im,np.float32)
    lo,hi=0.0,1.0
    for _ in range(12):
        mid=(lo+hi)/2
        al=alpha_map(H,W,zones,mid,BASE)[:,:,None]
        comp=arr0*(1-al)+np.array([18,17,20],np.float32)*al
        if measure(comp,zones)>=4.6: hi=mid
        else: lo=mid
    al=alpha_map(H,W,zones,hi,BASE)[:,:,None]
    comp=np.clip(arr0*(1-al)+np.array([18,17,20],np.float32)*al,0,255).astype(np.uint8)
    out=Image.fromarray(comp)
    p=os.path.join(UI,art+".jpg")
    for q in (86,82,78,74,70,66):
        out.save(p,quality=q,optimize=True,progressive=True)
        if os.path.getsize(p)//1024<=budget or q==66: break
    c=measure(comp.astype(np.float32),zones)
    report[art]=dict(k=round(hi,3),contrast=round(c,2),kb=os.path.getsize(p)//1024)
    print(f"{art} k={hi:.2f} 最低对比 {c:5.2f}  {os.path.getsize(p)//1024:4d}KB")
json.dump(report,open(os.path.join(UI,"scrim-report.json"),"w"),ensure_ascii=False,indent=2)
