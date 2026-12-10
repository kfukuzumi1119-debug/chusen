# アイコンと OGP 画像を作る（1回だけ）
from PIL import Image, ImageDraw, ImageFont
import os
os.makedirs('src', exist_ok=True)
NAVY=(29,42,74); GOLD=(201,154,46)
def ball(d, cx, cy, r):
    for i in range(r, 0, -1):
        t = i / r
        c = tuple(int(a*(t) + b*(1-t)) for a, b in zip((138,100,16), (255,240,200)))
        d.ellipse([cx-i-r*0.12*(1-t)*3, cy-i-r*0.18*(1-t)*3, cx+i-r*0.12*(1-t)*3, cy+i-r*0.18*(1-t)*3], fill=c)
for s, name in [(48,'favicon-48.png'),(180,'icon-180.png'),(192,'icon-192.png'),(512,'icon-512.png')]:
    im = Image.new('RGB', (s, s), NAVY); d = ImageDraw.Draw(im)
    ball(d, s/2, s/2, int(s*0.32))
    im.save('src/'+name)
font = 'C:/Windows/Fonts/YuGothB.ttc'
if not os.path.exists(font): font = 'C:/Windows/Fonts/meiryob.ttc'
im = Image.new('RGB', (1200, 630), NAVY); d = ImageDraw.Draw(im)
ball(d, 1000, 200, 150)
d.rectangle([0, 600, 1200, 630], fill=GOLD)
d.text((80, 170), '抽選ノート', font=ImageFont.truetype(font, 130), fill=(255,255,255))
d.text((84, 350), 'ポケカ・ウイスキー・ゲーム機・限定品', font=ImageFont.truetype(font, 46), fill=(243,226,179))
d.text((84, 420), '定価で買える抽選販売を、公式の告知で確かめて毎朝まとめ', font=ImageFont.truetype(font, 34), fill=(255,255,255))
im.save('src/og-image.png')
print('ok')
