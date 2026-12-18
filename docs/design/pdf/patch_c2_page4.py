"""Replace page 4: drop the annotation-diagram look, make it a real material comparison."""
import re

P = "D:/健脑/docs/design/pdf/mk_c2.py"
s = open(P, encoding="utf-8").read()

NEW = '''
def page4():
    def card(px, py, level, label, cap):
        if level == 0:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;
           background:rgba(255,250,244,.02)">
        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.86)">58–72</div>
      </div>"""
        elif level == 1:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;overflow:hidden;
           background:rgba(255,250,244,.09);backdrop-filter:blur(11px) saturate(1.1);
           box-shadow:inset 0 1px 0 rgba(255,255,255,.18)">
        <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-566px;top:-276px;width:1440px;height:1024px;
             filter:blur(11px) saturate(1.1);opacity:.55">
        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.86)">58–72</div>
      </div>"""
        else:
            inner = f"""
      <div style="position:absolute;left:46px;top:96px;width:308px;height:372px;border-radius:30px;overflow:hidden;
           box-shadow:0 30px 60px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.26),
             inset 0 -50px 70px rgba(8,10,12,.22)">
        <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-566px;top:-276px;width:1440px;height:1024px;
             filter:blur(26px) saturate(1.26) brightness(1.05);opacity:.52;transform:scale(1.04)">
        <div style="position:absolute;inset:0;background:linear-gradient(148deg,rgba(255,250,244,.14),rgba(255,250,244,.045) 46%,rgba(255,250,244,.09))"></div>
        <div style="position:absolute;left:0;top:0;width:100%;height:1px;
             background:linear-gradient(90deg,rgba(255,255,255,.06),rgba(255,255,255,.62) 20%,rgba(255,255,255,.12) 64%,transparent)"></div>
        <div style="position:absolute;left:0;top:0;height:100%;width:1px;
             background:linear-gradient(180deg,rgba(255,255,255,.44),rgba(255,255,255,.06) 48%,transparent)"></div>
        <div style="position:absolute;right:0;bottom:0;width:62%;height:1px;
             background:linear-gradient(90deg,transparent,rgba(150,214,204,.32))"></div>
        <div class="serif" style="position:absolute;left:26px;top:26px;font-size:34px;letter-spacing:-.8px">偏涩</div>
        <div class="mono" style="position:absolute;left:26px;top:92px;font-size:14px;color:rgba(242,236,222,.9)">58–72</div>
      </div>"""
        return f"""
  <div style="position:absolute;left:{px}px;top:232px;width:400px;height:560px;border-radius:26px;overflow:hidden;
       box-shadow:0 30px 70px rgba(0,0,0,.36)">
    <img src="data:image/jpeg;base64,{BG1}" style="position:absolute;left:-520px;top:-180px;width:1440px;height:1024px">
    <div style="position:absolute;inset:0;background:rgba(10,9,12,.10)"></div>
    {inner}
  </div>
  <div style="position:absolute;left:{px}px;top:816px;width:400px">
    <div class="mono" style="font-size:11px;letter-spacing:2.2px;color:rgba(226,241,238,.62)">{label}</div>
    <div style="font-size:13.5px;color:rgba(242,236,222,.84);margin-top:9px;font-weight:300;line-height:1.6">{cap}</div>
  </div>"""

    return f"""
<section class="page" style="background:#0C0B0E">
  <div class="glow" style="left:520px;top:-320px;width:1200px;height:900px;background:radial-gradient(closest-side,rgba(255,158,110,.09),transparent)"></div>
  <div class="serif" style="position:absolute;left:84px;top:84px;font-size:58px;letter-spacing:-1.6px">玻璃不是盒子</div>
  <div style="position:absolute;left:88px;top:172px;font-size:15.5px;color:rgba(242,236,222,.82);font-weight:300">
    同一张照片、同一个位置，只改折射强度。左到右：没有、模糊、折射。
  </div>
  {card(84, 232, 0, "0 层 · 直接压字", "文字贴在照片上。最清楚，也最像贴纸。")}
  {card(522, 232, 1, "1 层 · 只做模糊", "模糊抹平了边缘，卡也跟着糊掉了。")}
  {card(960, 232, 2, "3 层 · 折射", "光被折进卡里，边缘只剩受光的一条。")}
  <div class="mono" style="position:absolute;left:84px;top:944px;font-size:11px;letter-spacing:2.1px;color:rgba(226,241,238,.42)">
    实现口径：backdrop-filter blur 26px + 同源背景对齐缩放 1.04 + 1px 受光边（上 / 左）+ 右下青边
  </div>
</section>"""


def main():'''

s2 = re.sub(r"def page4\(\):.*?\n\ndef main\(\):", NEW, s, flags=re.S)
assert s2 != s, "page4 not replaced"
open(P, "w", encoding="utf-8").write(s2)
print("page4 replaced,", len(s2), "chars")