import sys, random, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
OUT = Path(sys.argv[1])
COL = {'maanen':((20,30,80),(120,90,170)),'huset':((40,30,60),(210,150,70)),'viggo':((15,45,40),(120,170,90)),
       'ulven':((20,35,70),(170,200,230)),'skyen':((40,80,140),(240,190,150)),'skibet':((10,40,70),(60,150,170)),
       'droemme':((45,25,70),(230,140,90)),'karla':((60,30,30),(240,180,90))}
def img(w,h,c1,c2,seed,moon=True):
    random.seed(seed); im=Image.new('RGB',(w,h))
    d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/h; d.line([(0,y),(w,y)],fill=tuple(int(c1[i]*(1-t)+c2[i]*t) for i in range(3)))
    for _ in range(w*h//4000):
        x,y=random.randrange(w),random.randrange(int(h*.7)); r=random.choice([1,1,2])
        d.ellipse([x-r,y-r,x+r,y+r],fill=(255,245,220))
    if moon:
        glow=Image.new('L',(w,h),0); g=ImageDraw.Draw(glow); cx,cy,R=int(w*.72),int(h*.32),int(h*.16)
        g.ellipse([cx-R*2,cy-R*2,cx+R*2,cy+R*2],fill=90); glow=glow.filter(ImageFilter.GaussianBlur(R))
        im=Image.composite(Image.new('RGB',(w,h),(255,235,190)),im,glow)
        ImageDraw.Draw(im).ellipse([cx-R,cy-R,cx+R,cy+R],fill=(255,240,205))
    d=ImageDraw.Draw(im); pts=[(0,h)]
    for x in range(0,w+40,40): pts.append((x,h*.82-40*random.random()))
    pts.append((w,h)); d.polygon(pts,fill=tuple(int(v*.45) for v in c1))
    return im
for k,(a,b) in COL.items():
    img(1774,887,a,b,k).save(OUT/f'{k}_art.webp',quality=80)
    s=Image.new('RGB',(1254,1254))
    for i in range(4):
        q=img(627,627,a,b,k+str(i),moon=i%2==0); s.paste(q,((i%2)*627,(i//2)*627))
    s.save(OUT/f'{k}_scenes.webp',quality=80)
print('ok')
