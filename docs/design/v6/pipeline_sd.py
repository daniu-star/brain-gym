"""seedream 版：调色 → 裁切导出 → 压字 scrim，一次跑完。"""
import os, glob, json
import numpy as np
from PIL import Image

SRC="docs/design/v6/art-sd"; GRD=os.path.join(SRC,"grade"); UI=os.path.join(SRC,"ui")
os.makedirs(GRD,exist_ok=True); os.makedirs(UI,exist_ok=True)
PAPER=np.array([246,242,233],np.float32); INK=np.array([23,21,18],np.float32)

def grade(im,sat_cap=0.22,grain=0.055,seed=11):
    a=np.asarray(im.convert("RGB"),np.float32)/255.0
    lum=(0.2126*a[:,:,0]+0.7152*a[:,:,1]+0.0722*a[:,:,2])[...,None]
    mx=a.max(2,keepdims=True); mn=a.min(2,keepdims=True)
    s=np.where(mx>1e-6,(mx-mn)/np.maximum(mx,1e-6),0)
    k=np.where(s>sat_cap,sat_cap/np.maximum(s,1e-6),1.0)
    a=lum+(a-lum)*k
    t=np.clip(lum,0,1)
    warm=(t**1.6)*0.10; cool=((1-t)**1.6)*0.08
    a=a*(1-warm-cool)+PAPER[None,None,:]/255.0*warm+INK[None,None,:]/255.0*cool
    a[...,0]*=1.012; a[...,2]*=0.988
    rng=np.random.default_rng(seed)
    n=np.stack([rng.normal(0,1,a.shape[:2]) for _ in range(3)],-1).astype(np.float32)
    w=grain*(1.35-0.9*t[...,0])
    return Image.fromarray((np.clip(a+n*w[...,None],0,1)*255+.5).astype(np.uint8))

# art: (W,H,budget,fx,fy)
JOBS={
 "ART-01":(1440,1024,200,0.50,0.46),"ART-02":(976,560,48,0.50,0.42),
 "ART-03":(720,480,36,0.50,0.55),"ART-04":(840,1536,180,0.55,0.58),
 "ART-05":(236,368,24,0.50,0.40),"ART-06":(236,368,24,0.50,0.40),
 "ART-07":(236,368,24,0.50,0.40),"ART-08":(236,368,24,0.50,0.40),
 "ART-09":(992,576,56,0.50,0.35),"ART-10":(976,544,52,0.50,0.50),
 "ART-11":(784,544,44,0.50,0.45),"ART-12":(816,736,60,0.50,0.40),
 "ART-13":(780,960,72,0.50,0.54),"ART-14":(684,304,28,0.50,0.50),
 "ART-15":(736,1280,96,0.50,0.46),"ART-16":(960,416,40,0.50,0.50),
 "BG-EV":(1440,420,90,0.50,0.50),
}
SRCMAP={"ART-01":"V6-01","ART-02":"V6-08","ART-03":"V6-16","ART-04":"V6-03","ART-05":"V6-04",
 "ART-06":"V6-05","ART-07":"V6-06","ART-08":"V6-07","ART-09":"V6-09","ART-10":"V6-10",
 "ART-11":"V6-11","ART-12":"V6-14","ART-13":"V6-13","ART-14":"V6-12","ART-15":"V6-13",
 "ART-16":"V6-15","BG-EV":"V6-02"}

def crop_to(im,W,H,fx,fy):
    tr=W/H; sr=im.width/im.height
    if sr>tr:
        nw=int(round(im.height*tr)); x=int(round((im.width-nw)*fx)); return im.crop((x,0,x+nw,im.height))
    nh=int(round(im.width/tr)); y=int(round((im.height-nh)*fy)); return im.crop((0,y,im.width,y+nh))

def bottom(h,start,amax,p=1.35):
    t=np.linspace(0,1,h)[:,None]; return np.repeat(np.clip((t-start)/max(1e-6,1-start),0,1)**p*amax,3,1)
def top(h,end,amax):
    t=np.linspace(0,1,h)[:,None]; return np.repeat(np.clip((end-t)/max(1e-6,end),0,1)*amax,3,1)
def scrim(im,bs,bmax,te,tm):
    W,H=im.size; al=bottom(H,bs,bmax)
    if tm>0: al=np.maximum(al,top(H,te,tm))
    arr=np.asarray(im,np.float32); out=arr*(1-al[:,None,:])+np.array([18,17,20],np.float32)*al[:,None,:]
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8))

SCRIM={"ART-01":(0.00,0.88,0.62,0.62),"ART-04":(0.34,0.76,0.30,0.80),
       "ART-13":(0.34,0.66,0.30,0.58),"ART-15":(0.00,0.72,0.00,0.00)}

stats=[]
for art,(W,H,budget,fx,fy) in JOBS.items():
    src=os.path.join(SRC,SRCMAP[art]+".jpg")
    im=Image.open(src); g=grade(im,seed=abs(hash(art))%999)
    g.save(os.path.join(GRD,art+".jpg"),quality=90,optimize=True,progressive=True)
    im2=crop_to(g,W,H,fx,fy).resize((W,H),Image.LANCZOS)
    if art in SCRIM: im2=scrim(im2,*SCRIM[art])
    out=os.path.join(UI,art+".jpg")
    for q in (84,80,76,72,68,64,60):
        im2.save(out,quality=q,optimize=True,progressive=True)
        if os.path.getsize(out)//1024<=budget or q==60: break
    kb=os.path.getsize(out)//1024
    a=np.asarray(im2,np.float32)/255
    mx=a.max(2); mn=a.min(2); sat=float(np.mean(np.where(mx>1e-6,(mx-mn)/np.maximum(mx,1e-6),0)))
    lum=float(np.mean(0.2126*a[:,:,0]+0.7152*a[:,:,1]+0.0722*a[:,:,2]))
    flag="" if kb<=budget else f" over{budget}"
    print(f"{art} {W}x{H} {kb:4d}KB q{q} sat {sat:.3f} lum {lum:.3f}{flag}")
    stats.append(dict(art=art,src=SRCMAP[art],w=W,h=H,kb=kb,sat=round(sat,3),lum=round(lum,3)))
json.dump(stats,open(os.path.join(UI,"stats.json"),"w"),ensure_ascii=False,indent=2)
print("done",len(stats))
