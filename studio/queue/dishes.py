"""python studio/queue/dishes.py <folder> <sheet.jpg> name name ...: cut pictures drawn on blue, and show them on light and dark."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cutout
from PIL import Image
folder, sheet, *names = sys.argv[1:]
for n in names: cutout.cut(f'{folder}/art/{n}.png', f'{folder}/cut/{n}.webp', mode='blue')
c=min(6,len(names)); rows=-(-len(names)//c); o=Image.new('RGB',(c*330,rows*660),(240,225,200))
for i,k in enumerate(names):
    im=Image.open(f'{folder}/cut/{k}.webp').convert('RGBA'); s=min(310/im.width,310/im.height); im=im.resize((int(im.width*s),int(im.height*s))); x,y=i%c*330,i//c*660
    o.paste(im,(x+10,y+10),im); d=Image.new('RGB',(330,330),(30,20,60)); d.paste(im,(10,10),im); o.paste(d,(x,y+330))
o.save(sheet,quality=90); print(o.size)
