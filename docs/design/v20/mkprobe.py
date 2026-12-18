# -*- coding: utf-8 -*-
"""生成文本度量探针：同一段文字，不同 fontSize/lineHeight/对齐，
   看 Ardot 文本框里墨迹相对盒顶的偏移，从而反推排版模型。"""
import io

L = []
L.append('PF=I("66:1",{type:"frame",x:6200,y:0,width:900,height:3200,fill:"#FFFFFF",name:"probe-text-metrics"})')

# 同一个字串，含汉字与数字，便于定位
TXT = "57 国"

CASES = [
    (96, 83), (96, 96), (96, 102), (96, "auto"),
    (176, 144), (176, 176), (176, 200),
    (44, 36), (44, 77),
    (26, 46), (26, 26), (26, 60),
    (17, 30), (15, 26), (15, 15), (15, 40),
]

row = 0
for fs, lh in CASES:
    y = 40 + row * 190
    lh_s = '"auto"' if lh == "auto" else str(lh)
    L.append('A%d=I(PF,{type:"text",x:30,y:%d,width:380,content:"%s",fontSize:%d,lineHeight:%s,'
             'fontName:{family:"Noto Serif SC",style:"SemiBold"},fill:"#111111"})' % (row, y, TXT, fs, lh_s))
    L.append('B%d=I(PF,{type:"text",x:450,y:%d,width:400,content:"%s",fontSize:%d,lineHeight:%s,'
             'fontName:{family:"Noto Serif SC",style:"SemiBold"},fill:"#111111",textAlignHorizontal:"RIGHT"})'
             % (row, y, TXT, fs, lh_s))
    row += 1

# 完全相同的盒子，逐像素参考条：把 y 增加 0/1/2 看亚像素是否量化
base = 40 + row * 190
for k in range(4):
    L.append('C%d=I(PF,{type:"text",x:30,y:%d,width:380,content:"57",fontSize:96,lineHeight:96,'
             'fontName:{family:"IBM Plex Mono",style:"Medium"},fill:"#111111"})' % (k, base + k * 130))

# 对齐方式与垂直对齐探测
base2 = base + 560
L.append('D0=I(PF,{type:"text",x:30,y:%d,width:380,height:200,content:"居中对齐",fontSize:26,lineHeight:26,'
         'fontName:{family:"Noto Sans SC",style:"Regular"},fill:"#111111",textAlignHorizontal:"CENTER"})' % base2)
L.append('D1=I(PF,{type:"text",x:30,y:%d,width:380,height:200,content:"垂直居中",fontSize:26,lineHeight:26,'
         'fontName:{family:"Noto Sans SC",style:"Regular"},fill:"#111111",textAlignVertical:"CENTER"})' % (base2 + 240))
L.append('D2=I(PF,{type:"text",x:30,y:%d,width:380,height:200,content:"底部对齐",fontSize:26,lineHeight:26,'
         'fontName:{family:"Noto Sans SC",style:"Regular"},fill:"#111111",textAlignVertical:"BOTTOM"})' % (base2 + 480))

io.open(r"D:\健脑\docs\design\v20\flat\probe1.txt", "w", encoding="utf-8").write("\n".join(L))
print("ops", len(L))
